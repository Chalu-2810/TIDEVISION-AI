"""Phase 7, stage 2: Historical Explorer page logic executed against the stand-in Streamlit (not a browser).

What this proves: control defaults, error/empty branches and that the page runs. What it does NOT prove: rendering, Plotly
output in a browser, or the real download button. Those are BLOCKED here.
"""

import runpy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "streamlit_app" / "pages" / "02_explorer.py"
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


def test_defaults_render_full_analysis(fake_st):
    text = run(fake_st)
    assert not fake_st.errors
    for label in ("Start value", "End value", "Net change", "Mean level", "Minimum", "Maximum", "Standard deviation", "Mean annual change"):
        assert label in text
    assert "1880-2023" in text and "download:Download selected period (CSV)" in fake_st.calls
    assert "Decadal analysis" in text and "Compare two periods" in text and "not a perfectly homogeneous" in text


def test_kpis_follow_the_selected_range(fake_st):
    fake_st.overrides["Period (start year - end year)"] = (1990, 2000)
    text = run(fake_st)
    assert "1990-2000 (11 years)" in text and "1880-2023 (144 years)" not in text


def test_inverted_or_outside_range_shows_error_state_and_stops(fake_st):
    for bad in ((2000, 1990), (1700, 1800)):
        fake_st.shown.clear()
        fake_st.overrides["Period (start year - end year)"] = bad
        with pytest.raises(fake_st.Stop):
            run(fake_st)
        assert "cannot be analysed" in "\n".join(fake_st.shown)


def test_empty_selection_shows_empty_state(fake_st):
    fake_st.overrides["Series"] = "processed"
    fake_st.overrides["Period (start year - end year)"] = (1880, 2000)
    with pytest.raises(fake_st.Stop):
        run(fake_st)
    assert "No data in this selection" in "\n".join(fake_st.shown)


def test_overlapping_comparison_is_blocked_but_page_continues(fake_st):
    fake_st.overrides["Period A"] = (1880, 1960)
    fake_st.overrides["Period B"] = (1950, 2023)
    text = run(fake_st)
    assert "cannot be compared" in text and "overlap" in text and "Download" not in "".join(fake_st.errors)
    assert "download:Download selected period (CSV)" in fake_st.calls


def test_window_longer_than_selection_hides_rolling_with_warning(fake_st):
    fake_st.overrides["Period (start year - end year)"] = (2010, 2016)
    fake_st.overrides["Rolling window (years, odd)"] = 31
    text = run(fake_st)
    assert "longer than the selection" in text and "Too few years for a trend" in text


def test_page_does_not_mutate_cached_series(fake_st):
    import pandas as pd

    from src.analysis_service import build_bundle

    before = build_bundle().series.copy(deep=True)
    fake_st.overrides["Period (start year - end year)"] = (1950, 2000)
    run(fake_st)
    pd.testing.assert_frame_equal(build_bundle().series, before)
