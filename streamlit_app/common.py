"""Shared Streamlit helpers (thin layer: all analytics live in ``src``)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import streamlit as st

from src import config as C
from src.analysis_service import AnalysisBundle, build_bundle
from src.data.calibration import calibration_disclosure
from src.data.errors import DataLoadError
from src.data.provenance import verify_dataset_checksum
from src.visualization.dashboard_components import (
    badge_html,
    badge_strip_html,
    callout_html,
    chart_header_html,
    download_card_html,
    insight_card_html,
    kpi_card_html,
    kpi_card_pro_html,
    loading_state_html,
    metadata_rows_html,
    page_header_html,
    panel_html,
    provenance_badges,
    provenance_rows,
    report_card_html,
    section_header_html,
    status_bar_html,
)
from src.visualization.themes import PLOTLY_CONFIG, dashboard_css

SERIES_OPTIONS = {"Spliced CSIRO + offset-adjusted NOAA (1880-2023, assumption-based)": "spliced", "CSIRO only, no calibration (1880-2013)": "csiro_only"}
WINDOW_OPTIONS = {"All overlap years (default)": None, "Last 15 overlap years": 15, "Last 10 overlap years": 10,
                  "Last 5 overlap years": 5}
SCOPE_NOTE = ("Scope: global mean sea level (CSIRO tide-gauge reconstruction + NOAA satellite altimetry, compiled by US EPA). "
              "Not a single station or region. Forecasts are statistical extrapolations, not climate projections.")


def apply_theme() -> None:
    st.markdown(dashboard_css(), unsafe_allow_html=True)


def data_fingerprint(path: Path = C.RAW_DATA_PATH) -> str:
    """SHA-256 of the raw file; part of the cache key so a changed file invalidates cached results."""
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return "missing"


@st.cache_data(show_spinner="Running the TIDEVISION AI pipeline (validate, calibrate, evaluate)...")
def _cached_bundle(series: str, window: int | None, test_years: int, fingerprint: str) -> AnalysisBundle:
    return build_bundle(series=series, calibration_window=window, test_years=test_years)


def sidebar_controls() -> None:
    sb = st.sidebar
    sb.markdown('<div class="tv-sidebar-group">Dataset configuration</div>', unsafe_allow_html=True)
    sb.radio("Analytical series", list(SERIES_OPTIONS), key="series_label",
             help="CSIRO-only avoids the calibration assumption but ends in 2013.")
    sb.selectbox("Calibration overlap window", list(WINDOW_OPTIONS), key="window_label",
                 help="Which CSIRO/NOAA overlap years set the additive offset. Ignored for CSIRO-only.")
    sb.selectbox("Held-out test period (years)", [10, 15, 20, 25], index=2, key="test_years",
                 help="Targets in these final years are never used for model selection.")
    sb.warning("The default series splices two instruments with an assumed constant offset. It is an analytical construction, "
               "not a homogeneous record. See the calibration banner on each page.")
    integrity = verify_dataset_checksum(C.RAW_DATA_PATH)["status"]
    if integrity != "match":
        sb.warning(f"Dataset integrity check: {integrity}. The data file differs from the checksum recorded in the source registry "
                   "(or the registry has none); results may not reproduce the documented analysis.")
    sb.caption(f"v{C.VERSION} - data: US EPA / CSIRO / NOAA")


def get_bundle() -> AnalysisBundle:
    series = SERIES_OPTIONS[st.session_state.get("series_label", next(iter(SERIES_OPTIONS)))]
    window = WINDOW_OPTIONS[st.session_state.get("window_label", next(iter(WINDOW_OPTIONS)))]
    test_years = int(st.session_state.get("test_years", 20))
    try:
        return _cached_bundle(series, window, test_years, data_fingerprint())
    except (DataLoadError, ValueError) as exc:
        st.error(f"The analysis could not be built: {exc}")
        st.info("Check the dataset file and the sidebar configuration (for example, a very short calibration window "
                "or an overlong test period). The rest of the app needs a valid analytical series.")
        st.stop()
        raise  # unreachable; keeps type checkers happy


def page_header(title: str, subtitle: str) -> None:
    st.title(title)
    st.caption(subtitle)


# ---- design-system wrappers (Phase 9). Pages should use these rather than writing HTML. All text is escaped. ----
def hero_header(title: str, subtitle: str = "", eyebrow: str = "") -> None:
    st.markdown(page_header_html(title, subtitle, eyebrow), unsafe_allow_html=True)


def panel(kind: str, title: str, text: str = "") -> None:
    st.markdown(panel_html(kind, title, text), unsafe_allow_html=True)


def chart_header(title: str, caption: str = "", source: str = "") -> None:
    st.markdown(chart_header_html(title, caption, source), unsafe_allow_html=True)


def report_card(title: str, description: str, meta: list[tuple[str, str]] | None = None, status: str = "") -> None:
    st.markdown(report_card_html(title, description, meta, status), unsafe_allow_html=True)


def download_card(label: str, description: str = "", fmt: str = "", status: str = "") -> None:
    st.markdown(download_card_html(label, description, fmt, status), unsafe_allow_html=True)


def metadata_rows(rows: list[tuple[str, str]]) -> None:
    html = metadata_rows_html(rows)
    if html:
        st.markdown(html, unsafe_allow_html=True)


def loading_state(text: str = "Working...") -> None:
    st.markdown(loading_state_html(text), unsafe_allow_html=True)


def explain(title: str, text: str, expanded: bool = False) -> None:
    """Expandable scientific explanation (native Streamlit expander; plain text, no HTML)."""
    with st.expander(title, expanded=expanded):
        st.markdown(text)


def scope_note() -> None:
    st.markdown(callout_html(SCOPE_NOTE), unsafe_allow_html=True)


def calibration_banner(bundle: AnalysisBundle) -> None:
    """Prominent, always-visible statement of what the analytical series is and how it was calibrated."""
    pipe = bundle.pipeline
    spliced = pipe.series == "spliced"
    kind = "warn" if spliced else "info"
    last = int(bundle.series[C.YEAR_COLUMN].max())
    st.markdown(callout_html("<b>Calibration limits.</b> " + calibration_disclosure(pipe.calibration, pipe.series, last_year=last),
                             kind), unsafe_allow_html=True)


def callout(text: str, kind: str = "info") -> None:
    st.markdown(callout_html(text, kind), unsafe_allow_html=True)


def badge(text: str, kind: str = "info") -> None:
    st.markdown(badge_html(text, kind), unsafe_allow_html=True)


def kpi_row(kpis: list[dict]) -> None:
    cols = st.columns(len(kpis))
    for col, k in zip(cols, kpis, strict=True):
        col.markdown(kpi_card_html(k["label"], k["value"], k.get("note", ""), definition=k.get("definition", ""),
                                   period=k.get("period", ""), source=k.get("source", "")), unsafe_allow_html=True)


def kpi_row_pro(kpis: list[dict]) -> None:
    """Executive KPI cards in one horizontal row (icon, value, sparkline). Each dict may carry icon, spark and spark_label."""
    for col, k in zip(st.columns(len(kpis)), kpis, strict=True):
        col.markdown(kpi_card_pro_html(k["label"], k["value"], k.get("note", ""), icon=k.get("icon", ""), spark=k.get("spark"),
                                       spark_label=k.get("spark_label", ""), definition=k.get("definition", ""),
                                       period=k.get("period", ""), source=k.get("source", "")), unsafe_allow_html=True)


def top_bar(bundle: AnalysisBundle, crumb: str) -> None:
    """Compact status bar: checksum, data quality, provenance status (UNKNOWN/UNVERIFIED shown as such) and the data period."""
    last = int(bundle.series[C.YEAR_COLUMN].max())
    st.markdown(status_bar_html(crumb, provenance_badges(bundle) + [(f"Data through {last}", "info")]), unsafe_allow_html=True)


def dashboard_panel(name: str):
    """A bordered dashboard panel (context manager). The key gives the CSS a stable hook (``tvp_<name>``)."""
    return st.container(key=f"tvp_{name}")


def insight_cards(insights) -> None:
    st.markdown("".join(insight_card_html(i.text, i.level) for i in insights), unsafe_allow_html=True)


def provenance_panel(bundle: AnalysisBundle) -> None:
    metadata_rows(provenance_rows(bundle))


def section_header(title: str, subtitle: str = "") -> None:
    st.markdown(section_header_html(title, subtitle), unsafe_allow_html=True)


def status_strip(bundle: AnalysisBundle) -> None:
    """Data-integrity / provenance / quality badges, derived from the checksum result and the source registry."""
    st.markdown(badge_strip_html(provenance_badges(bundle)), unsafe_allow_html=True)


def chips(items: list[tuple[str, str]]) -> None:
    """A row of status chips (icon + text) from (text, kind) pairs; text is escaped."""
    st.markdown(badge_strip_html(items), unsafe_allow_html=True)


def card_grid(cards: list[tuple[str, str, list[tuple[str, str]], str]], per_row: int = 3) -> None:
    """Cards laid out in rows: (title, description, metadata rows, status text)."""
    for i in range(0, len(cards), per_row):
        row = cards[i:i + per_row]
        for col, card in zip(st.columns(per_row), row, strict=False):
            col.markdown(report_card_html(*card), unsafe_allow_html=True)


def show_chart(spec: dict) -> None:
    """Render a chart spec with Plotly; degrade to a message (never crash) if Plotly rejects it."""
    try:
        import plotly.graph_objects as go

        st.plotly_chart(go.Figure(spec), width="stretch", config=PLOTLY_CONFIG)
    except Exception as exc:  # noqa: BLE001 - UI must not crash on a chart problem
        st.warning(f"This chart could not be rendered ({type(exc).__name__}). The underlying table is still available.")


def show_table(df, **kwargs) -> None:
    st.dataframe(df, width="stretch", hide_index=True, **kwargs)
