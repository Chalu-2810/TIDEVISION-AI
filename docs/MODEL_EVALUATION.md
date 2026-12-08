# Model Evaluation (generated 2026-11-22 by `python -m scripts.generate_docs`)

All numbers below are out-of-sample rolling-origin results on the spliced 1880-2023 series (inches). Re-run the script after any change to data or code.

## Validation design

| Item | Value |
|---|---|
| first_training_year | 1880 |
| min_training_years | 40 |
| first_origin_year | 1919 |
| last_observed_year | 2023 |
| validation_targets | 1920-2003 |
| test_targets | 2004-2023 |
| max_horizon | 30 |
| scheme | expanding window, refit at every origin |

## Summary by horizon and phase

Validation-phase rankings choose the model; the held-out test phase is reported but never used to choose. A lower RMSE is **not** evidence of superiority unless the Diebold-Mariano test (last two columns) supports it. 'Forecast cases' are rolling-origin forecasts whose multi-year errors overlap, so they are not independent.

| Horizon | Phase | Forecast cases | Lowest RMSE | Best baseline | Best candidate | Candidate/baseline RMSE | DM p-value | Interpretation |
|---|---|---|---|---|---|---|---|---|
| 1 | validation | 84 | Drift (baseline) | Drift (baseline) | Linear trend (last 30 yrs) | 1.177 | 0.044 | worse than baseline |
| 1 | test | 20 | Drift (baseline) | Drift (baseline) | Linear trend (last 30 yrs) | 1.907 | 0.034 | worse than baseline |
| 5 | validation | 80 | Drift (baseline) | Drift (baseline) | Linear trend (last 30 yrs) | 1.022 | 0.838 | no statistically detectable difference |
| 5 | test | 20 | Drift (baseline) | Drift (baseline) | Linear trend (last 30 yrs) | 1.185 | 0.389 | no statistically detectable difference |
| 10 | validation | 75 | Drift (baseline) | Drift (baseline) | Linear trend (last 30 yrs) | 1.117 | 0.561 | no statistically detectable difference |
| 10 | test | 20 | Quadratic trend | Drift (baseline) | Quadratic trend | 0.960 | 0.876 | no statistically detectable difference |
| 20 | validation | 65 | Drift (baseline) | Drift (baseline) | Linear trend (last 30 yrs) | 1.216 | 0.431 | no statistically detectable difference |
| 20 | test | 20 | Ridge polynomial (deg 3, tuned) | Drift (baseline) | Ridge polynomial (deg 3, tuned) | 0.391 | nan | test not possible: small-sample correction undefined: 20 paired forecasts is too few for a 20-year horizon (overlapping multi-step errors) |

## Horizon 1 years

| model | phase | n | MAE | RMSE | Bias | MASE | is_baseline | RMSE vs best baseline |
|---|---|---|---|---|---|---|---|---|
| Drift (baseline) | test | 20 | 0.131 | 0.171 | -0.065 | 0.698 | True | 1.000 |
| Persistence (baseline) | test | 20 | 0.170 | 0.206 | -0.132 | 0.905 | True | 1.203 |
| Linear trend (last 30 yrs) | test | 20 | 0.238 | 0.326 | -0.226 | 1.271 | False | 1.907 |
| Quadratic trend | test | 20 | 0.450 | 0.483 | -0.450 | 2.403 | False | 2.823 |
| Ridge polynomial (deg 3, tuned) | test | 20 | 0.472 | 0.596 | -0.472 | 2.523 | False | 3.483 |
| Linear trend | test | 20 | 1.182 | 1.213 | -1.182 | 6.312 | False | 7.084 |
| Drift (baseline) | validation | 84 | 0.166 | 0.207 | -0.018 | 0.884 | True | 1.000 |
| Persistence (baseline) | validation | 84 | 0.175 | 0.217 | -0.070 | 0.936 | True | 1.048 |
| Linear trend (last 30 yrs) | validation | 84 | 0.198 | 0.244 | -0.029 | 1.058 | False | 1.177 |
| Quadratic trend | validation | 84 | 0.207 | 0.252 | -0.041 | 1.106 | False | 1.214 |
| Ridge polynomial (deg 3, tuned) | validation | 84 | 0.284 | 0.349 | -0.143 | 1.519 | False | 1.685 |
| Linear trend | validation | 84 | 0.300 | 0.360 | -0.214 | 1.600 | False | 1.739 |

**Selection (validation phase only):** The lowest validation RMSE at horizon 1 belongs to a baseline (Drift (baseline)); no candidate model demonstrated value beyond it.

## Horizon 5 years

| model | phase | n | MAE | RMSE | Bias | MASE | is_baseline | RMSE vs best baseline |
|---|---|---|---|---|---|---|---|---|
| Drift (baseline) | test | 20 | 0.383 | 0.449 | -0.365 | 2.047 | True | 1.000 |
| Linear trend (last 30 yrs) | test | 20 | 0.450 | 0.532 | -0.450 | 2.400 | False | 1.185 |
| Quadratic trend | test | 20 | 0.566 | 0.599 | -0.566 | 3.022 | False | 1.334 |
| Ridge polynomial (deg 3, tuned) | test | 20 | 0.595 | 0.680 | -0.595 | 3.175 | False | 1.514 |
| Persistence (baseline) | test | 20 | 0.689 | 0.734 | -0.689 | 3.679 | True | 1.636 |
| Linear trend | test | 20 | 1.314 | 1.346 | -1.314 | 7.015 | False | 2.998 |
| Drift (baseline) | validation | 80 | 0.265 | 0.319 | -0.077 | 1.415 | True | 1.000 |
| Linear trend (last 30 yrs) | validation | 80 | 0.267 | 0.326 | -0.051 | 1.428 | False | 1.022 |
| Quadratic trend | validation | 80 | 0.290 | 0.340 | -0.072 | 1.551 | False | 1.066 |
| Ridge polynomial (deg 3, tuned) | validation | 80 | 0.324 | 0.399 | -0.018 | 1.731 | False | 1.252 |
| Linear trend | validation | 80 | 0.361 | 0.422 | -0.262 | 1.930 | False | 1.325 |
| Persistence (baseline) | validation | 80 | 0.383 | 0.451 | -0.334 | 2.043 | True | 1.417 |

**Selection (validation phase only):** The lowest validation RMSE at horizon 5 belongs to a baseline (Drift (baseline)); no candidate model demonstrated value beyond it.

## Horizon 10 years

| model | phase | n | MAE | RMSE | Bias | MASE | is_baseline | RMSE vs best baseline |
|---|---|---|---|---|---|---|---|---|
| Quadratic trend | test | 20 | 0.690 | 0.732 | -0.690 | 3.684 | False | 0.960 |
| Ridge polynomial (deg 3, tuned) | test | 20 | 0.691 | 0.738 | -0.691 | 3.691 | False | 0.968 |
| Drift (baseline) | test | 20 | 0.705 | 0.762 | -0.705 | 3.764 | True | 1.000 |
| Linear trend (last 30 yrs) | test | 20 | 0.763 | 0.816 | -0.763 | 4.074 | False | 1.071 |
| Persistence (baseline) | test | 20 | 1.327 | 1.355 | -1.327 | 7.086 | True | 1.777 |
| Linear trend | test | 20 | 1.458 | 1.495 | -1.458 | 7.784 | False | 1.961 |
| Drift (baseline) | validation | 75 | 0.316 | 0.372 | -0.170 | 1.688 | True | 1.000 |
| Linear trend (last 30 yrs) | validation | 75 | 0.341 | 0.415 | -0.108 | 1.822 | False | 1.117 |
| Quadratic trend | validation | 75 | 0.372 | 0.458 | -0.144 | 1.986 | False | 1.230 |
| Linear trend | validation | 75 | 0.434 | 0.489 | -0.348 | 2.316 | False | 1.314 |
| Ridge polynomial (deg 3, tuned) | validation | 75 | 0.454 | 0.558 | 0.183 | 2.422 | False | 1.498 |
| Persistence (baseline) | validation | 75 | 0.679 | 0.750 | -0.679 | 3.628 | True | 2.015 |

**Selection (validation phase only):** The lowest validation RMSE at horizon 10 belongs to a baseline (Drift (baseline)); no candidate model demonstrated value beyond it.

## Horizon 20 years

| model | phase | n | MAE | RMSE | Bias | MASE | is_baseline | RMSE vs best baseline |
|---|---|---|---|---|---|---|---|---|
| Ridge polynomial (deg 3, tuned) | test | 20 | 0.481 | 0.535 | -0.221 | 2.568 | False | 0.391 |
| Quadratic trend | test | 20 | 0.745 | 0.844 | -0.737 | 3.978 | False | 0.617 |
| Linear trend (last 30 yrs) | test | 20 | 1.122 | 1.195 | -1.122 | 5.992 | False | 0.874 |
| Drift (baseline) | test | 20 | 1.331 | 1.368 | -1.331 | 7.108 | True | 1.000 |
| Linear trend | test | 20 | 1.655 | 1.704 | -1.655 | 8.840 | False | 1.246 |
| Persistence (baseline) | test | 20 | 2.483 | 2.505 | -2.483 | 13.259 | True | 1.831 |
| Drift (baseline) | validation | 65 | 0.400 | 0.493 | -0.366 | 2.137 | True | 1.000 |
| Linear trend (last 30 yrs) | validation | 65 | 0.456 | 0.599 | -0.268 | 2.436 | False | 1.216 |
| Linear trend | validation | 65 | 0.581 | 0.635 | -0.551 | 3.100 | False | 1.289 |
| Quadratic trend | validation | 65 | 0.557 | 0.758 | -0.371 | 2.972 | False | 1.538 |
| Ridge polynomial (deg 3, tuned) | validation | 65 | 0.902 | 1.110 | 0.827 | 4.815 | False | 2.255 |
| Persistence (baseline) | validation | 65 | 1.369 | 1.396 | -1.369 | 7.311 | True | 2.835 |

**Selection (validation phase only):** The lowest validation RMSE at horizon 20 belongs to a baseline (Drift (baseline)); no candidate model demonstrated value beyond it.

## Interval back-test (nominal 95%, horizon 10)

| Model | Empirical-interval coverage | Mean width (in) | n |
|---|---|---|---|
| Persistence (baseline) | 0.773 | 1.079 | 66 |
| Drift (baseline) | 0.773 | 1.107 | 66 |
| Linear trend | 0.606 | 1.335 | 66 |
| Linear trend (last 30 yrs) | 0.833 | 1.431 | 66 |
| Quadratic trend | 0.939 | 1.378 | 66 |
| Ridge polynomial (deg 3, tuned) | 0.621 | 1.617 | 66 |

- Classical OLS prediction interval, Linear trend: coverage 0.537 over 95 forecasts (mean width 1.14 in).
- Classical OLS prediction interval, Quadratic trend: coverage 0.632 over 95 forecasts (mean width 1.08 in).

## Reading these results honestly

- Rankings use few independent forecasts (annual data, overlapping multi-year horizons); 'no detectable difference' is common.
- Negative Bias means the model under-predicts the later, faster rise.
- Test-phase numbers were not used to choose models.
