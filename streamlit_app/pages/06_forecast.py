"""TideCast Forecasting Engine."""

import numpy as np
import streamlit as st

from src import config as C
from src.models import forecasting as F
from src.reporting.exports import to_csv_bytes
from src.visualization import charts
from streamlit_app.common import (
    calibration_banner,
    callout,
    chart_header,
    chips,
    dashboard_panel,
    get_bundle,
    hero_header,
    kpi_row_pro,
    panel,
    scope_note,
    section_header,
    show_chart,
    show_table,
    top_bar,
)

bundle = get_bundle()
df = bundle.series
top_bar(bundle, "TideCast Forecasting Engine")
hero_header("TideCast Forecasting Engine", "Model-generated statistical forecasts with empirical out-of-sample intervals.",
            eyebrow=f"{C.APP_NAME} | Forecasting")
scope_note()
calibration_banner(bundle)
panel("caveat", "Statistical extrapolation, not a climate projection.", "These are statistical extrapolations of this historical record, not authoritative climate projections or scenarios.")

callout("Source transitions: forecasts are fitted to a record that switches from CSIRO tide gauges to NOAA altimetry after 2013. A trend or drift estimated across the "
        "transition can partly reflect the change of instrument rather than the ocean, and the forecast starting level depends on the calibration "
        "window. Compare with the CSIRO-only series (sidebar) and the calibration sensitivity table.", "warn")

models = F.available_models()
default = bundle.selection["selected"] if bundle.selection["selected"] in models else F.DEFAULT_MODEL
last = int(df[C.YEAR_COLUMN].max())
min_end = int(df[C.YEAR_COLUMN].min()) + C.MIN_TRAIN_YEARS - 1

section_header("Forecast configuration", "Pick a model, horizon, forecast start and interval level. Defaults follow the validation-phase selection.")
with dashboard_panel("config"):
    c1, c2, c3, c4 = st.columns(4)
    model = c1.selectbox("Model", models, index=models.index(default),
                         help="Pre-selected by validation-phase evaluation; baselines are valid choices.")
    horizon = c2.slider("Horizon (years)", 1, C.MAX_FORECAST_HORIZON, 10,
                        help=f"Supported range 1-{C.MAX_FORECAST_HORIZON}; longer horizons have too few out-of-sample errors.")
    train_end = c3.slider("Forecast start (last training year)", min_end, last, last,
                          help="Move back to produce a hindcast you can compare with what actually happened.")
    level = c4.selectbox("Interval level", [0.80, 0.90, 0.95], index=2, format_func=lambda v: f"{int(v * 100)}%")
    st.caption(F.MODEL_SPECS[model].description)

try:
    fc = F.forecast(df, model, horizon, train_end_year=train_end, level=level, error_table=bundle.evaluation.errors)
except ValueError as exc:
    st.error(f"Invalid selection: {exc}")
    st.stop()

chips([(f"Model: {model}", "info"), (f"Horizon: {horizon} years", "info"), (f"Training ends: {train_end}", "info"),
       (f"Status: statistical extrapolation, {int(level * 100)}% prediction interval", "warn")])
section_header("Forecast summary", "Computed from the forecast below; every figure is a statistical extrapolation of the record.")
hist = df[df[C.YEAR_COLUMN] <= train_end]
level_now = float(hist[C.SEA_LEVEL_COLUMN].iloc[-1])
width = fc.upper - fc.lower
has_band = bool(np.isfinite(fc.lower[-1]) and np.isfinite(fc.upper[-1]))
kpi_row_pro([
    {"label": f"Forecast for {int(fc.years[-1])}", "value": f"{fc.point[-1]:+.2f} in", "icon": "trend",
     "definition": "Point forecast of annual global-mean sea level (inches relative to the CSIRO 1880 baseline).",
     "spark": fc.point.tolist(), "spark_label": f"Point forecast, {int(fc.years[0])}-{int(fc.years[-1])}",
     "period": f"{horizon} years after {train_end}", "source": model},
    {"label": f"{int(level * 100)}% prediction interval",
     "value": f"{fc.lower[-1]:+.2f} to {fc.upper[-1]:+.2f} in" if has_band else "not available", "icon": "scale",
     "note": "from past out-of-sample errors" if has_band else "too few past errors at this horizon",
     "definition": "Range expected to contain a future annual value; not a confidence interval for a parameter.",
     "spark": width[np.isfinite(width)].tolist() if has_band else None, "spark_label": "Interval width by forecast year (in)",
     "period": f"year {int(fc.years[-1])}", "source": "rolling-origin backtest errors"},
    {"label": "Last training level", "value": f"{level_now:+.2f} in", "icon": "wave", "note": f"year {int(hist[C.YEAR_COLUMN].iloc[-1])}",
     "definition": "Annual value of the analytical series in the last training year; where the forecast starts from.",
     "spark": hist[C.SEA_LEVEL_COLUMN].tail(30).tolist(), "spark_label": "Last 30 training values",
     "period": f"to {train_end}", "source": "analytical series"},
    {"label": "Forecast change", "value": f"{fc.point[-1] - level_now:+.2f} in", "icon": "pulse",
     "note": f"{(fc.point[-1] - level_now) / horizon * 10:+.2f} in/decade implied",
     "definition": "Point forecast at the horizon minus the last training value: a model output, not an observed change.",
     "period": f"{horizon} years", "source": model},
])

main, side = st.columns([2.1, 1], gap="medium")
with main, dashboard_panel("forecast_chart"):
    chart_header(f"Historical record and {horizon}-year forecast (inches relative to the CSIRO 1880 baseline)",
                 f"Shaded band: {int(level * 100)}% prediction interval from past out-of-sample errors (not a confidence interval). Dashed: classical OLS interval, shown only for contrast.",
                 "Source: project dataset and rolling-origin forecast errors.")
    show_chart(charts.forecast_chart(df, fc))
    for w in fc.warnings:
        callout(w, "warn")
with side, dashboard_panel("forecast_table"):
    chart_header("Forecast table", "Inches relative to the CSIRO 1880 baseline.")
    tbl = fc.to_frame()
    show_table(tbl.round(3))
    if not (fc.actual != fc.actual).all():  # any held-out actuals?
        mask = ~np.isnan(fc.actual)
        err = fc.point[mask] - fc.actual[mask]
        st.markdown(f"**Hindcast check:** over {int(mask.sum())} held-out year(s) the mean error was {err.mean():+.2f} in "
                    f"(RMSE {np.sqrt((err ** 2).mean()):.2f} in).")
    st.download_button("Download forecast (CSV)", to_csv_bytes(tbl), f"tidecast_{model.split()[0].lower()}_{horizon}y.csv", "text/csv")

with st.expander("Assumptions and limitations", expanded=False):
    st.markdown(
        "- The relationship learned from the historical record continues unchanged over the horizon.\n"
        "- The **empirical interval** is the quantile range of real rolling-origin forecast errors at the same horizon; it reflects "
        "*statistical* forecast error on this record only.\n"
        "- The **classical OLS interval** (dashed) assumes independent errors and is shown only to illustrate how optimistic it is.\n"
        "- Not included: ice-sheet dynamics, emission scenarios, regional effects, structural breaks, measurement-system changes."
    )
