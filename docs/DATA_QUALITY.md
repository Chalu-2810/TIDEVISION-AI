# Data Quality (generated 2026-11-27 by `python -m scripts.generate_docs`)

Raw dataset validation: **PASSED**; analytical dataset: **PASSED**.

## Raw dataset findings

| severity | code | message | count |
|---|---|---|---|
| info | missing_values | CSIRO Adjusted Sea Level: 10 missing value(s) (retained, not imputed). | 10 |
| info | missing_values | NOAA Adjusted Sea Level: 113 missing value(s) (retained, not imputed). | 113 |
| info | missing_values | Lower Error Bound: 10 missing value(s) (retained, not imputed). | 10 |
| info | missing_values | Upper Error Bound: 10 missing value(s) (retained, not imputed). | 10 |

## Analytical dataset findings

| severity | code | message | count |
|---|---|---|---|
| info | source_boundary_step | Step of -0.027 inches between 2013 (CSIRO) and 2014 (NOAA (calibrated)); typical annual change is 0.177 inches. | 0 |

## Checks implemented

required_columns, unexpected_columns, year_type, year_duplicates, year_order, year_gaps, values:CSIRO Adjusted Sea Level, values:NOAA Adjusted Sea Level, values:Lower Error Bound, values:Upper Error Bound, sample_size, overlap, annual_change, unit_heuristic, error_bounds, missing_values; required_columns, finite_values, continuity, ordering, sample_size, boundary

## Cleaning steps applied

| name | purpose | method | rows_affected |
|---|---|---|---|
| strip_column_names | Avoid lookup failures caused by stray whitespace. | str.strip on header names | 0 |
| cast_year_to_int | Year is an integer calendar year. | astype(int64) after verifying all values are integral | 0 |
| sort_chronologically | Time-series methods require chronological order. | stable sort by Year | 0 |

## Calibration

- Offset +0.1693 in from 21 overlap years (1993-2013); std 0.289.
- CSIRO-NOAA difference trend +0.0369 in/yr (p = 0.0059, conservative (HAC / AR(1)); classical OLS p = 1.9e-05, shown for comparison only); constant offset adequate: False.
- Mismatch in 2013: -0.158 in.

- CSIRO is GIA-corrected and NOAA is not (EPA documentation); an additive offset aligns baselines but does not make the products identical.
- The CSIRO-NOAA difference trends by +0.037 inches/yr over the overlap (p = 0.0059, conservative (HAC / AR(1))); a single constant offset is therefore not adequate and results depend on the chosen overlap window.
- In 2013, the last year with both sources, calibrated NOAA differs from CSIRO by -0.158 inches, so the two records are not aligned at the splice.

## CSIRO-NOAA difference trend: inference methods (generated)

Same slope, different standard-error methods. The conservative row is the decision rule; OLS ignores serial correlation; bootstrap rows are a sensitivity check (see `MODEL_METHODOLOGY.md` for their measured error rates).

| Method | Slope (in/yr) | CI low | CI high | p-value | Role |
|---|---|---|---|---|---|
| OLS (classical) | 0.03687 | 0.02320 | 0.05054 | 0.00002 | comparison only; ignores serial correlation |
| Newey-West HAC | 0.03687 | 0.01808 | 0.05566 | 0.00060 | component of the conservative rule (2 lags) |
| AR(1) effective sample size | 0.03687 | 0.01420 | 0.05954 | 0.00595 | component of the conservative rule (n_eff ~ 9.5 of 21) |
| Conservative (decision rule) | 0.03687 | 0.01420 | 0.05954 | 0.00595 | used for 'constant offset adequate?' |
| Circular block bootstrap (L=3) | 0.03687 | 0.02107 | 0.05220 | 0.00025 | sensitivity only; 4000 resamples, smallest possible p = 2.5e-04 |
| Circular block bootstrap (L=5) | 0.03687 | 0.02029 | 0.05272 | 0.00025 | sensitivity only; 4000 resamples, smallest possible p = 2.5e-04 |
| Theil-Sen (robust slope) | 0.03205 | 0.01664 | 0.05083 | nan | robust to outliers; interval assumes independence |

## Sensitivity to the calibration choice

| Series | Offset (in) | Last year | Latest level (in) | Full-record trend (in/decade) | Trend since 2000 (in/decade) | Forecast year | Forecast 10 yrs ahead (in) |
|---|---|---|---|---|---|---|---|
| Spliced: all overlap years | 0.169 | 2023 | 10.373 | 0.669 | 1.376 | 2033 | 11.099 |
| Spliced: last 15 overlap years | 0.261 | 2023 | 10.465 | 0.672 | 1.432 | 2033 | 11.197 |
| Spliced: last 10 overlap years | 0.370 | 2023 | 10.574 | 0.675 | 1.498 | 2033 | 11.313 |
| Spliced: last 5 overlap years | 0.595 | 2023 | 10.799 | 0.681 | 1.635 | 2033 | 11.555 |
| CSIRO only (no calibration, ends 2013) | nan | 2013 | 8.913 | 0.629 | 1.611 | 2023 | 9.584 |

## Source transition and continuity (generated)

Trend estimates by source and period. The two sources are measured differently (CSIRO tide-gauge reconstruction, GIA-corrected; NOAA satellite altimetry, not GIA-corrected) and the file's annual values are anomalies on their own baselines; trends are compared in in/decade with conservative intervals (the wider of HAC and AR(1)-adjusted). Short periods give wide intervals, so differences between rows are indicative, not conclusive.

| Series / period | n | Trend (in/decade) | Conservative 95% CI low | Conservative 95% CI high |
|---|---|---|---|---|
| CSIRO alone, overlap 1993-2013 | 21 | 1.401 | 1.205 | 1.597 |
| NOAA alone (uncalibrated), same overlap years | 21 | 1.032 | 0.951 | 1.113 |
| Calibrated NOAA only, 2014-2023 | 10 | 1.507 | 1.337 | 1.677 |
| Spliced series, 1880-2023 | 144 | 0.669 | 0.569 | 0.770 |
| CSIRO only, 1880-2013 | 134 | 0.629 | 0.561 | 0.697 |

- Measurement uncertainty available in the file: CSIRO +/-1 standard-deviation bounds only (mean half-width 0.44 in; 0.95 in in 1880, 0.35 in in 2013). The file provides no uncertainty for the NOAA values, and the calibration offset adds its own uncertainty that the bounds do not include.
- Continuity: CSIRO has 134 values (1880-2013), NOAA 31 (1993-2023); no year in the analytical series is missing.
- Structural breaks: no change-point test is implemented. The CSIRO-NOAA difference trend and the calibration-window sensitivity above are the available evidence that the source transition is not a pure level shift.
