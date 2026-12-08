"""Tests for src.data_loader."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.data_loader import (
    CSIRO_LAST_YEAR,
    SOURCE_CSIRO,
    SOURCE_NOAA_CALIBRATED,
    DataLoadError,
    build_continuous_series,
    build_quality_report,
    clean_for_regression,
    load_sea_level_data,
)


def test_load_sea_level_data_success():
    df = load_sea_level_data()
    assert "Year" in df.columns
    assert "CSIRO Adjusted Sea Level" in df.columns
    assert len(df) > 100


def test_load_missing_file_raises(tmp_path: Path):
    missing = tmp_path / "does_not_exist.csv"
    with pytest.raises(DataLoadError):
        load_sea_level_data(missing)


def test_load_empty_file_raises(tmp_path: Path):
    empty_file = tmp_path / "empty.csv"
    empty_file.write_text("")
    with pytest.raises(DataLoadError):
        load_sea_level_data(empty_file)


def test_load_missing_columns_raises(tmp_path: Path):
    bad_file = tmp_path / "bad.csv"
    bad_file.write_text("Foo,Bar\n1,2\n")
    with pytest.raises(DataLoadError):
        load_sea_level_data(bad_file)


def test_clean_for_regression_drops_trailing_nans():
    """Legacy CSIRO-only helper — kept for backward compatibility."""
    df = pd.DataFrame(
        {
            "Year": [2011, 2012, 2013, 2014],
            "CSIRO Adjusted Sea Level": [8.9, 9.2, 8.9, None],
        }
    )
    cleaned = clean_for_regression(df)
    assert len(cleaned) == 3
    assert cleaned["CSIRO Adjusted Sea Level"].isna().sum() == 0


# --- build_continuous_series ---------------------------------------------


@pytest.fixture
def synthetic_raw_df() -> pd.DataFrame:
    """A small synthetic CSIRO/NOAA dataset with a known, deliberate offset.

    CSIRO: 2010-2013. NOAA: 2012-2015 (overlaps 2012-2013 with CSIRO).
    NOAA is constructed exactly 0.5 below CSIRO in the overlap years, so
    the expected calibration offset is exactly +0.5.
    """
    years = list(range(2010, 2016))
    csiro = [10.0, 10.1, 10.2, 10.3, np.nan, np.nan]
    noaa = [np.nan, np.nan, 9.7, 9.8, 9.9, 10.0]  # 0.5 below CSIRO where both exist
    return pd.DataFrame(
        {"Year": years, "CSIRO Adjusted Sea Level": csiro, "NOAA Adjusted Sea Level": noaa}
    )


def test_build_continuous_series_has_no_nans(synthetic_raw_df):
    result = build_continuous_series(synthetic_raw_df)
    assert result["Sea Level"].isna().sum() == 0


def test_build_continuous_series_calibration_offset_is_correct(synthetic_raw_df):
    result = build_continuous_series(synthetic_raw_df)
    # 2014 (NOAA-only year): raw NOAA=9.9, offset should be +0.5 -> 10.4
    row_2014 = result[result["Year"] == 2014].iloc[0]
    assert row_2014["Sea Level"] == pytest.approx(10.4, abs=1e-9)


def test_build_continuous_series_no_boundary_discontinuity(synthetic_raw_df):
    """The calibrated splice should not introduce an artificial jump."""
    result = build_continuous_series(synthetic_raw_df)
    ordered = result.sort_values("Year")["Sea Level"].to_numpy()
    year_over_year_diff = np.diff(ordered)
    # Synthetic series rises by ~0.1/year everywhere; no single step
    # should be wildly larger than that once calibrated.
    assert np.all(np.abs(year_over_year_diff) < 0.3)


def test_build_continuous_series_source_labels(synthetic_raw_df):
    result = build_continuous_series(synthetic_raw_df)
    sources = dict(zip(result["Year"], result["Data Source"], strict=True))
    assert sources[2011] == SOURCE_CSIRO
    assert sources[2014] == SOURCE_NOAA_CALIBRATED


def test_build_continuous_series_uses_csiro_through_last_csiro_year():
    """CSIRO should win in the overlap window (2010-2013 boundary here)."""
    df = load_sea_level_data()
    result = build_continuous_series(df)
    csiro_era = result[result["Year"] <= CSIRO_LAST_YEAR]
    assert (csiro_era["Data Source"] == SOURCE_CSIRO).all()


def test_build_continuous_series_real_data_matches_csiro_where_available():
    """Sanity check against the real dataset: pre-2014, Sea Level == CSIRO exactly."""
    df = load_sea_level_data()
    result = build_continuous_series(df)
    csiro_era = result[result["Year"] <= CSIRO_LAST_YEAR]
    assert np.allclose(
        csiro_era["Sea Level"], csiro_era["CSIRO Adjusted Sea Level"], atol=1e-9
    )


# --- build_quality_report ---------------------------------------------


def test_build_quality_report_on_continuous_series():
    df = load_sea_level_data()
    continuous = build_continuous_series(df)
    report = build_quality_report(continuous)

    assert report.total_observations == len(continuous)
    assert report.year_range[0] == int(continuous["Year"].min())
    assert report.year_range[1] == int(continuous["Year"].max())
    assert report.missing_values == 0
    assert report.is_continuous is True
    assert report.ready_for_modeling is True
    assert report.csiro_observations + report.noaa_observations == report.total_observations


def test_quality_report_detects_non_continuous_timeline():
    df = pd.DataFrame(
        {
            "Year": [2000, 2001, 2003],  # gap at 2002
            "Sea Level": [1.0, 1.1, 1.3],
            "Data Source": ["CSIRO", "CSIRO", "CSIRO"],
        }
    )
    report = build_quality_report(df)
    assert report.is_continuous is False
    assert report.ready_for_modeling is False


def test_calibration_offset_never_silently_zero():
    import numpy as np

    from src.data.errors import CalibrationError
    from src.data_loader import _calibration_offset

    with pytest.raises(CalibrationError):
        _calibration_offset(pd.DataFrame({"Year": [1, 2], "Sea Level": [1.0, 2.0]}))
    no_overlap = pd.DataFrame({"Year": [1, 2], "CSIRO Adjusted Sea Level": [1.0, np.nan],
                               "NOAA Adjusted Sea Level": [np.nan, 2.0]})
    with pytest.raises(CalibrationError):
        _calibration_offset(no_overlap)


def test_quality_report_on_merged_frame_has_unknown_not_zero_offset():
    import math

    df = pd.DataFrame({"Year": [2000, 2001, 2002], "Sea Level": [1.0, 2.0, 3.0], "Data Source": ["CSIRO"] * 3})
    assert math.isnan(build_quality_report(df).calibration_offset)
