# Model Methodology

## Series and units
Spliced annual global mean sea level in inches (anomaly). A CSIRO-only option (1880-2013) removes the calibration assumption.

## Statistics (`src/analytics`)
* Trend = OLS slope on centred years. Annual sea level is strongly autocorrelated, so three standard errors are computed: classical OLS (optimistic), Newey-West HAC
  (Bartlett kernel, bandwidth floor(4(n/100)^(2/9))) and an AR(1) effective-sample-size adjustment. The **conservative** interval/p-value used in the UI is the wider/larger of HAC and AR(1).
* Theil-Sen is shown as a robust cross-check. Mann-Kendall was deliberately not used (it assumes independence).
* Acceleration = twice the quadratic coefficient, tested with the same conservative inference. Measured size of this test on simulated straight-line data: about 4 % false positives
  with iid noise and about 8 % with AR(1) phi = 0.8 (nominal 5 %) - mildly liberal under strong persistence.
* Change-point detection: **not implemented** (the series is too short and serially dependent to justify it); start-year sensitivity is provided instead.

## Models (`src/models`)
Baselines: *Persistence* (last value), *Drift* (last value + average historical annual change). Candidates: *Linear trend*, *Linear trend (last 30 yrs)*, *Quadratic trend*,
*Ridge polynomial (deg 3)* with penalty chosen by an inner rolling-origin search on training data only. Regression uses centred, scaled years (condition number < 50).
ARIMA was not implemented (statsmodels is not available in the build environment; adding an untestable model would not be defensible).

## Validation (`src/evaluation`)
Expanding-window rolling-origin: at each origin year the model is refitted on data up to that year and forecasts 1..30 years ahead. First training span 40 years. Targets in the last
`test_years` (default 20) years are a held-out **test phase**; earlier targets are the **validation phase** used for selection. No shuffling. Metrics: MAE, RMSE, bias, MASE
(R-squared is not used for forecasting skill; MAPE is guarded and unused because the series is an anomaly near zero).
A model is called better than a baseline only if a Diebold-Mariano test (squared error, Harvey-Leybourne-Newbold correction, Bartlett HAC lag h-1) supports it.
A lower RMSE alone is reported as a ranking, not as evidence. When the HLN correction is undefined (too few overlapping paired forecasts for the horizon, e.g. 20 test cases at h = 20) the test is reported as "not possible" with the reason, never as a win or loss.
Reading results: model *selection* uses the validation phase only; the *test* phase is a one-time held-out report; *significance* (DM) is separate from RMSE ranking; and the number of forecast cases (`Forecast cases` column in `MODEL_EVALUATION.md`) limits every conclusion. The per-horizon summary there is generated, not hand-written.

## Uncertainty
* Parameter confidence interval - uncertainty of a coefficient.
* Classical OLS prediction interval - assumes independent errors; shown only for contrast and back-tested (its realised 95 % coverage at horizon 10 is in `MODEL_EVALUATION.md`).
* **Empirical interval (default)** - quantiles of real rolling-origin errors at the same horizon, using only errors observable at the forecast origin. Back-tested coverage is reported per model.
* Model uncertainty - spread across models/windows/degrees (Uncertainty page). Scenario/physical uncertainty - not modelled.

## Diagnostics (`src/diagnostics`)
Durbin-Watson, lag-1 and Ljung-Box autocorrelation, ACF, Jarque-Bera, Breusch-Pagan (against time), AR(1) effective sample size, error-by-horizon, error over time, forecast revisions when the
origin moves, design-matrix condition number. Interpretation sentences are generated from the statistics.


## CSIRO-NOAA overlap difference: inference (Phase 4.1 review)
**Question.** Does the CSIRO-minus-NOAA difference trend over the 1993-2013 overlap (21 annual values)? If so, a constant offset is not adequate.

**Defect found and corrected.** `calibrate()` previously reported the *classical OLS* p-value of that trend (p = 1.9e-05). Annual differences are serially correlated (lag-1 autocorrelation of the residuals about 0.38, effective n about 9.5 of 21), so the OLS p-value is optimistic and contradicted the project's own rule of quoting the conservative inference. `calibrate()` now uses the conservative rule - the larger of the Newey-West HAC and AR(1)-effective-n p-values (p = 0.0059) - and keeps the OLS value in `diff_trend_p_ols` for comparison. The conclusion is unchanged (constant offset not adequate); only the quoted p-value and its description changed. With fewer than 8 overlap years robust inference is not possible and the OLS value is used and labelled as such.

**Methods compared** (`overlap_difference_inference`, shown on the Pipeline page and in `DATA_QUALITY.md`): OLS; Newey-West HAC (Bartlett kernel, automatic lag); AR(1) effective sample size; the conservative rule; a residual **circular block bootstrap** (blocks of 3 and 5 years, 4000 resamples, seeded, residuals rescaled by sqrt(n/(n-2))); and Theil-Sen as a robust slope.

**Measured false-positive rates** on 21-year series with *no* trend (nominal 5 %; 2000 seeded replications per cell; reproduce with `python -m scripts.simulate_overlap_inference`; synthetic AR(1) noise is used only to measure the tests):

| AR(1) phi | OLS | Conservative (HAC / AR(1)) | Circular block bootstrap L=3 | Circular block bootstrap L=5 |
|---|---|---|---|---|
| 0.000 | 0.052 | 0.043 | 0.104 | 0.135 |
| 0.400 | 0.196 | 0.116 | 0.189 | 0.230 |
| 0.800 | 0.489 | 0.193 | 0.382 | 0.406 |

**Reading.** (1) OLS is badly optimistic under persistence (49 % at phi = 0.8). (2) The conservative rule is closer to nominal but still too liberal when persistence is strong (19 % at phi = 0.8); it is adequate for iid noise (4 %). (3) The block bootstrap does **not** fix this for a series this short: it is liberal even for iid noise (10-14 %), so it is reported only as a sensitivity check and never used as the decision rule. (4) The measured persistence of the real differences is moderate (lag-1 about 0.4), so the true error rate of the conservative rule is likely between its phi = 0.4 and iid values; its p-value (0.006) should be read as "clearly below 0.05 but approximate". All methods place the slope at +0.032 to +0.037 in/yr with intervals above zero; the effect is also large in practical terms (about 0.7 in over the overlap against a difference standard deviation of 0.29 in).

**Limits and assumptions.** The linear-trend model for the difference, stationary errors around it, and about 20 observations; HAC needs a lag choice (automatic here) and is unreliable at this n; the bootstrap assumes the residual dependence is captured by short blocks. Statistical significance does not remove the main scientific caveat: CSIRO and NOAA measure slightly different quantities (GIA treatment), so a trending difference may be real physics, a processing artefact, or both. The calibration-window sensitivity table and the CSIRO-only series remain the primary protection against over-trusting the splice.
