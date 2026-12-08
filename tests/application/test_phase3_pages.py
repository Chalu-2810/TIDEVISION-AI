"""Phase 9, phase 3: redesigned Pages 03-11, executed against a stand-in Streamlit.

Checks structure, wiring and preserved caveats. NOT verified: browser appearance, narrow-viewport behaviour, real downloads.
"""

from __future__ import annotations

import re
import runpy
import sys
from pathlib import Path

import pytest

from src.visualization import themes as T

ROOT = Path(__file__).resolve().parents[2]
PAGES = ROOT / "streamlit_app" / "pages"
sys.path.insert(0, str(Path(__file__).parent))

# page file -> (hero title, eyebrow fragment, caveat strings that must stay visible)
SPEC = {
    "03_pipeline.py": ("OceanData Pipeline & Lineage", "Data lineage", ["Ingestion-to-analysis flow", "does not authenticate the source", "UNKNOWN", "Licence: UNVERIFIED"]),
    "04_data_lab.py": ("Climate Data Laboratory", "Data laboratory", ["Nothing is imputed or invented", "Export"]),
    "05_analytics.py": ("Analytics & Statistical Intelligence", "Statistical analytics", ["autocorrelated", "do not establish causes", "Calibration limits."]),
    "06_forecast.py": ("TideCast Forecasting Engine", "Forecasting", ["Statistical extrapolation, not a climate projection.", "Source transitions", "Forecast configuration"]),
    "07_models.py": ("Model Intelligence & Diagnostics", "Model intelligence", ["Statistical comparisons on one spliced record; not official projections."]),
    "08_uncertainty.py": ("Uncertainty & Sensitivity Laboratory", "Uncertainty analysis",
                          ["Statistical uncertainty on one spliced record; not physical climate uncertainty, not official projections."]),
    "09_reports.py": ("Insights & Reports", "Report Centre", ["Reports describe statistical analysis of one spliced record.", "Report types", "UNVERIFIED"]),
    "10_methodology.py": ("Methodology & Limitations", "Methodology and limitations",
                          ["What this platform cannot establish", "assumption-based splice", "not confidence intervals", "Reproducibility"]),
    "11_climate_lab.py": ("Climate Analytics Laboratory", "Analytical laboratory", ["Statistical evidence, not physical attribution."]),
}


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


@pytest.mark.parametrize("page", sorted(SPEC))
def test_page_uses_the_shared_header_status_and_keeps_its_caveats(fake_st, page):
    title, eyebrow, needles = SPEC[page]
    text = run(fake_st, page)
    assert not fake_st.errors
    assert 'class="tv-page"' in text and f"<h1>{title.replace('&', '&amp;')}</h1>" in text and eyebrow in text
    for needle in needles:
        assert needle in text, f"{page}: {needle}"
    assert "&lt;b&gt;" not in text and "&lt;/b&gt;" not in text
    assert "<script" not in text


@pytest.mark.parametrize("page", sorted(SPEC))
def test_page_source_uses_shared_components_not_raw_headers_or_html(page):
    src = (PAGES / page).read_text(encoding="utf-8")
    assert "hero_header(" in src and "page_header(" not in src
    for line in src.splitlines():  # raw HTML may only come from the shared, escaping helpers
        if "unsafe_allow_html" in line:
            assert "_html(" in line or line.strip().startswith(("unsafe_allow_html", '"')), f"{page}: {line.strip()[:80]}"
    assert not re.search(r'"<b>|<div|<span', src.replace('"<b>Best single', "")), page


def test_caveat_panels_replace_the_old_bold_callouts_with_the_same_wording(fake_st):
    for page, phrase in (("07_models.py", "Statistical comparisons on one spliced record; not official projections."),
                         ("08_uncertainty.py", "not physical climate uncertainty, not official projections."),
                         ("09_reports.py", "never the dataset's rows"), ("11_climate_lab.py", "Statistical evidence, not physical attribution.")):
        fake_st.shown.clear()
        text = run(fake_st, page)
        assert 'class="tv-panel caveat"' in text and phrase.replace("'", "&#x27;") in text.replace("'", "&#x27;"), page


def test_remaining_literal_bold_strings_render_as_bold(fake_st):
    text = run(fake_st, "11_climate_lab.py")
    assert "<b>Best single break:" in text or "Best single break" not in text  # only shown after the scan runs
    assert "&lt;b&gt;" not in text


def test_pipeline_flow_reports_real_statuses_and_does_not_authenticate_source(fake_st):
    text = run(fake_st, "03_pipeline.py")
    for stage in ("1 Local file loaded", "2 Raw validation:", "4 Analytical validation:", "5 Calibration applied"):
        assert stage in text, stage
    assert "unchanged" in text and "does not authenticate the source independently" in text
    assert "authenticated" not in text.lower().replace("not authenticate", "")


def test_data_lab_still_offers_both_downloads_and_no_raw_export_claim(fake_st):
    text = run(fake_st, "04_data_lab.py")
    assert "download:Download CSV" in fake_st.calls and "download:Download Excel" in fake_st.calls
    assert "Raw redistribution rights are unverified" in text


def test_forecast_page_summary_card_matches_the_forecast_engine(fake_st):
    from src.analysis_service import build_bundle
    from src.models import forecasting as F

    b = build_bundle()
    model = b.selection["selected"] if b.selection["selected"] in F.available_models() else F.DEFAULT_MODEL
    fc = F.forecast(b.series, model, 10, train_end_year=int(b.series["Year"].max()), level=0.95, error_table=b.evaluation.errors)
    text = run(fake_st, "06_forecast.py")
    assert f"{fc.point[-1]:+.2f} in" in text and "Horizon: 10 years" in text and "95% prediction interval" in text
    assert "not a confidence interval" in text


def test_report_centre_still_shows_six_report_cards_and_generation_is_not_automatic(fake_st):
    from src.reporting import report_centre as RC

    text = run(fake_st, "09_reports.py")
    assert text.count('class="tv-card"') >= len(RC.REPORT_TYPES)
    for spec in RC.REPORT_TYPES.values():
        assert spec["label"] in text
    report_downloads = [c for c in fake_st.calls if c.startswith(("download:Download report", "download:Download tables", "download:Download manifest"))]
    assert report_downloads == []  # nothing is generated, and no report download appears, until the button is pressed
    assert "Markdown ready" not in text


def test_methodology_reproducibility_facts_come_from_the_provenance_record(fake_st):
    from src.analysis_service import build_bundle

    b = build_bundle()
    text = run(fake_st, "10_methodology.py")
    assert b.pipeline.provenance["input_file"]["sha256"] in text and "python -m src.data.pipeline --verify-only" in text


# ------------------------------------------------------------------ chart colour roles
def test_series_colours_come_from_the_shared_roles_where_the_meaning_matches():
    r, s = T.CHART_ROLES, T.SERIES
    assert (s["csiro"], s["noaa"], s["forecast"], s["band"], s["baseline"], s["danger"]) == (
        r["observation"], r["processed"], r["forecast"], r["interval"], r["reference"], r["negative"])
    assert s["forecast"] != s["noaa"]  # forecast and processed observations stay distinguishable


def test_nothing_else_changed_about_routes_or_page_count():
    app = (ROOT / "app.py").read_text(encoding="utf-8")
    assert len(re.findall(r'"streamlit_app/pages/\d\d_[a-z_]+\.py"', app)) == 12 and len(list(PAGES.glob("*.py"))) == 12


def test_export_status_chips_appear_only_after_a_real_generation(fake_st):
    fake_st.overrides["Generate report"] = True
    text = run(fake_st, "09_reports.py")
    assert not fake_st.errors
    for chip in ("Markdown ready", "PDF ready", "CSV bundle ready", "Manifest ready", "No dataset rows included"):
        assert chip in text, chip
    assert "download:Download report (PDF)" in fake_st.calls and "download:Download manifest (JSON)" in fake_st.calls
