# Data Governance

## Principles
1. **Authentic data only.** The application's sole primary dataset is `epa-sea-level.csv` (EPA compilation of CSIRO and NOAA observations). No synthetic or simulated observations are generated, substituted or used as a fallback; a missing or invalid file stops the pipeline with a clear error.
2. **Raw data are immutable.** The pipeline reads the file and never writes to it; cleaning works on a copy (tested). A new file is introduced only by a deliberate, documented replacement (`DATA_ACQUISITION_GUIDE.md`).
3. **Nothing is asserted without evidence.** Unknown facts are recorded as UNKNOWN / UNVERIFIED / NOT RETRIEVED. `validate_registry` (and tests) reject a registry that invents a licence, a retrieval date or a download URL.
4. **Every transformation is logged and reproducible.** Derived data are regenerated from the raw file; the same input gives an identical analytical series (tested).
5. **Observations, processed values, estimates and forecasts are different things** and are labelled as such on every surface.

## Ownership and change control
Dataset and registry changes go through a commit that updates, together: the file, `expected_sha256`, the registry's `datasets` entry, `DATA_SOURCES.md` and `CHANGELOG.md`. Test fixtures that damage the data are synthetic copies created in a temporary directory and labelled SYNTHETIC in `tests/data/test_data_governance.py`; they are never used by the app.

## Validation rules (src/data/validation.py)
| Code | Severity | Rule |
|---|---|---|
| missing_columns / empty_dataset | error | required columns present; at least one row |
| invalid_year, duplicate_years, not_chronological | error | integer years 1000-3000, unique, increasing (cleaning sorts and logs; duplicates raise) |
| year_gaps | warning (raw) / error (analytical) | annual spacing |
| non_numeric, infinite_values | error | value columns numeric and finite |
| implausible_values | error | values within the configured plausible range (a unit change such as millimetres is caught here) |
| large_annual_change, possible_unit_mismatch | warning | year-over-year jumps above the configured limit |
| error_bound_violation | warning | CSIRO value outside its own bounds |
| insufficient_observations / insufficient_overlap | error / warning | minimum sample sizes; overlap needed for calibration |
| missing_values | info (raw) / error (analytical) | NaNs retained in the raw file, never imputed; none allowed in the analytical series |
| unexpected_columns | warning | extra columns ignored |
The checksum check is separate: `--verify-only`, build/start of the container, CI, and a sidebar warning.

## Missing-data policy
Missing values (CSIRO after 2013, NOAA before 1993, error bounds after 2013) are structural, not errors. They are retained as missing in the raw and cleaned data and never imputed or interpolated. The analytical series is built from real values only: CSIRO where available, calibrated NOAA afterwards.

## Calibration governance
The additive offset is an **assumption**, disclosed with its window and value on every dashboard page and in reports; the CSIRO-NOAA difference trends over the overlap (see `DATA_QUALITY.md`), so alternative windows and a CSIRO-only series are always available. The spliced series is an analytical construction, not a homogeneous measurement record.

## Licence status: UNVERIFIED
See `DATA_SOURCES.md` section 4. Code is MIT; data remain subject to the publishers' terms.

## Known limitations
Origin URL and retrieval date of the local file are unknown; its values equal a third-party public copy (DataHub, text comparison, 2026-11-28) but were not compared with EPA's own 1880-2023 file and no reference checksum was computed; no change-point test exists; the file carries no NOAA uncertainty; source pages were read through an automated summarising fetch tool and should be re-checked by a person before the licence status is relied on.
