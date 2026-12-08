"""Build the analytical (spliced) series from the cleaned raw data."""

from __future__ import annotations

import pandas as pd

from src import config as C
from src.data.calibration import CalibrationResult
from src.data.errors import DataLoadError

SERIES_SPLICED = "spliced"  # CSIRO then calibrated NOAA
SERIES_CSIRO_ONLY = "csiro_only"  # no calibration needed


def build_analytical_series(
    raw: pd.DataFrame,
    calibration: CalibrationResult | None,
    *,
    series: str = SERIES_SPLICED,
) -> pd.DataFrame:
    """Return the modelling dataset with ``Sea Level`` and ``Data Source`` columns.

    The splice year is derived from the data (last year with a CSIRO value),
    not hard-coded. All raw columns are retained next to the new ones.

    Raises:
        DataLoadError: a spliced series was requested without calibration, or
            the NOAA record does not cover every year after the splice year.
    """
    out = raw.copy()
    csiro = out[C.CSIRO_COLUMN]

    if series == SERIES_CSIRO_ONLY:
        out = out[csiro.notna()].copy()
        out[C.SEA_LEVEL_COLUMN] = out[C.CSIRO_COLUMN]
        out[C.SOURCE_COLUMN] = C.SOURCE_CSIRO
        return out.reset_index(drop=True)
    if series != SERIES_SPLICED:
        raise ValueError(f"Unknown series {series!r}")
    if calibration is None:
        raise DataLoadError("A calibrated NOAA offset is required to build the spliced series.")

    boundary = int(out.loc[csiro.notna(), C.YEAR_COLUMN].max())
    is_csiro = out[C.YEAR_COLUMN] <= boundary
    calibrated = out[C.NOAA_COLUMN] + calibration.offset
    out[C.SEA_LEVEL_COLUMN] = csiro.where(is_csiro, calibrated)
    out[C.SOURCE_COLUMN] = [C.SOURCE_CSIRO if flag else C.SOURCE_NOAA_CALIBRATED for flag in is_csiro]
    missing = out[C.SEA_LEVEL_COLUMN].isna()
    if missing.any():
        years = out.loc[missing, C.YEAR_COLUMN].tolist()
        raise DataLoadError(f"No CSIRO or NOAA value for year(s) {years}; refusing to fill them.")
    return out.reset_index(drop=True)
