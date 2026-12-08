import numpy as np
import pandas as pd
import pytest

from src import config as C
from src.data.errors import ValidationError
from src.data.validation import validate_analytical, validate_raw


def make_raw(n=60):
    years = np.arange(1950, 1950 + n)
    csiro = 0.1 * (years - 1950)
    noaa = np.full(n, np.nan)
    noaa[-20:] = csiro[-20:] - 0.3
    csiro = csiro.astype(float)
    csiro[-5:] = np.nan
    return pd.DataFrame({"Year": years, C.CSIRO_COLUMN: csiro, C.NOAA_COLUMN: noaa})


def test_valid_dataset_passes():
    rep = validate_raw(make_raw())
    assert rep.ok and rep.status in {"PASSED", "PASSED WITH WARNINGS"}


def test_real_dataset_passes(real_raw):
    assert validate_raw(real_raw).ok


def test_missing_required_column():
    rep = validate_raw(make_raw().drop(columns=[C.CSIRO_COLUMN]))
    assert "missing_columns" in rep.codes() and not rep.ok


def test_empty_dataset():
    assert "empty_dataset" in validate_raw(make_raw().iloc[0:0]).codes()


def test_non_numeric_values_flagged_not_coerced():
    df = make_raw().astype({C.CSIRO_COLUMN: object})
    df.loc[3, C.CSIRO_COLUMN] = "abc"
    assert "non_numeric" in validate_raw(df).codes()


def test_duplicate_years_error():
    df = pd.concat([make_raw(), make_raw().iloc[[5]]], ignore_index=True)
    assert "duplicate_years" in validate_raw(df).codes()


def test_not_chronological():
    df = make_raw().iloc[::-1].reset_index(drop=True)
    assert "not_chronological" in validate_raw(df).codes()


def test_infinite_values():
    df = make_raw()
    df.loc[2, C.CSIRO_COLUMN] = np.inf
    assert "infinite_values" in validate_raw(df).codes()


def test_implausible_values():
    df = make_raw()
    df.loc[2, C.CSIRO_COLUMN] = 500.0
    assert "implausible_values" in validate_raw(df).codes()


def test_invalid_year():
    df = make_raw().astype({"Year": object})
    df.loc[0, "Year"] = "nineteen"
    assert "invalid_year" in validate_raw(df).codes()


def test_year_gap_warning():
    df = make_raw().drop(index=[10, 11]).reset_index(drop=True)
    assert "year_gaps" in validate_raw(df).codes()


def test_insufficient_observations():
    assert "insufficient_observations" in validate_raw(make_raw(10)).codes()


def test_insufficient_overlap_is_warning_not_error():
    df = make_raw()
    df[C.NOAA_COLUMN] = np.nan
    df.loc[df.index[-4:], C.NOAA_COLUMN] = 1.0
    rep = validate_raw(df)
    assert "insufficient_overlap" in rep.codes() and rep.ok


def test_unit_mismatch_heuristic():
    df = make_raw()
    df[C.CSIRO_COLUMN] = df[C.CSIRO_COLUMN] * 2000  # millimetre-scale steps
    df[C.NOAA_COLUMN] = np.nan
    assert "possible_unit_mismatch" in validate_raw(df).codes()


def test_error_bound_violation():
    df = make_raw()
    df[C.LOWER_BOUND_COLUMN] = df[C.CSIRO_COLUMN] - 0.5
    df[C.UPPER_BOUND_COLUMN] = df[C.CSIRO_COLUMN] + 0.5
    df.loc[3, C.LOWER_BOUND_COLUMN] = df.loc[3, C.CSIRO_COLUMN] + 1
    assert "error_bound_violation" in validate_raw(df).codes()


def test_unexpected_column_warning():
    df = make_raw()
    df["Extra"] = 1
    assert "unexpected_columns" in validate_raw(df).codes()


def test_raise_if_failed():
    with pytest.raises(ValidationError):
        validate_raw(make_raw().iloc[0:0]).raise_if_failed()


def test_analytical_gap_is_error():
    df = pd.DataFrame({"Year": [*range(1900, 1940), *range(1942, 1960)], C.SEA_LEVEL_COLUMN: 1.0})
    assert "year_gaps" in validate_analytical(df).codes()


def test_analytical_nan_is_error():
    df = pd.DataFrame({"Year": range(1900, 1950), C.SEA_LEVEL_COLUMN: 1.0})
    df.loc[4, C.SEA_LEVEL_COLUMN] = np.nan
    assert "missing_values" in validate_analytical(df).codes()
