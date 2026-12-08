"""Global Intelligence Overview: the executive dashboard.

Layout: status bar, header, four KPI cards, a dominant trend + forecast chart beside an insights / provenance column, and a bottom
row of supporting panels. Every number comes from the analysis bundle; the capability cards are navigation facts, not results.
"""

import pandas as pd
import streamlit as st

from src import config as C
from src.analytics import descriptive as D
from src.models import forecasting as F
from src.visualization import charts
from src.visualization.dashboard_components import executive_kpis
from src.visualization.themes import SERIES
from streamlit_app.common import (
    calibration_banner,
    card_grid,
    chart_header,
    dashboard_panel,
    get_bundle,
    hero_header,
    insight_cards,
    kpi_row_pro,
    panel,
    provenance_panel,
    section_header,
    show_chart,
    show_table,
    top_bar,
)

bundle = get_bundle()
df = bundle.series
first, last = int(df[C.YEAR_COLUMN].min()), int(df[C.YEAR_COLUMN].max())

top_bar(bundle, "Global Intelligence Overview")  # checksum, data quality, origin/retrieval/licence status, series type: all derived
hero_header(
    "Global Intelligence Overview",
    f"{C.TAGLINE} Reproducible analytics for the annual global-mean sea-level record, {first}-{last}: data lineage, trend statistics, "
    "leakage-safe forecasting, model comparison, uncertainty analysis and exportable reports in one place.",
    eyebrow=f"{C.APP_NAME} | Global climate intelligence and predictive sea-level analytics",
)
calibration_banner(bundle)
kpi_row_pro(executive_kpis(bundle))

# The overview forecast uses the model selected on the validation phase and the selection horizon (a baseline can be selected).
fc = None
try:
    fc = F.forecast(df, bundle.selection["selected"], bundle.selection_horizon, error_table=bundle.evaluation.errors)
except ValueError as exc:  # never crash the landing page; the history chart is still shown
    st.warning(f"The overview forecast could not be computed ({exc}). The historical chart is still shown.")

main, side = st.columns([2.1, 1], gap="medium")
with main:
    with dashboard_panel("trend"):
        chart_header("Global mean sea level: history and statistical forecast",
                     "Markers are source measurements (CSIRO) or processed measurements (NOAA shifted by the calibration offset). "
                     "The teal line is a rolling mean; the dashed amber line is a fitted estimate, not a physical rate. "
                     + (f"The line after {fc.train_end} is a {fc.model} forecast: a model-generated statistical extrapolation with an "
                        f"empirical {int(fc.level * 100)}% prediction interval, not an official projection." if fc is not None else ""),
                     "Source: project dataset (origin URL and retrieval date UNKNOWN; licence UNVERIFIED), processed by the TIDEVISION AI pipeline.")
        show_chart(charts.executive_trend_chart(df, fc))
with side:
    with dashboard_panel("insights"):
        chart_header("Key analytical insights", "Computed from the data on every run; caution notes are shown in amber.")
        insight_cards(bundle.insights)
    with dashboard_panel("provenance"):
        chart_header("Dataset provenance", "Read from the checksum result and the source registry; unknown stays unknown.")
        provenance_panel(bundle)

pipe = bundle.pipeline
if pipe.calibration and not pipe.calibration.constant_offset_adequate:
    panel("warn", "The CSIRO-to-NOAA offset is not constant",
          "A constant offset is not adequate for this overlap; see OceanData Pipeline and Uncertainty & Sensitivity Lab for how much that matters.")

section_header("Supporting analytics", "Rates by decade, where the record comes from, and trend estimates by period.")
c1, c2, c3 = st.columns(3, gap="medium")
with c1:
    with dashboard_panel("decadal"):
        chart_header("Rate of change by decade", "Mean annual change x 10 (in per decade); grey bars are incomplete decades.")
        show_chart(charts.compact_chart(charts.decadal_chart(D.decadal_summary(df)), 300))
with c2:
    with dashboard_panel("sources"):
        counts = df[C.SOURCE_COLUMN].value_counts()
        chart_header("Where the record comes from", "Annual values by source. The processed NOAA years rest on the calibration assumption.")
        if len(counts) > 1:
            order = [s for s in (C.SOURCE_CSIRO, C.SOURCE_NOAA_CALIBRATED) if s in counts.index]
            show_chart(charts.donut_chart(order, [int(counts[s]) for s in order], centre_title=str(len(df)), centre_sub="annual values",
                                          colors=[SERIES["csiro"] if s == C.SOURCE_CSIRO else SERIES["noaa"] for s in order], unit="years"))
        else:
            st.caption(f"All {len(df)} annual values come from one source ({counts.index[0]}); no calibration is applied.")
with c3:
    with dashboard_panel("periods"):
        chart_header("Trend by period", "Least-squares slope with a conservative 95% interval; shorter periods are less certain.")
        pt = bundle.period_table
        show_table(pd.DataFrame({"Period": pt["Period"], "Trend (in/decade)": pt["Trend (in/decade)"].map(lambda v: f"{v:+.2f}"),
                                 "95% CI": [f"{lo:+.2f} to {hi:+.2f}" for lo, hi in zip(pt["95% CI low"], pt["95% CI high"], strict=True)]}))

section_header("Explore the platform", "Where to find forecasts, model comparison and uncertainty. Results are computed on those pages, never here.")
card_grid([
    ("Historical Sea Level Explorer", "Filter any period, smooth it, estimate a trend with serial-correlation-aware uncertainty, compare periods.",
     [("Page", "02")], ""),
    ("TideCast Forecasting Engine", "Statistical forecasts with empirical prediction intervals; forecasts are extrapolations, not projections.",
     [("Page", "06")], ""),
    ("Model Intelligence & Diagnostics", "Leakage-safe model comparison, significance tests against baselines and the selection trace.",
     [("Page", "07")], ""),
    ("Uncertainty & Sensitivity Lab", "Interval coverage, error tails, bootstrap and what each source of uncertainty contributes.",
     [("Page", "08")], ""),
    ("Insights & Reports", "Six deterministic reports as Markdown, PDF, CSV bundle and JSON manifest; no raw dataset rows.",
     [("Page", "09")], ""),
    ("Predictive Climate Intelligence", "Rolling-origin backtests, forecast with prediction interval, residual and training-window sensitivity.",
     [("Page", "12")], ""),
])

panel("caveat", "Read before interpreting any result",
      "Values describe the **global mean**, not a local coastline. The record joins CSIRO and NOAA data with an **assumption-based "
      "splice**. Forecasts are **statistical extrapolations, not official climate projections**, and prediction intervals are not "
      "confidence intervals. Dataset origin and retrieval date are UNKNOWN and the redistribution licence is UNVERIFIED, so raw "
      "data are not offered for download.")
st.caption("Dataset origin, retrieval date and licence details are on the OceanData Pipeline & Lineage page.")
