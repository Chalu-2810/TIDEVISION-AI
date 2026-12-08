"""Statistical analysis and modeling for sea level trend prediction.

Two models are compared, which is an honest fit for two features
(Year -> Sea Level) and ~140 data points:
    - Linear regression (scipy.stats.linregress)
    - Degree-2 polynomial regression (numpy.polyfit)

Metrics reported: R-squared, MAE, RMSE — computed via in-sample fit,
which is standard practice for this kind of small, single-series
trend-fitting problem (a train/test split would starve an already-small
yearly series). Both models also expose `predict_interval`, giving a
95% prediction interval computed analytically from OLS theory (linear)
or the coefficient covariance matrix (polynomial) — not simulated or
bootstrapped, which would be unnecessary complexity at this data size.

A degree-2 polynomial was chosen over an exponential-trend or piecewise
model deliberately: see `render_methodology_tab` in app.py for the
full reasoning, but in short, polynomial regression already captures
the acceleration that motivates those alternatives, and both would add
complexity (curve-family choice, or breakpoint selection) this ~140-point
series can't reliably support.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

import numpy as np
import pandas as pd
from scipy.stats import linregress
from scipy.stats import t as t_dist

from src.data_loader import SEA_LEVEL_COLUMN, YEAR_COLUMN

CONFIDENCE_LEVEL = 0.95


class ModelType(str, Enum):
    LINEAR = "Linear Regression"
    POLYNOMIAL = "Polynomial Regression (deg 2)"


@dataclass(frozen=True)
class RegressionResult:
    """Fitted model, its evaluation metrics, and a prediction-interval function."""

    model_type: ModelType
    predict: callable = field(compare=False, repr=False)  # np.ndarray[year] -> np.ndarray[level]
    predict_interval: callable = field(compare=False, repr=False)
    # np.ndarray[year] -> tuple[np.ndarray lower, np.ndarray upper], at CONFIDENCE_LEVEL
    r_squared: float
    mae: float
    rmse: float
    slope_per_year: float  # inches/year, for linear interpretability


def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> tuple[float, float]:
    mae = float(np.mean(np.abs(y_true - y_pred)))
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    return mae, rmse


def fit_linear(df: pd.DataFrame, since_year: int | None = None) -> RegressionResult:
    """Fit an ordinary least-squares line, optionally restricted to a window.

    Args:
        df: DataFrame with the continuous "Year" / "Sea Level" columns
            (see `src.data_loader.build_continuous_series`).
        since_year: If given, only rows with Year >= since_year are used
            (e.g. 2000, to fit the "recent rate" line).
    """
    data = df if since_year is None else df[df[YEAR_COLUMN] >= since_year]
    x, y = data[YEAR_COLUMN].to_numpy(dtype=float), data[SEA_LEVEL_COLUMN].to_numpy(dtype=float)
    n = len(x)

    slope, intercept, r_value, _, _ = linregress(x, y)
    y_pred = slope * x + intercept
    mae, rmse = _metrics(y, y_pred)

    # Analytic OLS prediction interval: se_pred(x0) = s * sqrt(1 + 1/n + (x0-xbar)^2/Sxx),
    # where s is the residual standard error. Widens with distance from
    # the observed data's center, which is the correct behavior for
    # extrapolation risk (see docs/methodology for why this — not a
    # bootstrap or simulation — is the appropriate method here).
    residual_std_error = float(np.sqrt(np.sum((y - y_pred) ** 2) / max(n - 2, 1)))
    x_mean = x.mean()
    sxx = float(np.sum((x - x_mean) ** 2))
    t_value = float(t_dist.ppf((1 + CONFIDENCE_LEVEL) / 2, max(n - 2, 1)))

    def _predict_interval(years, s=slope, i=intercept, se=residual_std_error, xm=x_mean, sxx_=sxx, tv=t_value):
        years_arr = np.asarray(years, dtype=float)
        point = s * years_arr + i
        se_pred = se * np.sqrt(1 + 1 / n + (years_arr - xm) ** 2 / sxx_) if sxx_ > 0 else np.full_like(years_arr, se)
        margin = tv * se_pred
        return point - margin, point + margin

    return RegressionResult(
        model_type=ModelType.LINEAR,
        predict=lambda years, s=slope, i=intercept: s * np.asarray(years, dtype=float) + i,
        predict_interval=_predict_interval,
        r_squared=float(r_value**2),
        mae=mae,
        rmse=rmse,
        slope_per_year=float(slope),
    )


def fit_polynomial(df: pd.DataFrame, degree: int = 2) -> RegressionResult:
    """Fit a polynomial regression to the full continuous Sea Level series."""
    x, y = df[YEAR_COLUMN].to_numpy(dtype=float), df[SEA_LEVEL_COLUMN].to_numpy(dtype=float)
    n = len(x)
    coeffs, cov = np.polyfit(x, y, degree, cov=True)
    poly = np.poly1d(coeffs)

    y_pred = poly(x)
    mae, rmse = _metrics(y, y_pred)
    ss_res = np.sum((y - y_pred) ** 2)
    ss_tot = np.sum((y - np.mean(y)) ** 2)
    r_squared = 1 - ss_res / ss_tot

    # Approximate current-day slope (derivative at the last observed year)
    deriv = poly.deriv()
    slope_now = float(deriv(x.max()))

    # Prediction interval via the coefficient covariance matrix: for a
    # design vector v = [x0^deg, ..., x0, 1], Var(fit) = v^T @ cov @ v.
    # Adding the residual variance gives a *prediction* interval (for a
    # new observation) rather than a narrower confidence interval for
    # the mean curve — the more honest, wider choice for forecasting.
    residual_variance = float(ss_res / max(n - (degree + 1), 1))
    t_value = float(t_dist.ppf((1 + CONFIDENCE_LEVEL) / 2, max(n - (degree + 1), 1)))

    def _predict_interval(years, p=poly, c=cov, deg=degree, rv=residual_variance, tv=t_value):
        years_arr = np.asarray(years, dtype=float)
        point = p(years_arr)
        design = np.vstack([years_arr**power for power in range(deg, -1, -1)])  # shape (deg+1, m)
        fit_variance = np.einsum("ij,jk,ki->i", design.T, c, design)
        se_pred = np.sqrt(np.clip(fit_variance, 0, None) + rv)
        margin = tv * se_pred
        return point - margin, point + margin

    return RegressionResult(
        model_type=ModelType.POLYNOMIAL,
        predict=lambda years, p=poly: p(np.asarray(years, dtype=float)),
        predict_interval=_predict_interval,
        r_squared=float(r_squared),
        mae=mae,
        rmse=rmse,
        slope_per_year=slope_now,
    )


def compare_models(df: pd.DataFrame) -> list[RegressionResult]:
    """Fit all candidate models and return them, best R-squared first."""
    results = [fit_linear(df), fit_polynomial(df, degree=2)]
    return sorted(results, key=lambda r: r.r_squared, reverse=True)


def best_model(df: pd.DataFrame) -> RegressionResult:
    """Return the model with the highest R-squared."""
    return compare_models(df)[0]


def rolling_average(df: pd.DataFrame, window: int = 5) -> pd.Series:
    """Rolling mean of the continuous Sea Level series, smoothing short-term noise."""
    return df[SEA_LEVEL_COLUMN].rolling(window=window, center=True).mean()


def generate_insights(df: pd.DataFrame) -> list[str]:
    """Produce plain-English business insights from the fitted models.

    Returns:
        A list of short, standalone insight strings suitable for
        display as bullet points in the dashboard.
    """
    linear_all = fit_linear(df)
    linear_recent = fit_linear(df, since_year=2000)
    poly = fit_polynomial(df)

    first_year, last_year = int(df[YEAR_COLUMN].min()), int(df[YEAR_COLUMN].max())
    first_level = float(df[SEA_LEVEL_COLUMN].iloc[0])
    last_level = float(df[SEA_LEVEL_COLUMN].iloc[-1])
    total_rise = last_level - first_level

    pred_2050_all = float(linear_all.predict([2050])[0])
    pred_2050_recent = float(linear_recent.predict([2050])[0])

    acceleration_pct = (
        (linear_recent.slope_per_year - linear_all.slope_per_year)
        / linear_all.slope_per_year
        * 100
    )

    if acceleration_pct > 0:
        acceleration_phrase = f"an acceleration of {abs(acceleration_pct):.0f}%"
    else:
        acceleration_phrase = "roughly in line with the long-term trend"

    insights = [
        f"Sea level rose **{total_rise:.2f} inches** from {first_year} to {last_year} "
        f"({first_level:.2f}\u2192{last_level:.2f} in, merged CSIRO+NOAA series).",
        f"The long-term trend ({first_year}\u2013{last_year}) rises at "
        f"**{linear_all.slope_per_year * 12:.2f} in/decade** "
        f"(R\u00b2 = {linear_all.r_squared:.3f}).",
        f"Since 2000, the rate has been **{linear_recent.slope_per_year * 12:.2f} in/decade** "
        f"\u2014 {acceleration_phrase} versus the full-history trend.",
        f"Linear extrapolation (all data) predicts **{pred_2050_all:.2f} inches** by 2050; "
        f"using only the post-2000 rate instead predicts **{pred_2050_recent:.2f} inches**.",
        f"A degree-2 polynomial fit (R\u00b2 = {poly.r_squared:.3f}) captures curvature the "
        f"linear model misses, suggesting the true rise is accelerating rather than constant.",
    ]
    return insights
