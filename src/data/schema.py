"""Declarative schema of the raw EPA sea-level file (single source of truth for
validation and for the data dictionary)."""

from __future__ import annotations

from dataclasses import dataclass

from src import config as C


@dataclass(frozen=True)
class ColumnSpec:
    name: str
    kind: str  # "int" | "float"
    required: bool
    nullable: bool
    unit: str
    description: str


RAW_SCHEMA: tuple[ColumnSpec, ...] = (
    ColumnSpec(C.YEAR_COLUMN, "int", True, False, "calendar year", "Observation year (annual mean)."),
    ColumnSpec(
        C.CSIRO_COLUMN, "float", True, True, C.UNIT,
        "CSIRO tide-gauge reconstruction of global mean sea level, anomaly relative to 1880 (=0). Covers 1880-2013.",
    ),
    ColumnSpec(C.LOWER_BOUND_COLUMN, "float", False, True, C.UNIT, "CSIRO value minus one standard deviation (EPA documentation)."),
    ColumnSpec(C.UPPER_BOUND_COLUMN, "float", False, True, C.UNIT, "CSIRO value plus one standard deviation (EPA documentation)."),
    ColumnSpec(
        C.NOAA_COLUMN, "float", False, True, C.UNIT,
        "NOAA Laboratory for Satellite Altimetry global mean sea level (1993-2023), on its own baseline.",
    ),
)

REQUIRED_COLUMNS = [c.name for c in RAW_SCHEMA if c.required]
KNOWN_COLUMNS = [c.name for c in RAW_SCHEMA]
VALUE_COLUMNS = [C.CSIRO_COLUMN, C.NOAA_COLUMN]
