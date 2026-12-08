"""Centralised validation for the raw and analytical sea-level datasets.

Validation never mutates data and never raises for data problems by itself:
it returns a :class:`ValidationReport` listing every finding with a severity.
Callers decide what to do (``report.raise_if_failed()`` converts blocking
errors into :class:`~src.data.errors.ValidationError`).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src import config as C
from src.data.errors import ValidationError
from src.data.schema import KNOWN_COLUMNS, REQUIRED_COLUMNS, VALUE_COLUMNS

ERROR, WARNING, INFO = "error", "warning", "info"


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    severity: str
    message: str
    count: int = 0


@dataclass
class ValidationReport:
    """All findings of one validation run."""

    subject: str
    issues: list[ValidationIssue] = field(default_factory=list)
    checks_run: list[str] = field(default_factory=list)

    def add(self, code: str, severity: str, message: str, count: int = 0) -> None:
        self.issues.append(ValidationIssue(code, severity, message, count))

    @property
    def errors(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == ERROR]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == WARNING]

    @property
    def ok(self) -> bool:
        return not self.errors

    @property
    def status(self) -> str:
        if self.errors:
            return "FAILED"
        return "PASSED WITH WARNINGS" if self.warnings else "PASSED"

    def codes(self) -> set[str]:
        return {i.code for i in self.issues}

    def raise_if_failed(self) -> None:
        if self.errors:
            joined = "; ".join(f"{i.code}: {i.message}" for i in self.errors)
            raise ValidationError(f"{self.subject} validation failed - {joined}")

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame(
            [(i.severity, i.code, i.message, i.count) for i in self.issues],
            columns=["severity", "code", "message", "count"],
        )

    def to_dict(self) -> dict:
        return {
            "subject": self.subject,
            "status": self.status,
            "checks_run": list(self.checks_run),
            "issues": [i.__dict__ for i in self.issues],
        }


def _numeric_view(series: pd.Series) -> tuple[pd.Series, int]:
    """Return a numeric copy and the number of non-null entries that were not numeric."""
    numeric = pd.to_numeric(series, errors="coerce")
    bad = int((series.notna() & numeric.isna()).sum())
    return numeric.astype(float), bad


def validate_raw(
    df: pd.DataFrame,
    *,
    min_observations: int = C.MIN_OBSERVATIONS,
    min_overlap_years: int = C.MIN_OVERLAP_YEARS,
) -> ValidationReport:
    """Validate the raw EPA file (schema, types, ranges, duplicates, ordering, units, overlap)."""
    rep = ValidationReport("raw dataset")

    rep.checks_run.append("required_columns")
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        rep.add("missing_columns", ERROR, f"Missing required column(s): {missing}", len(missing))
        return rep
    if df.empty:
        rep.add("empty_dataset", ERROR, "Dataset has no rows.")
        return rep

    rep.checks_run.append("unexpected_columns")
    extra = [c for c in df.columns if c not in KNOWN_COLUMNS]
    if extra:
        rep.add("unexpected_columns", WARNING, f"Unexpected column(s) ignored: {extra}", len(extra))

    # ---- Year column ---------------------------------------------------
    rep.checks_run += ["year_type", "year_duplicates", "year_order", "year_gaps"]
    year, bad_year = _numeric_view(df[C.YEAR_COLUMN])
    if bad_year or year.isna().any():
        n = int(year.isna().sum())
        rep.add("invalid_year", ERROR, f"{n} Year value(s) are missing or non-numeric.", n)
        return rep
    if np.isinf(year).any() or (year % 1 != 0).any() or (year < 1000).any() or (year > 3000).any():
        rep.add("invalid_year", ERROR, "Year values must be finite integers between 1000 and 3000.")
        return rep
    dup = int(year.duplicated().sum())
    if dup:
        rep.add("duplicate_years", ERROR, f"{dup} duplicate year(s).", dup)
    if not year.is_monotonic_increasing:
        rep.add("not_chronological", ERROR, "Years are not in increasing chronological order.")
    steps = year.sort_values().diff().dropna()
    gaps = int((steps > 1).sum())
    if gaps:
        rep.add("year_gaps", WARNING, f"{gaps} gap(s) in the annual timeline.", gaps)

    # ---- Value columns ---------------------------------------------------
    numeric: dict[str, pd.Series] = {}
    for col in VALUE_COLUMNS + [C.LOWER_BOUND_COLUMN, C.UPPER_BOUND_COLUMN]:
        if col not in df.columns:
            continue
        rep.checks_run.append(f"values:{col}")
        values, bad = _numeric_view(df[col])
        if bad:
            rep.add("non_numeric", ERROR, f"{col}: {bad} non-numeric entr(y/ies).", bad)
        n_inf = int(np.isinf(values).sum())
        if n_inf:
            rep.add("infinite_values", ERROR, f"{col}: {n_inf} infinite value(s).", n_inf)
            values = values.replace([np.inf, -np.inf], np.nan)
        lo, hi = C.PLAUSIBLE_LEVEL_RANGE
        n_out = int(((values < lo) | (values > hi)).sum())
        if n_out:
            rep.add("implausible_values", ERROR, f"{col}: {n_out} value(s) outside [{lo}, {hi}] {C.UNIT}.", n_out)
        numeric[col] = values

    csiro = numeric.get(C.CSIRO_COLUMN)
    noaa = numeric.get(C.NOAA_COLUMN)
    if csiro is not None and csiro.notna().sum() == 0:
        rep.add("empty_primary_series", ERROR, f"{C.CSIRO_COLUMN} has no valid values.")
    if noaa is None or noaa.notna().sum() == 0:
        rep.add("no_secondary_series", WARNING, f"{C.NOAA_COLUMN} is absent or empty; calibration is unavailable.")

    # ---- Sample size & overlap ------------------------------------------
    rep.checks_run += ["sample_size", "overlap"]
    any_value = pd.concat([s.notna() for s in (csiro, noaa) if s is not None], axis=1).any(axis=1)
    if int(any_value.sum()) < min_observations:
        rep.add("insufficient_observations", ERROR,
                f"Only {int(any_value.sum())} observation(s); at least {min_observations} required.")
    if csiro is not None and noaa is not None:
        n_overlap = int((csiro.notna() & noaa.notna()).sum())
        if n_overlap < min_overlap_years:
            rep.add("insufficient_overlap", WARNING,
                    f"CSIRO/NOAA overlap has {n_overlap} year(s); {min_overlap_years} required to calibrate.", n_overlap)

    # ---- Annual change & unit heuristics ---------------------------------
    rep.checks_run += ["annual_change", "unit_heuristic"]
    order = year.sort_values().index
    for ser in (csiro, noaa):
        if ser is None or ser.notna().sum() < 3:
            continue
        series = ser.loc[order].dropna()
        diffs = series.diff().abs().dropna()
        n_jump = int((diffs > C.MAX_ABS_ANNUAL_CHANGE).sum())
        if n_jump:
            rep.add("large_annual_change", WARNING,
                    f"{ser.name}: {n_jump} year-over-year change(s) larger than {C.MAX_ABS_ANNUAL_CHANGE} {C.UNIT}.", n_jump)
        if len(diffs) and not (0.005 <= float(diffs.median()) <= 1.5):
            rep.add("possible_unit_mismatch", WARNING,
                    f"{ser.name}: median annual step {diffs.median():.3f} is atypical for {C.UNIT}; "
                    "check the measurement unit.")

    # ---- CSIRO error bounds -----------------------------------------------
    if csiro is not None and C.LOWER_BOUND_COLUMN in numeric and C.UPPER_BOUND_COLUMN in numeric:
        rep.checks_run.append("error_bounds")
        lower, upper = numeric[C.LOWER_BOUND_COLUMN], numeric[C.UPPER_BOUND_COLUMN]
        viol = int(((lower > csiro) | (upper < csiro)).sum())
        if viol:
            rep.add("error_bound_violation", WARNING, f"{viol} row(s) where the value lies outside its error bounds.", viol)

    # ---- Information about missingness ----------------------------------
    rep.checks_run.append("missing_values")
    for col, values in numeric.items():
        n_missing = int(values.isna().sum())
        if n_missing:
            rep.add("missing_values", INFO, f"{col}: {n_missing} missing value(s) (retained, not imputed).", n_missing)
    return rep


def validate_analytical(df: pd.DataFrame, *, min_observations: int = C.MIN_OBSERVATIONS) -> ValidationReport:
    """Validate the spliced analytical series used for modelling."""
    rep = ValidationReport("analytical dataset")
    needed = [C.YEAR_COLUMN, C.SEA_LEVEL_COLUMN]
    missing = [c for c in needed if c not in df.columns]
    rep.checks_run.append("required_columns")
    if missing:
        rep.add("missing_columns", ERROR, f"Missing required column(s): {missing}", len(missing))
        return rep
    if df.empty:
        rep.add("empty_dataset", ERROR, "Analytical dataset has no rows.")
        return rep

    rep.checks_run += ["finite_values", "continuity", "ordering", "sample_size", "boundary"]
    levels = pd.to_numeric(df[C.SEA_LEVEL_COLUMN], errors="coerce")
    n_nan = int(levels.isna().sum())
    if n_nan:
        rep.add("missing_values", ERROR, f"{n_nan} missing {C.SEA_LEVEL_COLUMN} value(s).", n_nan)
    if np.isinf(levels.to_numpy(dtype=float, na_value=np.nan)).any():
        rep.add("infinite_values", ERROR, "Infinite values in the analytical series.")
    years = df[C.YEAR_COLUMN].astype(int)
    if years.duplicated().any():
        rep.add("duplicate_years", ERROR, f"{int(years.duplicated().sum())} duplicate year(s).")
    if not years.is_monotonic_increasing:
        rep.add("not_chronological", ERROR, "Years are not in increasing order.")
    gaps = int((years.diff().dropna() != 1).sum())
    if gaps:
        rep.add("year_gaps", ERROR, f"{gaps} gap(s) in the annual timeline; models assume annual spacing.", gaps)
    if len(df) < min_observations:
        rep.add("insufficient_observations", ERROR, f"{len(df)} observation(s); {min_observations} required.")

    if C.SOURCE_COLUMN in df.columns:
        src = df[C.SOURCE_COLUMN]
        switch = src.ne(src.shift()).to_numpy(copy=True)
        switch[0] = False
        for idx in np.flatnonzero(switch):
            step = float(levels.iloc[idx] - levels.iloc[idx - 1])
            sev = WARNING if abs(step) > C.BOUNDARY_JUMP_WARN else INFO
            rep.add("source_boundary_step", sev,
                    f"Step of {step:+.3f} {C.UNIT} between {int(years.iloc[idx - 1])} ({src.iloc[idx - 1]}) "
                    f"and {int(years.iloc[idx])} ({src.iloc[idx]}); typical annual change is "
                    f"{float(levels.diff().abs().median()):.3f} {C.UNIT}.")
    return rep
