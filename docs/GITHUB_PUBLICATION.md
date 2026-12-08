# GitHub publication handoff

No push to GitHub has been performed from the build environment (the available `gh` token failed authentication, and no remote is configured). Do the steps below yourself.

## Before publishing
1. Unzip the release archive and review it (`unzip tidevision-ai.zip`; use `unzip`, not a tool that drops file permissions, or `scripts/ci_pytest_guard.sh` loses its executable bit).
2. `python -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt`
3. Run `bash scripts/ci_pytest_guard.sh`. With Plotly and Streamlit installed the expected outcome is **zero skips**; the guard fails otherwise. Record the real counts - they are expected to differ from the author's environment (see README Testing).
4. Run `ruff check .`, `mypy`, `python -m src.data.pipeline --verify-only`.
5. Launch `streamlit run app.py`, open all twelve pages, change the sidebar controls, generate the PDF and a download. Capture screenshots (see `assets/screenshots/README.md`).
6. Optional: `docker build -t tidevision-ai .` and `docker run --rm -p 8501:8501 tidevision-ai`; confirm `curl -fs http://localhost:8501/_stcore/health` prints `ok`.

## Publish
```bash
git init -b main && git add . && git status      # review the list; confirm no .env, caches or data/processed
git commit -m "TIDEVISION AI initial public release"
gh repo create tidevision-ai --public --source=. --remote=origin --push
```
(Or create the empty repo in the web UI and `git remote add origin <url> && git push -u origin main`.) The workflow triggers on pushes to `main` or `master`.

## After publishing
* Open the Actions tab and confirm the CI run on Python 3.10-3.13. If a Python 3.10 job fails because of a dependency resolution issue, record it honestly in the README rather than weakening the guard.
* Paste the description and topics from `docs/PORTFOLIO.md` into the repository settings.
* Optionally enable Dependabot alerts and run `pip install pip-audit && pip-audit -r requirements.txt`.
* Only after you have genuinely deployed and checked it, add a deployment URL to the README.

## Licence note
The code is MIT. The dataset's origin and licence remain UNKNOWN/UNVERIFIED: its values equal a third-party copy (DataHub, 2026-11-28) but were not verified against EPA's own file, and one source reports a CSIRO "unaltered, acknowledged" use condition. Before a public release either (a) clear redistribution with the data owners, or (b) replace `epa-sea-level.csv` with a file you downloaded from the official source, following `docs/DATA_ACQUISITION_GUIDE.md` (run `python -m scripts.compare_with_reference` first and record URL, date and checksum), or (c) keep the README provenance table exactly as it is and accept the stated risk. Do not remove the attribution to EPA, CSIRO and NOAA.
