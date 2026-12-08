"""Descriptive analytics for the analytical sea-level series (units: inches)."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from src import config as C


def _require(df: pd.DataFrame) -> None:
    for col in (C.YEAR_COLUMN, C.SEA_LEVEL_COLUMN):
        if col not in df.columns:
            raise ValueError(f"Missing column {col!r}")
    if df.empty:
        raise ValueError("Empty dataset")


def annual_changes(df: pd.DataFrame) -> pd.DataFrame:
    """Year-over-year change in inches (first year has no change)."""
    _require(df)
    out = df[[C.YEAR_COLUMN, C.SEA_LEVEL_COLUMN]].copy()
    out["Annual Change"] = out[C.SEA_LEVEL_COLUMN].diff()
    return out


def describe_series(df: pd.DataFrame) -> dict:
    """Summary statistics computed from the data (nothing hard-coded).

    Percentage change of the *level* is deliberately not reported: the series
    is an anomaly relative to an arbitrary baseline year, so a percentage of it
    is not physically meaningful (see :func:`pct_change_in_rate` instead).
    """
    _require(df)
    y = df[C.SEA_LEVEL_COLUMN].astype(float)
    yr = df[C.YEAR_COLUMN].astype(int)
    q1, q3 = float(y.quantile(0.25)), float(y.quantile(0.75))
    chg = y.diff().dropna()
    return {
        "n": int(len(y)),
        "start_year": int(yr.min()), "end_year": int(yr.max()),
        "mean": float(y.mean()), "median": float(y.median()), "std": float(y.std(ddof=1)),
        "min": float(y.min()), "min_year": int(yr[y.idxmin()]),
        "max": float(y.max()), "max_year": int(yr[y.idxmax()]),
        "range": float(y.max() - y.min()),
        "q1": q1, "q3": q3, "iqr": q3 - q1,
        "missing": int(y.isna().sum()), "duplicate_years": int(yr.duplicated().sum()),
        "first_level": float(y.iloc[0]), "latest_level": float(y.iloc[-1]),
        "total_change": float(y.iloc[-1] - y.iloc[0]),
        "mean_annual_change": float(chg.mean()), "std_annual_change": float(chg.std(ddof=1)),
        "skew_annual_change": float(stats.skew(chg)) if chg.std() > 1e-9 else float("nan"),
        "kurtosis_annual_change": float(stats.kurtosis(chg)) if chg.std() > 1e-9 else float("nan"),
    }


def pct_change_in_rate(rate_before: float, rate_after: float) -> float | None:
    """Percent change of a rate; ``None`` when the reference rate is ~0 or negative."""
    if not np.isfinite(rate_before) or rate_before <= 1e-9:
        return None
    return float((rate_after - rate_before) / rate_before * 100.0)


def decadal_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Per-decade mean level, mean annual change, and completeness."""
    _require(df)
    work = annual_changes(df)
    work["Decade"] = (work[C.YEAR_COLUMN] // 10) * 10
    g = work.groupby("Decade")
    out = pd.DataFrame({
        "Years": g[C.YEAR_COLUMN].count(),
        "Mean Level (in)": g[C.SEA_LEVEL_COLUMN].mean(),
        "Mean Annual Change (in/yr)": g["Annual Change"].mean(),
        "Std Annual Change (in)": g["Annual Change"].std(),
    }).reset_index()
    out["Complete Decade"] = out["Years"] == 10
    return out


def rolling_statistics(df: pd.DataFrame, window: int = C.ROLLING_WINDOW_DEFAULT, *, centered: bool = True) -> pd.DataFrame:
    """Rolling mean of the level and rolling std of annual changes."""
    _require(df)
    if window < 2 or window > len(df):
        raise ValueError(f"window must be between 2 and {len(df)}")
    out = annual_changes(df)
    out["Rolling Mean"] = out[C.SEA_LEVEL_COLUMN].rolling(window, center=centered).mean()
    out["Rolling Std (annual change)"] = out["Annual Change"].rolling(window, center=centered).std()
    return out


def detect_anomalies(df: pd.DataFrame, threshold: float = 3.5) -> pd.DataFrame:
    """Years whose annual change is an outlier by robust (median/MAD) z-score."""
    work = annual_changes(df).dropna()
    chg = work["Annual Change"].to_numpy(float)
    med = float(np.median(chg))
    mad = float(np.median(np.abs(chg - med)))
    if mad == 0:
        work["Robust Z"] = 0.0
    else:
        work["Robust Z"] = 0.6745 * (chg - med) / mad
    return work[work["Robust Z"].abs() > threshold].reset_index(drop=True)


def distribution_bins(values: np.ndarray, bins: int = 15) -> pd.DataFrame:
    counts, edges = np.histogram(np.asarray(values, dtype=float), bins=bins)
    return pd.DataFrame({"left": edges[:-1], "right": edges[1:], "count": counts})
