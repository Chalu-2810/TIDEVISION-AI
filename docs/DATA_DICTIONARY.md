# Data Dictionary

## Raw file `epa-sea-level.csv` (as published, never modified)

| Column | Type | Unit | Missing | Description |
|---|---|---|---|---|
| `Year` | int | calendar year | never | Annual observation year, 1880-2023, consecutive |
| `CSIRO Adjusted Sea Level` | float | inches | 2014-2023 (10 rows) | CSIRO tide-gauge reconstruction of global mean sea level, anomaly relative to 1880 (=0) |
| `Lower Error Bound` | float | inches | 2014-2023 | CSIRO value minus one standard deviation (per EPA documentation) |
| `Upper Error Bound` | float | inches | 2014-2023 | CSIRO value plus one standard deviation |
| `NOAA Adjusted Sea Level` | float | inches | 1880-1992 (113 rows) | NOAA satellite-altimetry global mean sea level on its own baseline |

(Schema defined in `src/data/schema.py`.)

## Analytical dataset (`data/processed/sea_level_analytical.csv`, generated, git-ignored)

All raw columns plus:

| Column | Type | Description |
|---|---|---|
| `Sea Level` | float, inches | **Processed** series used for modelling: CSIRO through its last year (2013), NOAA + calibration offset afterwards |
| `Data Source` | str | `CSIRO` (source measurement) or `NOAA (calibrated)` (processed measurement) |

## Derived tables (in the app and exports)

`Annual Change` (inches, year-over-year difference), `Rolling Mean`, trend tables (`in/decade`, conservative 95 % CI), forecast tables (`Forecast (in)`, empirical interval columns,
`Out-of-sample errors used`, `Label`). Forecast values are **model-generated**, never observations.

Terminology used throughout: *observed* = value in a source column; *processed* = NOAA shifted by the offset; *estimate* = fitted statistic; *forecast* = model output;
*scenario* = not provided by this project.

## Provenance and registry fields
`data/metadata/source_registry.json` (`schema_version` 2) -> `datasets[]` (one entry per dataset: `dataset_id`, `dataset_name`, `publisher`, `official_source_url`, `download_url`, `retrieval_timestamp`, `local_filename`, `file_format`, `sha256`, `licence`, `measurement_units`, `temporal_coverage`, `geographic_coverage`, `methodology_reference`, `transformation_history`, `verification_status`), `sources[]` (per-component details), `verification_status`, `licence_notes`, `verification_log`, `dataset.expected_sha256`, `attribution`, `limitations`. Allowed markers for unknown values: `UNKNOWN`, `UNVERIFIED`, `NOT RETRIEVED`, `NOT TRACKED`, `n/a`.
`data/metadata/provenance.json` -> `input_file.integrity` (`status`: match / mismatch / no_expected_hash / missing_file).
