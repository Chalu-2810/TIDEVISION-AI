"""Historical Sea-Level Explorer: an interactive analysis workspace for the annual global-mean series.

All numbers come from ``src.analytics.explorer`` (pure, tested); this file only wires controls to those functions.
Filters create new frames, so the cached analytical series is never modified.
"""

import streamlit as st

from src import config as C
from src.analytics import explorer as X
from src.visualization import charts
from src.visualization.dashboard_components import empty_state_html, error_state_html, explorer_kpis, format_p
from streamlit_app.common import (
    calibration_banner,
    callout,
    chart_header,
    chips,
    dashboard_panel,
    download_card,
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
full = bundle.series
FIRST, LAST = int(full[C.YEAR_COLUMN].min()), int(full[C.YEAR_COLUMN].max())

top_bar(bundle, "Historical Sea Level Explorer")
hero_header("Historical Sea Level Explorer", f"Annual global mean sea level, {FIRST}-{LAST}: filter, smooth, fit and compare.",
            eyebrow=f"{C.APP_NAME} | Historical analytics")
st.markdown(
    "Explore the annual global-mean sea-level record: filter a period, smooth it, estimate a trend with serial-correlation-aware "
    "uncertainty, and compare decades or two separate periods. Values are **inches relative to the CSIRO 1880 baseline**; they "
    "describe the global mean, not any local coastline.")
scope_note()
_rng = {src: (int(g[C.YEAR_COLUMN].min()), int(g[C.YEAR_COLUMN].max())) for src, g in full.groupby(C.SOURCE_COLUMN)}
_o, _p = _rng.get(C.SOURCE_CSIRO), _rng.get(C.SOURCE_NOAA_CALIBRATED)
panel("info", "Three kinds of values", "**Observations**: CSIRO annual values as supplied"
        + (f" ({_o[0]}-{_o[1]})" if _o else "") + ". **Processed**: NOAA satellite-era values shifted by one constant calibration "
        "offset so they join the CSIRO level" + (f" ({_p[0]}-{_p[1]}, the years after the CSIRO record ends)" if _p else "")
        + ". **Derived**: rolling means, annual changes, decade summaries and trend lines computed on this page. The join is an "
        "assumption-based splice, not a perfectly homogeneous instrument record.")
calibration_banner(bundle)

# ------------------------------------------------------------------ controls
section_header("Controls", "Every control changes the charts, KPIs and table below. Source data is never modified.")
with dashboard_panel("controls"):
    c1, c2 = st.columns([1, 2])
    view_key = c1.selectbox("Series", list(X.VIEW_LABELS), format_func=lambda k: X.VIEW_LABELS[k], index=0)
    period = c2.slider("Period (start year - end year)", min_value=FIRST, max_value=LAST, value=(FIRST, LAST))
    o1, o2, o3, o4 = st.columns(4)
    window = o1.slider("Rolling window (years, odd)", min_value=3, max_value=31, value=C.ROLLING_WINDOW_DEFAULT, step=2)
    show_roll = o2.toggle("Rolling mean", value=True)
    show_trend = o3.toggle("Linear trend", value=True)
    show_transition = o4.toggle("Mark source transition", value=True)
    st.caption(X.ROLLING_NOTE)

try:
    start, end, notes = X.normalise_range(period[0], period[1], FIRST, LAST)
    view_df = X.apply_view(full, view_key)
    sel = X.select_period(view_df, start, end)
except X.ExplorerError as exc:
    st.markdown(error_state_html("This selection cannot be analysed", str(exc)), unsafe_allow_html=True)
    st.stop()
for n in notes:
    callout(n, "warn")

if len(sel) < 2:
    st.markdown(empty_state_html("No data in this selection",
                                 f"The '{X.VIEW_LABELS[view_key]}' series has {len(sel)} year(s) between {start} and {end}. "
                                 "Widen the period or choose another series."), unsafe_allow_html=True)
    st.stop()

eff_window = window if window <= len(sel) else None
if eff_window is None and show_roll:
    callout(f"The rolling window ({window} years) is longer than the selection ({len(sel)} years); the rolling mean is hidden.", "warn")

# ------------------------------------------------------------------ KPIs
stats = X.period_stats(sel)
view_label = X.VIEW_LABELS[view_key].split(" (")[0]
section_header("Summary of the selected period", f"{stats.start_year}-{stats.end_year}, {stats.n} annual values; recalculated whenever the controls change.")
kpis = explorer_kpis(stats, view_label=view_label)
_icons = ["clock", "wave", "trend", "layers", "target", "target", "pulse", "pulse"]
for _k, _i in zip(kpis, _icons, strict=True):
    _k["icon"] = _i
_levels = sel[C.SEA_LEVEL_COLUMN].astype(float)
kpis[2]["spark"], kpis[2]["spark_label"] = _levels.tolist(), f"Annual values, {stats.start_year}-{stats.end_year}"
kpis[7]["spark"], kpis[7]["spark_label"] = _levels.diff().dropna().tolist(), "Year-over-year changes in the selection"
kpi_row_pro(kpis[:4])
kpi_row_pro(kpis[4:])

# ------------------------------------------------------------------ main chart
section_header("Sea level through time", "The selected period on the left; its trend estimate and how far to trust it on the right.")
main, side = st.columns([2.1, 1], gap="medium")
with main, dashboard_panel("history"):
    chart_header("Sea level in the selected period (inches relative to the CSIRO 1880 baseline)",
                 "Markers: CSIRO observations and processed NOAA values. Line: centred rolling mean (smoothing only, no new observations). "
                 "Dashed: linear fit to the selected period, a statistical description of that window, not evidence of acceleration or a physical rate.",
                 "Source: project dataset; origin and retrieval date UNKNOWN, licence UNVERIFIED.")
    chips([("Marker: observation (CSIRO) / processed (NOAA + offset)", "info"), ("Line: derived rolling mean", "ok"),
           ("Dashed: derived linear fit (a description, not a rate)", "warn")])
    show_chart(charts.history_chart(sel, rolling_window=(eff_window or 0) if show_roll else 0, show_trend=show_trend,
                                    title=f"Sea level {stats.start_year}-{stats.end_year} ({view_label})",
                                    mark_source_transition=show_transition))
with side, dashboard_panel("trend"):
    chart_header("Trend in the selected period", "Reuses the project's trend estimator; the interval and p-value are serial-correlation-aware.")
    ts = X.trend_summary(sel)
    if ts is None:
        st.markdown(empty_state_html("Too few years for a trend", f"At least {X.MIN_TREND_YEARS} years are needed; this selection has {len(sel)}."),
                    unsafe_allow_html=True)
    else:
        callout(f"<b>{ts['slope_per_decade']:+.2f} in per decade</b> over {ts['start_year']}-{ts['end_year']} "
                f"(95% interval {ts['ci_low']:+.2f} to {ts['ci_high']:+.2f}; conservative p {format_p(ts['p_conservative'])}). "
                f"n = {ts['n']}, effective n = {ts['n_effective']:.1f}, lag-1 residual autocorrelation = {ts['residual_lag1']:.2f}. "
                f"Method: {ts['method']}.", "info")
        if ts["ols_overstates_significance"]:
            callout("Ordinary OLS would call this significant while the autocorrelation-aware test does not; the conservative result is reported.", "warn")
        st.caption(ts["limits"])

# ------------------------------------------------------------------ decades
section_header("Decadal analysis", "Calendar decades. Decades with fewer than ten years in the selection are labelled partial and are excluded from decade-to-decade change.")
dec = X.decadal_table(sel)
outliers = X.annual_change_outliers(sel)
d1, d2 = st.columns(2, gap="medium")
with d1, dashboard_panel("decades"):
    chart_header("Mean level by decade", "Calendar decades in the selection.")
    show_chart(charts.compact_chart(charts.decadal_levels_chart(dec), 320))
    if not dec["Complete decade"].all():
        callout("Partial decades (grey) summarise fewer than ten years and are not comparable with complete decades.", "warn")
    show_table(dec)
with d2, dashboard_panel("changes"):
    chart_header("Year-over-year change", "Flagged years are outliers by a robust z-score; all remain in the data.")
    show_chart(charts.compact_chart(charts.annual_change_explorer_chart(sel, outliers, eff_window if show_roll else None), 320))

# ------------------------------------------------------------------ change / distribution
section_header("Annual changes, distribution and outliers", X.OUTLIER_NOTE)
changes = sel[C.SEA_LEVEL_COLUMN].diff().dropna()
h1, h2 = st.columns(2, gap="medium")
with h1, dashboard_panel("distribution"):
    chart_header("Distribution of year-over-year changes", "Annual changes, not levels.")
    if len(changes) >= 5:
        show_chart(charts.compact_chart(charts.histogram_chart(changes, "Distribution of year-over-year changes", "Annual change (inches)"), 300))
        st.caption("The distribution is of annual changes, not of levels: levels trend upward, so their histogram mostly reflects the length of the period.")
    else:
        st.caption("Too few annual changes for a distribution in this selection.")
with h2, dashboard_panel("outliers"):
    chart_header("Flagged annual changes", "Robust z beyond 3.5; flagged years are never removed.")
    if len(outliers):
        st.markdown(f"**{len(outliers)} year(s) flagged** (robust z beyond 3.5); all remain in the data.")
        show_table(outliers.rename(columns={C.SEA_LEVEL_COLUMN: "Sea level (in)", "Annual Change": "Annual change (in)"}))
    else:
        st.caption("No year-over-year change exceeds the robust-z threshold in this selection.")

# ------------------------------------------------------------------ comparison
section_header("Compare two periods", "Choose two separate windows (they may not overlap). Uses the series chosen above.")
mid = (FIRST + LAST) // 2
p1, p2 = st.columns(2)
pa = p1.slider("Period A", min_value=FIRST, max_value=LAST, value=(FIRST, mid))
pb = p2.slider("Period B", min_value=FIRST, max_value=LAST, value=(mid + 1, LAST))
try:
    cmp = X.compare_periods(view_df, pa, pb)
except X.ExplorerError as exc:
    st.markdown(error_state_html("These periods cannot be compared", str(exc)), unsafe_allow_html=True)
else:
    k = [{"label": "Mean A", "value": f"{cmp['a']['mean']:+.2f} in", "period": f"{cmp['a']['start']}-{cmp['a']['end']} ({cmp['a']['n']} years)",
          "definition": "Mean annual level in period A."},
         {"label": "Mean B", "value": f"{cmp['b']['mean']:+.2f} in", "period": f"{cmp['b']['start']}-{cmp['b']['end']} ({cmp['b']['n']} years)",
          "definition": "Mean annual level in period B."},
         {"label": "Difference (B - A)", "value": f"{cmp['difference_of_means']:+.2f} in", "period": "B minus A",
          "definition": "Difference of the two means; a percentage is not reported because levels are relative to an arbitrary baseline."}]
    if cmp["rate_difference"] is not None:
        k.append({"label": "Rate difference", "value": f"{cmp['rate_difference']:+.2f} in/decade",
                  "period": f"A {cmp['rate_a']:+.2f}, B {cmp['rate_b']:+.2f}", "definition": "Difference of the linear-trend rates (B - A)."})
    for _k, _i in zip(k, ["layers", "layers", "scale", "trend"], strict=False):
        _k["icon"] = _i
    kpi_row_pro(k)
    with dashboard_panel("comparison"):
        show_chart(charts.period_comparison_chart(cmp))
        callout(cmp["interpretation"], "info")

# ------------------------------------------------------------------ table
section_header("Data for the selected period", "Units are in the column names. Empty cells are values that do not exist (for example the first annual change); nothing is filled in.")
table = X.explorer_table(sel, eff_window if show_roll else None)
t1, t2 = st.columns([2.1, 1], gap="medium")
with t1, dashboard_panel("table"):
    show_table(table)
with t2, dashboard_panel("export"):
    download_card("Selected period", "Exactly the table shown at left (derived columns included). Raw dataset export is not offered: "
                  "redistribution rights are unverified.", "CSV")
    st.download_button("Download selected period (CSV)", data=X.to_csv_bytes(table), file_name=X.csv_filename(start, end, view_key), mime="text/csv")
    st.caption("Download = exactly the table shown. Series: "
               f"{X.VIEW_LABELS[view_key]}. Dataset origin, retrieval date and licence status are on the OceanData Pipeline & Lineage page.")
