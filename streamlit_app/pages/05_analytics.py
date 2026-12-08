"""Analytics & Statistical Intelligence."""

import pandas as pd
import streamlit as st

from src import config as C
from src.analytics import descriptive as D
from src.analytics import statistical as S
from src.analytics import trends as T
from src.diagnostics import residuals as R
from src.visualization import charts
from streamlit_app.common import (
    calibration_banner,
    callout,
    chart_header,
    dashboard_panel,
    get_bundle,
    hero_header,
    kpi_row_pro,
    panel,
    section_header,
    show_chart,
    show_table,
    top_bar,
)

bundle = get_bundle()
df = bundle.series
top_bar(bundle, "Analytics & Statistical Intelligence")
hero_header("Analytics & Statistical Intelligence", "Descriptive analytics, trend estimation and robust inference.",
            eyebrow=f"{C.APP_NAME} | Statistical analytics")
calibration_banner(bundle)
panel("warn", "Read p-values and intervals with care", "Annual sea-level residuals are strongly autocorrelated, so classical OLS p-values and intervals are optimistic. "
      "Tables show a conservative interval (the wider of Newey-West HAC and AR(1)-adjusted) next to the OLS one. "
      "Associations shown here (including correlations between sources) describe the record; they do not establish causes.")

# ------------------------------------------------------------------ headline statistics, all computed from the series
fit = S.fit_trend(df[C.YEAR_COLUMN], df[C.SEA_LEVEL_COLUMN])
theil = S.theil_sen(df[C.YEAR_COLUMN], df[C.SEA_LEVEL_COLUMN])
rv = T.recent_vs_earlier(df)
y0, y1 = int(df[C.YEAR_COLUMN].min()), int(df[C.YEAR_COLUMN].max())
full = bundle.period_table.iloc[0]
roll30 = T.rolling_trend(df, 30)
kpi_row_pro([
    {"label": "Linear trend", "value": f"{fit.slope_per_decade:+.2f} in/dec", "icon": "trend",
     "note": f"95% CI {full['95% CI low']:+.2f} to {full['95% CI high']:+.2f} (conservative)",
     "definition": "Slope of the least-squares line over the whole record; a fitted estimate, not a physical rate.",
     "spark": roll30["Trend (in/decade)"].tolist(), "spark_label": "Slope in each 30-year window", "period": f"{y0}-{y1}", "source": "OLS with HAC / AR(1) inference"},
    {"label": "Earlier vs recent", "value": f"z = {rv['comparison']['z']:.1f}", "icon": "scale",
     "note": f"{rv['earlier'].slope_per_decade:+.2f} to {rv['recent'].slope_per_decade:+.2f} in/dec",
     "definition": "Standardised difference between the earlier-period and recent-period slopes.", "period": f"before / from {C.RECENT_START_YEAR}", "source": "trend comparison"},
    {"label": "Robust check", "value": f"{theil['slope'] * 10:+.2f} in/dec", "icon": "target",
     "note": f"Theil-Sen, CI {theil['ci'][0] * 10:+.2f} to {theil['ci'][1] * 10:+.2f}",
     "definition": "Median-of-slopes estimate, less sensitive to outlying years than least squares.", "period": f"{y0}-{y1}", "source": "Theil-Sen"},
    {"label": "Goodness of fit", "value": f"R2 = {fit.r_squared:.3f}", "icon": "layers", "note": "fit, not predictive skill",
     "definition": "Share of variance explained by the straight line in-sample; it says nothing about forecasting skill.", "period": f"{y0}-{y1}", "source": "OLS"},
])

tab_d, tab_t, tab_dist, tab_s = st.tabs(["Descriptive", "Trends", "Distributions & anomalies", "Regression & tests"])

with tab_d:
    left, right = st.columns([1, 1.7], gap="medium")
    with left, dashboard_panel("describe"):
        chart_header("Descriptive statistics", "Of the analytical series.")
        desc = D.describe_series(df)
        show_table(pd.DataFrame({"Statistic": list(desc), "Value": [f"{v:.3f}" if isinstance(v, float) else str(v) for v in desc.values()]}))
        st.caption("Percentage change of the level is not reported: values are anomalies relative to a baseline year, so it is not meaningful.")
    with right, dashboard_panel("series"):
        chart_header("The analytical series", "Markers by source, 11-year rolling mean and a fitted line (a description, not a rate).")
        show_chart(charts.compact_chart(charts.history_chart(df, rolling_window=11, show_trend=True, mark_source_transition=True), 380))

with tab_t:
    left, right = st.columns([1, 1.7], gap="medium")
    with left, dashboard_panel("periods"):
        chart_header("Trend by period", "Least-squares slope with conservative interval.")
        show_table(bundle.period_table.round(3))
        st.markdown(f"**Earlier vs recent trend:** {rv['earlier'].slope_per_decade:+.2f} -> {rv['recent'].slope_per_decade:+.2f} in/decade, "
                    f"z = {rv['comparison']['z']:.1f}")
    with right, dashboard_panel("rolling"):
        window = st.slider("Rolling-trend window (years)", 15, 50, 30)
        chart_header(f"Trend in each {window}-year window (inches per decade)", "Each point is a fitted slope over one window; windows overlap, so neighbouring points are not independent.",
                     "Derived from the analytical series.")
        show_chart(charts.compact_chart(charts.rolling_trend_chart(T.rolling_trend(df, window), window), 380))

with tab_dist:
    roll = D.rolling_statistics(df, 11)
    an = D.detect_anomalies(df)
    left, right = st.columns([1.4, 1], gap="medium")
    with left, dashboard_panel("decadal"):
        chart_header("Decadal summary (inches relative to the CSIRO 1880 baseline)", "Descriptive summary by decade; no model is involved.", "Derived from the analytical series.")
        show_chart(charts.compact_chart(charts.decadal_chart(D.decadal_summary(df)), 340))
    with right, dashboard_panel("anomalies"):
        st.markdown("**Unusual annual changes (robust z > 3.5)**")
        show_table(an.round(3)) if len(an) else st.write("None detected.")
        st.markdown("**Rolling statistics (11-year window)**")
        st.dataframe(roll[[C.YEAR_COLUMN, "Rolling Mean", "Rolling Std (annual change)"]].dropna().round(3), width="stretch", hide_index=True)

with tab_s:
    left, right = st.columns([1.3, 1], gap="medium")
    with left, dashboard_panel("inference"):
        section_header("Trend inference", "The same slope with three inference methods; prefer the conservative rows.")
        rows = [("OLS (assumes independence)", fit.ci_ols, fit.p_ols), (f"Newey-West HAC (lags={fit.hac_lags})", fit.ci_hac, fit.p_hac),
                ("AR(1)-adjusted", fit.ci_ar1, fit.p_ar1)]
        show_table(pd.DataFrame([{"Method": m, "Slope (in/decade)": fit.slope_per_decade, "CI low": ci[0] * 10, "CI high": ci[1] * 10, "p-value": p}
                                 for m, ci, p in rows]).round(4))
        st.markdown(f"**Robust check (Theil-Sen):** {theil['slope'] * 10:+.3f} in/decade (CI {theil['ci'][0] * 10:+.3f} to {theil['ci'][1] * 10:+.3f}).")
        st.markdown(f"**Coefficient interpretation:** the slope is the average change per decade of the fitted straight line over "
                    f"{fit.start_year}-{fit.end_year}; R-squared {fit.r_squared:.3f} describes fit, not predictive skill.")
        if bundle.agreement:
            a = bundle.agreement
            st.markdown(f"**Source agreement ({a['years'][0]}-{a['years'][1]}, n={a['n_overlap']}):** level correlation {a['level_correlation']:.3f} "
                        f"(trivially high for trending series); correlation of year-to-year changes {a['change_correlation']:.3f}; "
                        f"difference std {a['difference_std']:.3f} in.")
    with right, dashboard_panel("notes"):
        chart_header("Acceleration notes", "How to read the curvature analysis.")
        for note in bundle.acceleration["notes"]:
            callout(note, "warn" if note.startswith("This is evidence") else "info")
        chart_header("Residual analysis", "Linear trend, in-sample.")
        for line in R.interpret(bundle.linear_diagnostics):
            callout(line, "info")
