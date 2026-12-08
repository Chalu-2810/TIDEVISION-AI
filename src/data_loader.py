"""Data loading and validation for the EPA/CSIRO/NOAA sea level dataset.

The source file combines two historical reconstructions:
    - CSIRO Adjusted Sea Level: tide-gauge based, covers 1880-2013.
    - NOAA Adjusted Sea Level: satellite-altimeter based, covers 1993-2023.

CSIRO and NOAA use different baselines, so they cannot simply be
concatenated end-to-end: doing so introduces a visible ~0.2 inch
discontinuity at the 2013/2014 boundary (verified against this dataset —
see `build_continuous_series`). Both series overlap for 1993-2013, which
this module uses to calibrate NOAA onto CSIRO's frame before splicing,
producing a single continuous `Sea Level` column (1880-2023) used
throughout the analytics pipeline.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.data.errors import CalibrationError, DataLoadError

logger = logging.getLogger(__name__)

# Single source of truth for column names used across src/ and app.py.
# Defined here (not duplicated as string literals) so a schema change
# only needs to happen in one place.
YEAR_COLUMN = "Year"
CSIRO_COLUMN = "CSIRO Adjusted Sea Level"
NOAA_COLUMN = "NOAA Adjusted Sea Level"
SEA_LEVEL_COLUMN = "Sea Level"
SOURCE_COLUMN = "Data Source"

# The last year with CSIRO coverage; NOAA (calibrated) is used from the
# following year onward. Centralized here so it isn't a magic number
# scattered through analysis/visualization code.
CSIRO_LAST_YEAR = 2013

SOURCE_CSIRO = "CSIRO"
SOURCE_NOAA_CALIBRATED = "NOAA (calibrated)"

REQUIRED_COLUMNS = [YEAR_COLUMN, CSIRO_COLUMN]
DEFAULT_DATA_PATH = Path(__file__).resolve().parent.parent / "epa-sea-level.csv"


@dataclass(frozen=True)
class DataQualityReport:
    """Summary of data quality checks run against the continuous dataset."""

    total_observations: int
    csiro_observations: int
    noaa_observations: int
    missing_values: int
    duplicate_rows: int
    year_range: tuple[int, int]
    is_continuous: bool
    calibration_offset: float

    @property
    def ready_for_modeling(self) -> bool:
        """True if the dataset has no gaps, no dupes, and no missing values."""
        return self.is_continuous and self.duplicate_rows == 0 and self.missing_values == 0

    def as_markdown(self) -> str:
        """Render the report as a short markdown bullet list."""
        ready = "Yes" if self.ready_for_modeling else "No — see checks above"
        return (
            f"- **Total observations:** {self.total_observations}\n"
            f"- **CSIRO observations:** {self.csiro_observations} "
            f"({self.year_range[0]}\u2013{CSIRO_LAST_YEAR})\n"
            f"- **NOAA observations (calibrated):** {self.noaa_observations} "
            f"({CSIRO_LAST_YEAR + 1}\u2013{self.year_range[1]})\n"
            f"- **Calibration offset applied:** {self.calibration_offset:+.3f} in "
            f"(mean CSIRO\u2212NOAA over the 1993\u2013{CSIRO_LAST_YEAR} overlap)\n"
            f"- **Missing values:** {self.missing_values}\n"
            f"- **Duplicate rows:** {self.duplicate_rows}\n"
            f"- **Continuous timeline:** {'Yes' if self.is_continuous else 'No'}\n"
            f"- **Ready for modeling:** {ready}\n"
        )


def load_sea_level_data(path: str | Path = DEFAULT_DATA_PATH) -> pd.DataFrame:
    """Load and validate the raw EPA/CSIRO/NOAA sea level dataset.

    Args:
        path: Path to the epa-sea-level.csv file.

    Returns:
        A validated DataFrame with the raw CSIRO/NOAA columns (not yet
        merged into the continuous series — see `build_continuous_series`).

    Raises:
        DataLoadError: If the file is missing, empty, or does not
            contain the expected columns.
    """
    path = Path(path)
    if not path.exists():
        raise DataLoadError(f"Data file not found: {path}")

    try:
        df = pd.read_csv(path)
    except pd.errors.EmptyDataError as exc:
        raise DataLoadError(f"Data file is empty: {path}") from exc
    except Exception as exc:  # noqa: BLE001 - surface as a domain error
        raise DataLoadError(f"Failed to parse {path}: {exc}") from exc

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise DataLoadError(f"Missing required column(s): {missing}")

    if df.empty:
        raise DataLoadError(f"Data file has no rows: {path}")

    logger.info("Loaded %d rows from %s", len(df), path)
    return df


def _calibration_offset(df: pd.DataFrame) -> float:
    """Mean (CSIRO - NOAA) over years where both series have a value.

    This offset corrects for the different baselines CSIRO (tide-gauge)
    and NOAA (satellite altimetry) use. Without it, splicing the two
    series produces a visible jump at the boundary year — verified
    against this dataset: a naive splice creates a ~0.2 inch discontinuity.
    The mean offset aligns the overlap *on average* only; see src.data.calibration
    for the trend/sensitivity caveats.

    Raises:
        CalibrationError: if either raw column is absent or there is no
            overlap. A zero offset is never substituted silently.
    """
    if CSIRO_COLUMN not in df.columns or NOAA_COLUMN not in df.columns:
        raise CalibrationError("Raw CSIRO/NOAA columns not present; cannot compute a calibration offset.")
    overlap = df.dropna(subset=[CSIRO_COLUMN, NOAA_COLUMN])
    if overlap.empty:
        raise CalibrationError("No CSIRO/NOAA overlap years found; cannot compute a calibration offset.")
    return float((overlap[CSIRO_COLUMN] - overlap[NOAA_COLUMN]).mean())


def build_continuous_series(df: pd.DataFrame) -> pd.DataFrame:
    """Build a single continuous Sea Level column spanning the full record.

    CSIRO is used through `CSIRO_LAST_YEAR` (2013); NOAA, calibrated onto
    CSIRO's baseline via the mean overlap-period offset, is used from the
    following year onward. This is the canonical dataset used everywhere
    else in the analytics pipeline — no other module should read
    `CSIRO_COLUMN` or `NOAA_COLUMN` directly.

    Args:
        df: Raw DataFrame as returned by `load_sea_level_data`.

    Returns:
        A copy of `df` with two new columns: `SEA_LEVEL_COLUMN` (the
        merged, continuous series) and `SOURCE_COLUMN` (which source each
        row came from, for transparency in the Data Quality tab).
    """
    offset = _calibration_offset(df)
    result = df.copy()

    is_csiro_era = result[YEAR_COLUMN] <= CSIRO_LAST_YEAR
    calibrated_noaa = result[NOAA_COLUMN] + offset

    result[SEA_LEVEL_COLUMN] = result[CSIRO_COLUMN].where(is_csiro_era, calibrated_noaa)
    result[SOURCE_COLUMN] = pd.Series(
        [SOURCE_CSIRO if is_csiro else SOURCE_NOAA_CALIBRATED for is_csiro in is_csiro_era],
        index=result.index,
    )

    n_missing = int(result[SEA_LEVEL_COLUMN].isna().sum())
    if n_missing:
        # Should not happen with the current dataset, but fail loudly
        # rather than silently modeling a series with gaps.
        raise DataLoadError(
            f"{n_missing} row(s) have no CSIRO or NOAA value and could not "
            "be filled into the continuous Sea Level series."
        )

    logger.info(
        "Built continuous Sea Level series: %d CSIRO rows, %d NOAA (calibrated) "
        "rows, offset=%.3f in",
        int(is_csiro_era.sum()),
        int((~is_csiro_era).sum()),
        offset,
    )
    return result


def clean_for_regression(df: pd.DataFrame) -> pd.DataFrame:
    """Legacy helper: drop rows missing CSIRO (kept for backward compatibility).

    Superseded by `build_continuous_series`, which fills 2014+ with
    calibrated NOAA instead of dropping those rows. This function is kept
    for anyone who specifically wants the pure, unmerged CSIRO-only series
    (e.g. to reproduce the original 1880-2013-only analysis).
    """
    return df.dropna(subset=[YEAR_COLUMN, CSIRO_COLUMN]).reset_index(drop=True)


def build_quality_report(df: pd.DataFrame) -> DataQualityReport:
    """Run data-quality checks against the continuous (merged) dataset.

    Args:
        df: The continuous DataFrame as returned by `build_continuous_series`.
    """
    years = df[YEAR_COLUMN]
    expected_years = set(range(int(years.min()), int(years.max()) + 1))
    is_continuous = expected_years == set(years.astype(int))

    source_counts = df[SOURCE_COLUMN].value_counts() if SOURCE_COLUMN in df.columns else {}

    try:
        offset = _calibration_offset(df)
    except CalibrationError:
        offset = float("nan")  # merged-only frame: offset is unknown, not zero

    return DataQualityReport(
        total_observations=len(df),
        csiro_observations=int(source_counts.get(SOURCE_CSIRO, 0)),
        noaa_observations=int(source_counts.get(SOURCE_NOAA_CALIBRATED, 0)),
        missing_values=int(df[SEA_LEVEL_COLUMN].isna().sum())
        if SEA_LEVEL_COLUMN in df.columns
        else int(df[CSIRO_COLUMN].isna().sum()),
        duplicate_rows=int(years.duplicated().sum()),
        year_range=(int(years.min()), int(years.max())),
        is_continuous=is_continuous,
        calibration_offset=offset,
    )
