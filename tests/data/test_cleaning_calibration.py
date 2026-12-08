import numpy as np
import pandas as pd
import pytest

from src import config as C
from src.data import calibration as cal
from src.data.cleaning import clean_raw
from src.data.errors import CalibrationError, ValidationError
from src.data.transformation import SERIES_CSIRO_ONLY, SERIES_SPLICED, build_analytical_series


def synth(offset=0.5, trend=0.0, n_overlap=15):
    years = np.arange(1980, 2020)
    csiro = 0.1 * (years - 1980.0)
    csiro[years > 2009] = np.nan
    noaa = np.full(len(years), np.nan)
    ov = (years >= 2010 - n_overlap) & (years <= 2019)
    base = 0.1 * (years - 1980.0) - offset
    noaa[ov] = base[ov] - trend * (years[ov] - 2000)
    csiro_full = 0.1 * (years - 1980.0)
    csiro = np.where(years <= 2009, csiro_full, np.nan)
    return pd.DataFrame({"Year": years, C.CSIRO_COLUMN: csiro, C.NOAA_COLUMN: noaa})


# ---- cleaning ---------------------------------------------------------
def test_clean_sorts_and_logs_and_does_not_mutate():
    df = synth().iloc[::-1].reset_index(drop=True)
    before = df.copy()
    out, log = clean_raw(df)
    pd.testing.assert_frame_equal(df, before)
    assert out["Year"].is_monotonic_increasing
    assert any(s.name == "sort_chronologically" and s.rows_affected > 0 for s in log.steps)


def test_clean_duplicate_years_error_by_default():
    df = pd.concat([synth(), synth().iloc[[3]]], ignore_index=True)
    with pytest.raises(ValidationError):
        clean_raw(df)


def test_clean_keep_last_is_logged():
    df = pd.concat([synth(), synth().iloc[[3]]], ignore_index=True)
    out, log = clean_raw(df, duplicate_years="keep_last")
    assert len(out) == len(synth())
    assert any(s.name == "drop_duplicate_years" and s.rows_affected == 1 for s in log.steps)


def test_clean_never_drops_rows_with_missing_values():
    out, _ = clean_raw(synth())
    assert len(out) == len(synth())


# ---- calibration ------------------------------------------------------
def test_known_offset_recovered_exactly():
    res = cal.calibrate(synth(offset=0.5))
    assert res.offset == pytest.approx(0.5)
    assert res.constant_offset_adequate
    assert res.boundary_gap == pytest.approx(0.0, abs=1e-9)


def test_trending_difference_detected():
    res = cal.calibrate(synth(offset=0.5, trend=0.05))
    assert not res.constant_offset_adequate
    assert res.diff_trend_slope == pytest.approx(0.05, abs=1e-9)
    assert any("not adequate" in c for c in res.caveats)


def test_insufficient_overlap_raises_never_zero():
    with pytest.raises(CalibrationError):
        cal.calibrate(synth(n_overlap=4))


def test_missing_noaa_column_raises():
    with pytest.raises(CalibrationError):
        cal.calibrate(synth().drop(columns=[C.NOAA_COLUMN]))


def test_invalid_window_raises():
    with pytest.raises(CalibrationError):
        cal.calibrate(synth(), window_years=2)
    with pytest.raises(CalibrationError):
        cal.calibrate(synth(n_overlap=12), window_years=50)


def test_window_changes_offset_when_difference_trends():
    df = synth(trend=0.05)
    assert cal.calibrate(df, window_years=5).offset != pytest.approx(cal.calibrate(df).offset)


def test_real_data_calibration_values(real_raw):
    res = cal.calibrate(real_raw)
    assert res.n_overlap_total == 21 and res.years_used == (1993, 2013)
    assert res.offset == pytest.approx(0.1693, abs=1e-3)
    assert res.boundary_gap == pytest.approx(-0.158, abs=2e-3)
    assert res.diff_trend_slope == pytest.approx(0.0369, abs=1e-3)
    assert not res.constant_offset_adequate


def test_sensitivity_table(real_raw):
    t = cal.calibration_sensitivity(real_raw)
    assert len(t) == 4 and t["Offset (in)"].is_monotonic_increasing


# ---- transformation ---------------------------------------------------
def test_splice_uses_data_derived_boundary_and_offset():
    raw = synth(offset=0.5)
    out = build_analytical_series(raw, cal.calibrate(raw))
    assert out[C.SEA_LEVEL_COLUMN].notna().all()
    assert (out[out["Year"] <= 2009][C.SOURCE_COLUMN] == C.SOURCE_CSIRO).all()
    assert (out[out["Year"] > 2009][C.SOURCE_COLUMN] == C.SOURCE_NOAA_CALIBRATED).all()
    assert np.allclose(np.diff(out[C.SEA_LEVEL_COLUMN]), 0.1)  # seamless because offset is exact


def test_spliced_requires_calibration():
    with pytest.raises(Exception, match="calibrated"):
        build_analytical_series(synth(), None)


def test_gap_after_boundary_raises():
    raw = synth()
    raw.loc[raw["Year"] == 2015, C.NOAA_COLUMN] = np.nan
    with pytest.raises(Exception, match="refusing"):
        build_analytical_series(raw, cal.calibrate(raw))


def test_csiro_only_series(real_raw):
    out = build_analytical_series(real_raw, None, series=SERIES_CSIRO_ONLY)
    assert len(out) == 134 and out["Year"].max() == 2013


def test_unknown_series_rejected(real_raw):
    with pytest.raises(ValueError):
        build_analytical_series(real_raw, None, series="nope")


def test_real_splice_shape(real_raw):
    out = build_analytical_series(real_raw, cal.calibrate(real_raw), series=SERIES_SPLICED)
    assert len(out) == 144 and out["Year"].is_monotonic_increasing


def test_calibration_disclosure_states_window_offset_and_assumption():
    import pandas as pd

    from src import config as C
    from src.data.calibration import calibrate, calibration_disclosure

    cal = calibrate(pd.read_csv(C.RAW_DATA_PATH), window_years=10)
    text = calibration_disclosure(cal, "spliced", last_year=2023)
    assert "Assumption-based" in text and "not a homogeneous" in text
    assert f"{cal.offset:.3f}" in text and "last 10 overlap years" in text
    assert "CSIRO only" in calibration_disclosure(None, "csiro_only")
