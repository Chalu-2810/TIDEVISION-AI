# Docker Guide

**Runtime status: BLOCKED / NOT VERIFIED.** The author's environment has no Docker daemon (`docker info` -> "failed to connect to the docker API at unix:///var/run/docker.sock"), so the image has never been built or started by the author. The configuration was reviewed statically only. The CI `docker` job builds the image, starts it and polls the health endpoint; it has not run yet.

## What the image does
* Base `python:3.11-slim-bookworm` (Streamlit 1.66+ requires Python >=3.11).
* Layering: `requirements.txt` is installed before application files, so code changes do not reinstall dependencies.
* Contains only what the app needs: `src/`, `streamlit_app/`, `data/metadata/`, `.streamlit/`, `app.py`, `legacy_app.py`, the two certification files and `epa-sea-level.csv`. Tests, docs, scripts, git history, caches, `.env*` and `.streamlit/secrets.toml` are excluded by `.dockerignore`.
* Runs as non-root user `tidevision` (uid 10001); files are owned via `COPY --chown`.
* `RUN python -m src.data.pipeline --verify-only` fails the **build** if the dataset checksum does not match; the entrypoint repeats the check at **every start**.
* Streamlit is headless with usage statistics off; CORS/XSRF protection stays on. Listens on `0.0.0.0:8501` inside the container.
* No secrets are embedded; none are required.

## Commands
```bash
docker build -t tidevision-ai .
docker run --rm -p 8501:8501 tidevision-ai
# in another terminal - health check (prints: ok)
curl -fs http://localhost:8501/_stcore/health
docker inspect --format '{{.State.Health.Status}}' <container>   # starting -> healthy
docker exec <container> id -u                                      # expect 10001
```
The command-line port (8501) overrides `STREAMLIT_SERVER_PORT`; to use another host port run `-p 9000:8501`. The image has **never been built here** (base-image pull blocked); see `WINDOWS_VALIDATION_GUIDE.md` section 9 for the exact smoke test.
Compose (one service): `docker compose up --build`. It publishes the port on `127.0.0.1` only, sets `no-new-privileges` and drops all capabilities; change the port mapping to `"8501:8501"` to expose it on your network. Those compose hardening options are unverified at runtime.

## Health check
`HEALTHCHECK` calls `http://127.0.0.1:8501/_stcore/health` with Python's `urllib` (no curl needed in the slim image), every 30 s, 5 s timeout, 30 s start period, 3 retries.

## Troubleshooting
| Symptom | Fix |
|---|---|
| Build stops at `--verify-only` | `epa-sea-level.csv` differs from the registry checksum; restore it |
| Container exits immediately | `docker logs <container>`; look for an `ERROR:` line from the integrity check |
| Health stays `starting` | first start loads libraries; wait for the start period, then check logs |
| Cannot reach the app | check the port mapping and that nothing else uses 8501 |

## Known limitations
Dependencies are range-pinned, not hash-pinned or locked, so rebuilds on different days can differ; the base image tag is not pinned by digest; no image vulnerability scan has been run; the image has not been run read-only.
