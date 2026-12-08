# Portfolio and publication copy

Every statement below is limited to what is verified in this repository. No performance, user, business-impact or deployment claims are made, and none should be added unless they become true and evidenced.

## GitHub repository description (one line)
Reproducible sea-level analytics and forecasting dashboard: validated EPA/CSIRO/NOAA data, HAC-robust statistics, chronological back-testing against baselines, and honest uncertainty. Python, Streamlit, Plotly.

## Suggested GitHub topics
`sea-level` `climate-data` `data-science` `data-analysis` `time-series` `forecasting` `streamlit` `plotly` `python` `pandas` `statistics` `data-provenance` `reproducible-research` `pytest` `docker` `github-actions`

## Portfolio summary
TIDEVISION AI turns a freeCodeCamp sea-level regression exercise into an end-to-end analytics project. It validates and checksums the source data, documents the provenance honestly (including what is unknown), calibrates two measurement systems (CSIRO tide gauges and NOAA satellite altimetry) with an explicit sensitivity analysis, and tests whether the calibration assumption holds using serial-correlation-robust inference (Newey-West HAC and AR(1)). The forecasting layer compares persistence and drift baselines with linear, quadratic and regularised polynomial models using chronological rolling-origin evaluation with a separate held-out test phase, Diebold-Mariano comparisons, and empirical prediction intervals. The main finding is a cautionary one: no model was shown to beat the drift baseline, and classical OLS intervals badly under-covered in back-testing. A twelve-page Streamlit dashboard exposes the pipeline, statistics, models, diagnostics and downloadable reports, with the scope and limits of every result stated next to it. The suite has 200+ automated tests, and a CI guard that cannot hide failed or skipped tests.

## LinkedIn project description
Built TIDEVISION AI, a Python/Streamlit sea-level analytics and forecasting platform on EPA/CSIRO/NOAA global-mean data. Focus on rigour over flash: checksum-verified data with explicit provenance, a CSIRO-NOAA calibration whose adequacy I tested with autocorrelation-robust statistics, chronological back-testing against naive baselines, and empirical prediction intervals. Finding: the simple drift baseline was not beaten by any candidate model. Stack: pandas, NumPy, SciPy, Plotly, Streamlit, pytest, Ruff, mypy, Docker, GitHub Actions. #DataScience #DataAnalytics #Python #TimeSeries

## Resume-ready description
**TIDEVISION AI - Sea-Level Analytics & Forecasting Platform** | Python, pandas, SciPy, Plotly, Streamlit, pytest, Docker
* *Data analytics:* built a validated data pipeline (schema/range checks, logged cleaning, SHA-256 integrity and provenance record) and a 12-page interactive dashboard (implemented; browser rendering not yet validated) with filters, KPI definitions, and CSV/Excel/PDF exports.
* *Data science:* compared baselines with linear, quadratic and ridge-polynomial models using rolling-origin chronological validation, Diebold-Mariano tests and empirical prediction intervals; found that no model beat the drift baseline and that classical OLS intervals under-covered.
* *Statistics:* tested a CSIRO-to-NOAA calibration assumption with Newey-West HAC, AR(1) and block-bootstrap inference; quantified false-positive rates by simulation.
* *Engineering:* 200+ pytest tests, Ruff/mypy, a CI guard that fails on failures and skips, Dockerised app with start-up data-integrity check.

## Interview talking points (all verifiable in the repo)
* Why the drift baseline was kept as the default even though the test phase is suggestive at long horizons (validation-based selection, 20 overlapping test cases).
* Why a significant quadratic coefficient is not proof of physical acceleration.
* The CI bug found and fixed: `pytest | tee` swallowing failures without `pipefail`.
* The OLS p-value defect in the calibration check and the measured error rates of OLS, HAC/AR(1) and bootstrap inference.
