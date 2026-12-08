# Deployment Guide

**Status: prepared, not deployed.** No live deployment exists. Nothing in this guide was exercised in a real Streamlit session, a browser, Docker or GitHub Actions by the author (see `IMPLEMENTATION_PROGRESS.md` for what was actually run). Treat these steps as reviewed instructions, not as verified results.

## 1. Requirements
* Python 3.10+ (declared in `pyproject.toml`). **Streamlit 1.66 (14 Oct 2026) dropped Python 3.10**, so on 3.10 pip resolves an older Streamlit (>=1.57, <1.66); use Python 3.11+ for the newest Streamlit. The Docker image uses 3.11.
* Dependencies are version-*ranges* in `requirements.txt` (no lock file), so two installs on different days can resolve different versions. For a reproducible environment, run `pip freeze > constraints.txt` after a successful install and install with `pip install -r requirements.txt -c constraints.txt`. CI uploads each job's `pip freeze` as an artifact.

## 2. Local setup (virtual environment)
Linux / macOS:
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt          # runtime + pytest, ruff, mypy
python -m src.data.pipeline --verify-only    # SHA-256 of epa-sea-level.csv vs registry (exit 0 = match)
python -m src.data.pipeline                  # validate, calibrate, write data/processed + data/metadata/provenance.json
streamlit run app.py                         # http://localhost:8501
```
Windows PowerShell:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python -m src.data.pipeline --verify-only
streamlit run app.py
```
The dashboard does **not** need `data/processed/`; it recomputes everything from `epa-sea-level.csv` (that file is generated output and is not committed). Running the pipeline CLI refreshes `data/metadata/provenance.json`, a tracked snapshot whose timestamp changes on each run.

## 3. Configuration
No secrets are needed. Optional variables are listed in `.env.example`; **no `.env` file is read automatically** - export variables in your shell or pass `--env-file` to Docker.
| Variable | Meaning | Default |
|---|---|---|
| `TIDEVISION_DATA_DIR` | directory containing `metadata/source_registry.json` (and receiving `processed/`) | `./data` |
| `STREAMLIT_*` | any Streamlit option, e.g. `STREAMLIT_SERVER_PORT`, when running `streamlit run app.py` directly. **Not for the port/address in Docker**: the image passes `--server.port=8501 --server.address=0.0.0.0` on the command line, which wins over the environment; use `-p HOST:8501` | see `.streamlit/config.toml` |

The raw dataset is always `epa-sea-level.csv` at the repository root (the certification code reads it by that relative name). Paths are built with `pathlib`, so they work on Windows, Linux and in the container.

## 4. Data integrity and failure behaviour
* `python -m src.data.pipeline --verify-only` exits 0 on a checksum match, 1 on a mismatch, 2 on a missing file/registry (one-line `ERROR:` message, no traceback).
* The Docker build and every container start run the same check; the container will not start Streamlit if it fails.
* In the app, a missing or unreadable dataset shows an error and stops; a checksum mismatch shows a sidebar warning (it is not fatal, because a deliberately updated file is legitimate - update `expected_sha256` in the registry when you do that).
* The application never substitutes synthetic data for missing real data.

## 5. Streamlit Community Cloud (not attempted)
Repository root, main file `app.py`, dependencies from `requirements.txt`, theme from `.streamlit/config.toml`, no secrets. Choose Python 3.11 or newer in the app's advanced settings (check the current Community Cloud UI; this was not tested). After deploying, open all twelve pages and generate each of the six reports on *Insights & Reports* (Markdown, PDF, CSV bundle, JSON manifest) and open the PDF in a viewer. **Dataset licence:** the licence of `epa-sea-level.csv` is UNVERIFIED and its origin URL and retrieval date are UNKNOWN, so do not publish or redistribute the raw dataset (for example in a public repository or image registry) until the licence is established; the reports and downloads contain derived statistics only. Forecasts are statistical extrapolations, never official projections. The free tier has limited memory/CPU; the first load runs the full evaluation pipeline (cached afterwards).

## 6. Docker
See `DOCKER_GUIDE.md`. CI/CD: `CI_CD_GUIDE.md`. Security: `SECURITY.md`.

## 7. Troubleshooting
| Symptom | Likely cause / fix |
|---|---|
| `ERROR: Data file not found` | run from the repository root; do not move `epa-sea-level.csv` |
| `ERROR: Source registry not found` | `TIDEVISION_DATA_DIR` points at a directory without `metadata/source_registry.json` |
| `checksum mismatch` | the CSV was edited or replaced; restore it or update the registry deliberately |
| `No matching distribution found for streamlit` on 3.10 | pip index unreachable, or use Python 3.11+ |
| Port 8501 busy | `streamlit run app.py --server.port 8502` |
| Blank charts | Plotly missing - `pip install -r requirements.txt` |

## 8. Known deployment limitations
Real Streamlit rendering, Docker, GitHub Actions and Community Cloud have not been verified by the author; there is no dependency lock file; no vulnerability scan has been run locally (CI has an advisory `pip-audit` job that has not yet run); no authentication, rate limiting or monitoring; no persistent storage (container output is ephemeral).
