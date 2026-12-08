"""Dashboard tests.

Two layers (see docs/IMPLEMENTATION_PROGRESS.md for what each proves):
* chart specs / HTML components / KPIs are pure Python and fully tested here;
* page scripts are executed against a *stand-in* Streamlit (``fake_streamlit.py``) to catch NameErrors, bad
  attribute access and data-shape bugs in our own code. This is NOT a browser test and does not validate
  real Streamlit API behaviour; a real ``streamlit.testing.v1.AppTest`` smoke test runs when Streamlit is installed.
"""

import json
import runpy
import sys
from pathlib import Path

import pytest

from src import config as C
from src.models import forecasting as F
from src.visualization import charts
from src.visualization.dashboard_components import badge_html, callout_html, format_p, kpi_card_html, overview_kpis
from src.visualization.themes import base_layout, dashboard_css

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
PAGES = sorted((ROOT / "streamlit_app" / "pages").glob("*.py"))


def test_all_app_files_compile():
    for f in [ROOT / "app.py", ROOT / "legacy_app.py", ROOT / "streamlit_app" / "common.py", *PAGES]:
        compile(f.read_text(encoding="utf-8"), str(f), "exec")
    assert len(PAGES) == 12


def test_html_components_escape_input():
    assert "<script>" not in kpi_card_html("<script>x</script>", "<b>", "n")
    assert "&lt;img" in callout_html("<img src=x onerror=1>")
    assert "tv-ok" in badge_html("ok", "ok") and format_p(1e-9) == "< 0.001" and format_p(float("nan")) == "n/a"


def test_theme_has_no_external_font_loading():
    css = dashboard_css()
    assert "@import" not in css and "fonts.googleapis" not in css and C.COLORS["teal"] in css
    assert base_layout("t")["paper_bgcolor"] == C.COLORS["deep_ocean"]


def test_overview_kpis_come_from_computation(bundle):
    k = {x["label"]: x for x in overview_kpis(bundle)}
    assert k["Historical coverage"]["value"] == "1880-2023"
    assert k["Latest processed observation"]["value"] == f"{bundle.series[C.SEA_LEVEL_COLUMN].iloc[-1]:.2f} in"
    assert "Calibration offset" in k


def test_chart_specs_are_strict_json_with_consistent_lengths(bundle):
    from src.analytics import descriptive as D
    from src.analytics import trends as T
    from src.data.calibration import overlap_frame
    from src.diagnostics import residuals as R

    df = bundle.series
    fc = F.forecast(df, "Quadratic trend", 15, error_table=bundle.evaluation.errors)
    specs = [
        charts.history_chart(df), charts.annual_change_chart(D.annual_changes(df)),
        charts.histogram_chart(D.annual_changes(df)["Annual Change"].dropna(), "d", "x"),
        charts.decadal_chart(D.decadal_summary(df)), charts.rolling_trend_chart(T.rolling_trend(df, 30), 30),
        charts.source_comparison_chart(bundle.pipeline.cleaned, df, 0.17),
        charts.calibration_difference_chart(overlap_frame(bundle.pipeline.cleaned), 0.17), charts.forecast_chart(df, fc),
        charts.model_comparison_chart(bundle.evaluation.metrics, 10), charts.horizon_chart(bundle.evaluation.metrics, "test"),
        charts.residual_time_chart(df.Year, df[C.SEA_LEVEL_COLUMN] - 1), charts.acf_chart(bundle.linear_diagnostics.acf_values, 144),
        charts.error_time_chart(R.error_over_time(bundle.evaluation.errors, "Quadratic trend", 10), 10, "Quadratic trend"),
        charts.coverage_chart([{"label": "a", "coverage": 0.5}], 0.95), charts.bar_chart(["a"], [1], "t", "y"),
        charts.interval_chart(["a"], [1], [0.5], [1.5], "t", "y"),
    ]
    for s in specs:
        json.dumps(s, allow_nan=False)
        assert s["data"] and "layout" in s
        for tr in s["data"]:
            if "x" in tr and "y" in tr and tr["type"] != "histogram":
                assert len(tr["x"]) == len(tr["y"])


def test_forecast_chart_labels_forecast_and_marks_hindcast(bundle):
    fc = F.forecast(bundle.series, "Linear trend", 5, train_end_year=2010, error_table=bundle.evaluation.errors)
    spec = charts.forecast_chart(bundle.series, fc)
    names = [t.get("name", "") for t in spec["data"]]
    assert "Held-out actuals" in names and any(n.startswith("Forecast:") for n in names)
    assert "not a climate projection" in spec["layout"]["title"]["text"]


def test_chart_nan_becomes_null():
    spec = charts.bar_chart(["a", "b"], [1.0, float("nan")], "t", "y")
    assert spec["data"][0]["y"] == [1.0, None]


# ---- stand-in Streamlit execution of every page -----------------------------------
@pytest.fixture
def fake_st(monkeypatch):
    import fake_streamlit

    st = fake_streamlit.install(monkeypatch)
    for mod in [m for m in sys.modules if m.startswith("streamlit_app")]:
        monkeypatch.delitem(sys.modules, mod, raising=False)
    return st


@pytest.mark.parametrize("page", PAGES, ids=[p.name for p in PAGES])
def test_page_executes_against_stand_in(page, fake_st):
    runpy.run_path(str(page), run_name="__page__")
    assert fake_st.calls, "page produced no output"
    assert not fake_st.errors, fake_st.errors


def test_forecast_page_invalid_selection_is_handled(fake_st, monkeypatch):
    # force an invalid horizon through the stand-in: the page must show an error, not raise
    fake_st.overrides["Horizon (years)"] = 99
    with pytest.raises(fake_st.Stop):
        runpy.run_path(str(ROOT / "streamlit_app" / "pages" / "06_forecast.py"), run_name="__page__")
    assert any("Invalid selection" in e for e in fake_st.errors)


def test_sidebar_warns_on_dataset_checksum_mismatch(fake_st, monkeypatch):
    """Runs against the stand-in only: checks our branching, not real Streamlit rendering."""
    import streamlit_app.common as common

    common.sidebar_controls()
    baseline = fake_st.calls.count("warning")  # the always-on splice warning; the shipped file matches its checksum
    monkeypatch.setattr(common, "verify_dataset_checksum", lambda *a, **k: {"status": "mismatch"})
    common.sidebar_controls()
    assert fake_st.calls.count("warning") == 2 * baseline + 1


def test_real_streamlit_app_if_available():
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120).run()
    assert not at.exception
