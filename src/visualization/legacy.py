"""Plotly chart builders for the interactive Streamlit dashboard.

Kept separate from `analysis.py` so chart styling can change without
touching any statistical logic.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from src.analysis import RegressionResult, rolling_average
from src.data_loader import (
    CSIRO_LAST_YEAR,
    SEA_LEVEL_COLUMN,
    SOURCE_COLUMN,
    SOURCE_CSIRO,
    YEAR_COLUMN,
)

TEMPLATE = "plotly_white"
CSIRO_MARKER_COLOR = "#1f2937"
NOAA_MARKER_COLOR = "#0891b2"
LINE_COLORS = {"all": "#ef4444", "recent": "#10b981", "poly": "#6366f1"}
FORECAST_SHADE_COLOR = "rgba(148, 163, 184, 0.12)"
CI_BAND_COLOR = "rgba(99, 102, 241, 0.15)"

# Shared config for every chart: adds a labeled PNG download button to the
# Plotly toolbar and removes the "Edit in Chart Studio" clutter button.
CHART_CONFIG = {
    "displaylogo": False,
    "modeBarButtonsToRemove": ["editInChartStudio", "sendDataToCloud"],
    "toImageButtonOptions": {"format": "png", "filename": "sea_level_chart", "scale": 2},
}


def _base_layout(fig: go.Figure, title: str, yaxis_title: str = "Sea Level (inches)") -> None:
    """Apply shared layout settings so every chart looks consistent."""
    fig.update_layout(
        template=TEMPLATE,
        title=title,
        xaxis_title="Year",
        yaxis_title=yaxis_title,
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=10, r=10, t=60, b=10),
        xaxis=dict(tickformat="d", showgrid=True, gridcolor="#f1f5f9"),
        yaxis=dict(ticksuffix=" in", showgrid=True, gridcolor="#f1f5f9"),
    )


def build_main_trend_chart(
    df: pd.DataFrame,
    linear_all: RegressionResult,
    linear_recent: RegressionResult,
    poly: RegressionResult,
    predict_to_year: int = 2050,
    show_confidence_band: bool = True,
) -> go.Figure:
    """Scatter of observed data (colored by source) plus fitted trend lines.

    Shades the forecast region (years beyond the last observed year) and,
    if `show_confidence_band` is True, draws the polynomial model's 95%
    prediction interval as a filled band — the model used for the
    headline forecast, so its uncertainty is the one worth showing by
    default without cluttering the chart with three overlapping bands.
    """
    last_observed_year = int(df[YEAR_COLUMN].max())
    years_full = np.arange(int(df[YEAR_COLUMN].min()), predict_to_year + 1)
    years_recent = np.arange(2000, predict_to_year + 1)

    fig = go.Figure()

    # Shade the forecast region so it's visually obvious which part of the
    # chart is observed data vs. extrapolation.
    if predict_to_year > last_observed_year:
        fig.add_vrect(
            x0=last_observed_year,
            x1=predict_to_year,
            fillcolor=FORECAST_SHADE_COLOR,
            line_width=0,
            layer="below",
            annotation_text="Forecast",
            annotation_position="top left",
            annotation_font_size=11,
            annotation_font_color="#64748b",
        )

    # Confidence band (polynomial model) — drawn before the trend lines so
    # it sits underneath them visually.
    if show_confidence_band:
        lower, upper = poly.predict_interval(years_full)
        fig.add_trace(
            go.Scatter(
                x=np.concatenate([years_full, years_full[::-1]]),
                y=np.concatenate([upper, lower[::-1]]),
                fill="toself",
                fillcolor=CI_BAND_COLOR,
                line=dict(width=0),
                hoverinfo="skip",
                name="95% prediction interval",
                showlegend=True,
            )
        )

    # Observed data, colored by source (CSIRO vs. NOAA-calibrated) for
    # transparency about where the continuous series comes from. Falls
    # back to a single ungrouped trace if the Data Source column isn't
    # present, rather than plotting every point twice under both labels.
    if SOURCE_COLUMN in df.columns:
        source_groups = [
            (SOURCE_CSIRO, CSIRO_MARKER_COLOR, "circle"),
            ("NOAA (calibrated)", NOAA_MARKER_COLOR, "diamond"),
        ]
    else:
        source_groups = [(None, CSIRO_MARKER_COLOR, "circle")]

    for source, color, symbol in source_groups:
        subset = df[df[SOURCE_COLUMN] == source] if source is not None else df
        if subset.empty:
            continue
        fig.add_trace(
            go.Scatter(
                x=subset[YEAR_COLUMN],
                y=subset[SEA_LEVEL_COLUMN],
                mode="markers",
                name=f"Observed ({source})" if source is not None else "Observed",
                marker=dict(color=color, size=6, opacity=0.75, symbol=symbol),
                hovertemplate="Year %{x}<br>%{y:.2f} in<extra></extra>",
            )
        )

    fig.add_trace(
        go.Scatter(
            x=years_full,
            y=linear_all.predict(years_full),
            mode="lines",
            name="Linear fit (all data)",
            line=dict(color=LINE_COLORS["all"], width=2),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=years_recent,
            y=linear_recent.predict(years_recent),
            mode="lines",
            name="Linear fit (2000+)",
            line=dict(color=LINE_COLORS["recent"], width=2, dash="dash"),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=years_full,
            y=poly.predict(years_full),
            mode="lines",
            name="Polynomial fit (deg 2)",
            line=dict(color=LINE_COLORS["poly"], width=2.5, dash="dot"),
        )
    )

    _base_layout(
        fig,
        title="Sea Level Rise: Observed Data & Model Predictions",
        yaxis_title="Sea Level (inches, relative to 1880)",
    )
    return fig


def build_rolling_average_chart(df: pd.DataFrame, window: int = 5) -> go.Figure:
    """Raw series vs. its rolling average, to visualize smoothed trend."""
    smoothed = rolling_average(df, window=window)

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df[YEAR_COLUMN],
            y=df[SEA_LEVEL_COLUMN],
            mode="lines",
            name="Raw (yearly)",
            line=dict(color="#cbd5e1", width=1),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df[YEAR_COLUMN],
            y=smoothed,
            mode="lines",
            name=f"{window}-year rolling average",
            line=dict(color="#0ea5e9", width=3),
        )
    )
    fig.add_vline(
        x=CSIRO_LAST_YEAR + 0.5,
        line_width=1,
        line_dash="dot",
        line_color="#94a3b8",
        annotation_text="CSIRO → NOAA",
        annotation_font_size=10,
        annotation_font_color="#64748b",
    )
    _base_layout(fig, title=f"{window}-Year Rolling Average")
    return fig


def build_model_comparison_chart(results: list[RegressionResult]) -> go.Figure:
    """Bar chart comparing R-squared across candidate models."""
    fig = go.Figure(
        go.Bar(
            x=[r.model_type.value for r in results],
            y=[r.r_squared for r in results],
            marker_color=["#10b981" if i == 0 else "#94a3b8" for i in range(len(results))],
            text=[f"{r.r_squared:.3f}" for r in results],
            textposition="outside",
            hovertemplate="%{x}<br>R\u00b2 = %{y:.4f}<extra></extra>",
        )
    )
    fig.update_layout(
        template=TEMPLATE,
        title="Model Comparison (R\u00b2, higher is better)",
        yaxis_title="R\u00b2",
        yaxis_range=[0, 1.05],
        margin=dict(l=10, r=10, t=60, b=10),
    )
    return fig
