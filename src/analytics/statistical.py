"""Regression-based statistics with autocorrelation-robust inference.

Annual sea-level series are strongly serially correlated (the audit measured a
lag-1 residual autocorrelation of ~0.9 around a straight line), so ordinary
OLS standard errors and p-values are far too optimistic. Every trend estimate
here is therefore reported with both classical (OLS) and Newey-West (HAC)
standard errors; the HAC values are the ones to trust for inference.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

from src import config as C


def newey_west_lags(n: int) -> int:
    """Andrews/Newey-West rule-of-thumb bandwidth: floor(4 (n/100)^(2/9))."""
    return max(1, int(np.floor(4.0 * (n / 100.0) ** (2.0 / 9.0))))


def ols_hac(X: np.ndarray, y: np.ndarray, lags: int | None = None):
    """OLS with classical and Newey-West (Bartlett kernel) covariance matrices.

    Returns:
        ``(beta, cov_ols, cov_hac, residuals, lags_used)``
    """
    n, k = X.shape
    if n <= k:
        raise ValueError(f"Need more observations ({n}) than parameters ({k}).")
    xtx_inv = np.linalg.inv(X.T @ X)
    beta = xtx_inv @ X.T @ y
    resid = y - X @ beta
    s2 = float(resid @ resid) / (n - k)
    cov_ols = s2 * xtx_inv
    lag_used = newey_west_lags(n) if lags is None else int(lags)
    lag_used = min(lag_used, n - 2)
    u = X * resid[:, None]
    s_mat = u.T @ u
    for lag in range(1, lag_used + 1):
        weight = 1.0 - lag / (lag_used + 1.0)
        gamma = u[lag:].T @ u[:-lag]
        s_mat += weight * (gamma + gamma.T)
    cov_hac = (n / (n - k)) * xtx_inv @ s_mat @ xtx_inv
    return beta, cov_ols, cov_hac, resid, lag_used


def lag1_autocorrelation(x: np.ndarray) -> float:
    x = np.asarray(x, dtype=float)
    if len(x) < 3 or np.allclose(x, x[0]):
        return float("nan")
    x = x - x.mean()
    denom = float(x @ x)
    return float(x[1:] @ x[:-1] / denom) if denom > 0 else float("nan")


def effective_sample_size(resid: np.ndarray) -> float:
    """AR(1) effective sample size n (1 - r) / (1 + r); n if r <= 0."""
    n = len(resid)
    r = lag1_autocorrelation(resid)
    if not np.isfinite(r) or r <= 0:
        return float(n)
    return float(n * (1 - r) / (1 + r))


@dataclass(frozen=True)
class TrendEstimate:
    """Linear trend of a series over one period (units: inches per year)."""

    start_year: int
    end_year: int
    n: int
    slope: float
    se_ols: float
    se_hac: float
    ci_ols: tuple[float, float]
    ci_hac: tuple[float, float]
    p_ols: float
    p_hac: float
    se_ar1: float  # OLS se inflated for AR(1) residual autocorrelation (effective n)
    ci_ar1: tuple[float, float]
    p_ar1: float
    r_squared: float
    residual_lag1: float
    n_effective: float
    hac_lags: int
    level: float

    @property
    def se_conservative(self) -> float:
        return max(self.se_hac, self.se_ar1)

    @property
    def ci_conservative(self) -> tuple[float, float]:
        """Wider of the HAC and AR(1)-adjusted intervals (the one to quote)."""
        return (min(self.ci_hac[0], self.ci_ar1[0]), max(self.ci_hac[1], self.ci_ar1[1]))

    @property
    def ci_conservative_per_decade(self) -> tuple[float, float]:
        lo, hi = self.ci_conservative
        return (lo * 10.0, hi * 10.0)

    @property
    def p_conservative(self) -> float:
        return max(self.p_hac, self.p_ar1)

    @property
    def slope_per_decade(self) -> float:
        return self.slope * 10.0

    @property
    def slope_mm_per_year(self) -> float:
        return self.slope * C.INCH_TO_MM

    @property
    def ci_hac_per_decade(self) -> tuple[float, float]:
        return (self.ci_hac[0] * 10.0, self.ci_hac[1] * 10.0)

    def to_dict(self) -> dict:
        return {**self.__dict__, "slope_per_decade": self.slope_per_decade,
                "slope_mm_per_year": self.slope_mm_per_year}


def fit_trend(years, values, *, level: float = C.CONFIDENCE_LEVEL, hac_lags: int | None = None) -> TrendEstimate:
    """Linear trend with OLS and HAC inference. Needs at least 8 observations."""
    x = np.asarray(years, dtype=float)
    y = np.asarray(values, dtype=float)
    if len(x) != len(y):
        raise ValueError("years and values must have the same length")
    if len(x) < 8:
        raise ValueError(f"At least 8 observations are required for a trend; got {len(x)}.")
    if not (np.isfinite(x).all() and np.isfinite(y).all()):
        raise ValueError("Non-finite values passed to fit_trend.")
    if np.allclose(x, x[0]):
        raise ValueError("Years are constant; trend is undefined.")
    z = x - x.mean()
    X = np.column_stack([np.ones_like(z), z])
    beta, cov_ols, cov_hac, resid, lags = ols_hac(X, y, hac_lags)
    n = len(x)
    df_resid = n - 2
    tcrit = float(stats.t.ppf(0.5 + level / 2.0, df_resid))
    se_ols, se_hac = float(np.sqrt(cov_ols[1, 1])), float(np.sqrt(cov_hac[1, 1]))
    slope = float(beta[1])
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1.0 - float(resid @ resid) / ss_tot if ss_tot > 0 else float("nan")

    def pval(se: float, df: float = df_resid) -> float:
        if se <= 0:
            return 0.0 if slope != 0 else 1.0
        return float(2 * stats.t.sf(abs(slope / se), df))

    n_eff = min(max(effective_sample_size(resid), 3.0), float(n))
    se_ar1 = se_ols * float(np.sqrt(n / n_eff))
    df_ar1 = max(n_eff - 2.0, 1.0)
    tcrit_ar1 = float(stats.t.ppf(0.5 + level / 2.0, df_ar1))

    return TrendEstimate(
        start_year=int(x.min()), end_year=int(x.max()), n=n, slope=slope,
        se_ols=se_ols, se_hac=se_hac,
        ci_ols=(slope - tcrit * se_ols, slope + tcrit * se_ols),
        ci_hac=(slope - tcrit * se_hac, slope + tcrit * se_hac),
        p_ols=pval(se_ols), p_hac=pval(se_hac),
        se_ar1=se_ar1, ci_ar1=(slope - tcrit_ar1 * se_ar1, slope + tcrit_ar1 * se_ar1), p_ar1=pval(se_ar1, df_ar1),
        r_squared=r2, residual_lag1=lag1_autocorrelation(resid), n_effective=effective_sample_size(resid),
        hac_lags=lags, level=level,
    )


@dataclass(frozen=True)
class AccelerationEstimate:
    """Quadratic-term analysis. ``acceleration`` = 2 x quadratic coefficient (in/yr^2)."""

    n: int
    acceleration: float
    se_hac: float
    ci_hac: tuple[float, float]
    p_hac: float
    p_ols: float
    p_ar1: float
    ci_ar1: tuple[float, float]
    rate_at_start: float  # in/yr
    rate_at_end: float
    hac_lags: int

    @property
    def p_conservative(self) -> float:
        return max(self.p_hac, self.p_ar1)

    @property
    def ci_conservative(self) -> tuple[float, float]:
        return (min(self.ci_hac[0], self.ci_ar1[0]), max(self.ci_hac[1], self.ci_ar1[1]))

    @property
    def significant(self) -> bool:
        """Statistical (not physical) significance under the more conservative of HAC and AR(1) inference."""
        return bool(self.p_conservative < C.ALPHA)


def fit_acceleration(years, values, *, level: float = C.CONFIDENCE_LEVEL) -> AccelerationEstimate:
    """Fit y = a + b z + c z^2 (z = centred year) and test c with HAC errors."""
    x = np.asarray(years, dtype=float)
    y = np.asarray(values, dtype=float)
    if len(x) < 15:
        raise ValueError(f"At least 15 observations are required for an acceleration fit; got {len(x)}.")
    z = x - x.mean()
    X = np.column_stack([np.ones_like(z), z, z**2])
    beta, cov_ols, cov_hac, resid, lags = ols_hac(X, y)
    n = len(x)
    c = float(beta[2])
    n_eff = min(max(effective_sample_size(resid), 4.0), float(n))
    df_ar1 = max(n_eff - 3.0, 1.0)
    se_a = float(np.sqrt(cov_ols[2, 2])) * float(np.sqrt(n / n_eff))
    tcrit_a = float(stats.t.ppf(0.5 + level / 2.0, df_ar1))
    se_h, se_o = float(np.sqrt(cov_hac[2, 2])), float(np.sqrt(cov_ols[2, 2]))
    tcrit = float(stats.t.ppf(0.5 + level / 2.0, n - 3))
    p = lambda se: float(2 * stats.t.sf(abs(c / se), n - 3)) if se > 0 else 1.0  # noqa: E731
    rate = lambda zz: float(beta[1] + 2 * c * zz)  # noqa: E731
    return AccelerationEstimate(
        n=n, acceleration=2 * c, se_hac=2 * se_h,
        ci_hac=(2 * (c - tcrit * se_h), 2 * (c + tcrit * se_h)),
        p_hac=p(se_h), p_ols=p(se_o),
        p_ar1=float(2 * stats.t.sf(abs(c / se_a), df_ar1)) if se_a > 0 else 1.0,
        ci_ar1=(2 * (c - tcrit_a * se_a), 2 * (c + tcrit_a * se_a)),
        rate_at_start=rate(float(z.min())), rate_at_end=rate(float(z.max())), hac_lags=lags,
    )


def compare_trends(a: TrendEstimate, b: TrendEstimate) -> dict:
    """Z-test of slope(b) - slope(a) for two *disjoint* periods using the conservative standard errors."""
    diff = b.slope - a.slope
    se = float(np.hypot(a.se_conservative, b.se_conservative))
    z = diff / se if se > 0 else float("nan")
    return {"difference": diff, "se": se, "z": z, "p_value": float(2 * stats.norm.sf(abs(z))) if np.isfinite(z) else float("nan")}


def theil_sen(years, values, level: float = C.CONFIDENCE_LEVEL) -> dict:
    """Robust Theil-Sen slope (inches/year) with a confidence interval."""
    res = stats.theilslopes(np.asarray(values, dtype=float), np.asarray(years, dtype=float), alpha=level)
    return {"slope": float(res.slope), "ci": (float(res.low_slope), float(res.high_slope))}


def source_agreement(raw: pd.DataFrame) -> dict:
    """How well do CSIRO and NOAA agree where both exist?

    Level correlation is trivially high for any two trending series, so the
    informative statistic is the correlation of year-to-year *changes*.
    """
    both = raw.dropna(subset=[C.CSIRO_COLUMN, C.NOAA_COLUMN]).sort_values(C.YEAR_COLUMN)
    if len(both) < 8:
        raise ValueError(f"Overlap has only {len(both)} year(s); at least 8 needed for an agreement analysis.")
    cs, no = both[C.CSIRO_COLUMN].to_numpy(float), both[C.NOAA_COLUMN].to_numpy(float)
    d_cs, d_no = np.diff(cs), np.diff(no)
    diff = cs - no
    t_cs = fit_trend(both[C.YEAR_COLUMN], cs)
    t_no = fit_trend(both[C.YEAR_COLUMN], no)
    t_diff = fit_trend(both[C.YEAR_COLUMN], diff)
    return {
        "n_overlap": len(both),
        "years": (int(both[C.YEAR_COLUMN].min()), int(both[C.YEAR_COLUMN].max())),
        "level_correlation": float(np.corrcoef(cs, no)[0, 1]),
        "change_correlation": float(np.corrcoef(d_cs, d_no)[0, 1]),
        "difference_mean": float(diff.mean()),
        "difference_std": float(diff.std(ddof=1)),
        "rmse_after_offset": float(np.sqrt(np.mean((diff - diff.mean()) ** 2))),
        "trend_csiro": t_cs, "trend_noaa": t_no, "trend_difference": t_diff,
    }


def block_bootstrap_slope(years, values, *, block_length: int | None = None, n_boot: int = 4000, seed: int = 20260101,
                          level: float = C.CONFIDENCE_LEVEL) -> dict:
    """Residual circular-block bootstrap for a linear trend (sensitivity check for serially dependent data).

    The line is fitted by OLS; its residuals (rescaled by sqrt(n/(n-2)) because OLS residuals understate the error variance) are resampled in circular blocks of ``block_length`` consecutive years
    (preserving short-range dependence) and added back to the fitted line; the slope is re-estimated each time.
    Returns the slope, a percentile interval, and a two-sided p-value for slope = 0 (distribution of the centred
    bootstrap slope; ``(count + 1) / (n_boot + 1)`` so it is never exactly zero). Deterministic for a given ``seed``.

    Limits: blocks shorter than the dependence length leave residual autocorrelation unrepresented, so the interval can
    still be too narrow for strongly persistent series and short samples; vary ``block_length`` to see the sensitivity.
    """
    x = np.asarray(years, dtype=float)
    y = np.asarray(values, dtype=float)
    n = len(x)
    if n != len(y):
        raise ValueError("years and values must have the same length")
    if n < 8:
        raise ValueError(f"At least 8 observations are required; got {n}.")
    if not (np.isfinite(x).all() and np.isfinite(y).all()):
        raise ValueError("Non-finite values passed to block_bootstrap_slope.")
    if np.allclose(x, x[0]):
        raise ValueError("Years are constant; trend is undefined.")
    block = int(block_length) if block_length is not None else max(2, int(np.ceil(n ** (1 / 3))))
    if not 1 <= block <= n:
        raise ValueError(f"block_length must be between 1 and {n}, got {block}.")
    z = x - x.mean()
    slope = float((z @ (y - y.mean())) / (z @ z))
    fitted = y.mean() + slope * z
    resid = y - fitted
    resid = (resid - resid.mean()) * np.sqrt(n / (n - 2))  # leverage correction: OLS residuals understate the error variance
    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(n_boot, n_blocks))  # circular blocks: every residual is equally likely to be drawn
    idx = ((starts[:, :, None] + np.arange(block)[None, None, :]) % n).reshape(n_boot, -1)[:, :n]
    y_star = fitted[None, :] + resid[idx]
    slopes = ((y_star - y_star.mean(axis=1, keepdims=True)) @ z) / (z @ z)
    alpha = 1.0 - level
    lo, hi = np.quantile(slopes, [alpha / 2, 1 - alpha / 2])
    count = int(np.sum(np.abs(slopes - slope) >= abs(slope)))
    return {"slope": slope, "ci": (float(lo), float(hi)), "p_value": (count + 1) / (n_boot + 1),
            "block_length": block, "n_boot": n_boot, "seed": seed, "n": n}
