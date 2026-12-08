"""Executive dashboard (Steps B and C): sparklines, icon KPI cards, status bar, donut, trend chart, and the redesigned Overview page.

Content and wiring only, checked against independently recomputed values. NOT verified here: how any of it looks in a browser.
"""

from __future__ import annotations

import math
import re
import runpy
import sys
from pathlib import Path

import numpy as np
import pytest

from src import config as C
from src.analysis_service import build_bundle
from src.models import forecasting as F
from src.visualization import charts
from src.visualization import dashboard_components as D
from src.visualization.themes import dashboard_css

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))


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


# ------------------------------------------------------------------ sparkline and icons
def test_sparkline_draws_exactly_the_finite_values_and_nothing_else():
    svg = D.sparkline_svg([1.0, float("nan"), 3.0, float("inf"), 2.0], "demo")
    pts = re.search(r'<polyline points="([^"]+)"', svg).group(1).split()
    assert len(pts) == 3  # NaN and inf dropped, nothing interpolated or padded
    ys = [float(p.split(",")[1]) for p in pts]
    assert ys[1] < ys[2] < ys[0]  # value 3 is highest (smallest y), value 1 lowest
    assert all(0 <= float(p.split(",")[0]) <= 120 and 0 <= float(p.split(",")[1]) <= 36 for p in pts)
    assert 'aria-label="demo"' in svg and 'role="img"' in svg


def test_sparkline_needs_two_finite_values_and_handles_constant_series():
    assert D.sparkline_svg([]) == "" and D.sparkline_svg([1.0]) == "" and D.sparkline_svg([float("nan"), 2.0]) == ""
    flat = D.sparkline_svg([2.0, 2.0, 2.0])
    assert "polyline" in flat and "nan" not in flat.lower()


def test_sparkline_label_is_escaped():
    svg = D.sparkline_svg([1, 2], '"><script>alert(1)</script>')
    assert "<script" not in svg and "&lt;script" in svg


def test_icons_are_decorative_and_unknown_names_are_empty():
    for name in ("wave", "trend", "pulse", "target", "clock"):
        assert 'aria-hidden="true"' in D.icon_svg(name)
    assert D.icon_svg("nope") == ""


# ------------------------------------------------------------------ KPI card, bar, insights
def test_pro_kpi_card_structure_and_escaping():
    html = D.kpi_card_pro_html("<b>x</b>", "1 in", "note", icon="wave", spark=[1, 2, 3], spark_label="three values",
                               definition="def <i>", period="2000", source="src")
    assert '<div class="lbl">&lt;b&gt;x&lt;/b&gt;</div><div class="val">1 in</div>' in html
    assert "<svg" in html and "three values" in html and "def &lt;i&gt;" in html and "2000 | src" in html
    assert "<i>" not in html


def test_pro_kpi_card_without_data_has_no_sparkline():
    html = D.kpi_card_pro_html("L", "V", spark=None)
    assert "spark" not in html and "<svg" not in html


def test_status_bar_carries_status_chips_with_text_and_icon():
    html = D.status_bar_html("Overview", [("Checksum: verified", "ok"), ("Licence: UNVERIFIED", "warn")])
    assert "Checksum: verified" in html and "Licence: UNVERIFIED" in html and 'class="ic"' in html and "Overview" in html


def test_insight_card_levels_and_escaping():
    assert 'class="tv-insight warn"' in D.insight_card_html("a", "caution")
    assert 'class="tv-insight bad"' in D.insight_card_html("a", "warning")
    assert 'class="tv-insight info"' in D.insight_card_html("a", "info")
    assert "<script" not in D.insight_card_html("<script>x</script>", "info")


# ------------------------------------------------------------------ executive KPIs come from the data
def test_executive_kpis_are_four_and_data_driven(bundle):
    k = D.executive_kpis(bundle)
    assert [x["icon"] for x in k] == ["wave", "trend", "pulse", "target"] and len(k) == 4
    df = bundle.series
    v = df[C.SEA_LEVEL_COLUMN].to_numpy(float)
    assert k[0]["value"] == f"{v[-1]:.2f} in" and k[0]["spark"] == v[-30:].tolist()
    full = bundle.period_table.iloc[0]
    assert k[1]["value"] == f"{full['Trend (in/decade)']:+.2f} in/dec"
    rec = df[df[C.YEAR_COLUMN] >= C.RECENT_START_YEAR][C.SEA_LEVEL_COLUMN].tolist()
    assert k[2]["spark"] == rec
    m = bundle.evaluation.metrics
    expect = m[(m["phase"] == "validation") & (m["model"] == bundle.selection["selected"])].sort_values("horizon")["RMSE"].tolist()
    assert k[3]["spark"] == expect and k[3]["value"] == bundle.selection["selected"]
    for x in k:
        assert x["definition"] and x["period"] and x["source"] and x["spark_label"]
        assert all(math.isfinite(s) for s in x["spark"])


def test_executive_kpis_invent_no_deltas_or_accuracy(bundle):
    blob = " ".join(str(v) for x in D.executive_kpis(bundle) for k, v in x.items() if k != "spark").lower()
    for banned in ("vs last", "vs previous", "yesterday", "accuracy", "live", "%↑"):
        assert banned not in blob


def test_provenance_rows_keep_unknown_unknown(bundle):
    rows = dict(D.provenance_rows(bundle))
    assert rows["Origin URL"].startswith("UNKNOWN") and rows["Retrieval date"].startswith("UNKNOWN") and rows["Licence"].startswith("UNVERIFIED")
    assert rows["Integrity"] == "match" and rows["SHA-256"].startswith("3664535a20c45493")
    assert all(str(v).strip() and "None" not in str(v) for v in rows.values())


# ------------------------------------------------------------------ charts
def test_donut_uses_given_counts_and_has_a_centre_label():
    spec = charts.donut_chart(["A", "B"], [134, 10], centre_title="144", centre_sub="annual values", colors=["#111111", "#222222"])
    tr = spec["data"][0]
    assert tr["type"] == "pie" and tr["values"] == [134.0, 10.0] and tr["hole"] > 0.5 and tr["sort"] is False
    assert "144" in spec["layout"]["annotations"][0]["text"] and "annual values" in spec["layout"]["annotations"][0]["text"]


def test_executive_trend_chart_contains_the_forecast_and_labels_it(bundle):
    df = bundle.series
    fc = F.forecast(df, bundle.selection["selected"], bundle.selection_horizon, error_table=bundle.evaluation.errors)
    spec = charts.executive_trend_chart(df, fc)
    names = [t.get("name", "") for t in spec["data"]]
    fct = next(t for t in spec["data"] if t.get("name", "").startswith("Forecast:"))
    assert "statistical extrapolation" in fct["name"] and np.allclose(fct["y"], fc.point) and list(fct["x"]) == list(fc.years)
    assert any("prediction interval" in n for n in names)
    assert any(s["type"] == "rect" and s["x0"] == fc.train_end + 0.5 for s in spec["layout"]["shapes"])  # forecast region shaded
    assert any("Source changes" in a["text"] for a in spec["layout"]["annotations"])
    assert not any("climate projection" in a["text"].lower() for a in spec["layout"]["annotations"])


def test_executive_trend_chart_without_forecast_has_no_forecast_trace(bundle):
    spec = charts.executive_trend_chart(bundle.series, None)
    assert not any("Forecast" in t.get("name", "") for t in spec["data"])


def test_compact_chart_resizes_without_touching_data(bundle):
    base = charts.decadal_chart(__import__("src.analytics.descriptive", fromlist=["x"]).decadal_summary(bundle.series))
    small = charts.compact_chart(base, 280)
    assert small["data"] is base["data"] and small["layout"]["height"] == 280 and small["layout"]["title"]["text"] == ""
    assert base["layout"]["height"] != 280 or base["layout"]["title"]["text"] != ""  # original spec not mutated


# ------------------------------------------------------------------ CSS
def test_dashboard_css_defines_the_new_components():
    css = dashboard_css()
    for needle in (".tv-topbar", ".tv-kpi-pro", ".tv-insight", 'div[class*="st-key-tvp_"]', 'a[data-testid="stSidebarNavLink"][aria-current="page"]'):
        assert needle in css


# ------------------------------------------------------------------ Overview page
def _run_overview(st, monkeypatch):
    figures: list[dict] = []
    import streamlit_app.common as common

    monkeypatch.setattr(common, "show_chart", lambda spec: figures.append(spec))
    runpy.run_path(str(ROOT / "streamlit_app" / "pages" / "01_overview.py"), run_name="__page__")
    return "\n".join(st.shown), figures


def test_overview_page_layout_content_and_charts(fake_st, monkeypatch, bundle):
    text, figures = _run_overview(fake_st, monkeypatch)
    assert not fake_st.errors
    assert text.count('class="tv-topbar"') == 1 and text.count('class="tv-kpi tv-kpi-pro"') == 4 and text.count("<svg class=\"spark\"") == 4
    assert text.count('class="tv-insight') == len(bundle.insights)
    for needle in ("Dataset provenance", "Key analytical insights", "Origin URL", "UNKNOWN", "UNVERIFIED", "statistical extrapolation",
                   "not an official projection", "Calibration limits."):
        assert needle in text, needle
    kinds = [t["type"] for f in figures for t in f["data"]]
    assert "pie" in kinds and "bar" in kinds  # donut + decadal bars
    assert any(t.get("name", "").startswith("Forecast:") for f in figures for t in f["data"])
    assert "download" not in text.lower().replace("so raw data are not offered for download", "")


def test_overview_page_with_single_source_series_has_no_donut(fake_st, monkeypatch):
    fake_st.session_state["series_label"] = next(k for k in __import__("streamlit_app.common", fromlist=["x"]).SERIES_OPTIONS if "CSIRO only" in k)
    captions: list[str] = []
    fake_st.caption = lambda body, *a, **k: captions.append(str(body))  # type: ignore[method-assign]
    text, figures = _run_overview(fake_st, monkeypatch)
    assert not fake_st.errors
    assert "pie" not in [t["type"] for f in figures for t in f["data"]]
    assert any("one source" in c for c in captions)
