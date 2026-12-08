"""Forecast intervals from *empirical out-of-sample errors*, plus honest coverage back-tests.

Three different things are kept apart throughout the app:

* parameter confidence interval - uncertainty of an estimated coefficient;
* classical OLS prediction interval - assumes independent errors (optimistic for this series);
* empirical prediction interval - quantiles of real rolling-origin forecast errors at the same
  horizon; this is the interval the app shows by default. It reflects *statistical* forecast
  error on this record only, not physical or scenario uncertainty.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src import config as C
from src.models.regression import PolynomialRegression

MIN_ERRORS = 20


def empirical_offsets(errors, level: float = C.CONFIDENCE_LEVEL) -> tuple[float, float]:
    """Quantiles (q_lo, q_hi) of signed errors; interval = [pred - q_hi, pred - q_lo]."""
    e = np.asarray(errors, dtype=float)
    if len(e) < MIN_ERRORS:
        raise ValueError(f"Need at least {MIN_ERRORS} out-of-sample errors; got {len(e)}.")
    tail = (1.0 - level) / 2.0
    return float(np.quantile(e, tail)), float(np.quantile(e, 1.0 - tail))


def interval_from_errors(point, errors, level: float = C.CONFIDENCE_LEVEL) -> tuple[np.ndarray, np.ndarray]:
    q_lo, q_hi = empirical_offsets(errors, level)
    p = np.asarray(point, dtype=float)
    return p - q_hi, p - q_lo


def intervals_for_horizons(error_table: pd.DataFrame, model: str, horizons, point, train_end_year: int,
                           level: float = C.CONFIDENCE_LEVEL):
    """Empirical interval per horizon using only errors observable at ``train_end_year``.

    Returns ``(lower, upper, n_used)``; entries are NaN where fewer than MIN_ERRORS errors exist.
    """
    lower, upper, counts = [], [], []
    sub = error_table[(error_table["model"] == model) & (error_table["target_year"] <= train_end_year)]
    for h, p in zip(horizons, point, strict=True):
        e = sub[sub["horizon"] == h]["error"].to_numpy()
        counts.append(len(e))
        if len(e) < MIN_ERRORS:
            lower.append(np.nan)
            upper.append(np.nan)
        else:
            lo, hi = interval_from_errors(p, e, level)
            lower.append(float(lo))
            upper.append(float(hi))
    return np.array(lower), np.array(upper), np.array(counts)


def backtest_empirical_coverage(error_table: pd.DataFrame, model: str, horizon: int,
                                level: float = C.CONFIDENCE_LEVEL) -> dict:
    """Realised coverage of the empirical interval, built only from errors known at each origin."""
    sub = error_table[(error_table["model"] == model) & (error_table["horizon"] == horizon)].sort_values("origin_year")
    hits, widths = [], []
    for row in sub.itertuples(index=False):
        prior = sub[sub["target_year"] <= row.origin_year]["error"].to_numpy()
        if len(prior) < MIN_ERRORS:
            continue
        lo, hi = empirical_offsets(prior, level)
        lower, upper = row.predicted - hi, row.predicted - lo
        hits.append(lower <= row.actual <= upper)
        widths.append(upper - lower)
    return {"n": len(hits), "coverage": float(np.mean(hits)) if hits else float("nan"),
            "mean_width": float(np.mean(widths)) if widths else float("nan"), "nominal": level}


def backtest_ols_coverage(years, values, horizon: int, *, degree: int = 1, min_train: int = C.MIN_TRAIN_YEARS,
                          level: float = C.CONFIDENCE_LEVEL) -> dict:
    """Realised coverage of the classical OLS prediction interval at one horizon (optimistic baseline)."""
    x = np.asarray(years, dtype=float)
    y = np.asarray(values, dtype=float)
    hits, widths = [], []
    for i in range(min_train - 1, len(x) - horizon):
        m = PolynomialRegression(degree).fit(x[: i + 1], y[: i + 1])
        lo, hi = m.analytic_interval([x[i] + horizon], level)
        hits.append(bool(lo[0] <= y[i + horizon] <= hi[0]))
        widths.append(float(hi[0] - lo[0]))
    return {"n": len(hits), "coverage": float(np.mean(hits)) if hits else float("nan"),
            "mean_width": float(np.mean(widths)) if widths else float("nan"), "nominal": level}
