"""Phase 7, stage 3: Climate Analytics Laboratory page on the stand-in Streamlit (not a browser; rendering is BLOCKED here)."""

import runpy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "streamlit_app" / "pages" / "11_climate_lab.py"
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


def run(st):
    runpy.run_path(str(PAGE), run_name="__page__")
    return "\n".join(st.shown)


def test_defaults_render_all_sections_and_downloads(fake_st):
    text = run(fake_st)
    assert not fake_st.errors
    for needle in ("Residual diagnostics", "Conventional versus robust", "Is there a change in slope", "sensitive is curvature",
                   "Statistical evidence, not physical attribution", "Best single break"):
        assert needle in text, needle
    assert {"download:Download report (Markdown)", "download:Download trend inference (CSV)",
            "download:Download acceleration grid (CSV)"} <= set(fake_st.calls)


def test_short_period_shows_empty_state(fake_st):
    fake_st.overrides["Analysis period (start year - end year)"] = (2010, 2015)
    with pytest.raises(fake_st.Stop):
        run(fake_st)
    assert "Too few years for diagnostics" in "\n".join(fake_st.shown)


def test_inverted_period_shows_error(fake_st):
    fake_st.overrides["Analysis period (start year - end year)"] = (2000, 1990)
    with pytest.raises(fake_st.Stop):
        run(fake_st)
    assert "Invalid period" in "\n".join(fake_st.shown)


def test_medium_period_skips_changepoint_but_runs_diagnostics(fake_st):
    fake_st.overrides["Analysis period (start year - end year)"] = (1995, 2023)
    text = run(fake_st)
    assert "Too few years for a change-point scan" in text and "Only 29 annual values" in text and "Residual diagnostics" in text


def test_empty_acceleration_selection_shows_empty_state(fake_st):
    fake_st.overrides["Start years"] = []
    text = run(fake_st)
    assert "Acceleration grid unavailable" in text or "No window long enough" in text


def test_page_does_not_mutate_series(fake_st):
    import pandas as pd

    from src.analysis_service import build_bundle

    before = build_bundle().series.copy(deep=True)
    run(fake_st)
    pd.testing.assert_frame_equal(build_bundle().series, before)
