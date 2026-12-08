"""Phase 7, stage 7: Report Centre page on the stand-in Streamlit (not a browser; rendering and real downloads are BLOCKED here)."""

import json
import runpy
import sys
import zipfile
from io import BytesIO
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "streamlit_app" / "pages" / "09_reports.py"
sys.path.insert(0, str(Path(__file__).parent))
LABELS = {"executive": "Executive climate intelligence report", "historical": "Historical sea-level analysis report",
          "predictive": "Predictive forecast report", "models": "Model comparison report",
          "uncertainty": "Uncertainty and sensitivity report", "provenance": "Data provenance and methodology report"}
DL = {"download:Download report (Markdown)", "download:Download report (PDF)", "download:Download tables (CSV bundle, ZIP)",
      "download:Download manifest (JSON)"}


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


def test_initial_state_is_empty_with_no_report_downloads(fake_st):
    text = run(fake_st)
    assert "No report generated yet" in text and not (DL & set(fake_st.calls))
    assert "Derived-result exports" in text and "not offered for download" in text


def test_page_never_offers_dataset_rows(fake_st):
    run(fake_st)
    assert "download:Analytical series (CSV)" not in fake_st.calls and "download:Workbook (Excel)" not in fake_st.calls


@pytest.mark.parametrize("rtype", list(LABELS))
def test_each_report_type_generates_and_downloads_match_preview(fake_st, rtype):
    fake_st.overrides["Report type"] = rtype
    fake_st.overrides["Generate report"] = True
    text = run(fake_st)
    assert not fake_st.errors and DL <= set(fake_st.calls)
    md = fake_st.downloads["Download report (Markdown)"].decode()
    assert md.startswith("# TIDEVISION AI - ") and md in text  # preview is the same text the download holds
    assert fake_st.downloads["Download report (PDF)"][:5] == b"%PDF-"
    manifest = json.loads(fake_st.downloads["Download manifest (JSON)"])
    assert manifest["report_type"] == rtype and manifest["dataset"]["sha256"] in md
    names = zipfile.ZipFile(BytesIO(fake_st.downloads["Download tables (CSV bundle, ZIP)"])).namelist()
    assert "manifest.json" in names and len(names) >= 3


def test_parameters_flow_into_report_and_manifest(fake_st):
    fake_st.overrides.update({"Report type": "predictive", "Generate report": True, "Forecast horizon (years)": 5,
                              "Prediction interval level": 0.9, "Analysis period (years)": (1900, 2010), "Model set": "extended"})
    run(fake_st)
    m = json.loads(fake_st.downloads["Download manifest (JSON)"])["parameters"]
    assert (m["start_year"], m["end_year"], m["horizon"], m["level"], m["model_set"]) == (1900, 2010, 5, 0.9, "extended")
    md = fake_st.downloads["Download report (Markdown)"].decode()
    assert "Analysis period: 1900-2010" in md and "Forecast / evaluation horizon: 5 years" in md and "90%" in md


def test_invalid_configuration_shows_error_state_and_no_downloads(fake_st):
    fake_st.overrides.update({"Report type": "historical", "Generate report": True, "Analysis period (years)": (1990, 1995)})
    text = run(fake_st)
    assert "This report cannot be generated" in text and not (DL & set(fake_st.calls))


def _labels_requested(st, rtype):
    seen: list[str] = []
    orig = st._pick
    st._pick = lambda label, default: (seen.append(label), orig(label, default))[1]  # type: ignore[method-assign]
    st.overrides["Report type"] = rtype
    run(st)
    return seen


@pytest.mark.parametrize("rtype, shown, hidden", [
    ("provenance", [], ["Analysis period (years)", "Forecast horizon (years)", "Horizon (years)", "Model", "Model set", "Prediction interval level"]),
    ("historical", ["Analysis period (years)"], ["Forecast horizon (years)", "Model", "Model set", "Prediction interval level"]),
    ("executive", ["Forecast horizon (years)", "Model", "Prediction interval level"], ["Analysis period (years)", "Model set"]),
    ("models", ["Analysis period (years)", "Horizon (years)", "Model set"], ["Model", "Prediction interval level", "Forecast horizon (years)"]),
])
def test_only_supported_controls_are_exposed(fake_st, rtype, shown, hidden):
    seen = _labels_requested(fake_st, rtype)
    assert all(label in seen for label in shown) and not any(label in seen for label in hidden)
