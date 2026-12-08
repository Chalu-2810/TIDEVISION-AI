# Architecture Decisions

| # | Decision | Reason |
|---|---|---|
| 1 | Keep `epa-sea-level.csv` at the repo root; no copy in `data/raw/` | The certification code reads it by relative name; a duplicate could drift. `data/` holds generated outputs and hand-curated metadata. |
| 2 | Keep the v2 modules importable; old dashboard moved to `legacy_app.py`; `src/visualization.py` became `src/visualization/legacy.py` with lazy re-exports | No working functionality removed; package name collision resolved. |
| 3 | Fix `_calibration_offset` to raise instead of returning 0.0; fix `draw_plot` with one `dropna` | Violated "never silently use a zero offset"; certification function produced NaN lines (H-6, H-8). |
| 4 | Default calibration = mean over all overlap years, with window sensitivity and a CSIRO-only mode | Transparent and consistent with v2 results; the offset trend is flagged everywhere rather than hidden. |
| 5 | Conservative inference = wider of Newey-West and AR(1)-adjusted intervals | Residual lag-1 r ~ 0.9; OLS intervals are ~3x too narrow. |
| 6 | Empirical (rolling-origin error quantile) intervals by default; classical OLS shown for contrast | Intervals are validated by back-test rather than assumed. |
| 7 | Drift/persistence baselines mandatory; Diebold-Mariano before claiming superiority | Prevents "best model by in-sample R-squared" (H-2). |
| 8 | Chart builders return plain dict specs | Testable without Plotly (not installable in the build environment) and strict-JSON checked; the UI wraps with `plotly.graph_objects.Figure`. |
| 9 | Own HAC/AR(1)/DM/diagnostic implementations (numpy/scipy) instead of statsmodels | statsmodels unavailable; each is unit-tested against known behaviour. No ARIMA. |
| 10 | 10 pages instead of 13 | Pipeline + Quality/Lineage merged; Exploratory + Statistical merged; Model Intelligence + Diagnostics merged: less navigation, same content. (Phase 7 later added pages 11 and 12, so the dashboard now has 12 pages.) |
| 11 | No database, no microservices | Single 144-row CSV; the pipeline runs in well under a second. |
| 12 | PDF/Excel/CSV/JSON exports; CSV/Excel formula-injection guard | Requested exports; user-visible strings could start with `=`. |
