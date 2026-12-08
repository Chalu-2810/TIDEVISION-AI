"""Phase 9, phase 2: redesigned Pages 01, 02 and 12, executed against a stand-in Streamlit.

Verifies content and wiring only (real values recomputed independently). NOT verified: how the pages look in a browser.
"""

from __future__ import annotations

import re
import runpy
import sys
from pathlib import Path

import pytest

from src import config as C
from src.analysis_service import build_bundle
from src.analytics import predictive as P
from src.visualization import charts

ROOT = Path(__file__).resolve().parents[2]
PAGES = ROOT / "streamlit_app" / "pages"
sys.path.insert(0, str(Path(__file__).parent))


@pytest.fixture
def fake_st(monkeypatch):
    import fake_streamlit

    st = fake_streamlit.install(monkeypatch)
    for mod in [m for m in sys.modules if m.startswith("streamlit_app")]:
        monkeypatch.delitem(sys.modules, mod, raising=False)
    shown: list[str] = []
    st.markdown = lambda body, *a, **k: shown.append(str(body))  # type: ignore[method-assign]
    st.shown = shown  # type: ignore[attr-defined]
    return st


def run(st, name):
    runpy.run_path(str(PAGES / name), run_name="__page__")
    return "\n".join(st.shown)


def kpis(text):
    return dict(re.findall(r'class="lbl">(.*?)</div><div class="val">(.*?)</div>', text))


# ------------------------------------------------------------------ Page 01
def test_overview_has_hero_four_executive_kpis_capability_cards_and_visible_caveats(fake_st):
    text = run(fake_st, "01_overview.py")
    assert not fake_st.errors
    assert 'class="tv-page"' in text and "Global Intelligence Overview" in text and "Predict the Future" in text
    assert text.count('class="tv-kpi tv-kpi-pro"') == 4  # executive redesign: four cards in one row (was six plain cards)
    assert "Explore the platform" in text and text.count('class="tv-card"') == 6
    for needle in ("Calibration limits.", "Checksum: verified", "Origin URL: UNKNOWN", "Licence: UNVERIFIED", "assumption-based",
                   "not official climate projections", "not confidence intervals", "global mean"):
        assert needle in text, needle
    assert "&lt;b&gt;" not in text and "&lt;/b&gt;" not in text


def test_overview_does_not_claim_downloadable_raw_data_or_projections(fake_st):
    text = run(fake_st, "01_overview.py").lower()
    assert "download" not in text.replace("so raw data are not offered for download", "")
    assert "climate projection" not in text.replace("not official climate projections", "")


def test_overview_hero_period_comes_from_the_data(fake_st):
    df = build_bundle().series
    text = run(fake_st, "01_overview.py")
    assert f"{int(df[C.YEAR_COLUMN].min())}-{int(df[C.YEAR_COLUMN].max())}" in text


# ------------------------------------------------------------------ Page 02
def test_explorer_marks_value_kinds_in_bold_and_distinguishes_series(fake_st):
    text = run(fake_st, "02_explorer.py")
    assert not fake_st.errors
    for needle in ("<b>Observations</b>", "<b>Processed</b>", "<b>Derived</b>", "not a perfectly homogeneous",
                   "Marker: observation", "Line: derived rolling mean", "Dashed: derived linear fit"):
        assert needle in text, needle
    assert "&lt;b&gt;" not in text
    assert 'role="group" aria-label="Selected period"' in text and "download:Download selected period (CSV)" in fake_st.calls


def test_explorer_download_card_does_not_offer_raw_data(fake_st):
    text = run(fake_st, "02_explorer.py")
    assert "Raw dataset export is not offered" in text
    assert not any("raw" in c.lower() for c in fake_st.calls if c.startswith("download:"))


# ------------------------------------------------------------------ Page 12
def test_predictive_header_cards_and_caveats_present(fake_st):
    text = run(fake_st, "12_predictive.py")
    assert not fake_st.errors
    for needle in ("Statistical extrapolation, not a climate projection.", "Caveat: ", "validation-selected", "Horizon: 10 years",
                   "Training data: 1880-2023", "Status: statistical extrapolation", "How to read the band", "not a confidence interval",
                   "model-assumption uncertainty"):
        assert needle in text, needle
    assert "&lt;b&gt;" not in text
    k = kpis(text)
    assert set(k) >= {"Forecast for 2033", "95% prediction interval", "Validation RMSE", "RMSE vs best baseline"}


def test_predictive_kpis_equal_an_independent_recomputation(fake_st):
    df = build_bundle().series
    cmp = P.compare_models(df, train_start=1880, train_end=2023, horizon=10, level=0.95, models=list(P.model_factories()))
    sel = cmp.selection["selected"]
    fc = P.forecast_result(cmp, df, sel)
    vt = P.validation_table(cmp)
    row = vt[(vt["Model"] == sel) & (vt["Phase"] == "validation")].iloc[0]
    k = kpis(run(fake_st, "12_predictive.py"))
    assert k["Forecast for 2033"] == f"{fc.point[-1]:+.2f} in"
    assert k["95% prediction interval"] == f"{fc.lower[-1]:+.2f} to {fc.upper[-1]:+.2f} in"
    assert k["Validation RMSE"] == f"{row['RMSE (in)']:.2f} in"
    assert k["RMSE vs best baseline"] == f"{row['RMSE / best baseline RMSE']:.2f}x"


def test_predictive_cards_follow_the_hindcast_end_year(fake_st):
    fake_st.overrides["Last training year"] = 2000
    text = run(fake_st, "12_predictive.py")
    assert "Forecast for 2010" in kpis(text) and "Training data: 1880-2000" in text


def test_predictive_flags_a_non_selected_model_in_the_header(fake_st):
    df = build_bundle().series
    cmp = P.compare_models(df, train_start=1880, train_end=2023, horizon=10, level=0.95, models=list(P.model_factories()))
    other = next(m for m in cmp.models if m != cmp.selection["selected"])
    fake_st.overrides["Model to display"] = other
    text = run(fake_st, "12_predictive.py")
    assert f"Model: {other} (not the validation-selected model)" in text
    assert f"Model: {cmp.selection['selected']} (validation-selected)" not in text


def test_forecast_chart_marks_the_forecast_region_without_changing_data():
    df = build_bundle().series
    cmp = P.compare_models(df, train_start=1880, train_end=2023, horizon=10, level=0.9, models=list(P.model_factories()))
    fc = P.forecast_result(cmp, df, cmp.selection["selected"])
    spec = charts.forecast_chart(df, fc)
    assert spec["layout"]["shapes"][0]["type"] == "line"  # the train/forecast divider is still first
    rect = spec["layout"]["shapes"][1]
    assert rect["type"] == "rect" and rect["x0"] == 2023.5 and rect["layer"] == "below"
    assert "statistical extrapolation" in spec["layout"]["annotations"][0]["text"]
    names = [t.get("name", "") for t in spec["data"]]
    assert any(n.startswith("Forecast:") for n in names) and any("interval" in n.lower() for n in names)
    assert "not a climate projection" in spec["layout"]["title"]["text"]


def test_exactly_twelve_pages_and_untouched_routes():
    assert len(list(PAGES.glob("*.py"))) == 12
    app = (ROOT / "app.py").read_text(encoding="utf-8")
    assert len(re.findall(r'"streamlit_app/pages/\d\d_[a-z_]+\.py"', app)) == 12
