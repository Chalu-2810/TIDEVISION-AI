"""Central configuration for TIDEVISION AI.

Every tunable constant (paths, column names, validation limits, modelling
defaults, brand palette) lives here so that analysis code never carries
magic numbers. Paths are derived from this file's location (no
machine-specific paths) and the data directory can be overridden with the
``TIDEVISION_DATA_DIR`` environment variable.
"""

from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "TIDEVISION AI"
APP_TITLE = "Global Climate Intelligence & Predictive Sea Level Analytics Platform"
TAGLINE = "See the Change. Predict the Future."
VERSION = "3.0.0"

# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
# The certification solution reads ``epa-sea-level.csv`` from the repository
# root, so the original file stays there and is the canonical raw input.
RAW_DATA_PATH = PROJECT_ROOT / "epa-sea-level.csv"
DATA_DIR = Path(os.environ.get("TIDEVISION_DATA_DIR", PROJECT_ROOT / "data"))
PROCESSED_DIR = DATA_DIR / "processed"
METADATA_DIR = DATA_DIR / "metadata"
SOURCE_REGISTRY_PATH = METADATA_DIR / "source_registry.json"
PROVENANCE_PATH = METADATA_DIR / "provenance.json"
ANALYTICAL_DATA_PATH = PROCESSED_DIR / "sea_level_analytical.csv"

# --------------------------------------------------------------------------
# Schema
# --------------------------------------------------------------------------
YEAR_COLUMN = "Year"
CSIRO_COLUMN = "CSIRO Adjusted Sea Level"
LOWER_BOUND_COLUMN = "Lower Error Bound"
UPPER_BOUND_COLUMN = "Upper Error Bound"
NOAA_COLUMN = "NOAA Adjusted Sea Level"
SEA_LEVEL_COLUMN = "Sea Level"
SOURCE_COLUMN = "Data Source"

SOURCE_CSIRO = "CSIRO"
SOURCE_NOAA_CALIBRATED = "NOAA (calibrated)"

UNIT = "inches"
UNIT_SHORT = "in"
INCH_TO_MM = 25.4

# --------------------------------------------------------------------------
# Validation limits
# --------------------------------------------------------------------------
# Values are anomalies relative to 1880 (inches). Anything outside this band
# is physically implausible for global mean sea level in 1880-2023.
PLAUSIBLE_LEVEL_RANGE = (-5.0, 20.0)
# A year-over-year change larger than this is flagged (warning) as suspicious.
MAX_ABS_ANNUAL_CHANGE = 2.5
MIN_OBSERVATIONS = 30
MIN_OVERLAP_YEARS = 10
# Largest tolerated |step| (inches) at the source boundary before a warning.
BOUNDARY_JUMP_WARN = 0.1

# --------------------------------------------------------------------------
# Statistics / modelling defaults
# --------------------------------------------------------------------------
CONFIDENCE_LEVEL = 0.95
ALPHA = 1.0 - CONFIDENCE_LEVEL
RECENT_START_YEAR = 2000
ROLLING_WINDOW_DEFAULT = 5
MIN_TRAIN_YEARS = 40
MAX_FORECAST_HORIZON = 30  # years beyond the last observation (documented limit)
EVAL_HORIZONS = (1, 5, 10, 20)
RIDGE_ALPHA_GRID = (0.01, 0.1, 1.0, 10.0)
RANDOM_SEED = 42

# --------------------------------------------------------------------------
# Brand palette (kept next to config so charts and CSS agree)
# --------------------------------------------------------------------------
COLORS = {
    "deep_ocean": "#071827",
    "ocean_blue": "#103B52",
    "teal": "#16B8B0",
    "cyan": "#35D6CE",
    "steel": "#7B9EAF",
    "cloud": "#F0F6FA",
    "warning": "#F2B84B",
    "danger": "#E5675A",
}
FONT_HEADING = "'Space Grotesk', 'Segoe UI', system-ui, sans-serif"
FONT_BODY = "'Inter', 'Segoe UI', system-ui, sans-serif"
FONT_MONO = "'JetBrains Mono', 'Consolas', 'Menlo', monospace"
