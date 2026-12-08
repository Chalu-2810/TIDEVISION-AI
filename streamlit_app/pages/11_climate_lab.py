"""Climate Analytics Laboratory: statistical diagnostics, robust inference, change-point and acceleration sensitivity.

All computation lives in ``src.analytics.laboratory`` (pure, tested). Results are exploratory statistics for one annual
global-mean series, not physical attribution and not projections.
"""

import pandas as pd
import streamlit as st

from src import config as C
from src.analytics import laboratory as L
from src.data.provenance import verify_dataset_checksum
from src.visualization import charts
from src.visualization.dashboard_components import empty_state_html, error_state_html, format_p, provenance_badges
from streamlit_app.common import (
    calibration_banner,
    callout,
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

top_bar(bundle, "Climate Analytics Laboratory")
hero_header("Climate Analytics Laboratory", f"{C.APP_NAME} - statistical diagnostics and robustness, {FIRST}-{LAST}",
            eyebrow=f"{C.APP_NAME} | Analytical laboratory")
st.markdown("Check whether the assumptions behind the trend estimates hold, compare conventional and robust uncertainty, and see how "
            "sensitive a change-point or curvature result is to the chosen window. Units: **inches relative to the CSIRO 1880 baseline** "
            "(trends in inches per decade).")
scope_note()
panel("caveat", "Statistical evidence, not physical attribution.", L.SCIENTIFIC_CAUTION)
calibration_banner(bundle)

# ------------------------------------------------------------------ controls
section_header("Controls", "Every control changes the analyses below. Random procedures use the fixed project seed "
                           f"({C.RANDOM_SEED}), so results are reproducible.")
with dashboard_panel("controls"):
    period = st.slider("Analysis period (start year - end year)", min_value=FIRST, max_value=LAST, value=(FIRST, LAST))
    c1, c2, c3, c4 = st.columns(4)
    lb_lags = c1.slider("Ljung-Box lags (years)", min_value=1, max_value=20, value=10)
    max_lag = c2.slider("ACF / PACF lags (years)", min_value=5, max_value=30, value=20)
    n_boot = c3.selectbox("Bootstrap draws", [500, 1000, 2000, 4000], index=2)
    trim = c4.slider("Change-point trimming (fraction at each end)", min_value=0.05, max_value=0.40, value=0.15, step=0.05)
start, end = int(period[0]), int(period[1])
n_years = int(((df[C.YEAR_COLUMN] >= start) & (df[C.YEAR_COLUMN] <= end)).sum())
if start > end:
    st.markdown(error_state_html("Invalid period", f"The start year ({start}) is after the end year ({end})."), unsafe_allow_html=True)
    st.stop()
if n_years < L.MIN_DIAG_YEARS:
    st.markdown(empty_state_html("Too few years for diagnostics",
                                 f"{start}-{end} contains {n_years} annual values; at least {L.MIN_DIAG_YEARS} are needed. Short samples give "
                                 "unstable estimates, so the analyses are not run."), unsafe_allow_html=True)
    st.stop()
if n_years < 40:
    callout(f"Only {n_years} annual values: every estimate below is unstable and its uncertainty large. Treat results as illustrative.", "warn")

# ------------------------------------------------------------------ diagnostics
section_header("Residual diagnostics of the linear trend", f"{start}-{end}. Residuals from the OLS line; findings apply to that model only.")
try:
    diag = L.diagnostic_suite(df, start, end, lags=min(lb_lags, n_years - 2), max_lag=max_lag)
except L.LabError as exc:
    st.markdown(error_state_html("Diagnostics unavailable", str(exc)), unsafe_allow_html=True)
    st.stop()
d = diag["diagnostics"]
inf = L.inference_comparison(df, start, end, n_boot=int(n_boot))
_cons = inf.iloc[3]  # row order: OLS, HAC, AR(1), Conservative, Theil-Sen, Block bootstrap
kpi_row_pro([
    {"label": "Durbin-Watson", "value": f"{d.durbin_watson:.2f}", "icon": "pulse", "note": "about 2 = no lag-1 autocorrelation",
     "definition": "Lag-1 autocorrelation check on the linear-trend residuals; values well below 2 mean positive autocorrelation.",
     "spark": [float(v) for v in diag["acf"]], "spark_label": "Residual ACF by lag", "period": f"{start}-{end}", "source": "OLS residuals"},
    {"label": "Ljung-Box p-value", "value": format_p(d.ljung_box_p), "icon": "shield", "note": f"{min(lb_lags, n_years - 2)} lags; small = autocorrelated",
     "definition": "Tests whether residual autocorrelations up to the chosen lag are jointly zero.", "period": f"{start}-{end}", "source": "OLS residuals"},
    {"label": "Trend (conservative)", "value": f"{_cons['Slope (in/decade)']:+.2f} in/dec", "icon": "trend",
     "note": f"95% CI {_cons['95% CI low']:+.2f} to {_cons['95% CI high']:+.2f}",
     "definition": "Slope with the wider of the HAC and AR(1)-adjusted intervals; the project's quoted uncertainty.", "period": f"{start}-{end}", "source": "OLS with robust inference"},
    {"label": "Normality (Jarque-Bera p)", "value": format_p(d.jarque_bera_p), "icon": "wave", "note": "small = non-normal residuals",
     "definition": "Tests whether residuals look normally distributed.", "spark": [float(v) for v in diag["residuals"]], "spark_label": "Residuals by year (in)",
     "period": f"{start}-{end}", "source": "OLS residuals"},
])
for f in diag["findings"]:
    callout(f, "info")
r1, r2 = st.columns([1.6, 1], gap="medium")
with r1, dashboard_panel("residuals"):
    show_chart(charts.compact_chart(charts.residual_time_chart(diag["years"], diag["residuals"]), 340))
with r2, dashboard_panel("checks"):
    show_table(pd.DataFrame([
        {"Check": "Ljung-Box (autocorrelation)", "Statistic": d.ljung_box_stat, "p-value": format_p(d.ljung_box_p)},
        {"Check": "Durbin-Watson (about 2 = no lag-1 autocorrelation)", "Statistic": d.durbin_watson, "p-value": "n/a"},
        {"Check": "Jarque-Bera (normality)", "Statistic": d.jarque_bera_stat, "p-value": format_p(d.jarque_bera_p)},
        {"Check": "Breusch-Pagan (variance changes with time)", "Statistic": d.breusch_pagan_stat, "p-value": format_p(d.breusch_pagan_p)},
    ]))
left, right = st.columns(2, gap="medium")
with left, dashboard_panel("acf"):
    show_chart(charts.compact_chart(charts.acf_chart(diag["acf"], diag["n"]), 320))
with right, dashboard_panel("pacf"):
    show_chart(charts.compact_chart(charts.pacf_chart(diag["pacf"], diag["n"]), 320))
st.caption(diag["note"] + " A slowly decaying ACF with a single large PACF spike at lag 1 is the signature of AR(1)-type dependence.")

# ------------------------------------------------------------------ inference
section_header("Conventional versus robust uncertainty for the trend", "Same slope, six ways of measuring its uncertainty (inches per decade).")
i1, i2 = st.columns([1.3, 1], gap="medium")
with i1, dashboard_panel("inference_chart"):
    show_chart(charts.compact_chart(charts.interval_chart(["OLS", "HAC", "AR(1)", "Conservative", "Theil-Sen", "Block bootstrap"], inf["Slope (in/decade)"],
                                                          inf["95% CI low"], inf["95% CI high"], "Trend estimate and 95% interval by method", "in per decade", "Method"), 340))
with i2, dashboard_panel("inference_table"):
    show_table(inf)
callout("Classical OLS intervals are the narrowest because they assume independent errors. With autocorrelated residuals the HAC/AR(1) "
        "intervals are the appropriate ones; the project quotes the wider of the two. Theil-Sen is robust to outliers but is not "
        "autocorrelation-aware.", "info")

# ------------------------------------------------------------------ change point
section_header("Is there a change in slope? (exploratory)", "Single-break search with a dependence-aware bootstrap p-value. A located year is a statistical summary, not a dated physical event.")
cp = None
if n_years < L.MIN_CHANGEPOINT_YEARS:
    st.markdown(empty_state_html("Too few years for a change-point scan", f"At least {L.MIN_CHANGEPOINT_YEARS} years are needed; this period has {n_years}."),
                unsafe_allow_html=True)
else:
    try:
        cp = L.changepoint_scan(df, start, end, trim=float(trim), n_boot=min(int(n_boot), 1000))
    except L.LabError as exc:
        st.markdown(error_state_html("Change-point scan unavailable", str(exc)), unsafe_allow_html=True)
if cp:
    callout(f"<b>Best single break: {cp['break_year']}.</b> Slope {cp['slope_before_per_decade']:+.2f} in/decade before and "
            f"{cp['slope_after_per_decade']:+.2f} after (change {cp['slope_change_per_decade']:+.2f}). Sup-F = {cp['sup_f']:.1f}; bootstrap p = "
            f"{format_p(cp['p_bootstrap'])} ({cp['n_boot']} draws, block {cp['block_length']}, {cp['candidates']} candidate years). "
            f"BIC prefers the {'broken line' if cp['bic_prefers_break'] else 'straight line'}.", "info")
    k1, k2 = st.columns(2, gap="medium")
    with k1, dashboard_panel("changepoint"):
        show_chart(charts.compact_chart(charts.changepoint_chart(df, cp), 340))
    with k2, dashboard_panel("changepoint_profile"):
        show_chart(charts.compact_chart(charts.changepoint_profile_chart(cp), 340))
    st.caption(cp["note"])

# ------------------------------------------------------------------ acceleration sensitivity
section_header("How sensitive is curvature to the window? (exploratory)", "Quadratic-term estimates over start/end years, using HAC and AR(1) inference and the conservative result.")
starts_all = [y for y in range(FIRST, LAST, 10)]
ends_all = [y for y in range(1990, LAST + 1, 5)] + [LAST]
with dashboard_panel("accel_controls"):
    a1, a2 = st.columns(2)
    starts = a1.multiselect("Start years", starts_all, default=[s for s in starts_all if s <= 1960])
    ends = a2.multiselect("End years", sorted(set(ends_all)), default=[1990, 2010, LAST])
try:
    grid = L.acceleration_sensitivity(df, starts, ends)
except L.LabError as exc:
    grid = None
    st.markdown(error_state_html("Acceleration grid unavailable", str(exc)), unsafe_allow_html=True)
summ = None
if grid is not None:
    if grid.empty:
        st.markdown(empty_state_html("No window long enough", "Choose earlier start years or later end years (each window needs at least 30 years)."),
                    unsafe_allow_html=True)
    else:
        summ = L.acceleration_summary(grid)
        callout(summ["text"], "warn")
        g1, g2 = st.columns([1.3, 1], gap="medium")
        with g1, dashboard_panel("accel_chart"):
            show_chart(charts.compact_chart(charts.acceleration_grid_chart(grid), 360))
        with g2, dashboard_panel("accel_table"):
            show_table(grid)

# ------------------------------------------------------------------ report and downloads
section_header("Reproducible report and downloads", "Everything is recomputed from the parameters shown; the report states them.")
sha = verify_dataset_checksum().get("actual") or "not available"
prov = {"series": f"analytical series ({bundle.pipeline.series})", "sha256": sha,
        "origin": "; ".join(t for t, _ in provenance_badges(bundle) if t.startswith(("Origin", "Retrieval"))) or "UNKNOWN",
        "licence": next((t for t, _ in provenance_badges(bundle) if t.startswith("Licence")), "UNVERIFIED")}
params = {"period": f"{start}-{end}", "Ljung-Box lags": lb_lags, "ACF/PACF lags": max_lag, "bootstrap draws": int(n_boot),
          "change-point trimming": trim, "random seed": C.RANDOM_SEED}
report = L.lab_report_markdown(start=start, end=end, params=params, diag=diag, inference=inf, change=cp, accel_summary=summ, provenance=prov)
with dashboard_panel("downloads"):
    d1, d2, d3 = st.columns(3)
    d1.download_button("Download report (Markdown)", data=report.encode("utf-8"), file_name=f"tidevision_lab_report_{start}-{end}.md", mime="text/markdown")
    d2.download_button("Download trend inference (CSV)", data=L.results_csv(inf), file_name=f"tidevision_lab_inference_{start}-{end}.csv", mime="text/csv")
    if grid is not None and not grid.empty:
        d3.download_button("Download acceleration grid (CSV)", data=L.results_csv(grid), file_name="tidevision_lab_acceleration_grid.csv", mime="text/csv")
st.caption("Dataset origin, retrieval date and licence status are on the OceanData Pipeline & Lineage page.")
