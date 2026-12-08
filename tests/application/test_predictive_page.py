"""Phase 7, stage 4: Predictive Climate Intelligence page on the stand-in Streamlit (not a browser; rendering is BLOCKED here)."""

import runpy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "streamlit_app" / "pages" / "12_predictive.py"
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


def test_defaults_render_sections_and_four_downloads(fake_st):
    text = run(fake_st)
    assert not fake_st.errors
    for needle in ("Statistical extrapolation, not a climate projection", "Validation result", "Rolling-origin backtest metrics",
                   "Residual diagnostics", "Sensitivity to the training period", "prediction interval", "1880-2023"):
        assert needle in text, needle
    assert {"download:Download forecasts (CSV)", "download:Download model comparison (CSV)", "download:Download backtest errors (CSV)",
            "download:Download report (Markdown)"} <= set(fake_st.calls)


def test_hindcast_end_year_is_reflected(fake_st):
    fake_st.overrides["Last training year"] = 2000
    text = run(fake_st)
    assert "1880-2000" in text and "2001-2010" in text


def test_too_short_training_window_shows_error_state(fake_st):
    fake_st.overrides["Training start year"] = 1950
    fake_st.overrides["Last training year"] = 1990
    with pytest.raises(fake_st.Stop):
        run(fake_st)
    assert "cannot be evaluated" in "\n".join(fake_st.shown)


def test_no_models_chosen_shows_empty_state(fake_st):
    fake_st.overrides["Models to compare"] = []
    with pytest.raises(fake_st.Stop):
        run(fake_st)
    assert "No models chosen" in "\n".join(fake_st.shown)


def test_long_horizon_warns(fake_st):
    fake_st.overrides["Forecast horizon (years)"] = 30
    assert "beyond 20 years" in run(fake_st)


def test_page_does_not_mutate_series(fake_st):
    import pandas as pd

    from src.analysis_service import build_bundle

    before = build_bundle().series.copy(deep=True)
    run(fake_st)
    pd.testing.assert_frame_equal(build_bundle().series, before)
