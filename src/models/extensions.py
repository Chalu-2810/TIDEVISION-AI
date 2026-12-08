"""Stage 4 extension forecasters: a robust trend and additive-trend exponential smoothing.

They are *not* part of the accepted ``MODEL_SPECS`` registry (so the existing selection and its tests are unchanged); the
Predictive Climate Intelligence page evaluates them alongside the registry with the same rolling-origin procedure.

* ``RobustTrend``: Theil-Sen line through the training record (median of pairwise slopes). Less sensitive to outliers than
  OLS; it does not model autocorrelation, so its prediction uncertainty comes only from backtest errors.
* ``HoltLinear``: Holt's additive-trend exponential smoothing. Smoothing constants are chosen by minimising the in-sample
  one-step squared error on the training data only (grid search). Appropriate for a persistent, trending annual series; it
  extrapolates the *last estimated* level and slope, so it follows recent behaviour.
"""

from __future__ import annotations

import numpy as np
from scipy import stats

from src.models.base import Forecaster, check_xy


class RobustTrend(Forecaster):
    name = "Robust trend (Theil-Sen)"

    def fit(self, years, values) -> RobustTrend:
        self._x, self._y = check_xy(years, values, 8)
        res = stats.theilslopes(self._y, self._x)
        self.slope_, self.intercept_ = float(res.slope), float(res.intercept)
        return self

    def predict(self, years) -> np.ndarray:
        return self.intercept_ + self.slope_ * np.asarray(years, dtype=float)

    def fitted_values(self) -> np.ndarray:
        return self.predict(self._x)

    def training_years(self) -> np.ndarray:
        return self._x


class HoltLinear(Forecaster):
    name = "Holt exponential smoothing (additive trend)"
    GRID = (0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 0.9)

    @staticmethod
    def _run(y: np.ndarray, alpha: float, beta: float) -> tuple[float, float, np.ndarray]:
        level, trend = float(y[0]), float(y[1] - y[0])
        fitted = np.empty(len(y))
        fitted[0] = y[0]
        for t in range(1, len(y)):
            fitted[t] = level + trend  # one-step-ahead forecast made before seeing y[t]
            new_level = alpha * y[t] + (1 - alpha) * (level + trend)
            trend = beta * (new_level - level) + (1 - beta) * trend
            level = new_level
        return level, trend, fitted

    def fit(self, years, values) -> HoltLinear:
        self._x, self._y = check_xy(years, values, 10)
        if not np.allclose(np.diff(self._x), 1.0):
            raise ValueError("HoltLinear requires consecutive annual years.")
        best = None
        for a in self.GRID:
            for b in self.GRID:
                lvl, tr, fit = self._run(self._y, a, b)
                sse = float(np.sum((self._y[1:] - fit[1:]) ** 2))
                if best is None or sse < best[0]:
                    best = (sse, a, b, lvl, tr, fit)
        assert best is not None
        _, self.alpha_, self.beta_, self.level_, self.trend_, self._fit = best
        return self

    def predict(self, years) -> np.ndarray:
        h = np.asarray(years, dtype=float) - self._x[-1]
        return self.level_ + self.trend_ * h

    def fitted_values(self) -> np.ndarray:
        return self._fit

    def training_years(self) -> np.ndarray:
        return self._x
