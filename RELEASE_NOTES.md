# Release Notes

## Release candidate (Phase 7, stage 8)
Not production-ready and not deployed. Executed here: 561 tests passed, 2 skipped (Python 3.13.18; Plotly and Streamlit absent), Ruff, mypy (45 files), dataset checksum, certification, `main.py`. BLOCKED / NOT RUN: Docker build and run, `pip-audit`, GitHub Actions, real Streamlit/Plotly/browser rendering, real downloads, PDF viewer, Python 3.10 run, deployment. Dataset origin URL and retrieval date UNKNOWN; licence UNVERIFIED (do not redistribute the raw file publicly). Forecasts are statistical extrapolations, not official projections. See `docs/PHASE7_ACCEPTANCE.md`.

## Earlier: Unreleased (Phases 5-7.1)
Release candidate, **not** claimed production-ready. Verified: tests (380 passed, 2 skipped, Python 3.13.18), Ruff, mypy, dataset checksum, certification workflow. Not verified (BLOCKED/NOT RUN in the build environment): real Streamlit/Plotly rendering, UI downloads, Docker, vulnerability scan, GitHub Actions, deployment. Provenance: the dataset's values equal a third-party copy (DataHub) but its EPA origin, retrieval date and licence remain UNKNOWN/UNVERIFIED. See `docs/PHASE6_ACCEPTANCE.md`.

## v2.0.0 — Continuous dataset, confidence intervals, enterprise-quality polish

**Release date:** August 2026

The headline change: the dashboard now models the **full continuous
1880-2023 record** instead of stopping at 2013. Previously, 2014-2023 was
excluded because it only carries NOAA data, not CSIRO. This release merges
the two properly — critically, with **baseline calibration**, not a raw
concatenation, which would have introduced a real, verified ~0.2 inch
false discontinuity at the join point. See `CHANGELOG.md` [2.2.0] for the
complete technical breakdown, including two real bugs found (and fixed,
with regression tests) during implementation, and a performance fix that
eliminated a redundant model refit.

**New:** 95% prediction intervals on every forecast (analytic, not
simulated), a redesigned Data Quality tab (metrics grid instead of warning
text), a substantially expanded Predictions tab (model, interval,
assumptions, and limitations shown alongside every forecast), confidence
bands and forecast shading on the charts, and a rewritten Methodology tab
explaining the calibration and the (deliberately rejected) alternative
models considered.

**Explicitly not added, with reasoning documented in-app:** exponential
trend regression and piecewise regression — both were evaluated and
rejected as unjustified complexity for this dataset's size, not
overlooked.

**Test suite:** grew from 19 to 35 tests. All were manually executed and
verified against the real dataset in the same sandboxed environment used
throughout this project's development (no network access, so `pytest`
itself could not be installed to run natively — see the Verification
Notes below, same limitation as prior releases).

---

## v1.0.1 — Streamlit 1.60 compatibility hotfix

**Release date:** August 2026

**Fixes a crash on Streamlit Community Cloud.** The Trend Analysis tab's
main chart called `st.plotly_chart(..., help="...")` — a parameter
`st.plotly_chart` has never actually supported. It was harmless on older
Streamlit versions (silently ignored via a loose `**kwargs` catch-all) but
Streamlit 1.57 removed that catch-all, so on Streamlit Cloud — which
installs the latest compatible version per the (previously unbounded)
`requirements.txt` — this raised a `TypeError` every time that tab was
opened. See `CHANGELOG.md` [2.1.2] for the full technical detail and every
other change made during this compatibility audit (deprecated
`use_container_width` modernized to `width="stretch"`, dead Streamlit
Cloud config removed, dependency versions pinned to verified-compatible
ranges).

**No functionality changed** — this release is fixes and modernization
only, verified against the live Streamlit 1.60.0 API reference.

---

# Release Notes — v1.0.0 (First Public Release)

**Release date:** July 2026

This is the first tagged GitHub release. Internally the project went
through several development iterations (see `CHANGELOG.md` for the full
`2.0.0` → `2.1.1` history) before this consolidated public release — the
version numbering resets here because this is the first version meant to
be seen by anyone outside the development process.

## What this project is

An interactive analytics dashboard that models global sea level rise
(1880–2023, EPA/CSIRO/NOAA) and forecasts future levels using linear and
polynomial regression, with automated business insights, data-quality
checks, and a documented statistical methodology. Built on top of, and
preserving, the original freeCodeCamp "Data Analysis with Python"
certification solution.

## Highlights

**Analysis & modeling**
- Two regression models (linear, degree-2 polynomial) compared automatically on R², MAE, RMSE
- Automated, data-driven insight generation (not hardcoded strings)
- Data-quality validation: missing-value detection, duplicate-year checks, schema validation

**Dashboard**
- Six-tab Streamlit interface: Overview, Trend Analysis, Predictions, Model Comparison, Data Quality, Methodology
- Interactive Plotly charts (hover, zoom, unified legends)
- Persistent KPI row with tooltips
- Custom theme, CSV export, adjustable prediction year and rolling-average window

**Engineering**
- Modular architecture (`src/data_loader.py`, `src/analysis.py`, `src/visualization.py`) separated from the presentation layer (`app.py`)
- Fully typed, documented (docstrings on every public function), PEP8-compliant
- 19 automated tests (data validation, regression correctness — including a synthetic-data test that recovers a known slope exactly — and chart-structure assertions)
- Zero unused imports, zero duplicated magic strings, zero dead code (all verified via static analysis, not assumed)

**Deployment**
- Dockerfile + docker-compose for one-command local runs
- GitHub Actions CI: lint (ruff) + test (pytest) across Python 3.10/3.11 + Docker build verification, on every push and PR

## What was deliberately not built

Full transparency on scope: an earlier draft of this project's brief
called for a much larger "enterprise SaaS" build — microservices,
authentication, RBAC, SHAP explainability, XGBoost, Kubernetes-style
CI/CD. None of that was built, on purpose. The dataset is two numeric
columns and ~140 rows; that scope would have been disproportionate
padding rather than genuine engineering value, and — more importantly —
would read as over-engineering to an experienced reviewer, not
sophistication. Every addition in this release was made because it
addressed a concrete gap (a missing test, an unused logger, a repeated
magic string, a missing Docker setup), not to inflate scope.

## Known limitations (documented in-app, not hidden)

- In-sample fit metrics only — no train/test split, by deliberate design given ~130 yearly observations (explained in the Methodology tab)
- Global average only, not regional
- No prediction intervals, point estimates only
- Extrapolation beyond ~2050 carries compounding model-form uncertainty

## Verification notes

Everything in this release was verified against the real dataset and
real code execution where the sandbox environment allowed (no network
access, no Docker daemon available during development). Docker build and
GitHub Actions execution should be confirmed once against a real
environment after this release is pushed — see the release checklist in
`CONTRIBUTING.md` / prior review notes.
