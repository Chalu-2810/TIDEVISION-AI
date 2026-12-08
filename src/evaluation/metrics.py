"""Forecast accuracy metrics (inputs are arrays of actual and predicted values)."""

from __future__ import annotations

import numpy as np


def _pair(y_true, y_pred) -> tuple[np.ndarray, np.ndarray]:
    a, b = np.asarray(y_true, dtype=float), np.asarray(y_pred, dtype=float)
    if a.shape != b.shape:
        raise ValueError("y_true and y_pred must have the same shape")
    return a, b


def mae(y_true, y_pred) -> float:
    a, b = _pair(y_true, y_pred)
    return float(np.mean(np.abs(a - b))) if a.size else float("nan")


def rmse(y_true, y_pred) -> float:
    a, b = _pair(y_true, y_pred)
    return float(np.sqrt(np.mean((a - b) ** 2))) if a.size else float("nan")


def bias(y_true, y_pred) -> float:
    """Mean error (prediction - actual); negative = under-prediction."""
    a, b = _pair(y_true, y_pred)
    return float(np.mean(b - a)) if a.size else float("nan")


def r2_score(y_true, y_pred) -> float:
    """1 - SSE/SST around the mean of ``y_true``. NaN when y_true is constant or empty."""
    a, b = _pair(y_true, y_pred)
    if a.size < 2:
        return float("nan")
    sst = float(np.sum((a - a.mean()) ** 2))
    return float("nan") if sst == 0 else 1.0 - float(np.sum((a - b) ** 2)) / sst


def mase(y_true, y_pred, scale: float) -> float:
    """MAE divided by ``scale`` (the in-sample one-step naive MAE)."""
    if not np.isfinite(scale) or scale <= 0:
        return float("nan")
    return mae(y_true, y_pred) / scale


def naive_scale(train_values) -> float:
    """Mean absolute one-step change of the training series (MASE denominator)."""
    v = np.asarray(train_values, dtype=float)
    return float(np.mean(np.abs(np.diff(v)))) if len(v) > 1 else float("nan")


def mape(y_true, y_pred, eps: float = 1e-6) -> float:
    """Mean absolute percentage error; NaN unless every actual value is safely non-zero.

    Not used for sea-level comparisons: the series is an anomaly relative to an
    arbitrary baseline year (values near/at zero), so percentage errors are not
    meaningful. The guard makes that explicit instead of returning inf.
    """
    a, b = _pair(y_true, y_pred)
    if a.size == 0 or np.any(np.abs(a) < eps):
        return float("nan")
    return float(np.mean(np.abs((a - b) / a)) * 100.0)
