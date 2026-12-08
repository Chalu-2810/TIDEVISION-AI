# Phase 7 - acceptance report (stages 1-7 implemented; real-environment validation BLOCKED)

Labels: **PASSED**, **FAILED**, **BLOCKED** (environment prevents it), **NOT RUN**, **NEEDS REVIEW** (implemented, but its visual/behavioural result has not been observed), **NOT STARTED**.
Plan, audit and stage table: [`PHASE7_PLAN.md`](PHASE7_PLAN.md). Baseline: Phase 6.1 (`653661c`).

## Current status (updated at stage 8.1; see the Stage 8 section for the final eight-stage matrix)
| Stage | Implemented and tested at logic level | Browser validation |
|---|---|---|
| 1 Overview and design system | yes | BLOCKED |
| 2 Historical Explorer | yes | BLOCKED (2.1 attempted twice) |
| 3 Climate Analytics Laboratory (page 11) | yes | BLOCKED (3.1 attempted) |
| 4 Predictive Climate Intelligence (page 12) | yes | BLOCKED (4.1 attempted) |
| 5 Model Intelligence (page 07 upgraded) | yes | BLOCKED (not attempted: no browser; guide section I) |
| 6 Uncertainty & Sensitivity Laboratory (page 08 upgraded) | yes | BLOCKED (not attempted: no browser; guide section J) |
| 7 Enterprise Report Centre (page 09 upgraded) | yes | BLOCKED (not attempted: no browser, no real downloads; guide section K) |
No stage has real-browser evidence in this repository: Streamlit and Plotly cannot be installed in the build environment (no network), so nothing has been launched, no screenshot exists, and no download button has been exercised. Everything below dated before stage 2 describes stage 1 only; the sections for later stages follow it. Project status: release candidate, not production-ready, not deployed; Stage 8 (final validation) executed locally, see the Stage 8 section. Only the **consolidated Windows checklist** ([`WINDOWS_VALIDATION_GUIDE.md`](WINDOWS_VALIDATION_GUIDE.md)) can move any BLOCKED row to PASSED/FAILED, and only for checks someone actually observed. Implemented-and-unit-tested does not mean accepted.

## What this iteration delivers (historical, Stage 1 record: design-system foundation + executive Overview)
* **Components** (`src/visualization/dashboard_components.py`): `kpi_card_html` now carries definition, period and source (tooltip, `aria-label`, visible text; old 3-argument calls still work); `section_header_html`, `empty_state_html` / `error_state_html` (ARIA roles), `badge_strip_html`, and `provenance_badges(bundle)` - derived from the checksum result, the validation report and the source registry, so origin/retrieval/licence read **UNKNOWN / UNVERIFIED** unless the registry records them.
* **Overview KPIs** (6, down from an unbounded list): latest processed observation, coverage, long-term trend, recent trend (2000-2023), selected model with **validation** RMSE against the best candidate, calibration offset with its overlap years. Every value is computed; tests recompute the trends and compare.
* **Chart**: `history_chart(..., mark_source_transition=True)` adds a dotted line and label at the CSIRO to NOAA (processed) boundary, computed from the data (2013.5), default off so other pages are unchanged.
* **Theme/CSS** (`themes.py`): spacing scale, `TEXT_PAIRS` token table, keyboard `:focus-visible` ring, `prefers-reduced-motion`, narrow-screen rules, no external resources.
* **Overview page**: status strip, scope note, calibration limits (still prominent), two KPI rows of three, annotated history chart, insights. Provenance caption now comes from the derived strip.
* Not changed: scientific methods, certification files, raw data, checksums, governance, CI guard.

## Acceptance matrix (historical: Stage 1 snapshot, 287 tests; "NOT STARTED" below describes the state at Stage 1 and is superseded by the table above and the Stage 8 matrix)
| Area | Status | Evidence / reason |
|---|---|---|
| Dashboard redesign | **NEEDS REVIEW** (Overview only; 7 other pages NOT STARTED) | code and structure tested; **no screenshots** exist - real rendering BLOCKED (no Streamlit/Plotly, no PyPI). Visual quality is unverified |
| Navigation | **BLOCKED** (real); stand-in **PASSED** | all 10 page scripts execute against the stand-in without errors; real navigation/AppTest not possible |
| Historical analysis | **PASSED** (analytics) / **NOT STARTED** (explorer redesign, stage 2) | analytical results covered by existing tests; KPI trend values re-derived independently in new tests |
| Forecasting | **PASSED** (unchanged engine) / **NOT STARTED** (forecast centre, stage 4) | no change to models or evaluation |
| Diagnostics | **PASSED** (unchanged) / **NOT STARTED** (stage 5) | metric explanations for MAE/RMSE/R2 not yet added |
| Uncertainty | **PASSED** (unchanged) / **NOT STARTED** (stage 6) | |
| Data provenance | **NEEDS REVIEW**: still UNKNOWN/UNVERIFIED | nothing new retrievable here; EPA 1880-2023 file, URL, date, licence not established; status strip displays this honestly |
| Data integrity | **PASSED** | `--verify-only` match, `3664535a...bf5`; pipeline rebuild exit 0 |
| Automated tests | **PASSED with documented skips** | 287 passed, 0 failed, 2 skipped (Plotly module; real Streamlit AppTest), Python 3.13.18; +28 new tests (26 design-system + 2 doc-link cases); each new test class mutation-checked (low-contrast colour, missing definition, mispositioned annotation all caught) |
| CI guard | **PASSED** (tests) | 37 guard tests pass; real-suite guard exits 1 on the 2 environment skips, with and without `FORCE_COLOR=1` |
| Ruff / mypy | **PASSED** | clean / no issues in 38 source files |
| Certification | **PASSED** | `main.py` exit 0, certification tests pass, files unmodified |
| Accessibility | **PARTIAL**: contrast **PASSED** (measured), rest **NEEDS REVIEW** | all 9 tracked text/background pairs >= 4.5:1 (lowest 5.49:1); focus ring, reduced-motion, narrow-screen CSS present but not observed in a browser; no desktop/laptop/tablet/narrow check, no keyboard test |
| Streamlit launch, Plotly rendering, AppTest | **BLOCKED** | packages not installable |
| Screenshots | **BLOCKED** | none captured, none fabricated |
| Exports (downloaded files) | **BLOCKED** | UI cannot run; generators covered by integration tests only |
| Docker | **BLOCKED** | no daemon |
| Security (`pip-audit`) | **BLOCKED** | not installed, no network; no clean scan is claimed |
| GitHub Actions | **NOT RUN** | no credentials; no run exists |
| Deployment | **BLOCKED** | none performed; handoff below and in `DEPLOYMENT_GUIDE.md` |
| Documentation | **PASSED** (consistency tests) | README, plan, this report agree; no claim exceeds the evidence |

## Stage 2 - Historical Sea-Level Explorer (acceptance, logic level)
| Requirement | Status | Evidence |
|---|---|---|
| Historical Explorer redesign | **PASSED** (code) / **NEEDS REVIEW** (look) | `02_explorer.py` rebuilt on Stage 1 components; runs against the stand-in Streamlit with no `st.error` |
| Interactive time-series chart | **PASSED** (spec) / **BLOCKED** (rendering) | controls change the spec (rolling, trend, transition annotation, period, series); Plotly never rendered |
| Historical KPIs | **PASSED** | 8 KPIs checked against independent NumPy; recalculated per range; every card has unit, period, definition |
| Decadal analysis | **PASSED** | aggregation checked against manual decade; partial 1880s/2020s labelled, no change computed from partial decades |
| Distribution analysis | **PASSED** | histogram and outlier table on annual changes (deliberate: a histogram of trending levels mostly shows period length); outliers flagged, never removed (1882, 1884 at robust z 3.5) |
| Period comparison | **PASSED** | means, difference, counts, rate difference with conservative z; overlap/inverted/out-of-record windows rejected; no percentage of baseline-relative levels |
| Rolling averages | **PASSED** | exact synthetic fixture and real-data window check; centred, edges empty, even/short/oversized windows rejected |
| Historical data table / CSV | **PASSED** (content) / **BLOCKED** (UI download) | CSV round-trip equals the selection; units in headers; empty cells for missing values; no internal columns |
| Automated tests | **PASSED with documented skips** | 316 passed, 0 failed, 2 skipped (Plotly module; real Streamlit AppTest); 29 new tests; mutation checks: centred=False, decade-change rule and overlap rule caught |
| Dataset checksum | **PASSED** | `--verify-only` match `3664535a...bf5` |
| Stage 1 Overview regression | **PASSED** | all 26 design-system tests and the Overview page test pass unchanged |
| Certification | **PASSED** | `main.py` exit 0, certification tests pass |
| CI guard / Ruff / mypy | **PASSED** | guard exits 1 on the 2 environment skips; ruff clean; mypy clean (39 files) |
| Browser rendering, controls, narrow layout, screenshots | **BLOCKED** | Streamlit/Plotly not installable here; none captured |

**Definitions.** Net change = last minus first annual value; mean annual change = mean of year-over-year differences; rolling mean = centred, odd window, no edge padding; decade = calendar decade, complete only with 10 years in the selection; outlier = |robust z| > 3.5 on annual changes. **Statistical assumptions.** Trend = OLS slope with the larger of HAC (Newey-West) and AR(1) effective-n uncertainty, because residuals are autocorrelated; it describes the chosen window and is not a physical rate or proof of acceleration. The NOAA-processed view has only the 2014-2023 years (10 values). **Limitations.** Series is a global mean on an assumption-based CSIRO-NOAA splice; histogram of levels not offered; no Streamlit caching added (computations are cheap and the cached bundle is not mutated, tested).

### Stage 2.1 - real-environment validation attempt (2026-11-29)
| Step | Status | Evidence |
|---|---|---|
| Environment assessment | done | Python 3.13.18; `import streamlit` and `import plotly` fail; `/usr/bin/google-chrome` and Python Playwright are present |
| Install declared dependencies | **BLOCKED** | `pip install streamlit plotly` fails: `pypi.org` name resolution failed (no network); `pip download` and `npm view plotly.js` also fail; no local copies of either package exist on the machine (searched the filesystem) |
| `streamlit run app.py` | **NOT RUN** | cannot start without Streamlit |
| Interaction validation (all 18 listed controls/outputs) | **BLOCKED** | no running app; only the stand-in tests from Stage 2 apply (they do not prove rendering) |
| Scientific-presentation check in a browser | **BLOCKED** | wording verified only in source and by stand-in page tests |
| Screenshots at 1440 / 1280 / 768 / 640 px, keyboard focus, table overflow | **BLOCKED** | none captured; no static-HTML or mock substitute was made |
| Real CSV download | **BLOCKED** | CSV bytes verified by round-trip tests only |
| Defects found / corrected | none identified | no defect could be observed, so no code was changed in 2.1 |
| Regression gate | **PASSED with documented skips** | 316 passed, 0 failed, 2 skipped (Plotly module; real Streamlit AppTest); guard exits 1 on those 2 environment skips (expected, not suppressed); ruff clean; mypy clean (39 files); `--verify-only` match `3664535a...bf5`; `main.py` exit 0 |

Stage 2.1 changed no application code. **Browser validation is unachieved, not passed.** To complete it elsewhere: install `requirements-dev.txt`, run `streamlit run app.py`, exercise the 18 items in the Stage 2.1 list at the four widths, save screenshots under `assets/screenshots/`, download the CSV and compare it with the table, then record results here.

### Stage 2.1 (second attempt, 2026-11-29 14:40 IST) - environment report and result
**Environment:** Linux 6.18.44, Python 3.13.18; pandas 3.0.5, NumPy 2.5.3, SciPy 1.18.1, matplotlib 3.11.2, reportlab 5.0.1, openpyxl 3.1.5, pytest 9.1.1, mypy 2.3.1, Playwright 1.63.0 (Python), `/usr/bin/google-chrome` present. Streamlit and Plotly: not installed.
**Step A - BLOCKED.** `python -m venv /tmp/venv_tv` succeeded; `pip install -r requirements-dev.txt` in it failed: `Failed to resolve 'pypi.org' ... Name or service not known` then `ERROR: No matching distribution found for streamlit<2.0,>=1.57`. `import streamlit` / `import plotly` raise `ModuleNotFoundError`. As instructed, dependent browser checks were stopped.
**Step B - actual results (exit codes):** `pytest -rs` 0 (316 passed, 0 failed, 2 skipped: Plotly module, real-Streamlit AppTest); `ci_pytest_guard.sh` 1 (the guard rejects those 2 environment skips, intended); `ruff check .` 0; `mypy` 0; `--verify-only` 0 (checksum match); `main.py` 0.
**Steps C and D - NOT RUN / BLOCKED:** app not launched; the 18 Explorer controls/outputs, scientific wording in the browser, CSV download, responsive widths (1440/1280/768/640), Tab order, focus rings, overflow, clipping, legend/annotation collisions are all unverified. No screenshots exist under `assets/screenshots/`; none were fabricated. No defects observed; no code changed.
**Acceptance rule:** Stage 2 is **not accepted**; the essential browser checks remain BLOCKED.

**Stage 2 is not fully accepted: UI validation is BLOCKED.** Stage 3 must not start until an independent review.

## Stage 3 - Climate Analytics Laboratory (acceptance, logic level)
**Baseline:** Stage 2 at `a71469d` (docs `80b187e`). The brief says Stage 2 completed real-browser validation; this repository contains no browser evidence, screenshots or run record, and Stage 2.1 above remains BLOCKED. That limitation is carried forward, not cleared.
| Requirement | Status | Evidence |
|---|---|---|
| ACF/PACF, residual diagnostics, heteroskedasticity, normality | **PASSED** | PACF equals the Yule-Walker solution at every lag (independent check); real data: Ljung-Box p < 0.001, Durbin-Watson < 0.5, lag-1 > 0.7; white-noise fixture not flagged |
| Autocorrelation-aware vs conventional inference | **PASSED** | six methods side by side; classical < HAC < AR(1) interval widths on the full record; conservative = wider of HAC/AR(1) |
| Change-point | **PASSED** (method) / exploratory (finding) | known-break fixture recovered within 3 years; straight-line fixture not rejected; sup-F equals independent nested-model F; deterministic; on the shipped data the best break is 1990 with bootstrap p < 0.05 (a statistical summary, not a dated physical event) |
| Acceleration sensitivity | **PASSED** (method) / exploratory (finding) | known quadratic recovered; windows under 30 years skipped; summary states curvature is not evidence of physical acceleration |
| Uncertainty / bootstrap / short-sample handling | **PASSED** | seeded block bootstrap; < 15 years (diagnostics) and < 30 years (change-point) give empty states; warning under 40 years |
| Lab page, controls, downloads | **PASSED** (stand-in) / **BLOCKED** (browser) | page runs on the stand-in with no `st.error`; invalid, short and empty branches tested; report and CSV content tested |
| Reproducible report | **PASSED** | contains period, units, parameters, seed, SHA-256, provenance status (UNKNOWN/UNVERIFIED shown as such), methods, results, limitations; byte-identical on rerun |
| Regression | **PASSED with documented skips** | 346 passed, 0 failed, 2 skipped (Plotly module; real AppTest); guard exits 1 on those skips; ruff, mypy (40 files) clean; `--verify-only` match; `main.py` exit 0 |
| Real Streamlit/browser | **BLOCKED** | Streamlit/Plotly cannot be installed here; no screenshots |
**Methodology.** Residuals are from the OLS line. Slope uncertainty: classical OLS, Newey-West HAC, AR(1) effective n, their wider interval (quoted), Theil-Sen (robust, not autocorrelation-aware), circular block bootstrap (block = ceil(n^(1/3)) by default). Change-point: continuous broken line with one hinge, candidates trimmed 15% at each end by default, sup-F over candidates, p by 300+ block-bootstrap repetitions of the whole search under the straight-line null. Acceleration: 2 x quadratic coefficient with HAC/AR(1) conservative inference. **Limits.** One break only; the break year is poorly determined (see the F profile); tests are approximate under autocorrelation; short windows are unstable; the series is a global mean on an assumption-based splice; none of this is physical attribution or a projection.

### Stage 3.1 - browser validation attempt (2026-11-30)
Repository confirmed at `74759f3` (clean tree). `pip install -r requirements-dev.txt` in the isolated venv again failed (`No matching distribution found for streamlit<2.0,>=1.57`; PyPI unreachable); `import streamlit` / `import plotly` raise `ModuleNotFoundError`. Missing Stage 2 browser evidence: none exists in the repository (see Stage 2.1).
| Check | Status |
|---|---|
| Real-browser validation of the Laboratory (every control, diagnostic charts, report generation, CSV downloads) | **BLOCKED** |
| Desktop/laptop/tablet/mobile viewports, keyboard focus, console and application logs | **BLOCKED** |
| Screenshots | **BLOCKED** (none exist; none fabricated) |
| Values derived from dataset and parameters | **PASSED** at logic level only (independent recomputation in tests); not observed in a browser |
| Provenance, limitation and interpretation wording visible and accurate | **PASSED** in source and stand-in page tests; **NEEDS REVIEW** as rendered |
| Defects found / fixed | none observed; no code changed |
| Regression gate (actual exit codes) | pytest 0 (346 passed, 0 failed, 2 skipped: Plotly module, real AppTest); `ci_pytest_guard.sh` 1 (rejects those 2 environment skips, expected); ruff 0; mypy 0; `--verify-only` 0; `main.py` 0 |

**Stage 3 is not accepted.** Local validation steps: (1) `pip install -r requirements-dev.txt`; (2) `pytest -rs` should then show 0 skips and the guard exit 0; (3) `streamlit run app.py`, open Climate Analytics Laboratory; (4) at 1440, 1280, 768 and 390-640 px exercise every control (period, Ljung-Box lags, ACF/PACF lags, bootstrap draws, trimming, start/end years), the short-period (<15 years), inverted-period and <30-year change-point states, and check the three downloads against the on-screen tables; (5) check Tab order, focus rings, browser console and the Streamlit log; (6) save screenshots to `assets/screenshots/` and record results here.

## Stage 4 - Predictive Climate Intelligence (acceptance, logic level)
**Baseline:** Stage 3 `74759f3` (docs `ee30d2c`). The brief says earlier stages were browser-validated; this repository holds no such evidence (Stages 2.1 and 3.1 are BLOCKED), so that limitation is carried forward.
| Requirement | Status | Evidence |
|---|---|---|
| Model set appropriate to the data | **PASSED** | persistence, drift, linear, linear (last 30 yrs), quadratic, tuned ridge cubic (accepted) + Theil-Sen and Holt (extensions); no deep learning |
| Chronological split, rolling origin, multiple origins, no leakage | **PASSED** | corrupting every value after the training end leaves forecasts, errors, metrics and selection byte-identical; truncating the data gives the same result; validation targets all precede test targets |
| Selection by validation only | **PASSED** | selected model equals the independent argmin of validation RMSE; test-phase values cannot change it |
| Metrics | **PASSED** | MAE, RMSE, MASE, bias recomputed from the backtest errors; RMSE relative to the best baseline |
| Prediction intervals (not confidence intervals) | **PASSED** | equal independent empirical error quantiles; width grows with level; absent (with warning) where fewer than 20 errors exist |
| Sensitivity to training period | **PASSED** | forecast by training start (1880/1920/1950/1980); spread reported as model-assumption uncertainty outside the interval |
| Residual diagnostics | **PASSED** | in-sample, reuses the existing diagnostics; described as fit, not skill |
| Exports and report | **PASSED** | four downloads; CSV round-trips; report contains checksum, provenance (UNKNOWN/UNVERIFIED), parameters, windows, methodology, metrics, uncertainty, limitations |
| Page, controls, empty/error states | **PASSED** (stand-in) / **BLOCKED** (browser) | horizon, training start/end, level, model choice; short window, no models, long horizon, hindcast tested |
| Regression | **PASSED with documented skips** | 380 passed, 0 failed, 2 skipped; guard exits 1 on those skips; ruff, mypy (42 files) clean; `--verify-only` match; `main.py` exit 0; pipeline rebuild exit 0 (generated timestamp reverted) |
| Real Streamlit/browser | **BLOCKED** | not installable here; no screenshots |
**Actual validation result on the shipped data (horizon 10, validation targets 1920-2003, test targets 2004-2023):** the model selected by validation is **Drift (baseline)** (validation RMSE 0.372 in); no candidate beat it there. On the held-out test phase Holt smoothing had the lowest RMSE (0.551 in vs 0.762 for drift), but the test phase is reported, never used for selection, and 20 test targets are few. The 2033 point forecasts of the eight models range from 9.11 in (Theil-Sen) to 11.72 in (ridge cubic); that spread is model uncertainty, larger than the selected model's own interval. Linear-trend forecasts vary with the training start from 9.52 in (1880) to 11.16 in (1980).
**Methodology and limits.** Expanding-window refit at every origin (first training window 40 years); intervals are empirical quantiles of past errors at the same horizon (prediction intervals for future annual values); an interval assumes future errors resemble past ones; horizons beyond 20 years have few errors; models extrapolate the training pattern only (no ice-sheet, emission or regional physics); the record is a splice of two instruments joined with a constant offset (assumption); not a climate projection; polynomial curvature is not evidence of physical acceleration.

### Stage 4.1 - browser validation attempt (2026-11-30)
Repository confirmed at `9c635ea`, clean tree. `pip install -r requirements-dev.txt` in the isolated venv failed again (`No matching distribution found for streamlit<2.0,>=1.57`; PyPI unreachable); `import streamlit` raises `ModuleNotFoundError`.
| Check | Status |
|---|---|
| A. 19 browser checks (horizon, training start, last training year, interval level, model multiselect, displayed model, validation/test presentation, forecast and comparison charts, backtest metrics, residuals, sensitivity, four downloads, empty selection, insufficient window, long-horizon warning, hindcast) | **BLOCKED** - not launched; the stand-in page tests cover the empty, short-window, long-horizon and hindcast branches only |
| B. 1440/1280/768/390-640 px, keyboard, focus, chart readability, overflow, clipping, console and logs | **BLOCKED** |
| Screenshots | **BLOCKED** - none captured, none fabricated |
| C. Selection not chosen with test metrics | **PASSED** (code and tests: independent argmin of validation RMSE; test-phase tampering cannot change it) |
| C. Intervals labelled prediction intervals, not parameter CIs | **PASSED** in source, report and page text; **NEEDS REVIEW** as rendered |
| C. Splice limitations and extrapolation disclaimer visible | **PASSED** in source (warning callout and calibration banner on the page); **NEEDS REVIEW** as rendered |
| D. Regression gate (actual exit codes) | pytest 0 (380 passed, 0 failed, 2 skipped: Plotly module, real AppTest); `ci_pytest_guard.sh` 1 (rejects those 2 environment skips, expected); ruff 0; mypy 0; `--verify-only` 0; `main.py` 0 |
| Defects found / fixed | none observed; no code changed in 4.1 |
**Stage 4 is not accepted.** Local steps: install `requirements-dev.txt`; confirm `pytest -rs` shows 0 skips and the guard exits 0; run `streamlit run app.py`, open Predictive Climate Intelligence; exercise the 19 checks at 1440, 1280, 768 and 390-640 px; check that each CSV and the Markdown report match the on-screen tables and parameters; check Tab order, focus rings, browser console and the Streamlit log; save screenshots under `assets/screenshots/` and record results here.

### Stage 4.2 - independent verification and handoff (2026-11-30)
**Package audit (actually executed).** Commit `d970f11` confirmed, clean tree. `tidevision-ai-phase7-stage4.1.zip` recomputed SHA-256 = `b76a815d9000ed49ea4aab41936d65e289bd8edc2caff773ad8889d5affea6ac` (matches the report); `testzip` clean; all 152 tracked files are byte-identical to `git show d970f11:<file>`; no `.git`, caches or generated data inside; guard script keeps mode 0755. Raw `epa-sea-level.csv` SHA-256 `3664535a...bf5`, unchanged since the v1.0.0 commit.
**Independent re-derivation** (plain NumPy/SciPy on the shipped series, not using `predictive.py`): 2033 drift forecast 11.10 in, OLS linear 9.52 in, Theil-Sen 9.11 in; expanding-window drift backtest at horizon 10 with validation targets up to 2003: n = 75, RMSE 0.372 in, MAE 0.316, bias -0.170 - all equal to the figures reported for Stage 4. The selection (Drift) and these metrics are therefore derived from the actual data.
**Code review notes (no defect found, no methodology changed):** every fit, backtest error, selection and interval uses `Year <= train_end` (tampering test); selection reads validation-phase rows only; the interval for a forecast uses signed errors of the same model and horizon whose target year is <= the training end (including test-phase targets - observable, so not leakage, but they are *not* held out from the interval); intervals are suppressed below 20 errors; Holt's constants are tuned by in-sample one-step error on the training window only and its fitted values never use the current observation; selection falls back to the longest horizon with validation errors in short windows and says so. Limits to keep in mind: expanding-window refits are not independent samples, 20 test targets are few, and the intervals assume future errors resemble past ones.
**Automated verification (exit codes):** pytest 0 (380 passed, 0 failed, 2 skipped: `tests/test_visualization.py:13` Plotly not installed; `tests/application/test_dashboard.py:132` Streamlit not installed); `ci_pytest_guard.sh` 1 (rejects those 2 skips; guard unchanged); ruff 0; mypy 0; `--verify-only` 0; `main.py` 0.
**Handoff:** [`WINDOWS_VALIDATION_GUIDE.md`](WINDOWS_VALIDATION_GUIDE.md) gives PowerShell steps for the isolated environment, regression suite, launch, the 19 checks, downloads, viewports, keyboard/focus, console/logs, screenshots and troubleshooting. No further installation attempts were made (no change in network access).
**Acceptance status:** Stage 4 **NOT ACCEPTED** (and stages 2 and 3 likewise): real rendering, interactive controls, downloads, responsive behaviour and screenshots have no evidence. Stage 5 NOT STARTED.

## Stage 5 - Model Intelligence (acceptance, logic level)
**Baseline:** Stage 4.3.1 `89699ce`. **Gate exception (recorded transparently):** the user explicitly authorised Stage 5 implementation *without* real-browser evidence for Stages 1-4. That is a decision to proceed, not evidence: Stages 1-4 remain **NOT ACCEPTED / BROWSER VALIDATION PENDING**, no browser result has been fabricated, and Stage 5 is judged on its own code, test and scientific criteria below. Page 07 was upgraded in place; the app still has twelve pages.
| Requirement | Status | Evidence |
|---|---|---|
| Pairwise Diebold-Mariano matrix | **PASSED** | every unordered pair of eligible models; statistic and p-value equal an independent autocovariance-sum recomputation (rel. 1e-9) on the real series; positive statistic = model A worse; untestable pairs listed with the reason |
| Holm adjustment over the complete family | **PASSED** | equals an independent loop implementation on 25 random vectors and the textbook example [.01,.04,.03,.005] -> [.03,.06,.06,.02]; family = all testable pairs (15 for the 6 registry models, 28 for the 8-model extended set); adjusted never below raw |
| Skill vs best baseline | **PASSED** | reference = lowest *validation* RMSE baseline (Drift); skill = 1 - RMSE/ref; R2 = 1 - MSE ratio (stated as NOT the R2 against the mean); a DM p-value and a plain-language note separate statistical from practical improvement; corrupting test data cannot change the reference (mutation-checked) |
| Auditable selection trace | **PASSED** | ordered steps; selected model and statement equal `selection_summary` at every evaluated horizon (1, 5, 10, 20); test phase shown as informational only |
| Bias with Newey-West SEs | **PASSED** | equals an independent full-matrix Bartlett computation; wider than the naive SE on autocorrelated fixtures; lag rule max(h-1, floor(4(n/100)^(2/9))) documented in code, page and report; t with n-1 df; fewer than 8 forecasts reported as not testable |
| Bias by horizon and phase | **PASSED** | table and chart for validation and test |
| Ranking stability across eras | **PASSED** | validation targets only (no test target); planted regime change is detected; winners and mean pairwise Spearman reported; thin eras flagged |
| Sensitivity to minimum training window | **PASSED** | settings compared on common validation targets (equals direct re-evaluation); test targets cannot affect it; defect found and fixed during this stage (see below) |
| Metric glossary | **PASSED** | MAE, RMSE, MASE, bias, out-of-sample R2 with units, reading and cautions |
| Page 07, controls, downloads | **PASSED** (stand-in) / **BLOCKED** (browser) | model set, horizon, phases, eras, window toggle; four downloads (metrics CSV, pairwise CSV, bias CSV, Markdown report); registry and Stage 4 extension models labelled |
| Reports | **PASSED** | Markdown holds checksum `3664535a...bf5`, Origin URL: UNKNOWN / Licence: UNVERIFIED as recorded, periods, models, methodology, multiple-comparison correction, limits; deterministic; no `nan`, no invented URLs |
| Mutation checks | **PASSED after one fix** | 10 targeted mutations (Holm running maximum, Holm multiplier, Newey-West weights, lag rule, skill sign, reference from test data, selection from test data, eras from test data, no Holm, normal instead of t): all caught; the reference-from-test mutation first SURVIVED (the test corrupted test RMSE uniformly, preserving order) and the test was strengthened so it now fails |
| Regression | **PASSED with documented skips** | 423 passed, 0 failed, 2 skipped (Plotly module, real AppTest); guard exits 1 on those skips; ruff 0; mypy 0 (43 files); `--verify-only` 0; `main.py` 0 |
| Real Streamlit/browser | **BLOCKED** | not installable here; no screenshots |
**Defect found and fixed in this stage:** `window_sensitivity` first computed the shared-target start across all horizons instead of the analysed horizon, so settings were not scored on identical targets; the test mirrored the same mistake and passed. Both were corrected and a test now asserts one common target count across settings.
**Actual results on the shipped data (horizon 10; validation targets 1920-2003; test targets 2004-2023):** the model selected by validation RMSE is **Drift (baseline)** (0.372 in), in both the 6-model registry set and the 8-model extended set; no candidate demonstrated value beyond it. Skill versus Drift is negative for every registry candidate; Linear trend is detectably *worse* (raw p = 0.029) and Persistence far worse. Of 15 registry pairs, 5 are significant before and 4 after Holm correction (validation); in the test phase 6 before and 4 after. In the 8-model extended set, 5 of 28 pairs are significant after Holm (validation). The held-out test ranking is led by Quadratic trend, which differs from the validation choice; this is informational and selection is not revised. Bias: 23 of 24 registry model/horizon cells on the test phase show a statistically nonzero under-forecast (e.g. Linear trend, h=10: -1.46 in), i.e. models trained on earlier data under-predicted the recent rise; that is a statement about these forecasts on this record, not about physical acceleration. Era winners at h=10 are Drift, Drift, then Linear trend (last 30 yrs); mean Spearman agreement of era rankings 0.20, so the ranking is not stable. With an expanding window the minimum training window does not change results on common validation targets (identical refits); it changes how many early targets are available (85/75/65/55 for 30/40/50/60 years).
**Methodology and limits.** Rolling-origin expanding-window refits; validation RMSE alone selects; the test period (about 20 years) is a major limitation: tests have little power and consecutive multi-step errors overlap, so the number of independent errors is much smaller than the number of rows. Statistical significance is distinct from practical improvement. One spliced record (CSIRO joined to processed NOAA by a constant offset; not shown to be homogeneous); global mean, not a local coastline; polynomial curvature is not evidence of physical acceleration; forecasts are statistical extrapolations, not official projections. Dataset origin URL and retrieval date UNKNOWN; licence UNVERIFIED.
**Acceptance status:** Stage 5 is **implemented and verified at logic level; browser validation PENDING (BLOCKED here)**. It is not accepted as a rendered product, and Stages 1-4 likewise remain NOT ACCEPTED. Stage 6 NOT STARTED.

## Stage 6 - Uncertainty & Sensitivity Laboratory (acceptance, logic level)
**Baseline:** Stage 5 `b463a36`. Stages 1-5 have no real-browser evidence and stay **NOT ACCEPTED / BROWSER VALIDATION PENDING**; Stage 6 is judged on its own code, test and scientific criteria. Page 08 was upgraded in place; the app still has twelve pages. **Audit:** `src/evaluation/uncertainty.py` already held the empirical-interval rule and single-horizon coverage back-tests; Stage 4 held training-start sensitivity and the prediction intervals; Stage 5 the model comparison. Those are reused, not duplicated; new work is limited to what was missing.
| Requirement | Status | Evidence |
|---|---|---|
| Coverage and width diagnostics | **PASSED** | walk-forward table equals an independent loop and the existing `backtest_empirical_coverage` aggregate; coverage and width monotone in nominal level; interval score recomputed on known values |
| Calibration by horizon and level | **PASSED** | table and calibration chart over 50/80/90/95% and horizons 1/5/10/20; planted over-confidence is flagged, iid-normal fixture is calibrated (SYNTHETIC) |
| Uncertainty about the coverage itself | **PASSED** | effective independent n = n / horizon; Wilson range equals SciPy's for integer samples; reading is "consistent with nominal (low power)" rather than "calibrated" when the range is wide |
| Error distribution and tails | **PASSED** | mean, sd, skewness, kurtosis, quantiles, worst errors, mean of worst 10% recomputed independently; short samples report "not estimated"; a systematic offset is named before tail shape |
| Block-bootstrap parameter uncertainty | **PASSED** | seeded, reproducible; bootstrap SD equals the analytic OLS forecast standard error on a SYNTHETIC line (12% tolerance); percentile range equals the requested quantiles of the draws; residuals centred; baselines (no estimated parameters) refused |
| Decomposition | **PASSED** | parameter, forecast-error, model-choice and training-window ranges recomputed independently; ranges stated as not additive and not probabilities; each unavailable component says why |
| Leakage and chronology | **PASSED** | corrupting errors whose target year follows an origin leaves that origin's interval unchanged; errors beyond the observed record do not enter the decomposition or the horizon profile; origins and prior-error counts are ordered and at least 20 |
| Wording | **PASSED** | forecast bands are "prediction intervals", never confidence intervals; the page, report and decomposition text say statistical, not physical, uncertainty; one-spliced-record and about-20-test-year limits are on the page and in the report |
| Page 08, controls, downloads | **PASSED** (stand-in) / **BLOCKED** (browser) | model set, model, horizon, level, bootstrap size and switch, error phase; three CSVs and a Markdown report; empty states for non-applicable bootstrap and short samples |
| Reports | **PASSED** | checksum `3664535a...bf5`, Origin URL: UNKNOWN / Licence: UNVERIFIED as recorded, periods, seed and block length, limits; deterministic; no `nan`; no URLs; CSVs round-trip |
| Mutation checks | **PASSED after one fix** | 11 targeted mutations (future errors allowed, effective n, interval sign, score penalty, residual centring, bootstrap percentile, decomposition and horizon profile using future errors, tail end, reading flip, seed ignored): 9 caught at once; centring and percentile level first SURVIVED and two tests were added; both now fail on the mutation. Centring is a no-op for OLS (residual mean zero), so it is tested on a Theil-Sen fit with skewed noise |
| Regression | **PASSED with documented skips** | 461 passed, 0 failed, 2 skipped (Plotly module, real AppTest); guard exits 1 on those skips; ruff 0; mypy 0 (44 files); `--verify-only` 0; `main.py` 0 |
| Real Streamlit/browser | **BLOCKED** | not installable here; no screenshots |
**Defect found and fixed in this stage:** the error-distribution table built a malformed row (one value too many) when a horizon had no errors; found by a test and fixed before any page used that path. A misleading "long over-forecast tail" reading on errors that are all negative was replaced by naming the systematic offset first.
**Actual results on the shipped data (95% nominal, walk-forward, validation and later targets):** of 18 registry model/horizon cells (horizons 1, 10, 20), 14 under-cover (realised coverage 54-94% for horizons 10 and 20, 74-89% at one year) and 4 are consistent with nominal only because the approximate range is wide (as few as 2 independent forecasts at 20 years). The empirical intervals are therefore over-confident for most models, which is a finding about this record. For Quadratic trend at 10 years the prediction interval around the 2033 forecast (10.97 in) is 1.37 in wide, the model-choice spread 2.20 in, the training-start spread 1.46 in and the bootstrap parameter range 0.60 in; for Linear trend (500 draws) they are 2.23, 2.20, 1.64 and 0.75 in. Parameter uncertainty is the smallest source, so intervals and analyst choices matter more than refit noise; this is a statement about the statistical forecasts, not about physical sea level. Interval width grows with horizon (1.02 in at 1 year to 2.04 in at 20 for Quadratic trend).
**Methodology and limits.** Intervals use only errors already observed at the forecast origin; at least 20 such errors are needed. Overlapping multi-step errors are dependent, so the effective sample size is approximated by n / horizon and coverage ranges are approximate and wide. The bootstrap is conditional on the model structure, omits the noise of the future observation and is therefore narrower than a prediction interval; it is skipped for models without estimated parameters. The test period is about 20 years. One spliced record (constant offset, not shown homogeneous); statistical uncertainty is not physical or scenario uncertainty; forecasts are not official projections. Dataset origin URL and retrieval date UNKNOWN; licence UNVERIFIED.
**Acceptance status:** Stage 6 is **implemented and verified at logic level; browser validation PENDING (BLOCKED here)**; it is not accepted as a rendered product, and Stages 1-5 likewise remain NOT ACCEPTED. Stage 7 NOT STARTED.

## Stage 7 - Enterprise Report Centre (acceptance, logic level)
**Baseline:** Stage 6 `401309b`. Stages 1-6 have no real-browser evidence and stay **NOT ACCEPTED / BROWSER VALIDATION PENDING**; Stage 7 is judged on its own code, test and scientific criteria. Page 09 was upgraded in place; the app still has twelve pages. **Audit:** the page held a one-page reportlab PDF (`report_generator.py`, retained), Excel/CSV exports (`exports.py`, reused) and the insights list; Stage 4, 5 and 6 each already produced a Markdown report (`predictive.report_markdown`, `model_intel.evaluation_report_markdown`, `uncertainty_lab.uncertainty_report_markdown`). The centre embeds those generators' output unchanged and adds the common sections, PDF, CSV bundle and manifest; no analysis is duplicated. An untested draft of `report_centre.py` was found in the working tree and was reviewed, corrected and tested rather than assumed correct.
| Requirement | Status | Evidence |
|---|---|---|
| Six report types | **PASSED** | each generates; required sections (title, executive summary, timestamp, checksum, provenance and licence status, parameters, key tables, limitations, reproducibility) asserted for every type |
| Provenance governance | **PASSED** | every report shows SHA-256 `3664535a...bf5`, "Origin URL: UNKNOWN", "Retrieval date: UNKNOWN", "Licence: UNVERIFIED"; if the badge source returned nothing the fallbacks still say UNKNOWN / UNVERIFIED (mutation-checked); no URLs, DOIs or invented sources in any report |
| Observed / processed / estimate / forecast separated | **PASSED** | reading guide and section tags; table classes in the manifest; no table redistributes observed rows |
| Only supported parameters exposed | **PASSED** | per-type parameter spec; 24 invalid configurations (unknown type, unsupported option, reversed or out-of-record or too-short period, bool/float/out-of-range horizon, non-evaluated horizon, bad level, unknown or unavailable model, unknown model set) raise `ReportError`; page tests confirm unsupported controls are not rendered |
| Parameter consistency | **PASSED** | historical statistics equal an independent `polyfit` on the chosen period; executive headline equals `forecast()`; models and uncertainty tables equal the Stage 5/6 functions; predictive report follows the chosen window, horizon, level, model set and defaults to the model the validation phase selects for that window |
| Markdown | **PASSED** | tables well formed, no `nan`/`None`/placeholders; tiny p-values shown as <0.001 (CSV keeps full precision) |
| CSV bundle | **PASSED** | deterministic ZIP (fixed timestamps), every table round-trips, columns and row counts equal the manifest |
| JSON manifest | **PASSED** | valid JSON; content hash equals SHA-256 of the report body; per-table CSV hashes equal the files; parameters only those the type supports; `rows_redistributed` false |
| PDF | **PASSED (structure and text) / NOT RUN (viewer)** | `%PDF-` header, `%%EOF`, text extracted with pypdf in this environment (checksum, UNVERIFIED, disclaimer, title present); non-Latin text does not crash; identical inputs give identical bytes. No PDF was opened in a real viewer or downloaded through a browser |
| Reproducibility | **PASSED** | same inputs give identical Markdown, manifest, ZIP; a different timestamp changes only the header line and not the content hash; different parameters change the hash |
| Page 09 | **PASSED** (stand-in) / **BLOCKED** (browser) | report type, supported controls, Generate, status, preview, tables, four downloads, stale-settings warning, empty and error states; downloads equal the preview text |
| Governance change | **DONE** | the page no longer offers the dataset's own rows (Excel "Series" sheet, analytical-series CSV) because the licence is unverified; derived results remain downloadable |
| Mutation checks | **PASSED after one addition** | 15 targeted mutations (content hash text, checksum omitted, licence fallback, reversed period, out-of-record period, unsupported option accepted, ZIP timestamps, horizon bounds, rows_redistributed flag, manifest parameter filter, limitations omitted, CSV hash, default model, p-value format, timestamp in hash): 14 caught at once; the licence-fallback mutation first SURVIVED (the fallback never triggers when the badge exists) and a monkeypatched test now kills it |
| Regression | **PASSED with documented skips** | 561 passed, 0 failed, 2 skipped (Plotly module, real AppTest); guard exits 1 on those skips; ruff 0; mypy 0 (45 files); `--verify-only` 0; `main.py` 0 |
| Real Streamlit/browser, real downloads, PDF viewer | **BLOCKED / NOT RUN** | not installable or not available here; no screenshots |
**Defects found and fixed in this stage:** the predictive, models and uncertainty reports lacked the centre's limitations and "derived statistics only" statement (their embedded generators use differently named sections); added to every report. Year values printed as `1882.000`; p-values printed `0.000`; the displayed forecast model defaulted to the full-record selection rather than the model selected for the chosen window; forecast intervals were read by column position. All corrected. During mutation testing a stray file was created by a shell redirection typo and removed before commit.
**Report examples (real data, default settings):** the provenance report is about 6.9k characters, 8 KB as PDF and a 1.7 KB CSV bundle; the executive report states the 1880-2023 trend 0.67 in/decade (conservative 95% interval 0.57 to 0.77, effective sample size about 9), that the lowest validation RMSE at 10 years belongs to the Drift baseline and that no candidate demonstrated value beyond it, and a 2033 statistical extrapolation of 11.10 in with a 95% prediction interval of 10.67 to 12.15 in, each labelled as not an official projection.
**Methodology and limits.** Reports are derived from the same bundle the pages use; bootstrap seed 20240601 with 200 draws wherever a bootstrap appears; reproducibility holds for the same dataset, configuration and software versions. One spliced record; the held-out test period is about 20 years; prediction intervals are not confidence intervals; no physical-acceleration claim. Dataset origin URL and retrieval date UNKNOWN; licence UNVERIFIED, so no dataset rows are redistributed. pypdf was used only for verification in this environment; it is not a project dependency, so that PDF text check is skipped silently (structure checks still run) where pypdf is absent.
**Acceptance status:** Stage 7 is **implemented and verified at logic level; browser rendering, real downloads and PDF-viewer checks PENDING (BLOCKED here)**; it is not accepted as a rendered product, and Stages 1-6 likewise remain NOT ACCEPTED. Stage 8 NOT STARTED.

## Stage 8: final validation and release
Baseline `5078aad`. No feature, scientific-method or provenance change; only documentation and configuration wording was corrected (see CHANGELOG).

### Evidence categories
| Category | Meaning here |
|---|---|
| Logic-level verification | page scripts and library code run against a stand-in Streamlit; chart specs, tables, reports checked as data |
| Independently executed tests | pytest, Ruff, mypy, dataset checksum, certification, `main.py` actually run in this sandbox |
| Real-environment checks | real Streamlit/Plotly, Docker, pip-audit, GitHub Actions, Python 3.10: not possible here |
| Browser checks | none; user cannot supply screenshots; stays BLOCKED / PENDING |
| Deployment checks | none; nothing deployed |

### Executed checks
| Check | Status | Evidence |
|---|---|---|
| Full pytest (Python 3.13.18) | **PASSED with documented skips** | 561 passed, 0 failed, 2 skipped in 116 s: `tests/test_visualization.py` (Plotly not installed), `tests/application/test_dashboard.py` (Streamlit not installed) |
| CI guard `scripts/ci_pytest_guard.sh` | **FAILS BY DESIGN here** (exit 1) | fail-closed on the 2 environment skips; guard's own 37 tests pass |
| Ruff / mypy (45 files) | **PASSED** | exit 0 |
| `--verify-only`, `main.py`, certification tests | **PASSED** | exit 0; SHA-256 `3664535a...bf5` |
| Report/PDF tests | **PASSED** (structure/text) / **NOT RUN** (viewer) | see Stage 7 |
| Python 3.11 / 3.12 | syntax compile **PASSED**; tests **NOT RUN** | 3.10 not installed: **NOT RUN** |
| Docker build and runtime | **BLOCKED** | Docker CLI and compose present; base-image pull refused by sandbox proxy (403). `docker compose config` PASSED (syntax only); container-filesystem simulation PASSED (not Docker) |
| pip-audit | **BLOCKED** | not installed, no network; no clean-scan claim |
| GitHub Actions | **NOT RUN** | workflow reviewed against local CI; steps in `CI_CD_GUIDE.md` |
| Static secrets/unsafe-default review | **PASSED (grep review)** | no credentials; `.env` not read or committed; non-root, no-new-privileges, cap_drop ALL, loopback publish |
| Config findings fixed | **DONE** | misleading `STREAMLIT_SERVER_PORT` wording for Docker; stale README claims; ARCHITECTURE page count |
| Open config observations | **NEEDS REVIEW** | no lock file (ranges only); Actions pinned to major versions, not SHAs; Python 3.10 job needs older Streamlit |
| Deployment readiness | **NOT DEPLOYED** | reproducible install from `requirements.txt`; required files present; dataset licence UNVERIFIED so no redistribution; forecasts never "official projections" |

### Final acceptance matrix (Stages 1-8, as of Stage 8.1)
Full-suite evidence is one shared run: 561 passed, 2 skipped (Python 3.13.18), covering all stages; guard exits 1 on the 2 environment skips.

| Stage | Implementation | Targeted tests | Full-suite evidence | Browser validation | Deployment / environment | Formal acceptance |
|---|---|---|---|---|---|---|
| 1 Overview and design system | implemented | PASSED (26 design-system tests + Overview page test) | in the 561 / 2-skip run | BLOCKED / PENDING | NOT RUN | NOT ACCEPTED (browser-validation exception recorded; not auto-accepted) |
| 2 Historical Explorer | implemented | PASSED (explorer unit and page tests) | in the 561 / 2-skip run | BLOCKED / PENDING | NOT RUN | NOT ACCEPTED (browser-validation exception recorded; not auto-accepted) |
| 3 Climate Analytics Laboratory (p.11) | implemented | PASSED (laboratory unit and page tests) | in the 561 / 2-skip run | BLOCKED / PENDING | NOT RUN | NOT ACCEPTED (browser-validation exception recorded; not auto-accepted) |
| 4 Predictive Climate Intelligence (p.12) | implemented | PASSED (predictive unit and page tests) | in the 561 / 2-skip run | BLOCKED / PENDING | NOT RUN | NOT ACCEPTED (browser-validation exception recorded; not auto-accepted) |
| 5 Model Intelligence (p.07) | implemented | PASSED (model_intel unit and page tests) | in the 561 / 2-skip run | BLOCKED / PENDING | NOT RUN | NOT ACCEPTED (browser-validation exception recorded; not auto-accepted) |
| 6 Uncertainty & Sensitivity Lab (p.08) | implemented | PASSED (uncertainty_lab unit and page tests) | in the 561 / 2-skip run | BLOCKED / PENDING | NOT RUN | NOT ACCEPTED (browser-validation exception recorded; not auto-accepted) |
| 7 Report Centre (p.09) | implemented | PASSED (86 report tests + 14 page tests) | in the 561 / 2-skip run | BLOCKED / PENDING | NOT RUN | NOT ACCEPTED (browser-validation exception recorded; not auto-accepted) |
| 8 Final validation and release | complete (docs/config only) | PASSED (release-consistency tests, guard tests) | 561 passed, 2 skipped | BLOCKED / PENDING | Docker BLOCKED, pip-audit BLOCKED, Actions NOT RUN, deployment NOT RUN | release candidate; NOT ACCEPTED as production-ready |

**Stage 8.1 gate re-run (Python 3.13.18, after the documentation fixes, no code change):**
| Command | Exit | Result |
|---|---|---|
| `python -m pytest -rs` | 0 | 561 passed, 2 skipped (Plotly missing: `tests/test_visualization.py:13`; Streamlit missing: `tests/application/test_dashboard.py:132`), about 94 s |
| `bash scripts/ci_pytest_guard.sh` | 1 | same 561 / 2; "tests were skipped" error is the intended fail-closed outcome in this environment |
| targeted: `tests/reporting`, `tests/application/test_reports_page.py`, `tests/test_release_consistency.py`, `tests/test_certification.py` | 0 | 113 passed |
| `ruff check .` / `mypy` | 0 / 0 | all checks passed / no issues in 45 source files |
| `python -m src.data.pipeline --verify-only` | 0 | checksum match `3664535a...bf5`; local file has 144 rows, 1880-2023 |
| `MPLBACKEND=Agg python main.py` | 0 | ran |
| Docker | BLOCKED | CLI only, no usable daemon / registry access |
| pip-audit | NOT RUN | not installed, no network |
| Workflow review | YAML parses; pytest step calls the guard, `continue-on-error` only on the advisory audit job; no hosted run |
Secrets review: `.env` is git-ignored, no key/secret/`.env` file is tracked.

**Remaining blockers:** install Streamlit/Plotly and run the 2 skipped tests; browser checks per `WINDOWS_VALIDATION_GUIDE.md` sections 6-7; Docker smoke test, pip-audit, lock file (section 9); first GitHub Actions run; dataset origin and licence determination; deployment decision.
**Acceptance status:** Phase 7 is **implemented and verified at logic level and by independently executed tests; every real-environment, browser and deployment criterion is BLOCKED / NOT RUN**. It is not accepted as a rendered product and not claimed production-ready.

## Phase 9 — Presentation Redesign and Release Verification
Scope: presentation only (design system `62641b7`, Pages 01/02/12 `bed3178`, Pages 03-11 `cb8addd`; see `DESIGN_SYSTEM.md`). No analytics, data, model, evaluation, reporting, certification, CI, Docker or requirements change. Browser appearance has never been observed.

**Verification evidence.** These figures were supplied as reported results and, for the items marked *re-run*, were also re-run in the build environment (Python 3.13.18, Plotly and Streamlit absent) on a fresh extract of the delivered ZIP.

| Check | Reported result |
|---|---|
| Delivered ZIP | SHA-256 matches `db8b3afea8a0e62173b42dd0ee9488c09f677b838e3f138eca0fc3da9bc579e4` |
| Full test suite | 644 passed, 2 skipped, **exit code 1** (re-run) |
| Skipped tests | Plotly and Streamlit unavailable in the verification environment: `tests/test_visualization.py:13`, `tests/application/test_dashboard.py:132` |
| Ruff / mypy | No issues reported across 45 files (re-run) |
| `--verify-only` | Checksum match, exit code 0 (re-run) |
| `python main.py` | Exit code 0 (re-run) |
| Dataset SHA-256 | `3664535a20c45493a78098c058036a1509b55744bc181c98432bc98ab5249bf5` |
| Dashboard page scripts | Exactly 12 |
| Release-consistency, certification and report tests | 27 passed (re-run) |

**Why the exit code is 1.** The CI guard (`scripts/ci_pytest_guard.sh`) is deliberately fail-closed and treats any skipped test as a failure. With the two environment skips it exits 1. This is **not a zero-skip pass**; a zero-skip result needs Plotly and Streamlit installed and has not been obtained.

**Executable-bit false alarm.** In one verification pass the ZIP was extracted with a method that did not preserve permissions, so `scripts/ci_pytest_guard.sh` lost its executable bit and `test_guard_script_enables_pipefail_and_is_executable` failed (1 failed, 643 passed, 2 skipped). A second extraction that preserved permissions showed the script is mode `100755` in Git and in the ZIP, and `tests/test_ci_guard.py` passed all 37 tests. This was an extraction artefact, not a confirmed repository defect. Windows file systems do not carry a Unix executable bit and Bash path handling differs, so Windows users may meet permission or path differences when unpacking or running the guard; run it from Git Bash or WSL. The guard and its assertions must not be disabled or weakened.

**NOT VERIFIED (nothing below is claimed to pass):**
- Browser rendering and interaction across all 12 dashboard pages.
- Sidebar active-page styling.
- A real Streamlit launch on the target Windows environment.
- A zero-skip full-suite run with Plotly and Streamlit installed.
- Docker build and runtime.
- `pip-audit`.
- GitHub Actions execution.

**Caveats unchanged.** The dataset origin URL and retrieval date are UNKNOWN and its redistribution licence is UNVERIFIED; the combined record rests on an assumption-based CSIRO-NOAA splice; forecasts are statistical extrapolations, not official climate projections, and prediction intervals are not confidence intervals. The project remains a release candidate; it is not production-ready, not deployed and not formally accepted at any stage.

## Honest limits of the evidence (written at Stage 1; the same limits apply to every later stage)
The new tests prove the HTML builders escape input, the KPIs are complete and match independent computation, the provenance badges reflect the registry and checksum, the annotation is at the computed boundary, the CSS contains the intended rules and the contrast numbers hold. They do **not** prove the page looks good, that the KPI definitions fit their cards, that the annotation label does not collide with the legend, that the layout works at 640 px, or that real Streamlit accepts every call. Those are the NEEDS REVIEW items.

## Handoff: what to run in a properly equipped environment (Stage 1 text, updated at Stage 8.1; current steps are in `WINDOWS_VALIDATION_GUIDE.md` sections 4-9)
1. `pip install -r requirements-dev.txt && pytest -rs && bash scripts/ci_pytest_guard.sh` - with Plotly and Streamlit the 8 Plotly tests and the real AppTest run; record true counts (the current code measured 561 passed / 2 skipped without them; with both installed the expectation is 0 skips, which is a prediction until run).
2. `streamlit run app.py`: open the Overview at desktop (~1440 px), laptop (~1280), tablet (~820) and narrow (~390) widths; check the KPI definitions, the status strip wrapping, the annotation label against the legend, keyboard Tab order and focus ring; save screenshots to `assets/screenshots/` (see its README).
3. Stages 2-8 are already implemented; what remains is the real-environment work: browser checks for every page (guide sections 6-7), then Docker, `pip-audit`, Actions and a deployment decision (guide section 9).

## Final project verdict (Stage 8.2; supersedes the Stage 1-era verdict, which is retained in git history)
* **Implementation:** work for Stages 1-8 is complete (twelve pages; Stage 8 changed documentation and configuration wording only).
* **Evidence:** Stages 1-7 have logic-level and targeted-test evidence. The recorded full suite is **561 passed, 2 skipped** (Python 3.13.18; Plotly and Streamlit not installed). The CI guard **exits 1** because it intentionally rejects skips. Ruff, mypy, `--verify-only` and `main.py` passed.
* **Browser validation:** **BLOCKED / PENDING** for Stages 1-7; no screenshot, real download or PDF-viewer check exists.
* **Docker** BLOCKED; **pip-audit** BLOCKED / NOT RUN; **GitHub Actions** NOT RUN; **deployment** NOT RUN.
* **Data governance:** dataset origin URL and retrieval date UNKNOWN; redistribution licence UNVERIFIED; checksum `3664535a...bf5` unchanged; raw-dataset exports stay disabled.
* **Status:** a **release candidate**, not a production-ready or deployed application. **No stage is marked formally accepted**; the recorded browser-validation exception is preserved.
* **Outstanding manual work:** see `WINDOWS_VALIDATION_GUIDE.md` sections 4-9.
