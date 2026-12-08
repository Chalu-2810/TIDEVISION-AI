# Project Audit — baseline before the TIDEVISION AI upgrade

Audit date: 2026-11-21. Scope: the repository as received (`sea_level_predictor.zip`, git tag `v2.0.0`, HEAD `845c0b6`).
Everything below was verified by reading the files or running the command shown; nothing is taken from the README.

## 1. What the repository is

A freeCodeCamp "Sea Level Predictor" certification solution (`sea_level_predictor.py`, `main.py`) extended with a
Streamlit/Plotly dashboard (`app.py`, `src/`), Docker files, and 3 test modules.

| Item | Verified fact |
|---|---|
| Python files | `main.py`, `sea_level_predictor.py`, `app.py` (584 lines), `src/{__init__,data_loader,analysis,visualization}.py`, 3 test modules, `conftest.py` |
| Dataset | `epa-sea-level.csv`, 144 rows x 5 columns, annual, 1880-2023, inches |
| Git history | 3 commits / tags `v1.0.0`, `v1.0.1`, `v2.0.0`, branch `master` |
| Working tree | `.github/workflows/ci.yml` is **deleted** (present in HEAD, absent on disk) |

## 2. Baseline commands and results (executed)

| Command | Result |
|---|---|
| `python3 -I -m pytest -q -p no:cacheprovider` | **27 passed, 1 skipped** in 0.9 s. Skip reason: `could not import 'plotly'` (tests/test_visualization.py:13) |
| `streamlit`, `plotly`, `statsmodels` import | **not installed** in the audit environment; the dashboard could not be started and was not UI-tested |
| `python3 --version` | 3.13 (project declares `>=3.10`) |

## 3. Dataset facts (computed from the file)

* Years 1880-2023, strictly increasing, no duplicates, step 1.
* CSIRO column: 134 values (1880-2013). NOAA column: 31 values (1993-2023). Overlap: 21 years (1993-2013).
* CSIRO value for 1880 is exactly 0, i.e. the series is an anomaly relative to 1880 by construction.
* Error-bound columns exist for the 134 CSIRO years only; EPA documents them as +/- 1 standard deviation.
* Coverage is **global mean sea level** (CSIRO tide-gauge reconstruction; NOAA satellite altimetry, 66S-66N) -
  not a single station. Source: EPA indicator documentation (see `DATA_SOURCES.md`).

## 4. Strengths to preserve

* Certification contract intact: `draw_plot()` and `main.py` are untouched since v1.0.0.
* Clean separation of loading / analysis / plotting; a domain exception (`DataLoadError`).
* Honest in-sample caveat in the Methodology text; fail-loud when a merged row would be NaN.
* Tests pass; sensible Ruff config; Docker health check present.

## 5. Findings summary

See `IDENTIFIED_ISSUES.md` for evidence per finding. Counts: 0 CRITICAL, 8 HIGH, 6 MEDIUM, 5 LOW, 3 IMPROVEMENT.

The most consequential problems are scientific rather than syntactic:

1. Models are ranked by **in-sample R-squared**, so the nested polynomial always "wins" (H-2).
2. The CSIRO->NOAA splice uses a **constant mean offset although the offset itself trends** (slope +0.037 in/yr, p = 1.9e-5, n = 21); calibrated NOAA sits 0.158 in below CSIRO in 2013, so the claim of a seamless splice does not hold (H-3).
3. Residuals are **strongly autocorrelated** (Durbin-Watson 0.17 for the linear fit, lag-1 r = 0.91, effective n ~ 7 of 144), so the displayed 95 % intervals are far too narrow (H-5).
4. Interpretive statements are **hard-coded** ("the true rise is accelerating") instead of derived from computation (H-4).
5. CI can never run: the workflow file is deleted locally and, in HEAD, triggers on `main` while the branch is `master` (H-1).

## 6. Environment limits that affect this project

No network package installs, no shell downloads from non-allow-listed sites, and no Streamlit/Plotly. Therefore the new
dashboard code can be written and statically checked here but **not launched**; this is reported as such in the final status table.
