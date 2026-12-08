"""Polynomial / ridge regression on centred, scaled years (numerically stable)."""

from __future__ import annotations

import numpy as np
from scipy import stats

from src import config as C
from src.models.base import Forecaster, check_xy


class PolynomialRegression(Forecaster):
    """Least-squares polynomial trend, optionally on a trailing window and/or ridge-penalised.

    Years are centred on the training mean and scaled to roughly [-1, 1] so the
    design matrix stays well conditioned (the legacy code regressed on raw
    calendar years). The intercept is never penalised.
    """

    def __init__(self, degree: int = 1, window: int | None = None, ridge_alpha: float = 0.0, label: str | None = None):
        if degree < 1 or degree > 5:
            raise ValueError("degree must be between 1 and 5")
        if ridge_alpha < 0:
            raise ValueError("ridge_alpha must be >= 0")
        self.degree, self.window, self.ridge_alpha = degree, window, ridge_alpha
        self.name = label or {1: "Linear trend", 2: "Quadratic trend"}.get(degree, f"Polynomial (deg {degree})")

    def _design(self, years: np.ndarray) -> np.ndarray:
        z = (np.asarray(years, dtype=float) - self._x0) / self._scale
        return np.vander(z, self.degree + 1, increasing=True)

    def fit(self, years, values) -> PolynomialRegression:
        x, y = check_xy(years, values, self.degree + 2)
        self._all_x = x
        if self.window is not None:
            if self.window < self.degree + 2:
                raise ValueError("window too small for the polynomial degree")
            x, y = x[-self.window:], y[-self.window:]
        self._x, self._y = x, y
        self._x0 = float(x.mean())
        self._scale = float(max((x.max() - x.min()) / 2.0, 1.0))
        X = self._design(x)
        penalty = np.diag([0.0] + [1.0] * self.degree) * self.ridge_alpha
        gram = X.T @ X + penalty
        self.coef_ = np.linalg.solve(gram, X.T @ y)
        resid = y - X @ self.coef_
        dof = max(len(x) - (self.degree + 1), 1)
        self.sigma_ = float(np.sqrt(resid @ resid / dof))
        self._gram_inv = np.linalg.inv(gram)
        return self

    def predict(self, years) -> np.ndarray:
        return self._design(np.atleast_1d(years)) @ self.coef_

    def fitted_values(self) -> np.ndarray:
        return self.predict(self._x)

    def training_years(self) -> np.ndarray:
        return self._x

    def condition_number(self) -> float:
        """Condition number of the (centred, scaled) design matrix - a numerical stability indicator."""
        return float(np.linalg.cond(self._design(self._x)))

    def rate_at(self, year: float) -> float:
        """Derivative of the fitted curve (inches/year) at ``year``."""
        z = (float(year) - self._x0) / self._scale
        return float(sum(k * self.coef_[k] * z ** (k - 1) for k in range(1, self.degree + 1)) / self._scale)

    def analytic_interval(self, years, level: float = C.CONFIDENCE_LEVEL) -> tuple[np.ndarray, np.ndarray]:
        """Classical OLS prediction interval (assumes independent errors - optimistic here).

        Only valid for unpenalised fits; provided so the app can *show* how much
        narrower it is than the empirical out-of-sample interval.
        """
        if self.ridge_alpha != 0:
            raise ValueError("Analytic OLS interval is not defined for ridge fits.")
        X0 = self._design(np.atleast_1d(years))
        var = self.sigma_**2 * (1.0 + np.einsum("ij,jk,ik->i", X0, self._gram_inv, X0))
        dof = max(len(self._x) - (self.degree + 1), 1)
        margin = stats.t.ppf(0.5 + level / 2.0, dof) * np.sqrt(var)
        point = X0 @ self.coef_
        return point - margin, point + margin


class TunedRidgePolynomial(Forecaster):
    """Ridge polynomial whose penalty is chosen by an *inner* rolling-origin search.

    The search only ever sees the training data passed to ``fit`` (no leakage).
    """

    def __init__(self, degree: int = 3, alphas: tuple[float, ...] = C.RIDGE_ALPHA_GRID, tune_horizon: int = 5):
        self.degree, self.alphas, self.tune_horizon = degree, tuple(alphas), tune_horizon
        self.name = f"Ridge polynomial (deg {degree}, tuned)"

    def fit(self, years, values) -> TunedRidgePolynomial:
        x, y = check_xy(years, values, self.degree + 12)
        n = len(x)
        first = max(self.degree + 8, n // 2)
        origins = list(range(first, n - self.tune_horizon + 1, max(1, (n - first) // 12)))
        scores = []
        for alpha in self.alphas:
            sq = []
            for o in origins:
                m = PolynomialRegression(self.degree, ridge_alpha=alpha).fit(x[:o], y[:o])
                sq.append((m.predict([x[o + self.tune_horizon - 1]])[0] - y[o + self.tune_horizon - 1]) ** 2)
            scores.append(float(np.mean(sq)) if sq else np.inf)
        self.alpha_ = self.alphas[int(np.argmin(scores))]
        self._model = PolynomialRegression(self.degree, ridge_alpha=self.alpha_).fit(x, y)
        return self

    def predict(self, years) -> np.ndarray:
        return self._model.predict(years)

    def fitted_values(self) -> np.ndarray:
        return self._model.fitted_values()

    def training_years(self) -> np.ndarray:
        return self._model.training_years()
