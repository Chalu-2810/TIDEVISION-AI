"""Baseline forecasters. Any candidate must beat these out of sample to be useful."""

from __future__ import annotations

import numpy as np

from src.models.base import Forecaster, check_xy


class Persistence(Forecaster):
    """Forecast = last observed value (no-change / naive forecast)."""

    name = "Persistence (baseline)"
    is_baseline = True

    def fit(self, years, values) -> Persistence:
        self._x, self._y = check_xy(years, values, 1)
        return self

    def predict(self, years) -> np.ndarray:
        return np.full(len(np.atleast_1d(years)), self._y[-1], dtype=float)

    def fitted_values(self) -> np.ndarray:
        return np.concatenate([[self._y[0]], self._y[:-1]])

    def training_years(self) -> np.ndarray:
        return self._x


class Drift(Forecaster):
    """Random walk with drift: last value plus the average historical change per year."""

    name = "Drift (baseline)"
    is_baseline = True

    def fit(self, years, values) -> Drift:
        self._x, self._y = check_xy(years, values, 2)
        self.drift_ = float((self._y[-1] - self._y[0]) / (self._x[-1] - self._x[0]))
        return self

    def predict(self, years) -> np.ndarray:
        t = np.asarray(years, dtype=float)
        return self._y[-1] + self.drift_ * (t - self._x[-1])

    def fitted_values(self) -> np.ndarray:
        return self._y[0] + self.drift_ * (self._x - self._x[0])

    def training_years(self) -> np.ndarray:
        return self._x
