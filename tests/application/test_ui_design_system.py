"""Phase 7, stage 1: design-system components, executive Overview KPIs, accessibility tokens, chart annotation.

All of this is pure Python and runs for real. What it does NOT prove: how any of it looks in a browser.
Cases marked SYNTHETIC feed hand-made stand-in objects to exercise a branch; they are never analytical data.
"""

from __future__ import annotations

import json
import runpy
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from src import config as C
from src.analysis_service import build_bundle
from src.visualization import charts
from src.visualization.dashboard_components import (
    badge_strip_html,
    empty_state_html,
    error_state_html,
    kpi_card_html,
    overview_kpis,
    provenance_badges,
    section_header_html,
)
from src.visualization.themes import SPACING, TEXT_PAIRS, dashboard_css

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))


@pytest.fixture(scope="module")
def bundle():
    return build_bundle()


# ------------------------------------------------------------------ accessibility
def _luminance(hex_colour: str) -> float:
    h = hex_colour.lstrip("#")
    chans = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in chans]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast_ratio(fg: str, bg: str) -> float:
    hi, lo = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_contrast_helper_is_correct_on_known_values():
    assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0, abs=1e-6)
    assert contrast_ratio("#777777", "#777777") == pytest.approx(1.0)


@pytest.mark.parametrize("name", sorted(TEXT_PAIRS))
def test_text_colour_pairs_meet_wcag_aa(name):
    fg, bg = TEXT_PAIRS[name]
    assert contrast_ratio(fg, bg) >= 4.5, f"{name}: {contrast_ratio(fg, bg):.2f}:1 is below WCAG AA (4.5:1)"


def test_css_has_focus_reduced_motion_and_narrow_screen_rules_and_no_external_resources():
    css = dashboard_css()
    assert ":focus-visible" in css and "prefers-reduced-motion" in css and "max-width: 640px" in css
    for forbidden in ("http://", "https://", "@import", "url("):
        assert forbidden not in css, f"CSS must not load external resources ({forbidden})"
    assert all(v > 0 for v in SPACING.values()) and f"{SPACING['md']}rem" in css


# ------------------------------------------------------------------ components
def test_kpi_card_shows_definition_period_source_and_stays_backward_compatible():
    html = kpi_card_html("Label", "1.00 in", "note", definition="What it means", period="1880-2023", source="EPA")
    assert 'class="def"' in html and "What it means" in html and "1880-2023 | EPA" in html
    assert 'title="What it means"' in html and 'aria-label="Label"' in html
    old = kpi_card_html("L", "V", "n")  # three-argument form used before Phase 7
    assert "tv-kpi" in old and 'class="def"' not in old and 'class="meta"' not in old


def test_every_new_component_escapes_html():
    hostile = '<script>alert(1)</script>"><img src=x onerror=1>'
    for html in (kpi_card_html(hostile, hostile, hostile, definition=hostile, period=hostile, source=hostile),
                 section_header_html(hostile, hostile), empty_state_html(hostile, hostile), error_state_html(hostile, hostile),
                 badge_strip_html([(hostile, "ok")])):
        assert "<script>" not in html and "<img" not in html
        assert 'onerror=1>' not in html


def test_state_components_have_accessible_roles():
    assert 'role="status"' in empty_state_html("No data", "Pick another range")
    assert 'role="alert"' in error_state_html("Failed", "Try again")


# ------------------------------------------------------------------ KPIs are complete, honest and computed
def test_every_overview_kpi_has_definition_unit_period_and_source(bundle):
    kpis = overview_kpis(bundle)
    assert 5 <= len(kpis) <= 6, "the brief asks for few, meaningful KPIs"
    for k in kpis:
        for field in ("label", "value", "definition", "period", "source"):
            assert str(k.get(field, "")).strip(), f"KPI {k.get('label')!r} lacks {field}"
    units = {k["label"]: k["value"] for k in kpis}
    assert units["Latest processed observation"].endswith(" in")
    assert units["Estimated long-term trend"].endswith("in/dec") and units["Recent trend (2000-2023)"].endswith("in/dec")
    assert units["Calibration offset"].endswith(" in")


def test_kpi_values_equal_an_independent_recomputation(bundle):
    from src.analytics import trends as T

    df = bundle.series
    k = {x["label"]: x for x in overview_kpis(bundle)}
    full = T.fit_trend(df[C.YEAR_COLUMN], df[C.SEA_LEVEL_COLUMN])
    assert k["Estimated long-term trend"]["value"] == f"{full.slope * 10:+.2f} in/dec"
    recent = df[df[C.YEAR_COLUMN] >= 2000]
    r = T.fit_trend(recent[C.YEAR_COLUMN], recent[C.SEA_LEVEL_COLUMN])
    assert k["Recent trend (2000-2023)"]["value"] == f"{r.slope * 10:+.2f} in/dec"
    assert k["Calibration offset"]["value"] == f"{bundle.pipeline.calibration.offset:+.3f} in"
    assert k["Latest processed observation"]["note"].startswith("2023 - NOAA (calibrated)")  # processed, not raw


def test_selected_model_kpi_reports_validation_not_training_performance(bundle):
    m = bundle.evaluation.metrics
    sel = bundle.selection
    kpi = next(x for x in overview_kpis(bundle) if x["label"].startswith("Selected model"))
    v = m[(m["phase"] == "validation") & (m["horizon"] == sel["horizon"])]
    chosen = float(v[v["model"] == sel["selected"]]["RMSE"].iloc[0])
    assert f"validation RMSE {chosen:.2f} in" in kpi["note"]
    assert "validation" in kpi["period"] and "baseline can win" in kpi["definition"].lower()


def test_kpi_text_makes_no_causal_acceleration_or_projection_claims(bundle):
    blob = " ".join(" ".join(str(v) for v in k.values()) for k in overview_kpis(bundle)).lower()
    for banned in ("accelerat", "projection", "proves", "official forecast"):
        assert banned not in blob, banned


def test_csiro_only_series_omits_recent_trend_cleanly_and_keeps_core_kpis():
    b = build_bundle(series="csiro_only")
    labels = [k["label"] for k in overview_kpis(b)]
    assert "Historical coverage" in labels and "Estimated long-term trend" in labels
    assert "Calibration offset" not in labels or b.pipeline.calibration is not None
    assert all(k["definition"] for k in overview_kpis(b))


# ------------------------------------------------------------------ provenance / status badges
def test_provenance_badges_show_unknown_and_unverified_for_the_real_registry(bundle):
    text = dict(provenance_badges(bundle))
    assert text["Checksum: verified"] == "ok"
    assert text["Origin URL: UNKNOWN"] == "warn" and text["Retrieval date: UNKNOWN"] == "warn"
    assert text["Licence: UNVERIFIED"] == "warn"
    assert text["Series: assumption-based splice"] == "warn"


def _synthetic_bundle(status="match", series="spliced", ok=True):
    prov = {"input_file": {"integrity": {"status": status}}}
    val = SimpleNamespace(status="PASSED" if ok else "FAILED", ok=ok)
    return SimpleNamespace(pipeline=SimpleNamespace(provenance=prov, analytical_validation=val, series=series))


def test_badges_flag_checksum_mismatch_and_failed_validation():  # SYNTHETIC stand-in bundle
    badges = dict(provenance_badges(_synthetic_bundle(status="mismatch", ok=False)))
    assert badges["Checksum: mismatch"] == "bad" and badges["Data quality: FAILED"] == "bad"


def test_badges_only_say_recorded_when_the_registry_actually_records_it(monkeypatch):  # SYNTHETIC registry
    import src.data.provenance as P

    reg = {"datasets": [{"dataset_id": "epa_sea_level_csv", "download_url": "https://example.invalid/x.csv",
                         "retrieval_timestamp": "2026-01-01T00:00:00Z", "licence": "UNVERIFIED: none found"}]}
    monkeypatch.setattr(P, "load_source_registry", lambda *a, **k: reg)
    badges = dict(provenance_badges(_synthetic_bundle(series="csiro_only")))
    assert badges["Origin URL: recorded"] == "ok" and badges["Retrieval date: recorded"] == "ok"
    assert badges["Licence: UNVERIFIED"] == "warn" and badges["Series: CSIRO only, no calibration"] == "info"


# ------------------------------------------------------------------ chart annotation
def test_history_chart_default_is_unchanged_and_has_no_annotation(bundle):
    layout = charts.history_chart(bundle.series)["layout"]
    assert "shapes" not in layout and "annotations" not in layout


def test_source_transition_marker_sits_between_last_csiro_and_first_noaa_year(bundle):
    spec = charts.history_chart(bundle.series, mark_source_transition=True)
    df = bundle.series
    last_csiro = int(df[df[C.SOURCE_COLUMN] == C.SOURCE_CSIRO][C.YEAR_COLUMN].max())
    first_noaa = int(df[df[C.SOURCE_COLUMN] == C.SOURCE_NOAA_CALIBRATED][C.YEAR_COLUMN].min())
    shape, note = spec["layout"]["shapes"][0], spec["layout"]["annotations"][0]
    assert shape["x0"] == shape["x1"] == (last_csiro + first_noaa) / 2 == 2013.5
    assert str(last_csiro) in note["text"] and str(first_noaa) in note["text"] and "processed" in note["text"]
    json.dumps(spec, allow_nan=False)
    assert len(spec["data"]) == len(charts.history_chart(df)["data"])  # annotation adds no traces


def test_no_marker_for_a_single_source_series():
    spec = charts.history_chart(build_bundle(series="csiro_only").series, mark_source_transition=True)
    assert "shapes" not in spec["layout"] and "annotations" not in spec["layout"]


# ------------------------------------------------------------------ the real Overview page script, against the stand-in
@pytest.fixture
def fake_st(monkeypatch):
    import fake_streamlit

    st = fake_streamlit.install(monkeypatch)
    for mod in [m for m in sys.modules if m.startswith("streamlit_app")]:
        monkeypatch.delitem(sys.modules, mod, raising=False)
    return st


def test_overview_page_renders_kpi_definitions_status_strip_and_annotated_chart(fake_st, monkeypatch):
    html: list[str] = []
    fake_st.markdown = lambda body, *a, **k: html.append(str(body))  # instance attribute wins over the recording fallback
    figures: list[dict] = []
    import streamlit_app.common as common

    monkeypatch.setattr(common, "show_chart", lambda spec: figures.append(spec))
    runpy.run_path(str(ROOT / "streamlit_app" / "pages" / "01_overview.py"), run_name="__page__")
    page = "\n".join(html)
    assert not fake_st.errors
    # executive redesign: four icon/sparkline cards, each still stating definition, period and source
    assert page.count('class="tv-kpi tv-kpi-pro"') == 4 and page.count('class="def"') == 4 and page.count('class="meta"') == 4
    assert "Checksum: verified" in page and "Origin URL: UNKNOWN" in page and "Licence: UNVERIFIED" in page
    assert "Calibration limits." in page  # the limits stay prominent
    assert any("shapes" in f["layout"] for f in figures)
