# Existing Architecture (as received)

```
epa-sea-level.csv --> src/data_loader.py --> src/analysis.py --> src/visualization.py --> app.py (6 tabs)
 (CSIRO, NOAA)         load, calibrate,        linregress,          Plotly figures         Streamlit
                       splice, quality         polyfit, CI,
                       report                  insights
sea_level_predictor.py / main.py : freeCodeCamp certification (matplotlib), independent of src/
```

* `data_loader.py` - schema constants, `load_sea_level_data`, `_calibration_offset` (mean overlap offset), `build_continuous_series` (CSIRO <= 2013, calibrated NOAA after), `DataQualityReport`.
* `analysis.py` - `fit_linear` (OLS + analytic PI), `fit_polynomial` (deg 2 + covariance PI), in-sample R2/MAE/RMSE, `generate_insights`.
* `visualization.py` - Plotly builders with a light theme.
* `app.py` - one page, sidebar controls (year, model, rolling window), KPI row, six tabs; `@st.cache_data` on data loading.
* Tooling: pytest, Ruff (E,F,W,I,UP,B), Dockerfile (python:3.11-slim), docker-compose, `.streamlit/config.toml` (light theme).
* Dependencies: streamlit, pandas, numpy, scipy, matplotlib, plotly.

Coupling notes: `analysis` and `visualization` import column constants from `data_loader`; `app.py` fits models on every rerun (cheap at n = 144).
