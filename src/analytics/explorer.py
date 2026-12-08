"""Pure analytics behind the Historical Explorer page (no Streamlit, no plotting).

Everything here takes the analytical series (units: inches, relative to the CSIRO 1880 baseline) and returns *new*
objects: the input frame is never modified. Existing project calculations are reused, not re-implemented:
``describe_series``, ``decadal_summary``, ``detect_anomalies`` (descriptive) and ``fit_trend`` / ``compare_trends``
(statistical, with serial-correlation-robust inference).

Definitions used by the page (also shown to the user):

* *Net change* = last selected value minus first selected value (two single annual values; noisy, not a rate).
* *Mean annual change* = mean of year-over-year differences inside the selection.
* *Rolling mean* = centred moving average over an odd window; the first and last (window-1)/2 years stay empty
  (no edge padding), and smoothing creates no new observations.
* *Decade* = calendar decade (1990s = 1990-1999). It is *complete* only if all ten calendar years are in the selection.
* *Outlier* = year whose annual change has a robust (median/MAD) z-score beyond a threshold. A statistical flag, not a
  verdict that the measurement is wrong; nothing is removed.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from src import config as C
from src.analytics import descriptive as D
from src.analytics import statistical as S

VIEW_FULL = "full"
VIEW_OBSERVED = "observed"
VIEW_PROCESSED = "processed"
VIEW_LABELS = {
    VIEW_FULL: "Full analytical series (observations + processed NOAA)",
    VIEW_OBSERVED: "CSIRO source observations only",
    VIEW_PROCESSED: "Processed NOAA (offset-adjusted) only",
}
SERIES_TYPE = {C.SOURCE_CSIRO: "Observation (CSIRO)", C.SOURCE_NOAA_CALIBRATED: "Processed (NOAA + calibration offset)"}

MIN_TREND_YEARS = 8
OUTLIER_NOTE = ("An outlier here is a statistical flag on a year-over-year change (robust median/MAD z-score). It is not "
                "automatically a measurement error, and no value has been removed or altered.")
ROLLING_NOTE = ("A rolling mean smooths short-term variation; it creates no new observations. It is centred, so the first and "
                "last (window - 1)/2 years are left empty rather than padded.")
TREND_LIMITS = ("Linear-trend estimate for the selected period. The 95% interval and p-value use the larger of the HAC "
                "(Newey-West) and AR(1) effective-sample standard errors because sea-level residuals are strongly "
                "autocorrelated; ordinary OLS significance would be overstated. The line describes the selected window, "
                "not a physical rate, and it depends on the window chosen.")


class ExplorerError(ValueError):
    """Invalid user selection (bad range, overlapping periods, too few years ...)."""


@dataclass(frozen=True)
class PeriodStats:
    start_year: int
    end_year: int
    n: int
    first_value: float
    last_value: float
    net_change: float
    mean: float
    minimum: float
    minimum_year: int
    maximum: float
    maximum_year: int
    std: float
    mean_annual_change: float


# ---------------------------------------------------------------- selection
def normalise_range(start: int, end: int, first: int, last: int) -> tuple[int, int, list[str]]:
    """Validate a year range against the available record. Out-of-record years are clamped (with a note);
    an inverted range or one wholly outside the record raises :class:`ExplorerError`."""
    try:
        s, e = int(start), int(end)
    except (TypeError, ValueError) as exc:
        raise ExplorerError(f"Years must be whole numbers (got {start!r}, {end!r}).") from exc
    if s > e:
        raise ExplorerError(f"The start year ({s}) is after the end year ({e}).")
    if e < first or s > last:
        raise ExplorerError(f"The period {s}-{e} lies outside the available record ({first}-{last}).")
    notes: list[str] = []
    if s < first:
        notes.append(f"Start year {s} is before the record begins; using {first}.")
        s = first
    if e > last:
        notes.append(f"End year {e} is after the record ends; using {last}.")
        e = last
    return s, e, notes


def apply_view(df: pd.DataFrame, view: str) -> pd.DataFrame:
    """Subset by source (observations / processed). Returns a copy; the input is never modified."""
    if view == VIEW_FULL:
        return df.copy()
    wanted = {VIEW_OBSERVED: C.SOURCE_CSIRO, VIEW_PROCESSED: C.SOURCE_NOAA_CALIBRATED}.get(view)
    if wanted is None:
        raise ExplorerError(f"Unknown series view {view!r}.")
    if C.SOURCE_COLUMN not in df.columns:
        raise ExplorerError("This series has no source column, so it cannot be split into observations and processed values.")
    return df[df[C.SOURCE_COLUMN] == wanted].copy()


def select_period(df: pd.DataFrame, start: int, end: int) -> pd.DataFrame:
    """Rows with start <= Year <= end, sorted by year, as a new frame. May be empty (the caller shows an empty state)."""
    if int(start) > int(end):
        raise ExplorerError(f"The start year ({int(start)}) is after the end year ({int(end)}).")
    out = df[(df[C.YEAR_COLUMN] >= int(start)) & (df[C.YEAR_COLUMN] <= int(end))]
    return out.sort_values(C.YEAR_COLUMN).reset_index(drop=True)


# ---------------------------------------------------------------- KPIs
def period_stats(sel: pd.DataFrame) -> PeriodStats:
    """Eight summary statistics of the selection, via the existing ``describe_series``. Needs at least 2 years."""
    if len(sel) < 2:
        raise ExplorerError("At least 2 years are needed for period statistics.")
    d = D.describe_series(sel)
    return PeriodStats(
        start_year=d["start_year"], end_year=d["end_year"], n=d["n"], first_value=d["first_level"], last_value=d["latest_level"],
        net_change=d["total_change"], mean=d["mean"], minimum=d["min"], minimum_year=d["min_year"], maximum=d["max"],
        maximum_year=d["max_year"], std=d["std"], mean_annual_change=d["mean_annual_change"])


# ---------------------------------------------------------------- smoothing and changes
def rolling_mean(sel: pd.DataFrame, window: int) -> pd.Series:
    """Centred rolling mean over an odd window >= 3; edges are NaN (no padding)."""
    if int(window) != window or window < 3 or window % 2 == 0:
        raise ExplorerError(f"The rolling window must be an odd whole number of years, at least 3 (got {window}).")
    if window > len(sel):
        raise ExplorerError(f"The rolling window ({window}) is longer than the selected period ({len(sel)} years).")
    return sel[C.SEA_LEVEL_COLUMN].rolling(int(window), center=True).mean()


def annual_change_outliers(sel: pd.DataFrame, threshold: float = 3.5) -> pd.DataFrame:
    """Years flagged by the existing robust-z rule (columns Year, Sea Level, Annual Change, Robust Z). Nothing is removed."""
    if len(sel) < 5:
        return pd.DataFrame(columns=[C.YEAR_COLUMN, C.SEA_LEVEL_COLUMN, "Annual Change", "Robust Z"])
    return D.detect_anomalies(sel, threshold)


# ---------------------------------------------------------------- decades
DECADE_COLUMNS = ["Decade", "Years in selection", "Coverage", "Complete decade", "Mean level (in)", "Min (in)", "Max (in)",
                  "Mean annual change (in/yr)", "Change in mean vs previous decade (in)"]


def decadal_table(sel: pd.DataFrame) -> pd.DataFrame:
    """Per-decade summary built on ``decadal_summary``; partial decades are labelled and excluded from decade-to-decade change."""
    if sel.empty:
        return pd.DataFrame(columns=DECADE_COLUMNS)
    base = D.decadal_summary(sel).copy()
    work = sel.copy()
    work["_d"] = (work[C.YEAR_COLUMN] // 10) * 10
    ext = work.groupby("_d")[C.SEA_LEVEL_COLUMN].agg(["min", "max"])
    base["Min (in)"] = base["Decade"].map(ext["min"])
    base["Max (in)"] = base["Decade"].map(ext["max"])
    complete = dict(zip(base["Decade"], base["Complete Decade"], strict=True))
    means = dict(zip(base["Decade"], base["Mean Level (in)"], strict=True))
    changes = []
    for dec, mean in zip(base["Decade"], base["Mean Level (in)"], strict=True):
        prev = dec - 10
        changes.append(mean - means[prev] if complete.get(dec) and complete.get(prev) else float("nan"))
    out = pd.DataFrame({
        "Decade": [f"{int(d)}s" for d in base["Decade"]],
        "Years in selection": base["Years"].astype(int),
        "Coverage": [f"{int(n)} of 10 years" + ("" if n == 10 else " (partial)") for n in base["Years"]],
        "Complete decade": base["Complete Decade"].astype(bool),
        "Mean level (in)": base["Mean Level (in)"], "Min (in)": base["Min (in)"], "Max (in)": base["Max (in)"],
        "Mean annual change (in/yr)": base["Mean Annual Change (in/yr)"],
        "Change in mean vs previous decade (in)": changes,
    })
    return out[DECADE_COLUMNS]


# ---------------------------------------------------------------- trend
def trend_summary(sel: pd.DataFrame) -> dict | None:
    """Linear trend of the selection with conservative inference, or ``None`` if fewer than 8 years (too few for inference)."""
    if len(sel) < MIN_TREND_YEARS:
        return None
    t = S.fit_trend(sel[C.YEAR_COLUMN], sel[C.SEA_LEVEL_COLUMN])
    lo, hi = t.ci_conservative_per_decade
    return {
        "start_year": t.start_year, "end_year": t.end_year, "n": t.n, "n_effective": t.n_effective,
        "slope_per_decade": t.slope_per_decade, "ci_low": lo, "ci_high": hi, "residual_lag1": t.residual_lag1,
        "p_conservative": t.p_conservative, "p_ols": t.p_ols,
        "ols_overstates_significance": bool(t.p_ols < C.ALPHA <= t.p_conservative),
        "method": "OLS slope; interval and p-value from the larger of HAC (Newey-West) and AR(1) effective-n standard errors",
        "limits": TREND_LIMITS, "estimate": t,
    }


# ---------------------------------------------------------------- period comparison
def compare_periods(df: pd.DataFrame, a: tuple[int, int], b: tuple[int, int]) -> dict:
    """Compare two *separate* periods: mean levels, difference, counts and (when each has >= 8 years) rates.

    Overlapping or inverted windows raise :class:`ExplorerError`. A percentage difference of *levels* is deliberately not
    reported (levels are anomalies from an arbitrary baseline); a percentage change of the *rate* is given only if the
    earlier rate is positive.
    """
    (a0, a1), (b0, b1) = (int(a[0]), int(a[1])), (int(b[0]), int(b[1]))
    for lab, (s, e) in (("A", (a0, a1)), ("B", (b0, b1))):
        if s > e:
            raise ExplorerError(f"Period {lab}: the start year ({s}) is after the end year ({e}).")
    if a0 <= b1 and b0 <= a1:
        raise ExplorerError(f"Periods A ({a0}-{a1}) and B ({b0}-{b1}) overlap; choose separate windows.")
    pa, pb = select_period(df, a0, a1), select_period(df, b0, b1)
    for lab, p, (s, e) in (("A", pa, (a0, a1)), ("B", pb, (b0, b1))):
        if len(p) < 2:
            raise ExplorerError(f"Period {lab} ({s}-{e}) has {len(p)} observation(s) in this series; at least 2 are needed.")
    ma, mb = float(pa[C.SEA_LEVEL_COLUMN].mean()), float(pb[C.SEA_LEVEL_COLUMN].mean())
    out: dict = {
        "a": {"start": a0, "end": a1, "n": len(pa), "mean": ma}, "b": {"start": b0, "end": b1, "n": len(pb), "mean": mb},
        "difference_of_means": mb - ma, "pct_difference_of_means": None,
        "pct_reason": "not reported: levels are anomalies relative to an arbitrary baseline, so a percentage of them has no physical meaning",
        "rate_a": None, "rate_b": None, "rate_difference": None, "rate_pct_change": None, "rate_test": None,
    }
    ta, tb = trend_summary(pa), trend_summary(pb)
    if ta and tb:
        out.update(rate_a=ta["slope_per_decade"], rate_b=tb["slope_per_decade"],
                   rate_difference=tb["slope_per_decade"] - ta["slope_per_decade"],
                   rate_pct_change=D.pct_change_in_rate(ta["slope_per_decade"], tb["slope_per_decade"]),
                   rate_test=S.compare_trends(ta["estimate"], tb["estimate"]))
    direction = "higher" if out["difference_of_means"] >= 0 else "lower"
    text = (f"The mean level in {b0}-{b1} is {abs(out['difference_of_means']):.2f} in {direction} than in {a0}-{a1} "
            f"({len(pb)} vs {len(pa)} annual values). Levels are relative to the CSIRO 1880 baseline, so this mostly reflects "
            "the long-term rise between the two windows.")
    if out["rate_difference"] is not None:
        rt = out["rate_test"]
        text += (f" Estimated rates: {out['rate_a']:+.2f} in/decade in A, {out['rate_b']:+.2f} in/decade in B (difference "
                 f"{out['rate_difference']:+.2f}; approximate z = {rt['z']:.1f} using conservative standard errors).")
    else:
        text += " A rate comparison needs at least 8 years in each period."
    out["interpretation"] = text + " These are descriptive comparisons; they do not establish a cause."
    return out


# ---------------------------------------------------------------- table and export
def explorer_table(sel: pd.DataFrame, window: int | None = None) -> pd.DataFrame:
    """The documented columns only, sorted by year: no internal or intermediate columns are exposed."""
    out = pd.DataFrame({C.YEAR_COLUMN: sel[C.YEAR_COLUMN].astype(int).to_numpy()})
    out["Sea level (in)"] = sel[C.SEA_LEVEL_COLUMN].to_numpy(dtype=float)
    if C.SOURCE_COLUMN in sel.columns:
        out["Data source"] = sel[C.SOURCE_COLUMN].to_numpy()
        out["Series type"] = [SERIES_TYPE.get(s, "Derived") for s in sel[C.SOURCE_COLUMN]]
    out["Annual change (in)"] = sel[C.SEA_LEVEL_COLUMN].diff().to_numpy(dtype=float)
    if window is not None and window <= len(sel):
        out[f"{int(window)}-yr rolling mean (in)"] = rolling_mean(sel, window).to_numpy(dtype=float)
    return out.sort_values(C.YEAR_COLUMN, kind="stable").reset_index(drop=True)


def to_csv_bytes(table: pd.DataFrame) -> bytes:
    """UTF-8 CSV with units in the column names; missing values are empty cells (never filled or zeroed)."""
    return table.to_csv(index=False, na_rep="", lineterminator="\n").encode("utf-8")


def csv_filename(start: int, end: int, view: str) -> str:
    return f"tidevision_sea_level_{view}_{int(start)}-{int(end)}.csv"


def has_enough_for_trend(n_years: int) -> bool:
    return bool(np.isfinite(n_years) and n_years >= MIN_TREND_YEARS)
