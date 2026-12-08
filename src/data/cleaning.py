"""Transparent, deterministic cleaning with a machine-readable log.

Only operations that cannot change a measurement are applied: header
whitespace stripping, chronological sorting, and integer casting of Year.
Rows are never dropped and values are never imputed; duplicate years raise
(or, if explicitly requested, keep the last row and log how many were removed).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from src import config as C
from src.data.errors import ValidationError


@dataclass(frozen=True)
class CleaningStep:
    name: str
    purpose: str
    method: str
    rows_affected: int


@dataclass
class CleaningLog:
    steps: list[CleaningStep] = field(default_factory=list)

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame([s.__dict__ for s in self.steps], columns=["name", "purpose", "method", "rows_affected"])

    def to_list(self) -> list[dict]:
        return [s.__dict__ for s in self.steps]


def clean_raw(df: pd.DataFrame, *, duplicate_years: str = "error") -> tuple[pd.DataFrame, CleaningLog]:
    """Return ``(cleaned_copy, log)``; the input frame is never modified.

    Args:
        duplicate_years: ``"error"`` (default) raises on duplicated years;
            ``"keep_last"`` keeps the last row per year and logs the removals.
    """
    if duplicate_years not in {"error", "keep_last"}:
        raise ValueError("duplicate_years must be 'error' or 'keep_last'")
    log = CleaningLog()
    out = df.copy()

    stripped = {c: c.strip() for c in out.columns if c != c.strip()}
    out = out.rename(columns=stripped)
    log.steps.append(CleaningStep("strip_column_names", "Avoid lookup failures caused by stray whitespace.",
                                  "str.strip on header names", len(stripped)))

    if C.YEAR_COLUMN in out.columns:
        year = pd.to_numeric(out[C.YEAR_COLUMN], errors="coerce")
        if year.notna().all() and (year % 1 == 0).all():
            changed = int(out[C.YEAR_COLUMN].dtype != "int64")
            out[C.YEAR_COLUMN] = year.astype("int64")
            log.steps.append(CleaningStep("cast_year_to_int", "Year is an integer calendar year.",
                                          "astype(int64) after verifying all values are integral", len(out) * changed))

        n_dup = int(out[C.YEAR_COLUMN].duplicated().sum())
        if n_dup and duplicate_years == "error":
            raise ValidationError(f"{n_dup} duplicate year(s) found; refusing to discard observations silently.")
        if n_dup:
            out = out.drop_duplicates(subset=C.YEAR_COLUMN, keep="last")
            log.steps.append(CleaningStep("drop_duplicate_years", "One observation per year.",
                                          "keep last row for each duplicated Year (explicit opt-in)", n_dup))

        unsorted = int((out[C.YEAR_COLUMN].diff().dropna() < 0).sum())
        out = out.sort_values(C.YEAR_COLUMN, kind="mergesort").reset_index(drop=True)
        log.steps.append(CleaningStep("sort_chronologically", "Time-series methods require chronological order.",
                                      "stable sort by Year", unsorted))
    return out, log
