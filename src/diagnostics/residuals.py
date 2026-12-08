"""Residual and forecast-error diagnostics, with plain-language interpretation derived from the numbers."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

from src import config as C
from src.analytics.statistical import effective_sample_size


def acf(x, nlags: int = 20) -> np.ndarray:
    """Sample autocorrelation function for lags 0..nlags."""
    v = np.asarray(x, dtype=float)
    v = v - v.mean()
    denom = float(v @ v)
    nlags = min(nlags, len(v) - 1)
    if denom == 0:
        return np.r_[1.0, np.full(nlags, np.nan)]
    return np.array([1.0] + [float(v[k:] @ v[:-k]) / denom for k in range(1, nlags + 1)])


def durbin_watson(resid) -> float:
    r = np.asarray(resid, dtype=float)
    denom = float(r @ r)
    return float(np.sum(np.diff(r) ** 2) / denom) if denom > 0 else float("nan")


def ljung_box(resid, lags: int = 10) -> tuple[float, float]:
    """Ljung-Box Q statistic and p-value (df = lags)."""
    r = np.asarray(resid, dtype=float)
    n = len(r)
    lags = min(lags, n - 2)
    rho = acf(r, lags)[1:]
    q = float(n * (n + 2) * np.sum(rho**2 / (n - np.arange(1, lags + 1))))
    return q, float(stats.chi2.sf(q, lags))


def breusch_pagan(resid, years) -> tuple[float, float]:
    """Breusch-Pagan LM test of heteroscedasticity against time (LM = n R^2 of e^2 on year)."""
    e2 = np.asarray(resid, dtype=float) ** 2
    t = np.asarray(years, dtype=float)
    if np.allclose(e2, e2[0]):
        return float("nan"), float("nan")
    X = np.column_stack([np.ones_like(t), t - t.mean()])
    beta, *_ = np.linalg.lstsq(X, e2, rcond=None)
    fitted = X @ beta
    sst = float(((e2 - e2.mean()) ** 2).sum())
    r2 = 1.0 - float(((e2 - fitted) ** 2).sum()) / sst if sst > 0 else 0.0
    lm = len(e2) * r2
    return float(lm), float(stats.chi2.sf(lm, 1))


@dataclass(frozen=True)
class ResidualDiagnostics:
    n: int
    mean: float
    std: float
    durbin_watson: float
    lag1: float
    ljung_box_stat: float
    ljung_box_p: float
    ljung_box_lags: int
    jarque_bera_stat: float
    jarque_bera_p: float
    skew: float
    excess_kurtosis: float
    breusch_pagan_stat: float
    breusch_pagan_p: float
    n_effective: float
    acf_values: tuple[float, ...]


def residual_diagnostics(years, resid, lags: int = 10) -> ResidualDiagnostics:
    r = np.asarray(resid, dtype=float)
    if len(r) < 15:
        raise ValueError(f"At least 15 residuals are required; got {len(r)}.")
    lb_stat, lb_p = ljung_box(r, lags)
    jb = stats.jarque_bera(r)
    bp_stat, bp_p = breusch_pagan(r, years)
    a = acf(r, 20)
    return ResidualDiagnostics(
        n=len(r), mean=float(r.mean()), std=float(r.std(ddof=1)), durbin_watson=durbin_watson(r),
        lag1=float(a[1]), ljung_box_stat=lb_stat, ljung_box_p=lb_p, ljung_box_lags=min(lags, len(r) - 2),
        jarque_bera_stat=float(jb.statistic), jarque_bera_p=float(jb.pvalue), skew=float(stats.skew(r)),
        excess_kurtosis=float(stats.kurtosis(r)), breusch_pagan_stat=bp_stat, breusch_pagan_p=bp_p,
        n_effective=effective_sample_size(r), acf_values=tuple(float(v) for v in a),
    )


def interpret(d: ResidualDiagnostics, alpha: float = C.ALPHA) -> list[str]:
    """Plain-language findings, each derived from a computed statistic."""
    out: list[str] = []
    if d.ljung_box_p < alpha:
        out.append(f"Residuals are serially correlated (Ljung-Box p = {d.ljung_box_p:.2g}, lag-1 r = {d.lag1:.2f}, "
                   f"Durbin-Watson = {d.durbin_watson:.2f}). Classical standard errors, p-values and prediction "
                   f"intervals assume independence and are overstated; the {d.n} residuals carry roughly "
                   f"{d.n_effective:.0f} independent observations' worth of information.")
    else:
        out.append(f"No significant residual autocorrelation was detected (Ljung-Box p = {d.ljung_box_p:.2g}).")
    if d.jarque_bera_p < alpha:
        out.append(f"Residuals depart from normality (Jarque-Bera p = {d.jarque_bera_p:.2g}; skew {d.skew:+.2f}, "
                   f"excess kurtosis {d.excess_kurtosis:+.2f}); normal-theory intervals may be mis-calibrated.")
    else:
        out.append(f"No significant departure from normality was detected (Jarque-Bera p = {d.jarque_bera_p:.2g}).")
    if np.isfinite(d.breusch_pagan_p):
        if d.breusch_pagan_p < alpha:
            out.append(f"Residual variance changes over time (Breusch-Pagan p = {d.breusch_pagan_p:.2g}); "
                       "a single constant error scale is not appropriate.")
        else:
            out.append(f"No significant change of residual variance over time (Breusch-Pagan p = {d.breusch_pagan_p:.2g}).")
    return out


def error_over_time(errors: pd.DataFrame, model: str, horizon: int, window: int = 10) -> pd.DataFrame:
    """Out-of-sample forecast errors by target year with a rolling mean absolute error."""
    sub = errors[(errors["model"] == model) & (errors["horizon"] == horizon)].sort_values("target_year").copy()
    sub["abs_error"] = sub["error"].abs()
    sub["rolling_mae"] = sub["abs_error"].rolling(window, min_periods=max(3, window // 2)).mean()
    return sub[["target_year", "actual", "predicted", "error", "abs_error", "rolling_mae"]].reset_index(drop=True)


def error_by_horizon(errors: pd.DataFrame, model: str) -> pd.DataFrame:
    sub = errors[errors["model"] == model]
    g = sub.groupby("horizon")["error"]
    return pd.DataFrame({"n": g.count(), "bias": g.mean(), "rmse": g.apply(lambda e: float(np.sqrt(np.mean(e**2)))),
                         "mae": g.apply(lambda e: float(np.mean(np.abs(e))))}).reset_index()
