"""Climate Data Laboratory."""

import streamlit as st

from src import config as C
from src.reporting.exports import to_csv_bytes, to_excel_bytes
from src.visualization import charts
from src.visualization.themes import SERIES
from streamlit_app.common import (
    chart_header,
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
top_bar(bundle, "Climate Data Laboratory")
hero_header("Climate Data Laboratory", "Inspect, filter, sort and export the datasets used by the platform.",
            eyebrow=f"{C.APP_NAME} | Data laboratory")
panel("info", "Two views of the same file", "**Analytical series**: the series used for modelling (calibrated NOAA values included). "
      "**Cleaned raw file**: the file as supplied after validation, before calibration. Nothing is imputed or invented in either view.")

section_header("Select data", "Dataset, columns, years and sources. Filters change only what you see and export.")

with dashboard_panel("filters"):
    r1a, r1b = st.columns([1, 1])
    choice = r1a.radio("Dataset", ["Analytical series (used for modelling)", "Cleaned raw file (as published)"], horizontal=True)
    df = bundle.series if choice.startswith("Analytical") else bundle.pipeline.cleaned
    first, last = int(df[C.YEAR_COLUMN].min()), int(df[C.YEAR_COLUMN].max())
    yr = r1b.slider("Years", first, last, (first, last))
    r2a, r2b = st.columns([2, 1])
    cols = r2a.multiselect("Columns", list(df.columns), default=list(df.columns))
    if C.SOURCE_COLUMN in df.columns:
        sources = r2b.multiselect("Data source", sorted(df[C.SOURCE_COLUMN].unique()), default=sorted(df[C.SOURCE_COLUMN].unique()))
        df = df[df[C.SOURCE_COLUMN].isin(sources)]
    df = df[(df[C.YEAR_COLUMN] >= yr[0]) & (df[C.YEAR_COLUMN] <= yr[1])]
    if not cols:
        st.info("Select at least one column.")
        st.stop()
    r3a, r3b = st.columns([2, 1])
    sort_col = r3a.selectbox("Sort by", cols)
    ascending = r3b.toggle("Ascending", value=True)
view = df[cols].sort_values(sort_col, ascending=ascending)

# ------------------------------------------------------------------ summary cards (computed from the current selection)
miss_total = int(df[cols].isna().sum().sum())
dup = int(df[C.YEAR_COLUMN].duplicated().sum())
num_cols = [c for c in cols if c != C.YEAR_COLUMN and str(df[c].dtype) != "object" and df[c].notna().sum() >= 2]
spark = df.sort_values(C.YEAR_COLUMN)[num_cols[0]].dropna().tolist() if num_cols else None
section_header("Preview")
kpi_row_pro([
    {"label": "Rows shown", "value": str(len(view)), "icon": "table", "note": choice.split(" (")[0],
     "definition": "Rows in the current selection after the filters above.", "period": f"{yr[0]}-{yr[1]}", "source": "selected dataset",
     "spark": spark, "spark_label": f"{num_cols[0]} by year" if num_cols else ""},
    {"label": "Columns shown", "value": str(len(cols)), "icon": "layers", "note": "of " + str(len(bundle.series.columns if choice.startswith("Analytical") else bundle.pipeline.cleaned.columns)),
     "definition": "Columns selected for the preview and the exports.", "period": f"{yr[0]}-{yr[1]}", "source": "selected dataset"},
    {"label": "Missing values", "value": str(miss_total), "icon": "database", "note": "in the selected columns",
     "definition": "Empty cells in the current selection; reported, never filled in.", "period": f"{yr[0]}-{yr[1]}", "source": "selected dataset"},
    {"label": "Duplicate years", "value": str(dup), "icon": "shield", "note": "should be zero",
     "definition": "Years that appear more than once in the selection.", "period": f"{yr[0]}-{yr[1]}", "source": "selected dataset"},
])
main, side = st.columns([2.1, 1], gap="medium")
with main, dashboard_panel("preview"):
    metadata_rows([("Dataset", choice), ("Rows shown", str(len(view))), ("Years", f"{yr[0]}-{yr[1]}"), ("Columns", ", ".join(cols))])
    show_table(view)
    st.caption(f"{len(view)} row(s) shown.")
with side:
    with dashboard_panel("quality"):
        chart_header("Data quality", "Missing values and duplicate years in the current selection.")
        miss = df[cols].isna().sum().rename("Missing").reset_index().rename(columns={"index": "Column"})
        show_table(miss)
        st.metric("Duplicate years", dup)
        st.caption("Missing values are reported, never imputed. In the raw file, NOAA is absent before 1993 and CSIRO after 2013 by design.")
    if C.SOURCE_COLUMN in df.columns and df[C.SOURCE_COLUMN].nunique() > 1:
        with dashboard_panel("composition"):
            counts = df[C.SOURCE_COLUMN].value_counts()
            order = [s for s in (C.SOURCE_CSIRO, C.SOURCE_NOAA_CALIBRATED) if s in counts.index]
            chart_header("Rows by data source", "Annual values in the selection; processed NOAA years rest on the calibration assumption.")
            show_chart(charts.donut_chart(order, [int(counts[s]) for s in order], centre_title=str(int(counts.sum())), centre_sub="rows",
                                          colors=[SERIES["csiro"] if s == C.SOURCE_CSIRO else SERIES["noaa"] for s in order], unit="rows", height=260))

section_header("Export", "Exports contain the selection above (derived and processed columns included). Raw redistribution rights are unverified, so use exports for your own analysis only.")
with dashboard_panel("export"):
    download_card("Current selection", "The table shown above, in the sort order shown.", "CSV / Excel")
    d1, d2 = st.columns(2)
    d1.download_button("Download CSV", to_csv_bytes(view), "tidevision_data.csv", "text/csv")
    d2.download_button("Download Excel", to_excel_bytes({"Data": view, "Validation": bundle.pipeline.analytical_validation.to_frame()}),
                       "tidevision_data.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
