"""Predictive Climate Intelligence: leakage-safe model comparison, forecasts with prediction intervals, backtests, exports.

Computation is in ``src.analytics.predictive`` (pure, tested). Forecasts are statistical extrapolations of the historical
record, not climate projections.
"""

import streamlit as st

from src import config as C
from src.analytics import predictive as P
from src.data.provenance import verify_dataset_checksum
from src.visualization import charts
from src.visualization.dashboard_components import empty_state_html, error_state_html, provenance_badges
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
FIRST, LAST = int(df[C.YEAR_COLUMN].min()), int(df[C.YEAR_COLUMN].max())

top_bar(bundle, "Predictive Climate Intelligence")
hero_header("Predictive Climate Intelligence", "Leakage-safe statistical forecasting, validation and prediction intervals for annual global mean sea level.",
            eyebrow=f"{C.APP_NAME} | Forecast intelligence")
st.markdown("Compare forecasting models fairly, see how far each has been right in rolling-origin backtests, and read forecasts with "
            "prediction intervals. Units: **inches relative to the CSIRO 1880 baseline**; global mean, not a local coastline.")
scope_note()
panel("caveat", "Statistical extrapolation, not a climate projection.", P.LIMITATIONS)
calibration_banner(bundle)

section_header("Controls", "Only data up to the last training year is used to fit, backtest, select and build intervals. Move the end back to produce a hindcast.")
with dashboard_panel("controls"):
    c1, c2, c3 = st.columns(3)
    horizon = c1.slider("Forecast horizon (years)", 1, C.MAX_FORECAST_HORIZON, 10)
    train_start = c2.selectbox("Training start year", [1880, 1900, 1920, 1950], index=0)
    train_end = c3.slider("Last training year", FIRST + C.MIN_TRAIN_YEARS + 20, LAST, LAST)
    c4, c5 = st.columns(2)
    level = c4.selectbox("Prediction interval level", list(P.LEVELS), index=2, format_func=lambda v: f"{int(v * 100)}%")
    names = list(P.model_factories())
    chosen = c5.multiselect("Models to compare", names, default=names)

if not chosen:
    st.markdown(empty_state_html("No models chosen", "Baselines are always evaluated; choose at least one model to compare."), unsafe_allow_html=True)
    st.stop()
try:
    cmp = P.compare_models(df, train_start=int(train_start), train_end=int(train_end), horizon=int(horizon), level=float(level), models=chosen)
except P.PredictiveError as exc:
    st.markdown(error_state_html("This selection cannot be evaluated", str(exc)), unsafe_allow_html=True)
    st.stop()
selected = cmp.selection["selected"]
with dashboard_panel("view"):
    view = st.selectbox("Model to display", cmp.models, index=cmp.models.index(selected),
                        help="Pre-selected by validation-phase RMSE. Choosing another model does not change which one validation selected.")
    st.caption(P.model_description(view))

status_chips = [(f"Forecasting: annual global mean sea level, {cmp.train_end + 1}-{cmp.train_end + cmp.horizon}", "info"),
                (f"Model: {view}" + (" (validation-selected)" if view == selected else " (not the validation-selected model)"), "ok" if view == selected else "warn"),
                (f"Horizon: {cmp.horizon} years", "info"), (f"Training data: {cmp.train_start}-{cmp.train_end}", "info"),
                (f"Status: statistical extrapolation, {int(cmp.level * 100)}% prediction interval", "warn")]
chips(status_chips)

section_header("Validation result", f"Selection uses validation-phase RMSE at the {cmp.selection_horizon}-year horizon; the last {cmp.test_years} target years are held-out test data.")
callout(cmp.selection["statement"], "info")
for w in cmp.warnings:
    callout(w, "warn")
st.markdown(f"Training window **{cmp.train_start}-{cmp.train_end}** ({cmp.train_end - cmp.train_start + 1} years); validation targets "
            f"{cmp.split['validation_targets']}; test targets {cmp.split['test_targets']}; scheme: {cmp.split['scheme']}.")

section_header(f"Forecast: {view}")
fc = P.forecast_result(cmp, df, view)
_vt = P.validation_table(cmp)
_row = _vt[(_vt["Model"] == view) & (_vt["Phase"] == "validation")]
_cards = [{"label": f"Forecast for {cmp.train_end + cmp.horizon}", "value": f"{fc.point[-1]:+.2f} in",
           "definition": "Point forecast of the annual global-mean level (inches relative to the CSIRO 1880 baseline).",
           "period": f"{cmp.horizon} years ahead of {cmp.train_end}", "source": view, "icon": "trend", "spark": fc.point.tolist(),
           "spark_label": f"Point forecast, {int(fc.years[0])}-{int(fc.years[-1])}"}]
if fc.lower[-1] == fc.lower[-1]:
    _cards.append({"label": f"{int(cmp.level * 100)}% prediction interval", "value": f"{fc.lower[-1]:+.2f} to {fc.upper[-1]:+.2f} in",
                   "definition": "Range expected to contain a future annual value, from empirical quantiles of past backtest errors. "
                                 "Not a confidence interval for a parameter.", "period": f"year {cmp.train_end + cmp.horizon}", "source": "backtest errors",
                   "icon": "scale"})
if len(_row):
    _cards.append({"label": "Validation RMSE", "value": f"{float(_row['RMSE (in)'].iloc[0]):.2f} in",
                   "definition": "Out-of-sample root-mean-square error in the validation phase (not training fit).",
                   "period": f"{cmp.selection_horizon}-year horizon", "source": "rolling-origin backtest", "icon": "target",
                   "spark": cmp.metrics[(cmp.metrics["model"] == view) & (cmp.metrics["phase"] == "validation")].sort_values("horizon")["RMSE"].tolist(),
                   "spark_label": "Validation RMSE by horizon (lower is better)"})
    _cards.append({"label": "RMSE vs best baseline", "value": f"{float(_row['RMSE / best baseline RMSE'].iloc[0]):.2f}x",
                   "definition": "1.00x means no better than the best baseline; below 1 beats it. Baselines can win.",
                   "period": "validation phase", "source": "rolling-origin backtest", "icon": "pulse"})
kpi_row_pro(_cards)
main, side = st.columns([2.1, 1], gap="medium")
with main, dashboard_panel("forecast"):
    chart_header(f"Historical observations and {cmp.train_end + 1}-{cmp.train_end + cmp.horizon} forecast (inches relative to the CSIRO 1880 baseline)",
                 "Grey-blue line: observed/processed history. Bright line: model forecast. Shaded band: prediction interval for future annual values "
                 f"({int(cmp.level * 100)}%, empirical quantiles of past backtest errors), not a confidence interval. Dashed red: optimistic classical OLS interval, "
                 "shown for contrast only.", "Source: project dataset and rolling-origin backtest errors.")
    show_chart(charts.forecast_chart(df[df[C.YEAR_COLUMN] >= cmp.train_start], fc))
    st.markdown(f"Forecast for {cmp.train_end + cmp.horizon}: **{fc.point[-1]:+.2f} in**"
                + ("" if fc.lower[-1] != fc.lower[-1] else f" (prediction interval {fc.lower[-1]:+.2f} to {fc.upper[-1]:+.2f} in)") + ".")
with side, dashboard_panel("forecast_side"):
    panel("info", "How to read the band", "The prediction interval describes where **future annual values** have fallen relative to forecasts "
          "in past backtests. It does not include model-assumption uncertainty (see the training-period sensitivity below) and it is "
          "not a confidence interval.")
    tbl = cmp.forecasts[cmp.forecasts["Model"] == view].drop(columns=["Baseline"])
    show_table(tbl.round(3))
with dashboard_panel("comparison"):
    chart_header("All models compared", "Every model's forecast from the same training window; the validation-selected model is highlighted.")
    show_chart(charts.forecast_comparison_chart(df, cmp.forecasts, cmp.train_end, selected))

section_header("Rolling-origin backtest metrics", "Every model is refit at every origin using only earlier data. Bias = forecast minus actual (negative = under-forecasting). MASE < 1 would beat the naive one-step scale.")
vt = P.validation_table(cmp)
m1, m2 = st.columns([1.2, 1.5], gap="medium")
with m1, dashboard_panel("metrics_chart"):
    show_chart(charts.compact_chart(charts.model_comparison_chart(cmp.metrics, cmp.selection_horizon), 380))
with m2, dashboard_panel("metrics_table"):
    show_table(vt.round(3))
    hz = st.selectbox("Show metrics at horizon (years)", list(C.EVAL_HORIZONS), index=list(C.EVAL_HORIZONS).index(cmp.selection_horizon))
    if hz != cmp.selection_horizon:
        show_table(P.validation_table(cmp, int(hz)).round(3))

section_header("Residual diagnostics (in-sample)", "How well the displayed model fits the training window; this describes fit, not forecast skill.")
try:
    rs = P.residual_summary(df, cmp, view)
    for f in rs["findings"]:
        callout(f, "info")
    r1, r2 = st.columns(2, gap="medium")
    with r1, dashboard_panel("residuals"):
        show_chart(charts.compact_chart(charts.residual_time_chart(rs["years"], rs["residuals"]), 320))
    with r2, dashboard_panel("acf"):
        show_chart(charts.compact_chart(charts.acf_chart(rs["diagnostics"].acf_values, rs["diagnostics"].n), 320))
except Exception as exc:  # noqa: BLE001 - UI must not crash on a diagnostic problem
    st.markdown(error_state_html("Residual diagnostics unavailable", str(exc)), unsafe_allow_html=True)

section_header("Sensitivity to the training period", "The same model trained from different start years (same end year, no later data).")
sens = P.training_start_sensitivity(df, view, cmp.train_end, cmp.horizon)
if sens.empty:
    st.markdown(empty_state_html("No window long enough", "Each training window needs at least 40 consecutive years."), unsafe_allow_html=True)
else:
    s1, s2 = st.columns([1.4, 1], gap="medium")
    with s1, dashboard_panel("sens_chart"):
        show_chart(charts.compact_chart(charts.bar_chart([str(s) for s in sens["Training start"]], sens.iloc[:, 2], f"{view}: forecast by training start",
                                                         "Forecast (in)", "Training start year"), 320))
    with s2, dashboard_panel("sens_table"):
        show_table(sens.round(3))
    spread = float(sens.iloc[:, 2].max() - sens.iloc[:, 2].min())
    callout(f"The forecast for {cmp.train_end + cmp.horizon} ranges over {spread:.2f} in depending on the training start; that spread is "
            "model-assumption uncertainty and is not included in the prediction interval.", "warn")

section_header("Reproducible exports", "Everything is recomputed from the parameters recorded in the report.")
sha = verify_dataset_checksum().get("actual") or "not available"
badges = [t for t, _ in provenance_badges(bundle)]
prov = {"series": f"analytical series ({bundle.pipeline.series})", "sha256": sha,
        "origin": "; ".join(t for t in badges if t.startswith(("Origin", "Retrieval"))) or "UNKNOWN",
        "licence": next((t for t in badges if t.startswith("Licence")), "Licence: UNVERIFIED")}
d1, d2, d3, d4 = st.columns(4)
d1.download_button("Download forecasts (CSV)", data=P.forecast_csv(cmp), file_name=f"tidevision_forecasts_{cmp.train_end}_h{cmp.horizon}.csv", mime="text/csv")
d2.download_button("Download model comparison (CSV)", data=P.comparison_csv(cmp), file_name=f"tidevision_model_comparison_{cmp.train_end}.csv", mime="text/csv")
d3.download_button("Download backtest errors (CSV)", data=P.backtest_csv(cmp), file_name=f"tidevision_backtest_{cmp.train_end}.csv", mime="text/csv")
d4.download_button("Download report (Markdown)", data=P.report_markdown(cmp, df, view, provenance=prov).encode("utf-8"),
                   file_name=f"tidevision_forecast_report_{cmp.train_end}_h{cmp.horizon}.md", mime="text/markdown")
st.caption("Dataset origin, retrieval date and licence status are on the OceanData Pipeline & Lineage page.")
