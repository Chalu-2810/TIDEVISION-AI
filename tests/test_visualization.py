"""Tests for src.visualization.

These assert chart *structure* (trace count, trace type, titles) rather
than rendered pixels — the correct level of testing for chart-builder
functions, since visual regression testing would be disproportionate
for a project this size.
"""

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("plotly")

from src.analysis import fit_linear, fit_polynomial  # noqa: E402
from src.visualization import (  # noqa: E402
    build_main_trend_chart,
    build_model_comparison_chart,
    build_rolling_average_chart,
)


@pytest.fixture
def sample_df() -> pd.DataFrame:
    """Continuous-format sample with a source split, like the real pipeline produces."""
    years = np.arange(1980, 2024)
    levels = 0.05 * (years - 1980) + np.sin(years) * 0.01
    sources = ["CSIRO" if y <= 2013 else "NOAA (calibrated)" for y in years]
    return pd.DataFrame({"Year": years, "Sea Level": levels, "Data Source": sources})


@pytest.fixture
def sample_df_no_source() -> pd.DataFrame:
    """Same data, but without a Data Source column (backward-compat path)."""
    years = np.arange(1980, 2014)
    levels = 0.05 * (years - 1980) + np.sin(years) * 0.01
    return pd.DataFrame({"Year": years, "Sea Level": levels})


def test_main_trend_chart_has_expected_traces(sample_df):
    linear_all = fit_linear(sample_df)
    linear_recent = fit_linear(sample_df, since_year=2000)
    poly = fit_polynomial(sample_df)

    fig = build_main_trend_chart(sample_df, linear_all, linear_recent, poly, predict_to_year=2050)

    # CI band (1) + 2 source-grouped scatter traces (CSIRO, NOAA) + 3 fitted lines = 6
    assert len(fig.data) == 6
    marker_traces = [t for t in fig.data if t.mode == "markers"]
    line_traces = [t for t in fig.data if t.mode == "lines"]
    assert len(marker_traces) == 2  # one per source
    assert len(line_traces) == 3  # linear-all, linear-recent, polynomial


def test_main_trend_chart_source_traces_are_labeled(sample_df):
    linear_all = fit_linear(sample_df)
    linear_recent = fit_linear(sample_df, since_year=2000)
    poly = fit_polynomial(sample_df)

    fig = build_main_trend_chart(sample_df, linear_all, linear_recent, poly, predict_to_year=2050)
    marker_names = {t.name for t in fig.data if t.mode == "markers"}
    assert marker_names == {"Observed (CSIRO)", "Observed (NOAA (calibrated))"}


def test_main_trend_chart_without_source_column_does_not_duplicate_points(sample_df_no_source):
    """Regression test: earlier version duplicated every point into both
    source traces when the Data Source column was absent."""
    linear_all = fit_linear(sample_df_no_source)
    linear_recent = fit_linear(sample_df_no_source, since_year=2000)
    poly = fit_polynomial(sample_df_no_source)

    fig = build_main_trend_chart(
        sample_df_no_source, linear_all, linear_recent, poly, predict_to_year=2050
    )
    marker_traces = [t for t in fig.data if t.mode == "markers"]
    assert len(marker_traces) == 1  # single fallback trace, not two
    assert len(marker_traces[0].x) == len(sample_df_no_source)  # no duplication
    assert marker_traces[0].name == "Observed"


def test_main_trend_chart_extends_to_prediction_year(sample_df):
    linear_all = fit_linear(sample_df)
    linear_recent = fit_linear(sample_df, since_year=2000)
    poly = fit_polynomial(sample_df)

    fig = build_main_trend_chart(sample_df, linear_all, linear_recent, poly, predict_to_year=2075)
    line_traces = [t for t in fig.data if t.mode == "lines"]
    assert max(line_traces[0].x) == 2075


def test_main_trend_chart_confidence_band_can_be_disabled(sample_df):
    linear_all = fit_linear(sample_df)
    linear_recent = fit_linear(sample_df, since_year=2000)
    poly = fit_polynomial(sample_df)

    fig = build_main_trend_chart(
        sample_df, linear_all, linear_recent, poly, predict_to_year=2050,
        show_confidence_band=False,
    )
    # 2 source traces + 3 fitted lines, no CI band = 5
    assert len(fig.data) == 5
    assert "prediction interval" not in [t.name for t in fig.data]


def test_rolling_average_chart_has_two_traces(sample_df):
    fig = build_rolling_average_chart(sample_df, window=5)
    assert len(fig.data) == 2
    assert "rolling average" in fig.data[1].name.lower()


def test_model_comparison_chart_matches_input_length(sample_df):
    results = [fit_linear(sample_df), fit_polynomial(sample_df)]
    fig = build_model_comparison_chart(results)
    assert len(fig.data[0].x) == len(results)
    assert len(fig.data[0].y) == len(results)


def test_model_comparison_chart_highlights_best_model(sample_df):
    results = sorted(
        [fit_linear(sample_df), fit_polynomial(sample_df)],
        key=lambda r: r.r_squared,
        reverse=True,
    )
    fig = build_model_comparison_chart(results)
    # First bar (best model) should be highlighted in the "best" color
    assert fig.data[0].marker.color[0] == "#10b981"
