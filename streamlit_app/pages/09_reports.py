"""Insights & Report Centre: six reproducible report types, preview, and Markdown / PDF / CSV / JSON-manifest downloads.

All formats are rendered from one report object (``src.reporting.report_centre``), so a download cannot differ from the preview.
Reports contain derived statistics and forecasts only: the dataset's rows are not redistributed while its licence is unverified.
"""

import hashlib

import streamlit as st

from src import config as C
from src.models import forecasting as F
from src.reporting import exports as E
from src.reporting import report_centre as RC
from src.visualization.dashboard_components import empty_state_html, error_state_html
from streamlit_app.common import (
    calibration_banner,
    callout,
    card_grid,
    chart_header,
    chips,
    dashboard_panel,
    get_bundle,
    hero_header,
    insight_cards,
    kpi_row_pro,
    panel,
    scope_note,
    section_header,
    show_table,
    top_bar,
)

bundle = get_bundle()
df = bundle.series
top_bar(bundle, "Insights & Reports")
hero_header("Insights & Reports", "Report Centre: reproducible climate intelligence reports with checksum, provenance and limitations built in.",
            eyebrow=f"{C.APP_NAME} | Report Centre")
scope_note()
panel("caveat", "Reports describe statistical analysis of one spliced record. Forecasts are statistical extrapolations, not official climate projections.",
      "Dataset origin URL and retrieval date are UNKNOWN and the licence is UNVERIFIED, so reports contain derived statistics only and never the dataset's rows.")
calibration_banner(bundle)

_integrity = bundle.pipeline.provenance["input_file"]["integrity"]["status"]
kpi_row_pro([
    {"label": "Report types", "value": str(len(RC.REPORT_TYPES)), "icon": "layers", "note": "Markdown, PDF, CSV bundle, JSON manifest",
     "definition": "Deterministic report types built from the same analysis shown on the other pages.", "period": "this release", "source": "report centre"},
    {"label": "Insights computed", "value": str(len(bundle.insights)), "icon": "pulse", "note": "recomputed on every run",
     "definition": "Analytical findings generated from the data, with cautions flagged.", "period": f"{int(df[C.YEAR_COLUMN].min())}-{int(df[C.YEAR_COLUMN].max())}", "source": "analysis bundle"},
    {"label": "Dataset integrity", "value": str(_integrity), "icon": "shield", "note": "checksum vs registry",
     "definition": "Whether the local file matches the registry checksum; stamped into every report.", "period": "this run", "source": "source registry"},
    {"label": "Dataset rows in reports", "value": "none", "icon": "database", "note": "licence UNVERIFIED",
     "definition": "Reports hold derived statistics and forecasts only; the dataset's own rows are never redistributed.", "period": "all reports", "source": "release policy"},
])
with dashboard_panel("insights"):
    chart_header("Analytical insights", "Computed from the data; caution notes are amber.")
    insight_cards(bundle.insights)

section_header("Report types", "Six deterministic reports. Each is built from the same analysis you see on the other pages and exported as Markdown, PDF, CSV bundle and JSON manifest.")
card_grid([(v["label"], v["description"], [("Report id", k)], "") for k, v in RC.REPORT_TYPES.items()])

# ---------------------------------------------------------------- configuration
section_header("Report configuration", "Only options the underlying analysis supports are shown for each report type.")
with dashboard_panel("config"):
    labels = {k: v["label"] for k, v in RC.REPORT_TYPES.items()}
    rtype = st.radio("Report type", list(labels), format_func=lambda k: labels[k])
    spec = RC.REPORT_TYPES[rtype]
    st.caption(spec["description"])
    params = spec["params"]
    first, last = int(df[C.YEAR_COLUMN].min()), int(df[C.YEAR_COLUMN].max())
    start, end = None, None
    horizon, level, model, model_set = 10, C.CONFIDENCE_LEVEL, None, "registry"
    c1, c2 = st.columns(2)
    if "period" in params:
        start, end = c1.slider("Analysis period (years)", first, last, (first, last))
    if "horizon" in params:
        if rtype in (RC.MODELS, RC.UNCERTAINTY):
            horizon = c2.select_slider("Horizon (years)", list(C.EVAL_HORIZONS), value=10)
        else:
            horizon = c2.slider("Forecast horizon (years)", 1, C.MAX_FORECAST_HORIZON, 10)
    c3, c4, c5 = st.columns(3)
    if "model_set" in params:
        model_set = c3.radio("Model set", list(RC.MODEL_SETS), format_func=lambda k: RC.MODEL_SETS[k])
    if "level" in params:
        level = c4.selectbox("Prediction interval level", list(RC.P.LEVELS), index=list(RC.P.LEVELS).index(C.CONFIDENCE_LEVEL),
                             format_func=lambda v: f"{int(v * 100)}%")
    if "model" in params:
        names = list(RC.P.model_factories(model_set == "extended")) if rtype in (RC.PREDICTIVE, RC.UNCERTAINTY) else list(F.available_models())
        auto = "Selected by validation for this configuration"
        options = ([auto] if rtype == RC.PREDICTIVE else []) + names
        default = auto if rtype == RC.PREDICTIVE else ("Quadratic trend" if rtype == RC.UNCERTAINTY and "Quadratic trend" in names else bundle.selection["selected"])
        pick = c5.selectbox("Model", options, index=options.index(default) if default in options else 0)
        model = None if pick == auto else pick
    cfg = RC.ReportConfig(rtype, start, end, int(horizon), model, float(level), model_set)

# ---------------------------------------------------------------- generation
section_header("Generate", "Nothing is computed until you ask; the preview and every download come from the same report.")
if st.button("Generate report"):
    try:
        with st.spinner("Building report..."):
            rep = RC.build_report(bundle, cfg)
            stem = f"tidevision_{rep.config.report_type}"
            st.session_state["report_centre"] = {
                "cfg": cfg, "rep": rep, "md": rep.markdown(), "pdf": rep.pdf(), "zip": rep.csv_zip(), "json": rep.manifest_json(), "stem": stem}
    except RC.ReportError as exc:
        st.session_state.pop("report_centre", None)
        st.markdown(error_state_html("This report cannot be generated", str(exc)), unsafe_allow_html=True)
    except Exception as exc:  # noqa: BLE001 - shown to the user, never hidden
        st.session_state.pop("report_centre", None)
        st.markdown(error_state_html("Report generation failed", f"{type(exc).__name__}: {exc}"), unsafe_allow_html=True)

state = st.session_state.get("report_centre")
if state is None:
    st.markdown(empty_state_html("No report generated yet", "Choose a report type and options, then select Generate report."), unsafe_allow_html=True)
else:
    rep = state["rep"]
    if state["cfg"] != cfg:
        callout("The settings above have changed since this report was generated. Generate again to refresh the preview and downloads.", "warn")
    section_header("Status", f"{rep.title}, generated {rep.generated_text}.")
    st.markdown(f"Content SHA-256 `{rep.manifest['content_sha256'][:16]}...` | dataset SHA-256 `{rep.manifest['dataset']['sha256'][:16]}...` | "
                f"{rep.manifest['dataset']['provenance']}; {rep.manifest['dataset']['licence']}")
    for line in rep.summary:
        callout(line, "info")
    pv, side = st.columns([1.7, 1], gap="medium")
    with pv, dashboard_panel("preview"):
        chart_header("Preview", "Exactly what the Markdown and PDF downloads contain.")
        with st.expander("Report preview", expanded=True):
            st.markdown(state["md"])
    with side:
        with dashboard_panel("downloads"):
            chart_header("Downloads", "Markdown and PDF hold the full report; the CSV bundle holds every table plus the manifest; the manifest records parameters and checksums.")
            chips([(f"Markdown ready ({len(state['md'].encode('utf-8')) / 1024:.0f} KB)", "ok"), (f"PDF ready ({len(state['pdf']) / 1024:.0f} KB)", "ok"),
                   (f"CSV bundle ready ({len(state['zip']) / 1024:.0f} KB)", "ok"), (f"Manifest ready ({len(state['json']) / 1024:.0f} KB)", "ok"),
                   ("No dataset rows included", "info")])
            d1, d2 = st.columns(2)
            d1.download_button("Download report (Markdown)", data=state["md"].encode("utf-8"), file_name=f"{state['stem']}.md", mime="text/markdown")
            d2.download_button("Download report (PDF)", data=state["pdf"], file_name=f"{state['stem']}.pdf", mime="application/pdf")
            d3, d4 = st.columns(2)
            d3.download_button("Download tables (CSV bundle, ZIP)", data=state["zip"], file_name=f"{state['stem']}_tables.zip", mime="application/zip")
            d4.download_button("Download manifest (JSON)", data=state["json"], file_name=f"{state['stem']}_manifest.json", mime="application/json")
            st.caption(f"ZIP SHA-256 {hashlib.sha256(state['zip']).hexdigest()[:16]}... (deterministic: identical settings, data and software give identical files apart from the timestamp line).")
        with dashboard_panel("tables"):
            chart_header("Tables", "Each table is also a CSV in the CSV download; classification marks observed, processed, estimated and forecast content.")
            st.dataframe([{"Table": n, "Kind": cls, "Rows": len(t), "Columns": len(t.columns)} for n, (t, cls) in rep.tables.items()], width="stretch", hide_index=True)

# ---------------------------------------------------------------- derived-result exports
section_header("Derived-result exports", "Results computed from the record. The dataset's own rows are not offered for download while its licence is unverified.")
sheets = {"Trends": bundle.period_table, "Model metrics": bundle.evaluation.metrics, "Calibration sensitivity": bundle.calibration_sensitivity,
          "Validation": bundle.pipeline.analytical_validation.to_frame()}
with dashboard_panel("derived"):
    c6, c7 = st.columns(2)
    c6.download_button("Results workbook (Excel)", E.to_excel_bytes(sheets), "tidevision_results.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    c7.download_button("Model evaluation summary (CSV)", E.to_csv_bytes(bundle.evaluation.metrics), "tidevision_model_evaluation.csv", "text/csv")
    show_table(bundle.period_table.round(3))
