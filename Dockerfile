# TIDEVISION AI - container image (single service, no orchestration needed)
# Build: docker build -t tidevision-ai .
# Run:   docker run --rm -p 8501:8501 tidevision-ai
# Health: curl -fs http://localhost:8501/_stcore/health   (prints "ok")
FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

# Unprivileged user (created first so COPY --chown works without a recursive chown layer).
RUN useradd --create-home --uid 10001 tidevision
WORKDIR /app

# Dependencies first: this layer is rebuilt only when requirements.txt changes.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY --chown=tidevision:tidevision src/ src/
COPY --chown=tidevision:tidevision streamlit_app/ streamlit_app/
COPY --chown=tidevision:tidevision data/metadata/ data/metadata/
COPY --chown=tidevision:tidevision .streamlit/ .streamlit/
COPY --chown=tidevision:tidevision app.py legacy_app.py sea_level_predictor.py main.py epa-sea-level.csv ./

# Writable location for optional pipeline output (data/processed is generated, never committed).
RUN mkdir -p data/processed && chown tidevision:tidevision data/processed
USER tidevision

# Fail the build if the shipped dataset does not match its recorded SHA-256.
RUN python -m src.data.pipeline --verify-only

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=4)" || exit 1

# Verify data integrity at every start, then replace the shell with Streamlit (so signals reach it).
ENTRYPOINT ["sh", "-c", "python -m src.data.pipeline --verify-only && exec streamlit run app.py --server.address=0.0.0.0 --server.port=8501"]
