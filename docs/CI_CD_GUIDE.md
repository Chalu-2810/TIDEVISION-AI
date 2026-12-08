# CI/CD Guide

**Status: workflow written and YAML-parsed; it has never run on GitHub Actions.** Do not treat CI as passing until a real run says so.

`.github/workflows/ci.yml` triggers on push to `main`/`master`, on pull requests and manually (`workflow_dispatch`). Permissions are read-only; superseded runs on the same ref are cancelled.

## Jobs
**`test`** - matrix Python 3.10, 3.11, 3.12, 3.13 (`fail-fast: false`), per entry:
1. install `requirements-dev.txt` (pip cache keyed on both requirements files) and upload `pip freeze` as an artifact;
2. fail early if Streamlit or Plotly cannot be imported (so the real-Streamlit test can never be silently absent);
3. `ruff check .`;
4. `mypy` (3.12 entry only - the configured type-check target);
5. `python -m src.data.pipeline --verify-only` (dataset SHA-256);
6. `python -m src.data.pipeline` (derived data rebuilt from the committed dataset; nothing generated is committed);
7. certification contract: `tests/test_certification.py`, `tests/test_data_loader.py`, `tests/test_analysis.py`, then `python main.py` with a headless matplotlib backend;
8. the full `pytest -rs`, which **fails the job if any test is reported as skipped**.

**`audit`** - advisory `pip-audit -r requirements.txt` (`continue-on-error`, so a finding is visible but does not block).

**`docker`** (needs `test`) - build the image (including the build-time checksum check), run it, poll `/_stcore/health` for up to 60 s, assert the container user is not root, print the container logs.

## How to trigger and review a run (nothing below has been done)
1. Push the repository to GitHub (see `GITHUB_PUBLICATION.md`; check the dataset licence question first). Pushing to `main`/`master` or opening a pull request starts the workflow.
2. Manual run: Actions tab, workflow "CI", "Run workflow"; or `gh workflow run ci.yml --ref <branch>` then `gh run watch` / `gh run view --log`.
3. Review: every `test` matrix entry green (the pytest step fails on any skip, so a green job means zero skips), `docker` job green (health poll and non-root check), the `audit` job log and the `pip freeze` artifacts. The `audit` job is advisory: read its findings even when it is green.
4. A red job is a result; record it, do not re-run until green without reading it. Only a real run's link and conclusion may be recorded as PASSED.

## Python versions
`pyproject.toml` declares `>=3.10`. Streamlit 1.66.0 (14 Oct 2026) dropped Python 3.10, so the 3.10 job installs an older Streamlit (>=1.57,<1.66). If that becomes impractical, raise `requires-python` to 3.11 and remove 3.10 from the matrix. Python 3.13 was used for the author's own test runs; 3.10-3.12 syntax was parsed but never executed by the author.

## Dependencies
Bounded ranges, no lock file (see `DEPLOYMENT_GUIDE.md` for how to freeze one). Actions are pinned to major versions (`@v4`/`@v5`), not commit SHAs.

## Run the same checks locally
```bash
pip install -r requirements-dev.txt
ruff check . && mypy
python -m src.data.pipeline --verify-only && python -m src.data.pipeline
pytest -rs
MPLBACKEND=Agg python main.py            # writes sea_level_plot.png (git-ignored)
```
