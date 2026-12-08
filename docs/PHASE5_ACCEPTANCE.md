# Phase 5 - audit, integration review and acceptance report

> Superseded for provenance and test counts by [`PHASE6_ACCEPTANCE.md`](PHASE6_ACCEPTANCE.md) (Phase 6 re-executed the checks and partly resolved provenance). Kept unchanged below as the Phase 5 record.

Status labels: **PASSED** (executed, succeeded), **FAILED**, **BLOCKED** (environment prevented it), **NOT RUN**, **REVIEWED** (inspected by reading, not executed).
Environment: Python 3.13.18, pandas 3.0.5, NumPy 2.5.3, SciPy 1.18.1, scikit-learn 1.9.1, matplotlib 3.11.2, openpyxl 3.1.5, reportlab 5.0.1. Plotly, Streamlit and statsmodels were **not installed** and could not be installed (network and package installs disabled). Docker CLI present, no daemon. `gh` token failed authentication.

## 5.1 Audit

| Area | Finding | Action |
|---|---|---|
| Certification workflow | `main.py`, `sea_level_predictor.py` `draw_plot()` unchanged; `tests/test_certification.py` passes; `python main.py` exits 0 | none needed |
| Architecture | Layered (`data` -> `analytics/models/evaluation/diagnostics` -> `analysis_service` -> UI/reporting), no circular or duplicated pipeline found by inspection; UI pages are thin | none; no restructuring |
| Unfinished features | No TODO/FIXME markers. Only `NotImplementedError` is the abstract model base class (intended) | none |
| Broken references | Four historical docs (CHANGELOG, RELEASE_NOTES, ARCHITECTURE_DECISIONS, UPGRADE_ROADMAP) mention `src/visualization.py`, which became the `src/visualization/` package in v3. They are history and the ADR already says so | left unchanged (history) |
| README | Missing sections: capabilities, data dictionary, Docker, deployment, project structure, architecture diagram; claimed numbers were "computed, not typed" although typed by hand | rewritten; numbers now guarded by a test |
| Screenshot guide | Described the removed v2 tabs and a README section that did not exist | rewritten for the v3 pages |
| Reproducibility | Dependencies are ranges, no lock file; rebuilding the pipeline rewrites `generated_at_utc` in the committed `provenance.json` (cosmetic diff on every rebuild) | documented as limitation; not changed (a lock file cannot be generated or tested without network) |
| Portfolio/publication material | None existed | `docs/PORTFOLIO.md`, `docs/GITHUB_PUBLICATION.md` |
| Version strings | `pyproject.toml` and `src/config.py` both 3.0.0 | test added |

Earlier-phase acceptance criteria were re-read in `docs/IMPLEMENTATION_PROGRESS.md` and CHANGELOG; no regression against them was found by the checks below.

## 5.2 End-to-end integration (executed)
`tests/integration/test_end_to_end.py` runs the real file through load, clean, validate, calibrate, build, analytics, models, rolling-origin evaluation, diagnostics, uncertainty and export (PDF/Excel/CSV) and checks determinism. Unit labels (inches), year ranges and the data-source labels are consistent across stages (asserted by the data and integration tests). Raw-data immutability and checksum corruption detection are tested (labelled SYNTHETIC corrupted copies only). No synthetic data is used as primary analytical data. Provenance remains UNKNOWN/UNVERIFIED.

## 5.3 Scientific review (REVIEWED + executed tests)
* Chronological splitting, no leakage (`test_no_future_leakage_in_rolling_origin`, `test_tuned_ridge_does_not_peek_at_future`, `test_hindcast_has_actuals_and_ignores_future`), deterministic seeds: tests exist and pass.
* Validation versus held-out test phases are reported separately; baselines always present; the README states that test-phase ranking at long horizons is inconclusive.
* Calibration inference uses the conservative HAC/AR(1) p-value (Phase 4.1); the spliced series is labelled assumption-based everywhere reviewed (README, dashboard banner, docs).
* Quadratic curvature is described as shape of the statistical record, not proof of physical acceleration (analysis notes, Methodology page, README).
* **Methodology was not changed in Phase 5.** Limits that remain: approximate p-values at n = 21 overlap years, no change-point test, overlapping multi-year test cases.

## 5.4 Dashboard
The existing ten pages already provide the brand theme, KPI cards with definitions, filters (series, calibration window, test period, years, columns, sources), loading spinner, error and empty states, provenance and integrity visibility, uncertainty charts and downloads. **No visual redesign was made**: without Streamlit or a browser the result could not be seen, and unverifiable styling changes were judged riskier than leaving a working design. Real rendering: **BLOCKED**.

## 5.5 Checks
| # | Check | Status | Evidence |
|---|---|---|---|
| 1 | Full pytest | **PASSED** | 225 passed, 0 failed, 2 skipped (Plotly module; real Streamlit AppTest) |
| 2 | CI guard tests | **PASSED** | 10 passed; guard on the real suite exits 1 because of the 2 skips (correct behaviour) |
| 3 | Dataset checksum | **PASSED** | `3664535a20c45493a78098c058036a1509b55744bc181c98432bc98ab5249bf5` matches the registry |
| 4 | Pipeline rebuild | **PASSED** | exit 0 (only `generated_at_utc` in `provenance.json` changed; reverted) |
| 5 | Certification workflow | **PASSED** | certification + legacy tests 30 passed; `python main.py` exit 0; certification files unmodified |
| 6 | Ruff | **PASSED** | all checks passed |
| 7 | Mypy | **PASSED** | no issues in 38 source files |
| 8 | Plotly visualization tests | **BLOCKED** | Plotly not installable; 8 tests skipped |
| 9 | Real Streamlit AppTest | **BLOCKED** | Streamlit not installable; skipped |
| 10 | Dashboard launch and navigation | **BLOCKED** | no Streamlit/browser |
| 11 | Export functionality | **PARTIAL** | PDF/Excel/CSV generators are executed by the integration tests; the dashboard download buttons themselves are BLOCKED |
| 12 | Docker build and health check | **BLOCKED** | Docker CLI present, no daemon |
| 13 | Security / dependency scan | **PARTIAL** | tracked-file scan for credential patterns found none (one prose mention of "secrets" in a doc); `pip-audit` BLOCKED (no network) |
| - | GitHub Actions | **NOT RUN** | `gh` token failed authentication; no remote configured |
| - | Python 3.10-3.12 | **PARTIAL** | 3.11 and 3.12 syntax compile OK; tests only on 3.13. A Python 3.10-incompatible `tomllib` import in a new test was caught by review and replaced |

New in Phase 5: `tests/test_release_consistency.py` (9 tests: README numbers match computed insights, version strings agree, doc links resolve, README sections present, no embedded missing images, no production-readiness claim, provenance stays UNKNOWN/UNVERIFIED).
Predicted (not executed) results in a fully equipped environment: 233 passed / 1 skipped with Plotly only, 234 passed / 0 skipped with Plotly and Streamlit.

## 5.6 Deployment readiness (REVIEWED)
Dockerfile (python 3.11-slim, non-root uid 10001, checksum check at build and start, HEALTHCHECK), `.dockerignore` (excludes tests, docs, `.env`, secrets), `.gitignore` (`.env`, `.streamlit/secrets.toml`, `data/processed/`), compose bound to 127.0.0.1 with `no-new-privileges` and `cap_drop: ALL`, CI with read-only permissions. A search of tracked files for key/token/password patterns found no credentials (see 5.5). Remaining: unpinned dependency ranges; Docker, CI and deployment never executed. **No deployment was performed; no deployment URL exists.** Instructions: `docs/DEPLOYMENT_GUIDE.md`, `docs/GITHUB_PUBLICATION.md`.

## 5.7 Documentation
README rewritten with all twenty requested sections (screenshots: none, honestly stated; results: only the verified ones; licence: MIT code, data UNVERIFIED). `docs/PORTFOLIO.md` has the repository description, topics, portfolio summary, LinkedIn text and resume text without invented metrics.

## 5.8 Release
The commit hash, archive size, entry count and archive SHA-256 cannot be written inside the commit and archive they describe; they are reported in the delivery message and can be recomputed with `git rev-parse HEAD` and `sha256sum tidevision-ai.zip` (archive built with `git archive --format=zip --prefix=tidevision-ai/ HEAD`).
Acceptance verdict: the repository is a **credible, tested portfolio release candidate**. It is **not** claimed to be production-ready: dashboard rendering, Docker, GitHub Actions, the vulnerability scan and deployment are unverified, and the dataset's origin and licence are UNKNOWN/UNVERIFIED.
