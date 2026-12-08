# Identified Issues (baseline audit)

Severity: CRITICAL / HIGH / MEDIUM / LOW / IMPROVEMENT. "Status" is updated as the upgrade proceeds
(see `IMPLEMENTATION_PROGRESS.md`).

## HIGH

**H-1 CI never runs.** `.github/workflows/ci.yml` is deleted in the working tree (`git status`: ` D`). In HEAD it triggers on
`branches: [main]` but the repository branch is `master`. README badge still contains the placeholder `USERNAME`.

**H-2 Model selection uses in-sample R-squared** (`analysis.compare_models`, `best_model`). A degree-2 polynomial nests the line, so
its in-sample R-squared can never be lower; "best model" is therefore decided by construction. No out-of-sample test, no baseline.
Exploratory check (rolling origin, 10-yr horizon, first fit on 60 yrs): RMSE persistence 0.96 in, linear 0.88, quadratic 0.52, drift 0.51 -
a trivial drift baseline is on par with the quadratic, which the app never shows.

**H-3 Calibration is not what the docs claim.** `data_loader._calibration_offset` applies the *mean* CSIRO-NOAA difference (+0.169 in).
Over 1993-2013 the difference has a significant trend (OLS slope +0.037 in/yr, r = 0.79, p = 1.9e-5), so no single offset is correct.
Consequences, all computed from the file: in 2013 (the last year with both sources) calibrated NOAA sits **0.158 in below** CSIRO, so the records are not aligned at the splice
(the docstring's "continuous by construction" only holds for the *overlap mean*; the visible 2013->2014 step is just -0.027 in because NOAA itself rose 0.13 in that year, which masks the mismatch);
the 2023 level ranges from 10.37 in (21-yr mean offset) to 10.83 in (3-yr offset) depending on window (0.46 in spread).
Also, per EPA documentation, CSIRO is GIA-corrected and NOAA is not, so the two are not the same quantity.

**H-4 Hard-coded scientific conclusions.** `analysis.generate_insights` always appends "suggesting the true rise is accelerating rather than constant";
the Methodology tab says the polynomial R-squared "corroborates" acceleration. A higher in-sample R-squared of a nested curve is not evidence of physical acceleration.

**H-5 Uncertainty is overconfident.** The 95 % intervals (`fit_linear`/`fit_polynomial`) assume independent errors. Residual lag-1 autocorrelation is 0.91
(linear) / 0.69 (quadratic); Durbin-Watson 0.17 / 0.62; AR(1) effective sample size ~ 6.6 of 144. Slope p-values and intervals are not valid as displayed,
and the intervals were never validated against held-out outcomes.

**H-6 Silent zero offset.** `_calibration_offset` returns `0.0` (log warning only) if columns are absent or the overlap is empty, which silently changes data.

**H-7 No validation layer or provenance.** Only file/columns/empty checks. No range, dtype, duplicate-year, ordering, unit or boundary checks;
no source URL, licence, retrieval date, checksum or processing history anywhere in the repo.

**H-8 Certification function is broken on the shipped CSV (since v1.0.0).** `draw_plot()` regresses on `CSIRO Adjusted Sea Level` without dropping the
10 trailing rows (2014-2023) that have no CSIRO value, so `linregress` returns NaN and both best-fit lines contain only NaN (verified: last y-value of each line is `nan`).
Fix (v3.0.0): one `dropna` line; signature, labels, title, return value and saved file unchanged. The grader's original 134-row file was never affected.

## MEDIUM

**M-1 Test count claims are wrong.** README, CHANGELOG and the v2.0.0 commit say "35 tests"; `pytest` collects 28 (27 pass, 1 skip).
**M-2 Version drift.** README badge `v2.0.0`, `pyproject.toml` 2.1.0, `src.__version__` 2.2.0, latest tag `v2.0.0`.
**M-3 Docker image drops Streamlit config.** `Dockerfile` copies `src/`, `app.py`, `main.py`, the CSV - not `.streamlit/` - so the theme is absent in containers. Container runs as root.
**M-4 No test of the certification contract.** Nothing asserts `draw_plot()` still returns the figure the freeCodeCamp grader expects.
**M-5 Dashboard untested.** No test imports `app.py`; plot tests are skipped when Plotly is absent.
**M-6 Data terms undocumented.** No licence/attribution/retrieval date for EPA/CSIRO/NOAA data; the CSV's origin file is unrecorded.

## LOW

**L-1** `RegressionResult.predict: "callable"` is not a valid type; closures with default-arg captures are hard to test/pickle.
**L-2** `fit_polynomial` regresses on raw calendar years (x ~ 2000, x^2 ~ 4e6): works for degree 2 but is ill-conditioned for higher degrees.
**L-3** `logging.basicConfig` is called at import time in `app.py`.
**L-4** `.gitignore` lacks `.env`, `data/processed`, build/venv variants; no `.env.example`.
**L-5** `requirements-dev.txt` has no type checker; no `mypy`/format check in CI.

## IMPROVEMENT

**I-1** Multi-page product structure, dark brand theme, downloadable reports. **I-2** Dynamic, computation-linked insights. **I-3** Sensitivity analyses (calibration window, start year).

## Not found (checked)

No hard-coded secrets, no `eval`/`exec`, no untrusted file upload path, no machine-specific absolute paths in source.
