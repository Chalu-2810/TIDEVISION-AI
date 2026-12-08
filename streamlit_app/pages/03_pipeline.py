"""OceanData Pipeline & Lineage."""


import pandas as pd
import streamlit as st

from src import config as C
from src.data.calibration import overlap_frame
from src.diagnostics.sensitivity import overlap_difference_inference
from src.reporting.exports import to_json_bytes
from src.visualization import charts
from streamlit_app.common import (
    badge,
    calibration_banner,
    callout,
    chart_header,
    chips,
    dashboard_panel,
    download_card,
    get_bundle,
    hero_header,
    kpi_row_pro,
    metadata_rows,
    panel,
    section_header,
    show_chart,
    show_table,
    top_bar,
)

bundle = get_bundle()
pipe = bundle.pipeline
prov = pipe.provenance
reg = prov["source_registry"]
top_bar(bundle, "OceanData Pipeline & Lineage")
hero_header("OceanData Pipeline & Lineage", "Where the data come from, how they were processed, and how far to trust them.",
            eyebrow=f"{C.APP_NAME} | Data lineage")
calibration_banner(bundle)

_ok = lambda ok: "ok" if ok else "bad"  # noqa: E731
_cal_ok = pipe.calibration is not None
_f = prov["input_file"]
_overlap = overlap_frame(pipe.cleaned) if _cal_ok else None
kpi_row_pro([
    {"label": "Rows loaded", "value": str(_f["rows"]), "icon": "database", "note": f"SHA-256 {_f['sha256'][:12]}...",
     "definition": "Annual rows read from the local file before cleaning.", "period": "local file", "source": "epa-sea-level.csv"},
    {"label": "File integrity", "value": str(_f["integrity"]["status"]), "icon": "shield", "note": "checksum vs source registry",
     "definition": "Whether the file's SHA-256 equals the registry value: unchanged, not authenticated.", "period": "this run", "source": "source registry"},
    {"label": "Validation", "value": f"{pipe.raw_validation.status} / {pipe.analytical_validation.status}", "icon": "layers",
     "note": "raw / analytical checks", "definition": "Status of the raw-file and analytical-series validation suites.", "period": "this run",
     "source": "project validators"},
    {"label": "Calibration offset", "value": f"{pipe.calibration.offset:+.3f} in" if pipe.calibration else "unavailable", "icon": "trend",
     "note": "added to NOAA (assumption)" if pipe.calibration else "", "definition": "Constant offset that aligns NOAA to the CSIRO level over the overlap years.",
     "spark": _overlap["Difference"].tolist() if _overlap is not None else None, "spark_label": "CSIRO - NOAA difference by overlap year",
     "period": "overlap years", "source": "project calibration"},
])
section_header("Ingestion-to-analysis flow", "Each stage reports its own status from this run; a stage is never marked complete unless it actually ran.")
with dashboard_panel("flow"):
    chips([("1 Local file loaded", _ok(prov["input_file"]["integrity"]["status"] == "match")),
           (f"2 Raw validation: {pipe.raw_validation.status}", _ok(pipe.raw_validation.ok)),
           ("3 Cleaning log recorded", "info"),
           (f"4 Analytical validation: {pipe.analytical_validation.status}", _ok(pipe.analytical_validation.ok)),
           ("5 Calibration applied" if _cal_ok else "5 Calibration unavailable", _ok(_cal_ok)),
           ("6 Analytical series feeds models and reports", "info")])
    panel("info", "What a matching checksum means", "It shows the local file is **unchanged** from the version recorded in the registry. It does not show "
          "where the file came from, and it does not authenticate the source independently.")

section_header("Source information", "Provenance as recorded in the source registry; UNKNOWN and UNVERIFIED are deliberate.")
integrity = prov["input_file"]["integrity"]["status"]
problems = prov.get("registry_check", {}).get("problems", [])
a, b = st.columns([1.3, 1], gap="medium")
with a, dashboard_panel("sources"):
    panel("caveat", "Provenance status", reg["dataset"]["provenance_status"])
    badge(f"File checksum vs registry: {integrity}", "ok" if integrity == "match" else "bad")
    st.caption("Download URL and retrieval date: UNKNOWN. Licence: UNVERIFIED. A matching checksum shows the file is unchanged, not where it came from.")
    for s in reg["sources"]:
        with st.expander(f"{s['series']} - {s['publisher']}", expanded=False):
            st.markdown(f"**Method:** {s['method']}  \n**Citation:** {s['citation']}  \n**Coverage:** {s['coverage']}  \n"
                        f"**Geography:** {s['geography']}  \n**Reference URLs:** {', '.join(s['reference_urls'])}")
    badge("Provenance registry: consistent" if not problems else f"Provenance registry: {len(problems)} problem(s)", "ok" if not problems else "bad")
    for pr in problems:
        callout(pr, "bad")
    st.markdown(f"**Compilation:** {reg['publisher_of_compilation']} - [{reg['indicator_page']}]({reg['indicator_page']})  \n"
                f"**Licence / terms:** {reg['license_and_terms']}  \n**Attribution:** {reg['attribution']}")
with b, dashboard_panel("ingestion"):
    chart_header("Ingestion status", "The local file as read on this run.")
    f = prov["input_file"]
    metadata_rows([("File", str(f.get("path", f.get("name", "")))), ("SHA-256", f["sha256"]), ("Rows loaded", str(f["rows"]))])
    c1, c2 = st.columns(2)
    c1.metric("Rows loaded", f["rows"])
    c2.metric("SHA-256 (first 12)", f["sha256"][:12])
    st.metric("Retrieval date", "unknown")
    st.caption("External refresh is not configured: the official endpoint formats could not be verified, so the app uses the "
               "last verified local file and never substitutes another dataset.")
with dashboard_panel("inventory"):
    st.markdown("**Dataset inventory** (every dataset the app touches; UNKNOWN / UNVERIFIED are deliberate, never filled in by guessing)")
    inv = pd.DataFrame([{"Dataset": d["dataset_id"], "Role": d["role"], "Publisher": d["publisher"], "Local file": d["local_filename"],
                         "Retrieval": d["retrieval_timestamp"], "Licence": d["licence"], "Verification": d["verification_status"]}
                        for d in reg.get("datasets", [])])
    show_table(inv)

section_header("Validation results", "Raw checks run on the file as supplied; analytical checks run on the series used for modelling.")
with dashboard_panel("validation"):
    badge(f"Raw: {pipe.raw_validation.status}", "ok" if pipe.raw_validation.ok else "bad")
    badge(f"Analytical: {pipe.analytical_validation.status}", "ok" if pipe.analytical_validation.ok else "bad")
    tab_raw, tab_an, tab_clean = st.tabs(["Raw dataset", "Analytical dataset", "Cleaning steps"])
    with tab_raw:
        st.write(", ".join(pipe.raw_validation.checks_run))
        show_table(pipe.raw_validation.to_frame())
    with tab_an:
        show_table(pipe.analytical_validation.to_frame())
    with tab_clean:
        show_table(pipe.cleaning_log.to_frame())

section_header("Calibration", "How the NOAA series is aligned to the CSIRO baseline. This is an assumption-based splice, not a homogeneous record.")
cal = pipe.calibration
if cal is None:
    callout(f"Calibration unavailable: {pipe.calibration_error}", "bad")
else:
    left, right = st.columns([1.7, 1], gap="medium")
    with left, dashboard_panel("calibration_chart"):
        chart_header("CSIRO-NOAA difference over the overlap years (inches)", "A flat difference supports a constant offset; a trend means the offset is not constant.",
                     "Source: overlap of the two source series in the project dataset.")
        show_chart(charts.calibration_difference_chart(overlap_frame(pipe.cleaned), cal.offset))
    with right, dashboard_panel("calibration_facts"):
        m1, m2 = st.columns(2)
        m1.metric("Offset applied to NOAA", f"{cal.offset:+.3f} in")
        m2.metric("Overlap years used", f"{cal.n_used} of {cal.n_overlap_total}", f"{cal.years_used[0]}-{cal.years_used[1]}")
        m3, m4 = st.columns(2)
        m3.metric("Std of difference", f"{cal.offset_std:.3f} in")
        m4.metric(f"Mismatch in {cal.boundary_year}", f"{cal.boundary_gap:+.3f} in")
        for cav in cal.caveats:
            callout(cav, "warn")
    with dashboard_panel("calibration_tables"):
        st.markdown("**Is the CSIRO-NOAA difference trending? Same question, several inference methods**")
        show_table(overlap_difference_inference(pipe.cleaned).round(4))
        st.caption("Annual differences are serially correlated, so classical OLS p-values are optimistic. Decisions use the conservative row "
                   "(larger of Newey-West HAC and AR(1)-adjusted p). Bootstrap rows are a sensitivity check; with about 20 overlap years every "
                   "method's p-value is approximate (see Methodology).")
        st.markdown("**Sensitivity of results to the calibration choice**")
        show_table(bundle.calibration_sensitivity.round(3))

section_header("Processing history", "Every transformation applied between the file and the analytical series.")
with dashboard_panel("history"):
    st.markdown("\n".join(f"{i + 1}. {step}" for i, step in enumerate(prov["transformation_history"])))
    download_card("Provenance record", "The full machine-readable record shown on this page (source registry, checksum, validation, history).", "JSON")
    st.download_button("Download provenance record (JSON)", to_json_bytes(prov), "tidevision_provenance.json", "application/json")
