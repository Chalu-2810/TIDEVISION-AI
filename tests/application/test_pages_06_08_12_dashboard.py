"""Step D2: pages 06, 07, 08 and 12 in the executive dashboard style. Page logic against the stand-in Streamlit; NOT verified in a browser."""

from __future__ import annotations

import re
import runpy
import sys
from html import escape
from pathlib import Path

import numpy as np
import pytest

from src import config as C
from src.analysis_service import build_bundle
from src.analytics import uncertainty_lab as UL
from src.models import forecasting as F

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


CARDS = {"06_forecast.py": 4, "07_models.py": 4, "08_uncertainty.py": 4, "12_predictive.py": 4}


@pytest.mark.parametrize("page", sorted(CARDS))
def test_page_has_top_bar_icon_kpis_sparklines_and_no_invented_figures(fake_st, page):
    text = run(fake_st, page)
    assert not fake_st.errors
    assert text.count('class="tv-topbar"') == 1
    assert text.count('class="tv-kpi tv-kpi-pro"') >= CARDS[page] and text.count('class="ico"') >= CARDS[page]
    assert text.count('<svg class="spark"') >= 2  # every page carries data-driven sparklines
    assert "Licence: UNVERIFIED" in text and "Origin URL: UNKNOWN" in text
    for banned in ("vs last", "vs previous", "yesterday", "model accuracy", "live feed"):
        assert banned not in text.lower()
    assert "not a confidence interval" in text.lower() or "not confidence intervals" in text.lower() or "not official" in text.lower()


def test_forecast_kpis_match_the_forecast(fake_st, bundle):
    fake_st.overrides["Horizon (years)"] = 5
    text = run(fake_st, "06_forecast.py")
    df = bundle.series
    fc = F.forecast(df, bundle.selection["selected"], 5, error_table=bundle.evaluation.errors, level=0.95)
    k = dict(KPI.findall(text))
    assert k[f"Forecast for {int(fc.years[-1])}"] == f"{fc.point[-1]:+.2f} in"
    assert k["Last training level"] == f"{df[C.SEA_LEVEL_COLUMN].iloc[-1]:+.2f} in"
    assert k["Forecast change"] == f"{fc.point[-1] - df[C.SEA_LEVEL_COLUMN].iloc[-1]:+.2f} in"
    assert "Statistical extrapolation, not a climate projection." in text and "download:Download forecast (CSV)" in fake_st.calls


def test_forecast_hindcast_start_changes_the_cards(fake_st, bundle):
    df = bundle.series
    fake_st.overrides["Forecast start (last training year)"] = 2000
    k = dict(KPI.findall(run(fake_st, "06_forecast.py")))
    level2000 = float(df.loc[df[C.YEAR_COLUMN] == 2000, C.SEA_LEVEL_COLUMN].iloc[0])
    assert k["Last training level"] == f"{level2000:+.2f} in"


def test_models_kpis_come_from_the_metrics(fake_st, bundle):
    text = run(fake_st, "07_models.py")
    m = bundle.evaluation.metrics
    val = m[(m["phase"] == "validation") & (m["horizon"] == 10)]
    tst = m[(m["phase"] == "test") & (m["horizon"] == 10)]
    k = dict(KPI.findall(text))
    assert k["Lowest validation RMSE"] == f"{val['RMSE'].min():.2f} in"
    assert k["Best baseline RMSE"] == f"{val[val['is_baseline']]['RMSE'].min():.2f} in"
    assert k["Lowest test RMSE"] == f"{tst['RMSE'].min():.2f} in" and k["Models compared"] == str(m["model"].nunique())
    assert "reported only" in text and "never used to choose" in text.lower()


def test_uncertainty_kpis_come_from_the_coverage_table(fake_st, bundle):
    text = run(fake_st, "08_uncertainty.py")
    ev = bundle.evaluation
    cov = UL.coverage_table(ev.errors, ["Quadratic trend"], list(C.EVAL_HORIZONS))
    row = cov[(cov["Horizon"] == 10) & (cov["Nominal level"] == 0.95)].iloc[0]
    k = dict(KPI.findall(text))
    assert k["Realised coverage"] == f"{row['Realised coverage'] * 100:.0f}%"
    assert k["Back-tested forecasts"] == str(int(row["Back-tested forecasts"]))
    assert k["Mean interval width"] == f"{row['Mean width (in)']:.2f} in"
    assert "not physical climate uncertainty" in text


def test_predictive_page_keeps_its_cards_and_labels(fake_st):
    text = run(fake_st, "12_predictive.py")
    k = dict(KPI.findall(text))
    assert any(label.startswith("Forecast for") for label in k) and "Validation RMSE" in k and "RMSE vs best baseline" in k
    assert all(np.isfinite(float(re.sub(r"[^0-9.\-+]", "", v) or "nan")) for lbl, v in k.items() if lbl == "Validation RMSE")
    assert "download:Download report (Markdown)" in fake_st.calls


# ------------------------------------------------------------------ Step D3: pages 09, 10, 11 (and the narrow-screen rules)
def test_reports_page_cards_come_from_the_report_centre_and_the_bundle(fake_st, bundle):
    from src.reporting import report_centre as RC

    text = run(fake_st, "09_reports.py")
    k = dict(KPI.findall(text))
    assert not fake_st.errors and text.count('class="tv-topbar"') == 1
    assert k["Report types"] == str(len(RC.REPORT_TYPES)) and k["Insights computed"] == str(len(bundle.insights))
    assert k["Dataset integrity"] == "match" and k["Dataset rows in reports"] == "none"
    assert text.count('class="tv-insight') == len(bundle.insights)
    assert "No report generated yet" in text and "derived statistics only" in text and "download:Download report (PDF)" not in fake_st.calls


def test_reports_page_generation_still_produces_all_downloads(fake_st):
    fake_st.overrides["Generate report"] = True
    text = run(fake_st, "09_reports.py")
    assert not fake_st.errors
    for label in ("Download report (Markdown)", "Download report (PDF)", "Download tables (CSV bundle, ZIP)", "Download manifest (JSON)"):
        assert f"download:{label}" in fake_st.calls, label
    assert "No dataset rows included" in text and "Markdown ready" in text


def test_methodology_cards_equal_the_evaluation_split(fake_st, bundle):
    text = run(fake_st, "10_methodology.py")
    sp = bundle.evaluation.split
    k = dict(KPI.findall(text))
    assert k["Annual values"] == str(len(bundle.series)) and k["Validation targets"] == str(sp["validation_targets"])
    assert k["Held-out test targets"] == str(sp["test_targets"]) and k["Maximum horizon"] == f"{sp['max_horizon']} yr"
    for needle in ("What this platform cannot establish", "assumption-based splice", "not climate projections", "Reproducibility"):
        assert needle in text


def test_lab_cards_equal_an_independent_recomputation(fake_st, bundle):
    from src.analytics import laboratory as L
    from src.visualization.dashboard_components import format_p

    text = run(fake_st, "11_climate_lab.py")
    df = bundle.series
    first, last = int(df[C.YEAR_COLUMN].min()), int(df[C.YEAR_COLUMN].max())
    diag = L.diagnostic_suite(df, first, last, lags=10, max_lag=20)
    d = diag["diagnostics"]
    k = dict(KPI.findall(text))
    assert not fake_st.errors
    assert k["Durbin-Watson"] == f"{d.durbin_watson:.2f}" and k["Ljung-Box p-value"] == escape(format_p(d.ljung_box_p))  # cards are HTML-escaped
    assert k["Normality (Jarque-Bera p)"] == escape(format_p(d.jarque_bera_p))
    assert "Statistical evidence, not physical attribution." in text and text.count('<svg class="spark"') == 2


def test_narrow_screen_rules_exist_for_the_new_components():
    from src.visualization.themes import dashboard_css

    css = dashboard_css()
    narrow = css[css.index("@media"):]
    assert ".tv-kpi-pro" in narrow and 'div[class*="st-key-tvp_"]' in narrow and ".tv-topbar" in narrow
