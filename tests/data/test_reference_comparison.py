"""Tests for scripts/compare_with_reference.py and the recorded provenance comparison.

The corrupted copies below are SYNTHETIC test fixtures derived from the real file; they only exercise the comparison tool
and are never analytical data.
"""

from __future__ import annotations

import shutil

import pandas as pd

from scripts.compare_with_reference import compare_frames, main, sha256_file
from src import config as C
from src.data.provenance import load_source_registry


def test_identical_copy_compares_identical(tmp_path):
    ref = tmp_path / "ref.csv"
    shutil.copy(C.RAW_DATA_PATH, ref)
    assert sha256_file(ref) == sha256_file(C.RAW_DATA_PATH)
    assert main([str(ref)]) == 0


def test_changed_value_is_detected(tmp_path):  # SYNTHETIC modified copy
    df = pd.read_csv(C.RAW_DATA_PATH)
    df.loc[df.Year == 1990, "CSIRO Adjusted Sea Level"] += 0.01
    res = compare_frames(pd.read_csv(C.RAW_DATA_PATH), df)
    assert res["identical"] is False and res["numeric_cells_equal"] == res["numeric_cells_compared"] - 1
    assert res["per_column"]["CSIRO Adjusted Sea Level"]["mismatch_years"] == [1990]
    ref = tmp_path / "bad.csv"
    df.to_csv(ref, index=False)
    assert main([str(ref)]) == 1


def test_missing_pattern_and_shape_changes_are_detected():  # SYNTHETIC modified copies
    base = pd.read_csv(C.RAW_DATA_PATH)
    holes = base.copy()
    holes.loc[holes.Year == 2000, "NOAA Adjusted Sea Level"] = float("nan")
    assert compare_frames(base, holes)["identical"] is False
    assert compare_frames(base, base.iloc[:-1])["identical"] is False
    renamed = base.rename(columns={"Year": "year"})
    assert compare_frames(base, renamed)["identical"] is False


def test_unreadable_reference_returns_error_code(tmp_path):
    assert main([str(tmp_path / "does-not-exist.csv")]) == 2


def test_registry_comparison_record_is_consistent_with_the_real_file():
    reg = load_source_registry()
    rec = reg["match_attempts"]["content_comparisons"][0]
    df = pd.read_csv(C.RAW_DATA_PATH)
    numeric = int(df.drop(columns="Year").notna().sum().sum())
    assert rec["rows_local"] == len(df) == 144
    assert rec["numeric_cells_compared"] == rec["numeric_cells_equal"] == numeric == 433
    assert "file checksum equality (reference bytes not obtained)" in rec["not_established"]
    assert "that DataHub's file is an unmodified EPA download" in rec["not_established"]


def test_registry_does_not_overclaim_epa_origin():
    reg = load_source_registry()
    primary = next(d for d in reg["datasets"] if d["dataset_id"] == "epa_sea_level_csv")
    assert primary["download_url"].startswith("UNKNOWN") and primary["retrieval_timestamp"].startswith("UNKNOWN")
    assert primary["licence"].startswith("UNVERIFIED")
    assert "NOT established to be an unmodified EPA download" in primary["verification_status"]
    assert reg["match_attempts"]["result"].startswith("PARTIAL")
    assert "NOT the EPA August 2016 edition" in reg["match_attempts"]["result"]
