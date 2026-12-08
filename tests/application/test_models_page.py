"""Phase 7, stage 5: Model Intelligence page on the stand-in Streamlit (not a browser; rendering is BLOCKED here)."""

import runpy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "streamlit_app" / "pages" / "07_models.py"
sys.path.insert(0, str(Path(__file__).parent))

DOWNLOADS = {"download:Download metrics (CSV)", "download:Download pairwise tests (CSV)", "download:Download bias tests (CSV)",
             "download:Download report (Markdown)"}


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
    for needle in ("Executive comparison", "Pairwise comparison matrix", "Selection decision trace", "Bias diagnostics",
                   "Ranking stability across eras", "Sensitivity to the minimum training window", "Metric definitions",
                   "Downloadable report", "not official projections", "Detailed diagnostics"):
        assert needle in text, needle
    assert DOWNLOADS <= set(fake_st.calls)
    assert "disagrees with the Stage 4 selection" not in text


def test_extended_model_set_runs(fake_st):
    fake_st.overrides["Model set"] = "Accepted registry + Stage 4 extensions"
    text = run(fake_st)
    assert not fake_st.errors and "Executive comparison" in text
    assert DOWNLOADS <= set(fake_st.calls)


@pytest.mark.parametrize("h", [1, 5, 20])
def test_other_horizons_and_test_phase(fake_st, h):
    fake_st.overrides["Horizon (years)"] = h
    fake_st.overrides["Phase for pairwise tests"] = "test"
    fake_st.overrides["Phase for bias"] = "test"
    assert "Bias diagnostics" in run(fake_st)


def test_sensitivity_can_be_switched_off(fake_st):
    fake_st.overrides["Run training-window sensitivity"] = False
    assert "Metric definitions" in run(fake_st)
