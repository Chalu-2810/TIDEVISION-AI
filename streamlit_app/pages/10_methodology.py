"""Methodology & Limitations."""

import streamlit as st

from src import config as C
from streamlit_app.common import (
    calibration_banner,
    dashboard_panel,
    explain,
    get_bundle,
    hero_header,
    kpi_row_pro,
    metadata_rows,
    panel,
    section_header,
    top_bar,
)

bundle = get_bundle()
top_bar(bundle, "Methodology & Limitations")
hero_header("Methodology & Limitations", "What was measured, how it was processed, what the models can and cannot say.",
            eyebrow=f"{C.APP_NAME} | Methodology and limitations")
calibration_banner(bundle)
panel("caveat", "What this platform cannot establish", "Origin and retrieval date of the dataset are **UNKNOWN** and its licence is **UNVERIFIED**. The record is an "
      "**assumption-based splice** of two products. Forecasts are **statistical extrapolations, not climate projections**, and prediction intervals are not confidence "
      "intervals. Curvature is not proof of physical acceleration. Values are a global mean, not a local coastline.")
reg = bundle.pipeline.provenance["source_registry"]
split = bundle.evaluation.split
kpi_row_pro([
    {"label": "Annual values", "value": str(len(bundle.series)), "icon": "database", "note": f"{int(bundle.series[C.YEAR_COLUMN].min())}-{int(bundle.series[C.YEAR_COLUMN].max())}",
     "definition": "Rows of the analytical series used for every analysis.", "period": "analytical series", "source": "CSIRO + calibrated NOAA",
     "spark": bundle.series[C.SEA_LEVEL_COLUMN].tolist(), "spark_label": "The full analytical series"},
    {"label": "Validation targets", "value": str(split["validation_targets"]), "icon": "target", "note": "used to select a model",
     "definition": "Chronological target years on which models are compared and the winner chosen.", "period": "rolling-origin", "source": "evaluation split"},
    {"label": "Held-out test targets", "value": str(split["test_targets"]), "icon": "shield", "note": "never used to select",
     "definition": "The most recent target years, reported only and never used for selection.", "period": "rolling-origin", "source": "evaluation split"},
    {"label": "Maximum horizon", "value": f"{split['max_horizon']} yr", "icon": "clock", "note": f"first origin {split['first_origin_year']}",
     "definition": "Longest forecast horizon evaluated; longer horizons have too few independent checks.", "period": "rolling-origin", "source": "evaluation split"},
])

left, right = st.columns(2, gap="medium")
with left, dashboard_panel("data"):
    st.markdown(f"""
### Data
Global mean sea level, annual, **{C.UNIT}** (anomaly; the CSIRO series is 0 in 1880). Two products compiled by US EPA:
CSIRO tide-gauge reconstruction (1880-2013, GIA-corrected) and NOAA satellite altimetry (1993-2023, not GIA-corrected).
They are joined by an additive offset estimated on the 1993-2013 overlap; the offset itself trends, so this is an assumption whose
effect is quantified (Pipeline and Uncertainty pages). Source limitations:
""")
    for item in reg["limitations"]:
        st.markdown(f"- {item}")
with right, dashboard_panel("statistics"):
    st.markdown("""
### Statistics
Trends are least-squares slopes. Because residuals are strongly autocorrelated, quoted intervals are the wider of Newey-West (HAC) and
AR(1)-adjusted intervals; classical OLS values are shown only for contrast. Curvature (a quadratic term) is reported as a statistical
shape of the record, never as proof of physical acceleration.
""")
    st.markdown(f"""
### Forecasting and evaluation
Candidates: persistence and drift baselines, linear trend, trailing-window linear trend, quadratic trend and a tuned ridge polynomial.
Evaluation is chronological **expanding-window rolling-origin**: first training span {split['min_training_years']} years, first origin
{split['first_origin_year']}, validation targets {split['validation_targets']}, held-out test targets {split['test_targets']}, horizons up to
{split['max_horizon']} years. Selection uses validation targets only; Diebold-Mariano tests decide whether a model is called better than a baseline.
""")
left2, right2 = st.columns(2, gap="medium")
with left2, dashboard_panel("intervals"):
    st.markdown("""
### Intervals
The default interval is empirical: quantiles of real out-of-sample errors at the same horizon. It reflects statistical forecast error on this
record. It excludes physical uncertainty (ice sheets, emissions scenarios, regional effects).
""")
with right2, dashboard_panel("cannot"):
    st.markdown("""
### What forecasts cannot establish
They are not climate projections; they do not identify causes; extrapolation beyond ~20 years rests on very few independent checks;
a good in-sample fit says little about predictive skill.
""")
with dashboard_panel("attribution"):
    st.markdown(f"""
### Attribution
{reg['attribution']}  Licence/terms: {reg['license_and_terms']}
""")

section_header("Reproducibility", "How to regenerate and check every number on these pages.")
_f = bundle.pipeline.provenance["input_file"]
with dashboard_panel("repro"):
    metadata_rows([("Dataset SHA-256", _f["sha256"]), ("Rows", str(_f["rows"])), ("Random seed", str(C.RANDOM_SEED)),
                   ("Checksum check", "python -m src.data.pipeline --verify-only"), ("Certification workflow", "python main.py")])
    explain("Why the checksum is not a source guarantee", "The checksum proves the local file is the file the registry describes. It does not identify the "
            "publisher's exact download URL or date, and it does not grant any redistribution right.")
