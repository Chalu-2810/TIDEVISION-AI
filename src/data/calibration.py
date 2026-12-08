"""CSIRO <-> NOAA calibration with explicit failure modes and sensitivity analysis.

CSIRO (tide-gauge reconstruction, GIA-corrected) and NOAA (satellite altimetry,
no GIA correction) are *different measurement products on different baselines*.
Placing NOAA onto the CSIRO baseline with an additive offset is an assumption,
not a proof of interchangeability. This module therefore

* refuses to calibrate (raises :class:`CalibrationError`) when the overlap is
  missing or too short - it never falls back to a zero offset;
* reports whether the CSIRO-NOAA difference trends over the overlap (which
  would make any constant offset inadequate) and the step left at the splice
  boundary;
* provides a sensitivity table over alternative overlap windows.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

from src import config as C
from src.analytics.statistical import fit_trend
from src.data.errors import CalibrationError

METHOD_MEAN_OVERLAP = "mean_overlap"
METHOD_RECENT_WINDOW = "recent_window"


@dataclass(frozen=True)
class CalibrationResult:
    """Outcome of calibrating NOAA onto the CSIRO baseline."""

    method: str
    window_years: int | None  # None = whole overlap
    offset: float  # inches added to NOAA
    n_overlap_total: int
    n_used: int
    years_used: tuple[int, int]
    offset_std: float  # sample std of (CSIRO - NOAA) over years used
    offset_sem: float
    diff_trend_slope: float  # inches / year over the *whole* overlap
    diff_trend_p_value: float  # autocorrelation-robust (conservative: the larger of HAC and AR(1)-adjusted p) when n >= 8
    boundary_year: int  # last CSIRO year
    boundary_gap: float  # calibrated NOAA - CSIRO in boundary_year (last shared year)
    constant_offset_adequate: bool
    caveats: tuple[str, ...]
    diff_trend_p_ols: float = float("nan")  # classical OLS p-value, reported for comparison only (optimistic under autocorrelation)
    diff_trend_p_method: str = "ols"  # "conservative (HAC / AR(1))" or "ols (too few overlap years for robust inference)"

    def to_dict(self) -> dict:
        d = dict(self.__dict__)
        d["years_used"] = list(self.years_used)
        d["caveats"] = list(self.caveats)
        return d


def overlap_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Rows with both CSIRO and NOAA values, with their difference (CSIRO - NOAA)."""
    for col in (C.YEAR_COLUMN, C.CSIRO_COLUMN, C.NOAA_COLUMN):
        if col not in df.columns:
            raise CalibrationError(f"Cannot calibrate: column {col!r} is missing.")
    both = df.dropna(subset=[C.CSIRO_COLUMN, C.NOAA_COLUMN]).copy()
    both["Difference"] = both[C.CSIRO_COLUMN] - both[C.NOAA_COLUMN]
    return both.sort_values(C.YEAR_COLUMN)


def calibrate(
    df: pd.DataFrame,
    *,
    window_years: int | None = None,
    min_overlap_years: int = C.MIN_OVERLAP_YEARS,
) -> CalibrationResult:
    """Estimate the additive NOAA offset from the CSIRO/NOAA overlap.

    Args:
        df: raw (cleaned) frame with both source columns.
        window_years: use only the most recent ``window_years`` overlap years
            (``None`` = every overlap year, the documented default).
        min_overlap_years: minimum overlap required; below it the call raises.

    Raises:
        CalibrationError: missing columns, overlap shorter than required, or an
            invalid window. A zero offset is never substituted.
    """
    ov = overlap_frame(df)
    n_total = len(ov)
    if n_total < min_overlap_years:
        raise CalibrationError(
            f"Calibration unavailable: {n_total} overlapping year(s), at least {min_overlap_years} required."
        )
    if window_years is not None and not (3 <= window_years <= n_total):
        raise CalibrationError(f"window_years must be between 3 and {n_total}, got {window_years}.")

    used = ov if window_years is None else ov.tail(window_years)
    diff = used["Difference"].to_numpy(dtype=float)
    offset = float(diff.mean())
    std = float(diff.std(ddof=1)) if len(diff) > 1 else float("nan")
    sem = std / np.sqrt(len(diff)) if len(diff) > 1 else float("nan")

    ov_years = ov[C.YEAR_COLUMN].to_numpy(dtype=float)
    ov_diff = ov["Difference"].to_numpy(dtype=float)
    ols = stats.linregress(ov_years, ov_diff)
    if len(ov_years) >= 8:
        # Annual differences are serially correlated, so the classical OLS p-value is optimistic: use the project's
        # conservative rule (larger of Newey-West HAC and AR(1)-effective-n p-values), as everywhere else.
        robust = fit_trend(ov_years, ov_diff)
        trend_slope, trend_p, p_method = float(robust.slope), float(robust.p_conservative), "conservative (HAC / AR(1))"
    else:
        trend_slope, trend_p, p_method = float(ols.slope), float(ols.pvalue), "ols (too few overlap years for robust inference)"
    boundary_year = int(df.loc[df[C.CSIRO_COLUMN].notna(), C.YEAR_COLUMN].max())
    at_boundary = ov[ov[C.YEAR_COLUMN] == boundary_year]
    if at_boundary.empty:
        boundary_gap = float("nan")
    else:
        row = at_boundary.iloc[0]
        boundary_gap = float(row[C.NOAA_COLUMN] + offset - row[C.CSIRO_COLUMN])

    # A perfectly constant difference gives an undefined p-value (zero variance): that is adequate, not a failure.
    adequate = bool(not np.isfinite(trend_p) or trend_p >= C.ALPHA)
    caveats = [
        "CSIRO is GIA-corrected and NOAA is not (EPA documentation); an additive offset aligns baselines "
        "but does not make the products identical.",
    ]
    if not adequate:
        caveats.append(
            f"The CSIRO-NOAA difference trends by {trend_slope:+.3f} {C.UNIT}/yr over the overlap "
            f"(p = {trend_p:.2g}, {p_method}); a single constant offset is therefore not adequate and results "
            "depend on the chosen overlap window."
        )
    if np.isfinite(boundary_gap) and abs(boundary_gap) > C.BOUNDARY_JUMP_WARN:
        caveats.append(
            f"In {boundary_year}, the last year with both sources, calibrated NOAA differs from CSIRO by "
            f"{boundary_gap:+.3f} {C.UNIT}, so the two records are not aligned at the splice."
        )
    return CalibrationResult(
        method=METHOD_MEAN_OVERLAP if window_years is None else METHOD_RECENT_WINDOW,
        window_years=window_years,
        offset=offset,
        n_overlap_total=n_total,
        n_used=len(used),
        years_used=(int(used[C.YEAR_COLUMN].min()), int(used[C.YEAR_COLUMN].max())),
        offset_std=std,
        offset_sem=float(sem),
        diff_trend_slope=trend_slope,
        diff_trend_p_value=trend_p,
        diff_trend_p_ols=float(ols.pvalue),
        diff_trend_p_method=p_method,
        boundary_year=boundary_year,
        boundary_gap=boundary_gap,
        constant_offset_adequate=adequate,
        caveats=tuple(caveats),
    )


def calibration_sensitivity(df: pd.DataFrame, windows: tuple[int | None, ...] | None = None) -> pd.DataFrame:
    """Offset, boundary step and latest-year level under alternative overlap windows."""
    ov = overlap_frame(df)
    if windows is None:
        windows = (None, 15, 10, 5)
    rows = []
    latest_year = int(df.loc[df[C.NOAA_COLUMN].notna(), C.YEAR_COLUMN].max())
    latest_noaa = float(df.loc[df[C.YEAR_COLUMN] == latest_year, C.NOAA_COLUMN].iloc[0])
    for w in windows:
        if w is not None and w > len(ov):
            continue
        res = calibrate(df, window_years=w)
        rows.append({
            "Window": "All overlap years" if w is None else f"Last {w} overlap years",
            "Years used": f"{res.years_used[0]}-{res.years_used[1]}",
            "Offset (in)": res.offset,
            "Offset mismatch in last shared year (in)": res.boundary_gap,
            f"Level {latest_year} (in)": latest_noaa + res.offset,
        })
    return pd.DataFrame(rows)


SPLICE_LABEL = "Assumption-based analytical construction (CSIRO + offset-adjusted NOAA); not a homogeneous measurement series"


def calibration_disclosure(cal: CalibrationResult | None, series: str, *, last_year: int | None = None) -> str:
    """Plain-language disclosure of the selected series, calibration window and offset (shared by dashboard and reports)."""
    if cal is None or series != "spliced":
        return ("Series in use: CSIRO only (1880-2013). No calibration is applied, so no source splice is involved; "
                "the record ends in 2013 and does not include the NOAA satellite-altimetry years.")
    window = "all overlap years" if cal.window_years is None else f"the last {cal.window_years} overlap years"
    ends = f" to {last_year}" if last_year else ""
    adequate = ("The CSIRO-NOAA difference is not constant over the overlap, so a constant offset is only an approximation."
                if not cal.constant_offset_adequate else "No significant trend was detected in the CSIRO-NOAA difference.")
    return (f"Series in use: {SPLICE_LABEL}. NOAA values (1993{ends}) are shifted by +{cal.offset:.3f} in, the mean CSIRO-minus-NOAA "
            f"difference over {window} ({cal.years_used[0]}-{cal.years_used[1]}, n={cal.n_used}; spread of the difference "
            f"{cal.offset_std:.3f} in). {adequate} The CSIRO-NOAA difference trends {cal.diff_trend_slope:+.3f} in/yr over the whole overlap "
            f"(p={cal.diff_trend_p_value:.2g}, {cal.diff_trend_p_method}). Post-2013 levels, trends across 2013 and forecast starting points depend on this choice; "
            "see the calibration sensitivity table (alternative windows and CSIRO-only).")
