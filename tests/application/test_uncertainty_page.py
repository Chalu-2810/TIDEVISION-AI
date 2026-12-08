"""Phase 7, stage 6: Uncertainty & Sensitivity page on the stand-in Streamlit (not a browser; rendering is BLOCKED here)."""

import runpy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "streamlit_app" / "pages" / "08_uncertainty.py"
sys.path.insert(0, str(Path(__file__).parent))

DOWNLOADS = {"download:Download coverage table (CSV)", "download:Download uncertainty decomposition (CSV)",
             "download:Download error distribution (CSV)", "download:Download report (Markdown)"}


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
    for needle in ("Executive uncertainty summary", "Prediction interval diagnostics", "Coverage and interval-width analysis",
                   "Model and training-window sensitivity", "Bootstrap sensitivity", "Scientific interpretation and limitations",
                   "Reproducible report", "not physical climate uncertainty", "not a confidence interval"):
        assert needle in text, needle
    assert DOWNLOADS <= set(fake_st.calls)


def test_extended_model_set_runs(fake_st):
    fake_st.overrides["Model set"] = "Accepted registry + Stage 4 extensions"
    fake_st.overrides["Model"] = "Holt exponential smoothing (additive trend)"
    text = run(fake_st)
    assert not fake_st.errors and "Executive uncertainty summary" in text


@pytest.mark.parametrize("h", [1, 5, 20])
def test_other_horizons_and_levels(fake_st, h):
    fake_st.overrides["Horizon (years)"] = h
    fake_st.overrides["Prediction interval level"] = 0.8
    fake_st.overrides["Phase for error distribution"] = "test"
    assert DOWNLOADS <= (run(fake_st) and set(fake_st.calls))


def test_baseline_model_bootstrap_not_applicable(fake_st):
    fake_st.overrides["Model"] = "Drift (baseline)"
    assert "Bootstrap not applicable" in run(fake_st)


def test_bootstrap_switched_off(fake_st):
    fake_st.overrides["Run block-bootstrap parameter sensitivity"] = False
    assert "Bootstrap switched off" in run(fake_st)
