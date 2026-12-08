# Upgrade Roadmap

| Phase | Deliverable | Addresses |
|---|---|---|
| 1 | `src/data/*`: schema, validation report, explicit calibration with failure modes and sensitivity, provenance JSON, pipeline | H-3, H-6, H-7, M-6 |
| 2-3 | `src/analytics/*`: descriptive, trends, HAC-robust statistics, computed insights | H-4, H-5 |
| 3 | `src/models`, `src/evaluation`: baselines, linear/polynomial/ridge, rolling-origin validation, empirical intervals | H-2, H-5 |
| 4 | `src/diagnostics`: residual tests, acceleration and start-year sensitivity | H-4, H-5 |
| 5 | `src/reporting`: CSV/Excel/PDF/JSON exports | - |
| 6 | Themed multipage Streamlit app on top of the above (`app.py`, `streamlit_app/`) | I-1 |
| 7 | Tests (unit, integration, scientific), Ruff, mypy, restored CI on `master` and `main` | H-1, M-1, M-4, M-5 |
| 8-9 | Docker fix, security notes, full docs, truthful README | M-2, M-3, L-4 |
| 10 | Independent review and status table | - |

Constraints: legacy modules (`sea_level_predictor.py`, `main.py`, `src/data_loader.py`, `src/analysis.py`, `src/visualization.py`) stay importable; the old dashboard moves to `legacy_app.py`.
Out of scope without network access: live refresh from NOAA/CSIRO (endpoint formats unverified), screenshots, a real Streamlit launch, ARIMA (statsmodels absent).
