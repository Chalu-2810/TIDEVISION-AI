"""Data-governance tests: registry, metadata completeness, integrity, corruption, preservation, reproducibility.

Fixture policy: tests marked REAL use the shipped authentic dataset (read only).
Fixtures marked SYNTHETIC are deliberately damaged *copies* of that file or hand-written registry dicts, created in
tmp_path purely to prove that corruption is detected; they are never used by the application.
"""

import copy
import hashlib
import re

import pandas as pd
import pytest

from src import config as C
from src.data import calibration as cal
from src.data import schema
from src.data.cleaning import clean_raw
from src.data.errors import DataLoadError, ValidationError
from src.data.ingestion import file_sha256, load_raw
from src.data.pipeline import run_pipeline
from src.data.provenance import REQUIRED_DATASET_FIELDS, load_source_registry, validate_registry, verify_dataset_checksum
from src.data.validation import validate_raw

RAW = C.RAW_DATA_PATH


def _sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


# ------------------------------------------------------------------ registry / metadata (REAL registry)
def test_shipped_registry_is_consistent_and_complete():
    reg = load_source_registry()
    assert validate_registry(reg) == []
    ids = {d["dataset_id"] for d in reg["datasets"]}
    assert {"epa_sea_level_csv", "csiro_gmsl_reconstruction", "noaa_lsa_gmsl", "analytical_series_spliced",
            "analytical_series_csiro_only", "provenance_record"} <= ids
    for d in reg["datasets"]:
        assert all(f in d for f in REQUIRED_DATASET_FIELDS), d["dataset_id"]


def test_registry_never_asserts_unverified_facts():
    reg = load_source_registry()
    primary = next(d for d in reg["datasets"] if d["dataset_id"] == "epa_sea_level_csv")
    assert primary["download_url"].startswith("UNKNOWN") and primary["retrieval_timestamp"].startswith("UNKNOWN")
    assert primary["licence"].startswith("UNVERIFIED")
    for d in reg["datasets"]:
        if d["dataset_id"] in ("csiro_gmsl_reconstruction", "noaa_lsa_gmsl"):
            assert d["retrieval_timestamp"].startswith("NOT RETRIEVED")  # no component file was ever downloaded
            assert d["licence"].startswith("UNVERIFIED")


def test_registry_sha_matches_file_and_docs():
    reg = load_source_registry()
    sha = file_sha256(RAW)
    assert reg["dataset"]["expected_sha256"] == sha
    assert next(d for d in reg["datasets"] if d["dataset_id"] == "epa_sea_level_csv")["sha256"] == sha
    for doc in ("docs/DATA_SOURCES.md",):
        assert sha in (C.PROJECT_ROOT / doc).read_text(encoding="utf-8"), doc


@pytest.mark.parametrize("mutate,expected", [  # SYNTHETIC registries
    (lambda r: r["datasets"][0].pop("sha256"), "missing field 'sha256'"),
    (lambda r: r["datasets"][0].update(licence="CC0-1.0"), "licence asserted"),
    (lambda r: r["datasets"][0].update(retrieval_timestamp="yesterday"), "retrieval_timestamp"),
    (lambda r: r["datasets"][0].update(download_url="https://example.org/x.csv"), "download URL is recorded"),
    (lambda r: r["datasets"][0].update(sha256="abc"), "sha256 is neither"),
    (lambda r: r["datasets"].append(copy.deepcopy(r["datasets"][0])), "duplicate dataset_id"),
])
def test_registry_validation_catches_invented_or_incomplete_metadata(mutate, expected):
    reg = copy.deepcopy(load_source_registry())
    mutate(reg)
    assert any(expected in p for p in validate_registry(reg)), validate_registry(reg)


def test_empty_registry_is_flagged():
    assert validate_registry({}) == ["registry has no 'datasets' list"]


# ------------------------------------------------------------------ schema / provenance consistency (REAL data)
def test_raw_columns_match_schema_and_dictionary():
    assert list(load_raw(RAW).columns) == schema.KNOWN_COLUMNS
    dictionary = (C.PROJECT_ROOT / "docs" / "DATA_DICTIONARY.md").read_text(encoding="utf-8")
    for col in schema.KNOWN_COLUMNS:
        assert f"`{col}`" in dictionary, col


def test_provenance_matches_pipeline_and_registry():
    res = run_pipeline(RAW)
    prov = res.provenance
    assert prov["input_file"]["integrity"]["status"] == "match"
    assert prov["input_file"]["sha256"] == file_sha256(RAW)
    assert prov["input_file"]["columns"] == schema.KNOWN_COLUMNS
    assert prov["registry_check"]["problems"] == []
    assert prov["calibration"]["offset"] == pytest.approx(res.calibration.offset)
    assert prov["analytical_dataset"]["rows"] == len(res.analytical)


# ------------------------------------------------------------------ raw preservation (REAL data)
def test_pipeline_never_modifies_raw_file_or_input_frame():
    before = _sha(RAW)
    raw = load_raw(RAW)
    snapshot = raw.copy(deep=True)
    run_pipeline(RAW)
    clean_raw(raw)
    assert _sha(RAW) == before
    pd.testing.assert_frame_equal(raw, snapshot)  # cleaning works on a copy


def test_missing_values_are_retained_not_imputed():
    raw = load_raw(RAW)
    res = run_pipeline(RAW)
    assert int(raw[C.CSIRO_COLUMN].isna().sum()) == 10 and int(raw[C.NOAA_COLUMN].isna().sum()) == 113
    assert int(res.cleaned[C.NOAA_COLUMN].isna().sum()) == 113  # cleaning does not fill gaps
    assert int(res.analytical[C.SEA_LEVEL_COLUMN].isna().sum()) == 0  # splice covers every year from real values
    assert "missing_values" in res.raw_validation.codes()


# ------------------------------------------------------------------ reproducibility (REAL data)
def test_transformation_is_reproducible_and_matches_documented_formula():
    a, b = run_pipeline(RAW), run_pipeline(RAW)
    pd.testing.assert_frame_equal(a.analytical, b.analytical)
    off = a.calibration.offset
    last_csiro = int(a.cleaned.loc[a.cleaned[C.CSIRO_COLUMN].notna(), C.YEAR_COLUMN].max())
    an = a.analytical.set_index(C.YEAR_COLUMN)
    ref = a.cleaned.set_index(C.YEAR_COLUMN)
    assert an.loc[:last_csiro, C.SEA_LEVEL_COLUMN].equals(ref.loc[:last_csiro, C.CSIRO_COLUMN])  # unchanged observations
    after = ref.loc[last_csiro + 1:, C.NOAA_COLUMN] + off  # documented: NOAA + additive offset
    assert (an.loc[last_csiro + 1:, C.SEA_LEVEL_COLUMN] - after).abs().max() < 1e-12
    assert set(an[C.SOURCE_COLUMN].unique()) == {C.SOURCE_CSIRO, C.SOURCE_NOAA_CALIBRATED}
    assert off == pytest.approx(cal.calibrate(a.cleaned).offset)


def test_csiro_only_series_has_no_noaa_values():
    res = run_pipeline(RAW, series="csiro_only")
    assert set(res.analytical[C.SOURCE_COLUMN].unique()) == {C.SOURCE_CSIRO}
    assert res.analytical[C.YEAR_COLUMN].max() == 2013


# ------------------------------------------------------------------ corruption detection (SYNTHETIC damaged copies)
def _damaged(tmp_path, edit):
    df = pd.read_csv(RAW)
    edit(df)
    p = tmp_path / "damaged.csv"
    df.to_csv(p, index=False)
    return p


def test_any_byte_change_is_detected_by_checksum(tmp_path):  # SYNTHETIC
    p = tmp_path / "x.csv"
    p.write_bytes(RAW.read_bytes().replace(b"1880,0,", b"1880,1,", 1))
    assert verify_dataset_checksum(p)["status"] == "mismatch"


@pytest.mark.parametrize("name,edit,code", [  # SYNTHETIC
    ("duplicate year", lambda d: d.__setitem__("Year", d["Year"].where(d.index != 5, d["Year"].iloc[4])), "duplicate_years"),
    ("unit rescale (mm)", lambda d: d.__setitem__("CSIRO Adjusted Sea Level", d["CSIRO Adjusted Sea Level"] * 25.4), "implausible_values"),
    ("non-numeric", lambda d: d.__setitem__("NOAA Adjusted Sea Level", d["NOAA Adjusted Sea Level"].astype("object").where(d.index != 120, "abc")), "non_numeric"),
    ("infinite", lambda d: d.__setitem__("CSIRO Adjusted Sea Level", d["CSIRO Adjusted Sea Level"].where(d.index != 50, float("inf"))), "infinite_values"),
])
def test_corrupted_copies_are_rejected_by_validation(tmp_path, name, edit, code):
    p = _damaged(tmp_path, edit)
    cleaned = None
    try:
        raw = load_raw(p)
        cleaned, _ = clean_raw(raw)
    except (DataLoadError, ValidationError):
        return  # rejected even earlier, at ingestion/cleaning
    rep = validate_raw(cleaned)
    assert code in rep.codes() and not rep.ok, (name, rep.codes())


def test_missing_required_column_and_empty_file_fail_clearly(tmp_path):  # SYNTHETIC
    p = _damaged(tmp_path, lambda d: d.__delitem__("CSIRO Adjusted Sea Level"))
    with pytest.raises(DataLoadError):
        run_pipeline(p)
    e = tmp_path / "empty.csv"
    e.write_text("")
    with pytest.raises(DataLoadError):
        run_pipeline(e)
    with pytest.raises(DataLoadError):
        run_pipeline(tmp_path / "does-not-exist.csv")


def test_no_silent_substitution_when_data_missing(tmp_path):
    # a missing dataset must raise, never fall back to generated data
    with pytest.raises(DataLoadError):
        run_pipeline(tmp_path / "nope.csv")
    assert not re.search(r"np\.random|default_rng|make_synthetic", (C.PROJECT_ROOT / "src" / "data" / "pipeline.py").read_text())


def test_out_of_order_rows_are_sorted_and_logged_not_silently_reordered(tmp_path):  # SYNTHETIC
    def swap(d):
        d.iloc[[7, 8]] = d.iloc[[8, 7]].to_numpy()

    p = _damaged(tmp_path, swap)
    raw = load_raw(p)
    assert not raw[C.YEAR_COLUMN].is_monotonic_increasing
    cleaned, log = clean_raw(raw)
    assert cleaned[C.YEAR_COLUMN].is_monotonic_increasing
    sort_step = next(s for s in log.steps if "sort" in s.name)
    assert sort_step.rows_affected > 0  # the reordering is recorded in the cleaning log
    pd.testing.assert_frame_equal(cleaned.reset_index(drop=True), pd.read_csv(RAW))  # values unchanged by the sort


def test_required_data_docs_exist_and_state_unknowns():
    docs = C.PROJECT_ROOT / "docs"
    for name in ("DATA_SOURCES", "DATA_PROVENANCE", "DATA_DICTIONARY", "DATA_GOVERNANCE", "DATA_ACQUISITION_GUIDE"):
        text = (docs / f"{name}.md").read_text(encoding="utf-8")
        assert len(text) > 500, name
    src = (docs / "DATA_SOURCES.md").read_text(encoding="utf-8")
    assert "UNKNOWN" in src and "UNVERIFIED" in src and "No data file was saved" in src


def test_registry_records_failed_match_attempts_and_makes_no_origin_claim():
    reg = load_source_registry()
    m = reg["match_attempts"]
    # Updated in Phase 6: a content match to a third-party copy was established, the EPA origin was not.
    assert m["result"].startswith("PARTIAL") and "EPA ORIGIN NOT ESTABLISHED" in m["result"] and len(m["attempts"]) >= 5
    status = reg["dataset"]["provenance_status"]
    assert "NOT established to be an unmodified EPA download" in status and "UNKNOWN" in status
    assert "extended to 2023" not in status  # an earlier, unsupported claim that was removed
    primary = next(d for d in reg["datasets"] if d["dataset_id"] == "epa_sea_level_csv")
    assert "NOT established" in primary["verification_status"]
    sources = (C.PROJECT_ROOT / "docs" / "DATA_SOURCES.md").read_text(encoding="utf-8")
    assert "NOT ESTABLISHED" in sources and "unmodified EPA download" in sources
