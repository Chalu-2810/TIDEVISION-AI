"""Period trends, rolling rates, and recent-versus-earlier comparisons."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src import config as C
from src.analytics.statistical import TrendEstimate, compare_trends, fit_trend


def _slice(df: pd.DataFrame, start: int | None, end: int | None) -> pd.DataFrame:
    out = df
    if start is not None:
        out = out[out[C.YEAR_COLUMN] >= start]
    if end is not None:
        out = out[out[C.YEAR_COLUMN] <= end]
    return out


def trend_for_period(df: pd.DataFrame, start: int | None = None, end: int | None = None) -> TrendEstimate:
    part = _slice(df, start, end)
    return fit_trend(part[C.YEAR_COLUMN], part[C.SEA_LEVEL_COLUMN])


def standard_period_table(df: pd.DataFrame) -> pd.DataFrame:
    """Trend (in/decade, conservative 95 % CI) for informative sub-periods that fit inside the data."""
    first, last = int(df[C.YEAR_COLUMN].min()), int(df[C.YEAR_COLUMN].max())
    mid = 1950
    periods = [("Full record", first, last), (f"{first}-{mid - 1}", first, mid - 1),
               (f"{mid}-{last}", mid, last), (f"{C.RECENT_START_YEAR}-{last}", C.RECENT_START_YEAR, last),
               (f"{last - 29}-{last}", last - 29, last)]
    rows = []
    for label, a, b in periods:
        if a < first or b > last or b - a < 12:
            continue
        t = trend_for_period(df, a, b)
        rows.append({
            "Period": label, "Years": t.n, "Trend (in/decade)": t.slope_per_decade,
            "95% CI low": t.ci_conservative_per_decade[0], "95% CI high": t.ci_conservative_per_decade[1],
            "p (conservative)": t.p_conservative, "p (OLS, optimistic)": t.p_ols, "R2": t.r_squared,
            "Residual lag-1 r": t.residual_lag1, "Effective n": t.n_effective,
        })
    return pd.DataFrame(rows)


def rolling_trend(df: pd.DataFrame, window: int = 30) -> pd.DataFrame:
    """Linear trend (in/decade) in every ``window``-year span, labelled by its end year."""
    n = len(df)
    if window < 10 or window > n:
        raise ValueError(f"window must be between 10 and {n}")
    years = df[C.YEAR_COLUMN].to_numpy(float)
    y = df[C.SEA_LEVEL_COLUMN].to_numpy(float)
    rows = []
    for end in range(window, n + 1):
        xs, ys = years[end - window:end], y[end - window:end]
        slope = float(np.polyfit(xs - xs.mean(), ys, 1)[0])
        rows.append({"End Year": int(xs[-1]), "Trend (in/decade)": slope * 10.0})
    return pd.DataFrame(rows)


def recent_vs_earlier(df: pd.DataFrame, split_year: int = C.RECENT_START_YEAR) -> dict:
    """Compare the trend after ``split_year`` with the trend before it (disjoint periods)."""
    first, last = int(df[C.YEAR_COLUMN].min()), int(df[C.YEAR_COLUMN].max())
    if not (first + 15 < split_year < last - 8):
        raise ValueError(f"split_year {split_year} leaves too little data on one side ({first}-{last}).")
    earlier = trend_for_period(df, first, split_year - 1)
    recent = trend_for_period(df, split_year, last)
    return {"earlier": earlier, "recent": recent, "comparison": compare_trends(earlier, recent)}
