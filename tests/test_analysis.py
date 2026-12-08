"""Tests for src.analysis."""

import numpy as np
import pandas as pd
import pytest

from src.analysis import (
    ModelType,
    best_model,
    compare_models,
    fit_linear,
    fit_polynomial,
    generate_insights,
    rolling_average,
)


@pytest.fixture
def synthetic_df() -> pd.DataFrame:
    """A perfectly linear synthetic series: level = 0.1 * (year - 1900)."""
    years = np.arange(1900, 2024)
    levels = 0.1 * (years - 1900)
    return pd.DataFrame({"Year": years, "Sea Level": levels})


@pytest.fixture
def noisy_df() -> pd.DataFrame:
    """A linear series with fixed-seed noise, for testing non-degenerate intervals."""
    rng = np.random.default_rng(42)
    years = np.arange(1900, 2024)
    levels = 0.1 * (years - 1900) + rng.normal(0, 0.2, size=len(years))
    return pd.DataFrame({"Year": years, "Sea Level": levels})


def test_fit_linear_recovers_known_slope(synthetic_df):
    result = fit_linear(synthetic_df)
    assert result.model_type == ModelType.LINEAR
    assert result.slope_per_year == pytest.approx(0.1, abs=1e-6)
    assert result.r_squared == pytest.approx(1.0, abs=1e-6)


def test_fit_linear_since_year_filters_data(synthetic_df):
    full = fit_linear(synthetic_df)
    recent = fit_linear(synthetic_df, since_year=2000)
    # Both should recover the same slope since the synthetic series is exactly linear.
    assert recent.slope_per_year == pytest.approx(full.slope_per_year, abs=1e-6)


def test_fit_polynomial_returns_valid_result(synthetic_df):
    result = fit_polynomial(synthetic_df, degree=2)
    assert result.model_type == ModelType.POLYNOMIAL
    assert 0 <= result.r_squared <= 1.0001


def test_predict_extrapolates_forward(synthetic_df):
    result = fit_linear(synthetic_df)
    predicted_2050 = result.predict([2050])[0]
    expected = 0.1 * (2050 - 1900)
    assert predicted_2050 == pytest.approx(expected, abs=1e-6)


def test_compare_models_sorted_by_r_squared(synthetic_df):
    results = compare_models(synthetic_df)
    r2_values = [r.r_squared for r in results]
    assert r2_values == sorted(r2_values, reverse=True)


def test_best_model_returns_top_result(synthetic_df):
    assert best_model(synthetic_df) == compare_models(synthetic_df)[0]


def test_rolling_average_length_matches_input(synthetic_df):
    smoothed = rolling_average(synthetic_df, window=5)
    assert len(smoothed) == len(synthetic_df)


def test_generate_insights_returns_nonempty_strings(synthetic_df):
    insights = generate_insights(synthetic_df)
    assert len(insights) >= 3
    assert all(isinstance(i, str) and len(i) > 0 for i in insights)


# --- confidence / prediction intervals ------------------------------------


def test_linear_interval_collapses_to_point_for_perfect_fit(synthetic_df):
    """A perfectly linear series has zero residual error, so the interval
    should collapse to the point estimate (not be artificially wide)."""
    result = fit_linear(synthetic_df)
    point = result.predict([2050])[0]
    lower, upper = result.predict_interval([2050])
    assert lower[0] == pytest.approx(point, abs=1e-6)
    assert upper[0] == pytest.approx(point, abs=1e-6)


def test_linear_interval_contains_point_estimate(noisy_df):
    result = fit_linear(noisy_df)
    point = result.predict([2050])[0]
    lower, upper = result.predict_interval([2050])
    assert lower[0] <= point <= upper[0]


def test_linear_interval_widens_with_extrapolation_distance(noisy_df):
    result = fit_linear(noisy_df)
    near_lower, near_upper = result.predict_interval([2024])  # just past the data
    far_lower, far_upper = result.predict_interval([2150])  # much further out
    assert (far_upper[0] - far_lower[0]) > (near_upper[0] - near_lower[0])


def test_polynomial_interval_contains_point_estimate(noisy_df):
    result = fit_polynomial(noisy_df)
    point = result.predict([2050])[0]
    lower, upper = result.predict_interval([2050])
    assert lower[0] <= point <= upper[0]


def test_polynomial_interval_widens_with_extrapolation_distance(noisy_df):
    result = fit_polynomial(noisy_df)
    near_lower, near_upper = result.predict_interval([2024])
    far_lower, far_upper = result.predict_interval([2150])
    assert (far_upper[0] - far_lower[0]) > (near_upper[0] - near_lower[0])


def test_interval_supports_multiple_years_at_once(noisy_df):
    result = fit_linear(noisy_df)
    lower, upper = result.predict_interval([2030, 2050, 2100])
    assert len(lower) == 3 and len(upper) == 3
    assert np.all(lower <= upper)
