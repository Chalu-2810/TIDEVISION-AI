"""Visualisation package.

``charts`` / ``themes`` / ``dashboard_components`` are pure Python (chart *specifications* as plain
dicts, HTML snippets) and import without Plotly or Streamlit. The v2 Plotly builders live in
``legacy`` and are re-exported lazily so ``from src.visualization import build_main_trend_chart``
keeps working without forcing a Plotly import for everything else.
"""

from __future__ import annotations

import importlib

_LEGACY_NAMES = {"build_main_trend_chart", "build_rolling_average_chart", "build_model_comparison_chart",
                 "CHART_CONFIG", "TEMPLATE", "LINE_COLORS", "CSIRO_MARKER_COLOR", "NOAA_MARKER_COLOR"}


def __getattr__(name: str):
    if name in _LEGACY_NAMES:
        return getattr(importlib.import_module("src.visualization.legacy"), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
