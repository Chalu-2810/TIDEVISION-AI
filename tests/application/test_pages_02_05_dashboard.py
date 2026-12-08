"""Step D1: pages 02-05 in the executive dashboard style. Page logic against the stand-in Streamlit; NOT verified in a browser."""

from __future__ import annotations

import re
import runpy
import sys
from pathlib import Path

import pytest

from src import config as C
from src.analysis_service import build_bundle
from src.analytics import statistical as S
from src.analytics import trends as T
from src.data.calibration import overlap_frame
from src.visualization import dashboard_components as D

ROOT = Path(__file__).resolve().parents[2]
PAGES = ROOT / "streamlit_app" / "pages"
sys.path.insert(0, str(Path(__file__).parent))
KPI = re.compile(r'class="lbl">(.*?)</div><div class="val">(.*?)</div>')


@pytest.fixture(scope="module")
def bundle():
    return build_bundle()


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


EXPECTED_CARDS = {"02_explorer.py": 12,  # 8 period KPIs + 4 comparison KPIs
                   "03_pipeline.py": 4, "04_data_lab.py": 4, "05_analytics.py": 4}


@pytest.mark.parametrize("page", sorted(EXPECTED_CARDS))
def test_page_has_top_bar_pro_kpis_and_no_invented_figures(fake_st, page):
    text = run(fake_st, page)
    assert not fake_st.errors
    assert text.count('class="tv-topbar"') == 1 and text.count('class="tv-kpi tv-kpi-pro"') == EXPECTED_CARDS[page]
    assert 'class="tv-badge' in text and "Licence: UNVERIFIED" in text and "Origin URL: UNKNOWN" in text
    low = text.lower()
    for banned in ("vs last", "vs previous", "yesterday", "model accuracy", "live feed"):
        assert banned not in low
    assert "<script" not in text and "&lt;b&gt;" not in text


def test_all_icons_render():
    for name in D._ICONS:
        assert D.icon_svg(name).startswith("<svg") and 'aria-hidden="true"' in D.icon_svg(name)


def test_explorer_sparklines_plot_the_selected_period(fake_st):
    fake_st.overrides["Period (start year - end year)"] = (1990, 2000)
    text = run(fake_st, "02_explorer.py")
    assert text.count("<svg class=\"spark\"") == 2  # net-change card (levels) and mean-annual-change card (changes)
    assert "Annual values, 1990-2000" in text and "Year-over-year changes in the selection" in text
    assert "Trend in the selected period" in text and "download:Download selected period (CSV)" in fake_st.calls


def test_pipeline_kpis_match_the_pipeline_result(fake_st, bundle):
    text = run(fake_st, "03_pipeline.py")
    k = dict(KPI.findall(text))
    pipe = bundle.pipeline
    assert k["Rows loaded"] == str(pipe.provenance["input_file"]["rows"])
    assert k["File integrity"] == "match"
    assert k["Calibration offset"] == f"{pipe.calibration.offset:+.3f} in"
    assert "CSIRO - NOAA difference by overlap year" in text
    n_overlap = len(overlap_frame(pipe.cleaned))
    assert n_overlap >= 2
    for needle in ("Ingestion-to-analysis flow", "does not authenticate the source independently", "Provenance record"):
        assert needle in text


def test_data_lab_cards_follow_the_filters(fake_st):
    fake_st.overrides["Years"] = (1990, 2000)
    k = dict(KPI.findall(run(fake_st, "04_data_lab.py")))
    assert k["Rows shown"] == "11" and k["Duplicate years"] == "0"
    assert int(k["Columns shown"]) >= 1 and int(k["Missing values"]) >= 0


def test_data_lab_missing_count_for_raw_file(fake_st, bundle):
    fake_st.overrides["Dataset"] = "Cleaned raw file (as published)"
    k = dict(KPI.findall(run(fake_st, "04_data_lab.py")))
    raw = bundle.pipeline.cleaned
    assert k["Missing values"] == str(int(raw.isna().sum().sum())) and k["Rows shown"] == str(len(raw))


def test_analytics_kpis_equal_an_independent_recomputation(fake_st, bundle):
    df = bundle.series
    fit = S.fit_trend(df[C.YEAR_COLUMN], df[C.SEA_LEVEL_COLUMN])
    rv = T.recent_vs_earlier(df)
    theil = S.theil_sen(df[C.YEAR_COLUMN], df[C.SEA_LEVEL_COLUMN])
    text = run(fake_st, "05_analytics.py")
    k = dict(KPI.findall(text))
    assert k["Linear trend"] == f"{fit.slope_per_decade:+.2f} in/dec"
    assert k["Earlier vs recent"] == f"z = {rv['comparison']['z']:.1f}"
    assert k["Robust check"] == f"{theil['slope'] * 10:+.2f} in/dec"
    assert k["Goodness of fit"] == f"R2 = {fit.r_squared:.3f}"
    assert "Slope in each 30-year window" in text
    for needle in ("autocorrelated", "do not establish causes", "Calibration limits.", "fit, not predictive skill"):
        assert needle in text
    assert len(T.rolling_trend(df, 30)) > 2
