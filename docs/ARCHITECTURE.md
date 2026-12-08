# Architecture

```
epa-sea-level.csv (raw, unchanged)
   |  src/data: ingestion -> cleaning -> validation -> calibration -> transformation -> provenance   (pipeline.py)
   v
analytical series (+ provenance.json)
   |  src/analytics: descriptive, trends, statistical (HAC/AR1), insights
   |  src/models + src/evaluation: baselines, regression, rolling-origin validation, comparison, empirical intervals
   |  src/diagnostics: residuals, sensitivity
   v
src/analysis_service.py  ->  AnalysisBundle (one call; pure Python)
   |-> src/reporting: CSV / Excel / JSON exports, PDF report (reportlab + matplotlib)
   |-> src/visualization: chart specs (plain dicts), theme, HTML components   (no plotly/streamlit imports)
   `-> streamlit_app + app.py: thin UI (12 pages) over the bundle
sea_level_predictor.py / main.py : freeCodeCamp certification (independent)
legacy_app.py, src/data_loader.py, src/analysis.py, src/visualization/legacy.py : v2 code kept working
```

Principles: analytics never import Streamlit; the UI contains no statistics; every displayed number comes from tested library code; configuration lives in `src/config.py`; no circular imports (checked by mypy/import in tests).
Caching: `st.cache_data` keyed by (series, calibration window, test years, SHA-256 of the raw file).
Dashboard pages (12: the original 10, which consolidate the 13 requested modules - see `ARCHITECTURE_DECISIONS.md` - plus Climate Analytics Laboratory and Predictive Climate Intelligence): Overview, Explorer, Pipeline & Lineage, Data Lab, Analytics & Statistics, TideCast Forecast, Model Intelligence & Diagnostics, Uncertainty & Sensitivity, Insights & Reports (Report Centre), Methodology, Climate Analytics Laboratory, Predictive Climate Intelligence.
