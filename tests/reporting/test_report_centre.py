"""Phase 7, stage 7: Report Centre (six report types; Markdown, PDF, CSV bundle, JSON manifest).

Real project data throughout; numbers in reports are recomputed here by independent calls. No synthetic data appears in any report.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import zipfile
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from src import config as C
from src.analysis_service import build_bundle
from src.analytics import model_intel as MI
from src.analytics import predictive as P
from src.models import forecasting as F
from src.reporting import report_centre as RC

STAMP = datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)
SHA = "3664535a20c45493a78098c058036a1509b55744bc181c98432bc98ab5249bf5"
TYPES = list(RC.REPORT_TYPES)


@pytest.fixture(scope="module")
def bundle():
    return build_bundle()


@pytest.fixture(scope="module")
def reports(bundle):
    return {t: RC.build_report(bundle, RC.ReportConfig(t), generated_at=STAMP) for t in TYPES}


# ------------------------------------------------------------------ required content for every report type
@pytest.mark.parametrize("rtype", TYPES)
def test_required_fields_in_every_report(reports, rtype):
    md = reports[rtype].markdown()
    assert md.startswith(f"# {C.APP_NAME} - {RC.REPORT_TYPES[rtype]['label']}")
    for needle in ("Generated 2026-12-02 10:00 UTC", "## Executive summary", "## How to read this report", SHA, "Origin URL: UNKNOWN",
                   "Retrieval date: UNKNOWN", "Licence: UNVERIFIED", "## Limitations and uncertainty", "## Reproducibility",
                   "not official climate projections", "not confidence intervals", "not evidence of physical acceleration",
                   "one spliced", "Statistical estimate", "Forecast", "Observed", "Processed"):
        assert needle in md, (rtype, needle)
    assert "derived statistics and forecasts only" in md and "not redistributed" in md.replace("does not redistribute", "not redistributed")


@pytest.mark.parametrize("rtype", TYPES)
def test_no_invented_sources_numbers_or_placeholders(reports, rtype):
    md = reports[rtype].markdown()
    assert not re.search(r"\bnan\b|\binf\b|TODO|lorem|synthetic", md, re.I) and not re.search(r"\bNone\b", md), rtype
    assert "http://" not in md and "https://" not in md and "doi" not in md.lower().replace("individual", "")


@pytest.mark.parametrize("rtype", TYPES)
def test_markdown_tables_are_well_formed(reports, rtype):
    lines = reports[rtype].markdown().split("\n")
    i = 0
    n_tables = 0
    while i < len(lines):
        if lines[i].startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i])
                i += 1
            counts = {ln.count("|") for ln in block}
            assert len(counts) == 1, (rtype, block[0])
            assert re.fullmatch(r"\|(---\|)+", block[1])
            n_tables += 1
        else:
            i += 1
    assert n_tables >= 1


def test_observed_data_estimates_and_forecasts_are_separated(reports, bundle):
    ex = reports["executive"]
    classes = {n: c for n, (_, c) in ex.tables.items()}
    assert classes["forecast"] == RC.CLASS_FORECAST and classes["trends_by_period"] == RC.CLASS_ESTIMATE
    md = ex.markdown()
    assert re.search(r"## Forecast: .* \[Forecast\]", md) and re.search(r"## Trends by period \[Statistical estimate\]", md)
    assert all(c != RC.CLASS_OBSERVED for c in classes.values())  # no observed rows are redistributed in the tables


# ------------------------------------------------------------------ numbers equal independent recomputation
def test_executive_headline_numbers_match_independent_computation(reports, bundle):
    md = reports["executive"].markdown()
    df = bundle.series
    x, y = df[C.YEAR_COLUMN].to_numpy(float), df[C.SEA_LEVEL_COLUMN].to_numpy(float)
    slope = np.polyfit(x, y, 1)[0] * 10
    assert f"linear trend of {slope:.2f} in/decade" in md
    fc = F.forecast(df, bundle.selection["selected"], 10, level=C.CONFIDENCE_LEVEL, error_table=bundle.evaluation.errors).to_frame()
    assert f"gives {fc['Forecast (in)'].iloc[-1]:.2f} in for {int(fc['Year'].iloc[-1])}" in md
    assert f"{len(df)} annual values" in md and f"{int(x[0])}-{int(x[-1])}" in md


def test_historical_report_matches_polyfit_for_the_chosen_period(bundle):
    r = RC.build_report(bundle, RC.ReportConfig("historical", start_year=1950, end_year=2000), generated_at=STAMP)
    d = bundle.series[(bundle.series[C.YEAR_COLUMN] >= 1950) & (bundle.series[C.YEAR_COLUMN] <= 2000)]
    x, y = d[C.YEAR_COLUMN].to_numpy(float), d[C.SEA_LEVEL_COLUMN].to_numpy(float)
    md = r.markdown()
    assert f"Over 1950-2000 ({len(d)} years)" in md
    assert f"changed by {y[-1] - y[0]:+.2f} in" in md and f"stimated linear trend {np.polyfit(x, y, 1)[0] * 10:+.2f} in/decade" in md
    assert "Analysis period: 1950-2000" in md
    stats = r.tables["period_statistics"][0].set_index("Statistic")["Value"]
    assert float(stats["Mean (in)"]) == pytest.approx(y.mean()) and int(stats["Year of maximum"]) == int(x[np.argmax(y)])
    comp = re.search(r"\| CSIRO \| (\d+) \|", md)
    assert comp and int(comp.group(1)) == len(d) and "| NOAA |" not in md.split("## Source composition")[1].split("##")[0]


def test_models_report_matches_stage5_functions(reports, bundle):
    r = reports["models"]
    cmp = P.compare_models(bundle.series, horizon=10, include_extensions=False)
    models = sorted(cmp.metrics["model"].unique())
    pairs = MI.pairwise_dm(cmp.errors, models, 10, "validation")
    n_sig = int(pairs["Significant after Holm"].sum())
    assert f"{n_sig} of {pairs.attrs['family_size']} testable model pairs" in r.markdown()
    pd.testing.assert_frame_equal(r.tables["pairwise_dm"][0], pairs)
    assert cmp.selection["statement"] in r.markdown() and r.tables["selection_trace"][0]["Step"].tolist()[0] == 1


def test_uncertainty_report_matches_stage6_functions(reports, bundle):
    from src.analytics import uncertainty_lab as UL

    r = reports["uncertainty"]
    cmp = P.compare_models(bundle.series, horizon=10, include_extensions=False)
    d = UL.decomposition(bundle.series, r.config.model, 10, cmp.errors, P.model_factories(False), n_boot=RC.BOOTSTRAP_DRAWS, seed=RC.BOOTSTRAP_SEED)
    pd.testing.assert_frame_equal(r.tables["uncertainty_decomposition"][0], d)
    assert "not additive" in r.markdown() and f"seed {RC.BOOTSTRAP_SEED}" in r.markdown()


def test_predictive_report_follows_configuration(bundle):
    cfg = RC.ReportConfig("predictive", start_year=1900, end_year=2010, horizon=5, level=0.9, model_set="extended")
    r = RC.build_report(bundle, cfg, generated_at=STAMP)
    cmp = P.compare_models(bundle.series, train_start=1900, train_end=2010, horizon=5, level=0.9, include_extensions=True)
    assert r.config.model == cmp.selection["selected"]  # default = model the validation phase selects for THIS configuration
    md = r.markdown()
    assert f"Training window {cmp.train_start}-{cmp.train_end}" in md and "90% prediction interval" in md and "Holt" in md
    f = r.tables["forecast"][0]
    assert f["Year"].min() == 2011 and f["Year"].max() == 2015 and set(f["Model"]) == {r.config.model}


def test_provenance_report_quotes_the_registry_without_embellishment(reports):
    from src.data.provenance import load_source_registry

    reg = load_source_registry()
    md = reports["provenance"].markdown()
    assert str(reg["dataset"]["provenance_status"]) in md and str(reg["dataset"]["expected_sha256_note"]) in md
    for s in reg["sources"]:
        assert str(s["licence"]).split(";")[0][:20] in md
    assert "UNKNOWN" in md and "VERIFIED" in md


# ------------------------------------------------------------------ manifest, CSV and ZIP integrity
@pytest.mark.parametrize("rtype", TYPES)
def test_manifest_is_valid_and_consistent(reports, rtype):
    r = reports[rtype]
    m = json.loads(r.manifest_json())
    body = r.markdown().split("\n\n", 2)[2]
    assert m["manifest_version"] == RC.MANIFEST_VERSION and m["report_type"] == rtype and m["generated_at_utc"] == "2026-12-02T10:00Z"
    assert m["content_sha256"] == hashlib.sha256(body.encode()).hexdigest()
    assert m["dataset"]["sha256"] == SHA and m["dataset"]["rows_redistributed"] is False and "UNKNOWN" in m["dataset"]["provenance"]
    assert m["dataset"]["licence"] == "Licence: UNVERIFIED" and m["dataset"]["checksum_status"] == "match"
    files = r.csv_files()
    assert [t["name"] + ".csv" for t in m["tables"]] == list(files)
    for t in m["tables"]:
        assert t["csv_sha256"] == hashlib.sha256(files[t["name"] + ".csv"]).hexdigest()
        frame = pd.read_csv(io.BytesIO(files[t["name"] + ".csv"]))
        assert list(frame.columns) == t["columns"] and len(frame) == t["rows"]
    assert set(m["parameters"]) == {"report_type"} | {k for k in ("start_year", "end_year", "horizon", "model", "level", "model_set") if RC._supports(rtype, k)}


@pytest.mark.parametrize("rtype", TYPES)
def test_csv_zip_matches_csv_files_and_is_deterministic(reports, rtype):
    r = reports[rtype]
    z = zipfile.ZipFile(io.BytesIO(r.csv_zip()))
    assert z.testzip() is None
    assert sorted(z.namelist()) == sorted(list(r.csv_files()) + ["manifest.json"])
    for n, data in r.csv_files().items():
        assert z.read(n) == data
    assert z.read("manifest.json") == r.manifest_json() and r.csv_zip() == r.csv_zip()
    assert all(i.date_time == (1980, 1, 1, 0, 0, 0) for i in z.infolist())


@pytest.mark.parametrize("rtype", TYPES)
def test_no_dataset_rows_are_redistributed(reports, bundle, rtype):
    r = reports[rtype]
    df = bundle.series
    for name, (frame, _) in r.tables.items():
        assert not (len(frame) == len(df) and C.YEAR_COLUMN in frame.columns and C.SEA_LEVEL_COLUMN in frame.columns), name
        assert C.SOURCE_COLUMN not in frame.columns or name == "unusual_annual_changes" or len(frame) < len(df)
    assert not any(n in r.csv_files() for n in ("series.csv", "raw_data.csv", "dataset.csv"))


# ------------------------------------------------------------------ PDF
@pytest.mark.parametrize("rtype", TYPES)
def test_pdf_is_valid_and_contains_the_report(reports, rtype):
    pdf = reports[rtype].pdf()
    assert pdf.startswith(b"%PDF-") and pdf.rstrip().endswith(b"%%EOF") and len(pdf) > 4000
    try:
        import pypdf
    except ImportError:  # structural checks above still apply where the optional reader is absent
        return
    rd = pypdf.PdfReader(io.BytesIO(pdf))
    text = " ".join(p.extract_text() for p in rd.pages)
    assert len(rd.pages) >= 1 and SHA in text.replace("\n", "") and "UNVERIFIED" in text and "not an official climate projection" in text
    assert RC.REPORT_TYPES[rtype]["label"] in " ".join(text.split())


def test_pdf_is_reproducible_and_uncompressed_variant_valid(reports):
    r = reports["provenance"]
    assert r.pdf() == r.pdf()
    assert RC.markdown_to_pdf("# T\n\nBody **bold** | *it*\n\n- a\n- b\n\n| x | y |\n|---|---|\n| 1 | 2 |\n", title="t", compress=False).startswith(b"%PDF-")


def test_pdf_handles_non_latin_text_without_crashing():
    out = RC.markdown_to_pdf("# Title – °\n\nPlain ≤ text ☃\n", title="t")
    assert out.startswith(b"%PDF-")


# ------------------------------------------------------------------ reproducibility
@pytest.mark.parametrize("rtype", ["executive", "provenance", "historical"])
def test_same_inputs_give_identical_outputs(bundle, reports, rtype):
    again = RC.build_report(bundle, RC.ReportConfig(rtype), generated_at=STAMP)
    a = reports[rtype]
    assert again.markdown() == a.markdown() and again.manifest_json() == a.manifest_json() and again.csv_zip() == a.csv_zip()


def test_timestamp_only_changes_the_header_not_the_content(bundle, reports):
    later = RC.build_report(bundle, RC.ReportConfig("provenance"), generated_at=datetime(2027, 1, 3, 8, 30, tzinfo=timezone.utc))
    a = reports["provenance"]
    assert later.manifest["content_sha256"] == a.manifest["content_sha256"] and later.markdown() != a.markdown()
    assert later.markdown().replace("2027-01-03 08:30", "2026-12-02 10:00") == a.markdown()


def test_different_parameters_change_content_hash(bundle, reports):
    h = RC.build_report(bundle, RC.ReportConfig("historical", start_year=1950, end_year=2000), generated_at=STAMP)
    assert h.manifest["content_sha256"] != reports["historical"].manifest["content_sha256"]
    e5 = RC.build_report(bundle, RC.ReportConfig("executive", horizon=5), generated_at=STAMP)
    assert e5.manifest["content_sha256"] != reports["executive"].manifest["content_sha256"] and "5 years" in e5.markdown()


# ------------------------------------------------------------------ invalid configuration and insufficient data
@pytest.mark.parametrize("cfg, match", [
    (RC.ReportConfig("nope"), "Unknown report type"),
    (RC.ReportConfig("provenance", horizon=5), "does not support the 'horizon'"),
    (RC.ReportConfig("provenance", start_year=1900, end_year=1990), "does not support a custom analysis period"),
    (RC.ReportConfig("executive", start_year=1900), "does not support a custom analysis period"),
    (RC.ReportConfig("historical", level=0.8), "does not support the 'level'"),
    (RC.ReportConfig("historical", model="Linear trend"), "does not support the 'model'"),
    (RC.ReportConfig("models", model_set="extended", level=0.8), "does not support the 'level'"),
    (RC.ReportConfig("historical", start_year=2000, end_year=1990), "after the end year"),
    (RC.ReportConfig("historical", start_year=1800, end_year=1990), "outside the available record"),
    (RC.ReportConfig("historical", start_year=1990, end_year=2050), "outside the available record"),
    (RC.ReportConfig("historical", start_year=1990, end_year=1995), "at least 10"),
    (RC.ReportConfig("predictive", start_year=1900, end_year=1950), "needs at least 61"),
    (RC.ReportConfig("historical", start_year=1990.5, end_year=2000), "whole numbers"),
    (RC.ReportConfig("historical", start_year=True, end_year=2000), "whole numbers"),
    (RC.ReportConfig("executive", horizon=0), "from 1 to 30"),
    (RC.ReportConfig("executive", horizon=31), "from 1 to 30"),
    (RC.ReportConfig("executive", horizon=True), "from 1 to 30"),
    (RC.ReportConfig("executive", horizon=2.5), "from 1 to 30"),
    (RC.ReportConfig("models", horizon=7), "evaluated horizons"),
    (RC.ReportConfig("uncertainty", horizon=30), "evaluated horizons"),
    (RC.ReportConfig("executive", level=0.77), "level must be one of"),
    (RC.ReportConfig("executive", model="Nope"), "not available"),
    (RC.ReportConfig("predictive", model="Holt exponential smoothing (additive trend)"), "not available"),
    (RC.ReportConfig("uncertainty", model_set="mystery"), "Unknown model set"),
])
def test_invalid_configurations_are_rejected(bundle, cfg, match):
    with pytest.raises(RC.ReportError, match=match):
        RC.build_report(bundle, cfg, generated_at=STAMP)


def test_extension_model_allowed_only_in_extended_set(bundle):
    r = RC.build_report(bundle, RC.ReportConfig("predictive", model="Holt exponential smoothing (additive trend)", model_set="extended"), generated_at=STAMP)
    assert r.config.model.startswith("Holt") and "Holt" in r.markdown()


def test_baseline_model_uncertainty_report_degrades_honestly(bundle):
    r = RC.build_report(bundle, RC.ReportConfig("uncertainty", model="Drift (baseline)"), generated_at=STAMP)
    md = r.markdown()
    assert "not available" in md and "no estimated parameters" in md and "Block-bootstrap" not in md.split("## Limitations")[0].split("Horizon profile")[-1]


def test_short_training_window_reports_missing_intervals_not_zeros(bundle):
    r = RC.build_report(bundle, RC.ReportConfig("predictive", start_year=1950, end_year=2023, horizon=20), generated_at=STAMP)
    assert "n/a" in r.markdown() or "not available" in r.markdown() or "fall" in r.markdown()
    assert not re.search(r"\bnan\b", r.markdown(), re.I)


# ------------------------------------------------------------------ helpers
def test_markdown_table_formatting():
    df = pd.DataFrame({"Name": ["a|b", "c"], "Value (in)": [1.23456, np.nan], "p-value": [0.0004, 0.5], "ok": [True, False], "n": [3, 4]})
    out = RC.markdown_table(df)
    assert out[0] == "| Name | Value (in) | p-value | ok | n |" and out[1] == "|---|---|---|---|---|"
    assert out[2] == "| a/b | 1.235 | <0.001 | yes | 3 |" and out[3] == "| c | n/a | 0.500 | no | 4 |"
    assert RC.markdown_table(pd.DataFrame({"Trend": [0.0001]}))[2] == "| 0.000 |"  # only p columns get the <0.001 form


def test_every_report_type_documents_only_parameters_the_modules_support():
    for spec in RC.REPORT_TYPES.values():
        assert set(spec["params"]) <= {"period", "horizon", "level", "model", "model_set"}
    assert RC.REPORT_TYPES["provenance"]["params"] == () and "period" in RC.REPORT_TYPES["historical"]["params"]
    assert set(RC.REPORT_TYPES) == {"executive", "historical", "predictive", "models", "uncertainty", "provenance"}


def test_provenance_fallbacks_never_claim_verification(bundle, monkeypatch):
    """If the badge source yields nothing, the report must still say UNKNOWN / UNVERIFIED, never a verified status."""
    monkeypatch.setattr(RC, "provenance_badges", lambda b: [])
    prov = RC._provenance_info(bundle)
    assert prov["origin"] == "Origin URL: UNKNOWN" and prov["licence"] == "Licence: UNVERIFIED" and prov["sha256"] == SHA
    r = RC.build_report(bundle, RC.ReportConfig("provenance"), generated_at=STAMP)
    assert "Licence: UNVERIFIED" in r.markdown() and r.manifest["dataset"]["licence"] == "Licence: UNVERIFIED"
