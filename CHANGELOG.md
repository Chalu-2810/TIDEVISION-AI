# Changelog
No entry below implies a production deployment; none has been performed.

## [Unreleased] - Phase 9, phase 3: Pages 03-11 redesign
### Changed
- Pages 03-11 rebuilt on the design system (hero headers, status chips, panels, KPI/forecast summary card, chart headers, metadata rows, download cards, report-type cards, export-status chips, Reproducibility section); bold warnings on pages 07, 08, 09, 11 became caveat panels with identical wording; `SERIES` colours now read `CHART_ROLES` (only the forecast line colour changed). Tests: `tests/application/test_phase3_pages.py`; the scan threshold in `test_design_system_phase9.py` lowered to 1 because nearly all literal `<b>` sites were converted.
- No data, statistics, model, interval, provenance or licence change. Browser rendering NOT VERIFIED.

## [Unreleased] - Phase 9, phase 2: Pages 01, 02 and 12 redesign
### Changed
- Pages 01, 02 and 12 rebuilt on the design system (hero headers, chips, KPI cards, chart headers, caveat / info panels, card grid); forecast chart gains a labelled forecast-region shade. New wrappers `chips` and `card_grid`; tests `tests/application/test_phase2_pages.py`; `tests/application/test_design_system_phase9.py` scan threshold lowered from 8 to 5 because two `<b>` sites moved to panels.
- No data, statistics, model, interval, provenance or licence change. Browser rendering NOT VERIFIED.

## [Unreleased] - Phase 9, phase 1: enterprise design system
### Added
- Design tokens (`TOKENS`, `TYPE`, `LAYOUT`), scoped CSS, Plotly colour roles, hover label and colourway; components `page_header_html`, `panel_html` (info/warn/bad/caveat), `metadata_rows_html`, `chart_header_html`, `report_card_html`, `download_card_html`, `loading_state_html`, `brand_html`, `rich_text`; Streamlit wrappers in `streamlit_app/common.py`; sidebar brand block, dataset-configuration group and active-page style; `docs/DESIGN_SYSTEM.md`; `tests/application/test_design_system_phase9.py`.
### Fixed
- Callouts showed literal `<b>...</b>` (e.g. "Statistical extrapolation, not a climate projection.") because text was escaped; bold is now rendered safely (only bold is allowed; other HTML stays escaped).
### Changed
- Status chips carry an icon so status is not colour-only. No page redesigned yet; no data, statistics, model, provenance or licence change. Browser rendering NOT VERIFIED.

## [Unreleased] - Phase 7, stage 8.2: final acceptance-document consistency
### Changed
- Documentation only: the Stage 1-era verdict at the end of `docs/PHASE7_ACCEPTANCE.md` replaced by a final project verdict; Stage 1 sections labelled historical; current-status note added to `docs/IMPLEMENTATION_PROGRESS.md`. No code, test, data or provenance change.

## [Unreleased] - Phase 7, stage 8.1: release-readiness remediation
### Changed
- Documentation only. `docs/PHASE7_ACCEPTANCE.md`: status heading no longer refers to stage 4.3; the Stage 1 acceptance matrix and handoff are labelled historical and the "proceed to stages 2-7" instruction replaced by the real remaining work; the final matrix now separates implementation, targeted tests, full-suite evidence, browser validation, deployment/environment and formal acceptance for Stages 1-8. No stage is changed to ACCEPTED. No code, test, data or provenance change.

## [Unreleased] - Phase 7, stage 8: final validation and release audit
### Changed
- Documentation and configuration wording only; no scientific method, data or provenance change. Docker port/address note (the image's command-line flags override `STREAMLIT_SERVER_*`), README page list (twelve), stale limitation removed, Docker/Python-3.10 status made precise, Report Centre and dataset-licence wording in the deployment guide, ARCHITECTURE page count, exact steps to trigger and review GitHub Actions, manual release steps in the Windows guide (section 9), Stage 8 acceptance matrix.
- Executed: 561 passed, 2 skipped; Ruff, mypy, `--verify-only`, `main.py` pass. BLOCKED / NOT RUN: Docker build, pip-audit, Actions, browser, deployment. Stages 1-7 browser validation remains PENDING.

## [Unreleased] - Phase 7, stage 7: Enterprise Report Centre
### Added
- `src/reporting/report_centre.py`: six report types (executive, historical, predictive, model comparison, uncertainty and sensitivity, data provenance and methodology) built once as Markdown plus named tables, then rendered to Markdown, PDF (reportlab, already a dependency), a deterministic CSV-bundle ZIP and a JSON manifest (parameters, dataset SHA-256, provenance and licence status, content hash, per-table CSV hashes, environment, seed). Reuses `analysis_service`, `analytics.explorer`, `analytics.predictive` (Stage 4), `analytics.model_intel` (Stage 5) and `analytics.uncertainty_lab` (Stage 6); every report carries the same limitations, reproducibility and reading-guide sections, and labels content as observed, processed, statistical estimate, forecast or metadata.
- Strict configuration validation (`ReportError`): only options the underlying modules support are accepted per report type.
- `tests/reporting/test_report_centre.py` (86 tests) and `tests/application/test_reports_page.py` (14 tests); `tests/application/fake_streamlit.py` now honours slider/button overrides and records download data.
### Changed
- Page 09 (Insights & Reports) upgraded in place (still twelve pages) into the Report Centre: report categories, supported controls only, generation status, preview, downloads, empty and error states. The earlier insights and derived-result exports are kept.
- **Governance:** the page no longer offers the dataset's own rows (the former Excel "Series" sheet and the analytical-series CSV) while the licence is unverified; reports state they contain derived statistics only. The legacy `report_generator.generate_pdf_report` module is retained and unchanged.
- Stages 1-6 remain NOT ACCEPTED / BROWSER VALIDATION PENDING. Total: 561 passed, 2 skipped (Python 3.13.18); mypy 45 source files.

## [Unreleased] - Phase 7, stage 6: Uncertainty & Sensitivity Laboratory
### Added
- `src/analytics/uncertainty_lab.py` (pure): walk-forward empirical prediction intervals (only errors already observed at each origin) with realised coverage, width and interval score; coverage by model, horizon and nominal level with an approximate Wilson range on an effective independent sample size (n / horizon); error distribution and tail diagnostics; residual circular-block bootstrap of one model's point forecast (parameter uncertainty, seeded); a four-way decomposition (parameter, forecast-error, model-choice, training-window) that is explicitly not additive; horizon profile; CSV and reproducible Markdown report.
- Chart factories `calibration_chart`, `interval_width_chart`, `uncertainty_decomposition_chart`, `bootstrap_distribution_chart`.
- `tests/analytics/test_uncertainty_lab.py` and `tests/application/test_uncertainty_page.py` (independent recomputation of coverage, Wilson, interval score, tails and bootstrap SE; leakage and chronology; labelled SYNTHETIC fixtures).
### Changed
- Page 08 (Uncertainty & Sensitivity Laboratory) upgraded in place (still twelve pages) into seven sections; the earlier OLS-versus-empirical coverage check, model/parameter/training-window, calibration-window and start-year sensitivity tables are kept. `src/evaluation/uncertainty.py` and the Stage 4/5 logic are unchanged.
- Stages 1-5 remain NOT ACCEPTED / BROWSER VALIDATION PENDING. Total: 461 passed, 2 skipped (Python 3.13.18); mypy 44 source files.

## [Unreleased] - Phase 7, stage 5: Model Intelligence
### Added
- `src/analytics/model_intel.py` (pure): pairwise Diebold-Mariano matrix (existing Harvey-Leybourne-Newbold correction) with Holm adjustment across the complete testable family; skill and out-of-sample R2 against the best *validation* baseline; auditable selection trace checked against the Stage 4 `selection_summary`; Newey-West bias tests (lag max(h-1, floor(4(n/100)^(2/9))), t with n-1 df) by model, horizon and phase; ranking stability across eras of validation targets (Spearman); sensitivity to the minimum training window; metric glossary (MAE, RMSE, MASE, bias, R2); CSV and reproducible Markdown report.
- Chart factories `pairwise_pvalue_chart`, `ranking_stability_chart`, `bias_by_horizon_chart`.
- `tests/analytics/test_model_intel.py` (independent DM, Holm and Newey-West recomputation, leakage resistance, planted-truth fixtures labelled SYNTHETIC) and `tests/application/test_models_page.py`.
### Changed
- Page 07 (Model Intelligence & Diagnostics) upgraded in place (still twelve pages): model-set choice (accepted registry or registry + Stage 4 extensions), executive comparison, pairwise matrix, decision trace, bias, era stability, window sensitivity, glossary, downloads; the earlier per-model diagnostics are kept under "Detailed diagnostics". The accepted registry and Stage 4 selection algorithm are unchanged.
- Gate exception recorded: the user authorised Stage 5 without real-browser evidence for Stages 1-4; those stages stay NOT ACCEPTED / BROWSER VALIDATION PENDING.
- Total: 423 passed, 2 skipped (Python 3.13.18); mypy 43 source files.

## [Unreleased] - Stage 4.3.1: documentation consistency fix
### Changed
- Documentation only. Current-facing ten-page references updated to twelve in `docs/ARCHITECTURE.md`, `docs/DATA_PROVENANCE.md`, `docs/PORTFOLIO.md` and `docs/DEPLOYMENT_GUIDE.md`; a dated note added to decision 10 in `docs/ARCHITECTURE_DECISIONS.md`; the README now cites the stage 4.3 status; the Windows validation guide title states it covers all 12 pages across stages 1-4. Historical records (earlier changelog entries, Phase 5/6 acceptance reports, the stage-1 acceptance table, `IMPLEMENTATION_PROGRESS.md` row 5) intentionally keep "10 pages" because they describe those versions. No application code, tests, data, checksums or calculations changed.

## [Unreleased] - Fast-track: documentation cleanup and consolidated validation checklist (stage 4.3)
### Changed
- Documentation only. README, PORTFOLIO, GITHUB_PUBLICATION and PHASE7_PLAN now say twelve pages (they said ten); the README verification note and `docs/PHASE7_ACCEPTANCE.md` header state "stages 1-4 implemented, none browser-accepted"; `docs/WINDOWS_VALIDATION_GUIDE.md` now holds ONE grouped checklist (navigation, controls, charts, downloads, error/empty states, responsive, keyboard, console/logs) covering all twelve pages, replacing the per-stage checklists. No code changed. Stage 5 NOT STARTED.

## [Unreleased] - Phase 7, stage 4.2: independent verification and Windows validation handoff
### Added
- `docs/WINDOWS_VALIDATION_GUIDE.md`: PowerShell procedure for genuine browser validation (venv, dependencies, regression suite, guard, launch, 19 predictive checks, earlier-stage walk-through, viewports, keyboard/focus, console, screenshots, troubleshooting).
### Changed
- `docs/PHASE7_ACCEPTANCE.md`: stage 4.2 audit record (archive hash, byte-identity with `d970f11`, independent re-derivation of the Stage 4 numbers, review notes, exit codes). No application code changed; Stage 4 remains NOT ACCEPTED.

## [Unreleased] - Phase 7, stage 4.1: browser validation attempt and report correction
### Changed
- Documentation only: `docs/PHASE7_ACCEPTANCE.md` header and intro corrected (it still said "stage 1 of 8 delivered"); stage 4.1 record added. Streamlit/Plotly still cannot be installed (no network): all browser, viewport, accessibility, console and download checks BLOCKED; no screenshots. No application code changed. Gate re-run: 380 passed, 2 skipped.

## [Unreleased] - Phase 7, stage 4: Predictive Climate Intelligence
### Added
- `src/models/extensions.py`: `RobustTrend` (Theil-Sen) and `HoltLinear` (additive-trend exponential smoothing, constants tuned on training data only). Deliberately **not** added to the accepted `MODEL_SPECS` registry, so the existing validation-based selection and its tests are unchanged.
- `src/analytics/predictive.py` (pure): `compare_models` (accepted six models + two extensions, rolling-origin evaluation and selection using only data up to the training end, so nothing later can influence fits, errors, selection or intervals), empirical prediction intervals at 80/90/95%, validation table (MAE, RMSE, MASE, bias), residual summary, training-start sensitivity, forecast / comparison / backtest CSV and Markdown report (dataset checksum, provenance status, parameters, methodology, metrics, uncertainty, limitations).
- `forecast_comparison_chart`; page `12_predictive.py` and navigation entry.
- 34 tests (`tests/analytics/test_predictive.py`, `tests/application/test_predictive_page.py`): leakage (tampering with later data changes nothing), independent argmin and quantile recomputation, metric recomputation from errors, interval-width monotonicity, invalid/short/gapped input, exports, determinism, immutability; labelled synthetic fixtures for the extension models. Mutation-checked (leakage, fixed interval level, Holt peeking at the current value).
### Fixed (found by the new tests)
- A short training window (for example 1950-2023) has no validation-phase errors at horizon 20, which made selection fail; selection now falls back to the longest evaluated horizon that has validation errors and says so in a warning.
### Changed
- Page-count pin 11 -> 12 in `tests/application/test_dashboard.py`; README counts. Total: 380 passed, 2 skipped (Python 3.13.18).
### Not changed / still blocked
- Accepted models, evaluation, selection, certification, data, CI guard, other pages. Real Streamlit/Plotly rendering and screenshots remain BLOCKED (no network); no earlier stage has browser evidence in this repository. Stage 5 NOT STARTED.

## [Unreleased] - Phase 7, stage 3.1: browser validation attempt
### Changed
- Documentation only: Streamlit/Plotly still cannot be installed (no network); all browser, viewport, accessibility, console and download checks remain BLOCKED; no screenshots. No application code changed. Gate re-run: 346 passed, 2 skipped.

## [Unreleased] - Phase 7, stage 3: Climate Analytics Laboratory
### Added
- `src/analytics/laboratory.py` (pure): PACF (Durbin-Levinson), residual diagnostic suite (reuses ACF, Ljung-Box, Durbin-Watson, Jarque-Bera, Breusch-Pagan), six-method slope-uncertainty comparison (classical OLS, HAC, AR(1), conservative, Theil-Sen, circular block bootstrap; reuses existing estimators), single-break change-point scan (sup-F with block-bootstrap p-value under a straight-line null, BIC comparison, F profile), acceleration-sensitivity grid over start/end years (reuses `fit_acceleration`), end-year trend sensitivity, reproducible Markdown report and CSV helpers. Seeded and deterministic.
- Charts `pacf_chart`, `changepoint_chart`, `changepoint_profile_chart`, `acceleration_grid_chart`; page `11_climate_lab.py` (controls, empty/error states, three downloads) and its navigation entry.
- 30 tests (`tests/analytics/test_laboratory.py`, `tests/application/test_climate_lab_page.py`): independent Yule-Walker and nested-model F checks, labelled seeded synthetic known-truth fixtures, real-data pins, edge cases, immutability, report/CSV content. Mutation-checked.
### Changed
- `tests/application/test_dashboard.py`: page-count pin 10 -> 11 (genuine dependency of the new page); stand-in Streamlit multiselect honours overrides. README page count.
- Total: 346 passed, 2 skipped (Python 3.13.18).
### Not changed / still blocked
- Methodology, data, certification, CI guard, Overview, Explorer. Real Streamlit/Plotly rendering and screenshots remain BLOCKED (no network; Stage 2 browser validation is not evidenced in this repository - the user's statement that it completed was not accompanied by evidence). Stage 4 NOT STARTED.

## [Unreleased] - Phase 7, stage 2.1: real-environment validation attempt
### Changed
- Documentation only (`docs/PHASE7_ACCEPTANCE.md`): Streamlit/Plotly could not be installed (no network), so the app was not launched; all browser, screenshot, responsive and download criteria remain BLOCKED/NOT RUN. No application code changed. Regression gate re-run: 316 passed, 2 skipped.

## [Unreleased] - Phase 7, stage 2: Historical Sea-Level Explorer
### Added
- `src/analytics/explorer.py` (pure, no Streamlit): range validation/clamping, source views (full / CSIRO observations / processed NOAA), period selection returning copies, eight period statistics via the existing `describe_series`, centred rolling mean with empty edges, decadal table (min/max/coverage; decade-to-decade change only between complete decades), outlier flags via the existing robust-z rule (nothing removed), trend summary reusing `fit_trend` (HAC/AR(1) conservative interval and p), two-period comparison (overlap rejected; no percentage of baseline-relative levels), documented-column table and CSV.
- Charts: `decadal_levels_chart`, `annual_change_explorer_chart`, `period_comparison_chart`; `explorer_kpis` cards (unit, period, definition, source).
- Page `02_explorer.py` rebuilt on the Stage 1 components; controls: series, period, rolling window, rolling/trend/transition toggles, two comparison periods; empty and error states; CSV download.
- 29 tests (`tests/analytics/test_explorer.py`, `tests/application/test_explorer_page.py`) on the real series; synthetic fixtures labelled. Mutation-checked. Stand-in Streamlit now honours control overrides for tuple sliders, radios and toggles (defaults unchanged).
- Total: 316 passed, 2 skipped (Python 3.13.18).
### Not changed / still blocked
- Overview, other pages, methodology, data, certification, CI guard. Real Streamlit/Plotly rendering, screenshots and UI download remain BLOCKED; appearance is NEEDS REVIEW. Stage 3 NOT STARTED.

## [Unreleased] - Phase 7, stage 1: design-system foundation and executive Overview
### Added
- Components: KPI cards with definition/period/source, section headers, empty/error states with ARIA roles, badge strip, `provenance_badges` derived from the registry and checksum (origin/retrieval/licence stay UNKNOWN/UNVERIFIED unless recorded).
- Overview KPIs: six computed indicators incl. recent trend and validation-based model summary; `history_chart(mark_source_transition=True)` annotation (default off).
- Theme: spacing scale, `TEXT_PAIRS` contrast token table, `:focus-visible`, `prefers-reduced-motion`, narrow-screen CSS (no external resources).
- 26 tests (`tests/application/test_ui_design_system.py`): WCAG contrast computed, KPI completeness and independent recomputation, escaping, badge logic (synthetic stand-ins labelled), annotation position, CSS rules, real Overview script on the stand-in. Mutation-checked. Total 287 passed, 2 skipped (Python 3.13.18).
- `docs/PHASE7_PLAN.md` (audit, design proposal, stage table) and `docs/PHASE7_ACCEPTANCE.md`.
### Changed
- Overview page layout (status strip, two KPI rows, annotated chart); provenance caption replaced by the derived strip.
### Not changed / still blocked
- Pages 2-10 (stages 2-7 NOT STARTED), scientific methods, certification, data. Real rendering, screenshots, UI exports, Docker, pip-audit, Actions, deployment remain BLOCKED/NOT RUN; appearance is NEEDS REVIEW.

## [Unreleased] - Phase 6.1: CI guard colour robustness
### Fixed
- `scripts/ci_pytest_guard.sh` missed skips when pytest output was colour-prefixed (`FORCE_COLOR=1`): the guard exited 0 on the real suite despite 2 skips. Now runs pytest with `--color=no`, strips ANSI sequences from a copy of the log before inspecting it, and checks both the `SKIPPED` lines and the `N skipped` summary. Exit-code propagation, full output and the workflow step are unchanged.
### Added
- 27 guard regression tests (plain/coloured/multiple skips, clean, failing, crashing, forced-colour variables, real-pytest cases); 18 of them fail against the old guard. Total 259 passed, 2 skipped (Python 3.13.18). Details in `docs/PHASE6_ACCEPTANCE.md` section 7.
### Not changed
- Application code, methodology, data, workflow YAML. GitHub Actions, Docker, Streamlit, security scan, deployment remain BLOCKED/NOT RUN.

## [Unreleased] - Phase 6: provenance comparison and re-verification
### Added
- Provenance: cell-by-cell comparison of `epa-sea-level.csv` with published files (2026-11-28, text transcriptions): identical to DataHub `core/sea-level-rise` `epa-sea-level.csv` (433/433 numeric cells); **not** equal to EPA's August 2016 edition (CSIRO differs from 1990, NOAA throughout). EPA origin, byte-level identity, retrieval date and licence remain UNKNOWN/UNVERIFIED.
- `scripts/compare_with_reference.py` (SHA-256 + parsed comparison of a downloaded reference) and `tests/data/test_reference_comparison.py` (6 tests, synthetic copies labelled; plus one added link-check case). Total 232 passed, 2 skipped (Python 3.13.18).
- `docs/PHASE6_ACCEPTANCE.md` with a per-criterion status table.
### Changed
- Registry match result "NO MATCH ESTABLISHED" -> "PARTIAL: ... EPA ORIGIN NOT ESTABLISHED"; two tests updated to the new wording while still forbidding unsupported origin/licence claims. Provenance docs, README and governance limitations updated.
### Not changed / still blocked
- Application and scientific code, raw data, certification files. Streamlit/Plotly/AppTest, screenshots, UI exports, Docker, pip-audit, GitHub Actions, deployment: BLOCKED/NOT RUN (no package installs, Docker daemon or GitHub access here).

## [Unreleased] - Phase 5: integration review, release hardening, publication material
### Added
- `docs/PHASE5_ACCEPTANCE.md` (audit, integration/science review, check-by-check status), `docs/PORTFOLIO.md` (repository description, topics, portfolio/LinkedIn/resume text, no invented metrics), `docs/GITHUB_PUBLICATION.md` (hand-off steps; nothing was pushed).
- `tests/test_release_consistency.py` (9 tests): README headline numbers must match the computed insights, version strings agree, doc links resolve, required README sections exist, no embedded missing images, no production-readiness claim, provenance stays UNKNOWN/UNVERIFIED. Total 225 passed, 2 skipped (author's environment, Python 3.13.18).
### Changed
- README rewritten to cover architecture diagram, capabilities, data dictionary, Docker, deployment, project structure and licence; verification status stated first. No screenshots (none captured).
- `assets/screenshots/README.md` updated from the removed v2 tabs to the v3 pages.
### Not changed
- Scientific methodology, application code, dashboard design, certification files, raw data. Dashboard rendering, Docker, GitHub Actions, vulnerability scan remain BLOCKED / NOT RUN; no deployment exists.

## [Unreleased] - Phase 4.1: final provenance and quality remediation
### Fixed
- `calibrate()` reported the classical OLS p-value (1.9e-05) for the CSIRO-NOAA difference trend, ignoring serial correlation; it now uses the conservative HAC / AR(1) p-value (0.0059). The conclusion (constant offset not adequate) is unchanged; the OLS value is retained as `diff_trend_p_ols`.
- CI: `pytest -rs 2>&1 | tee` under GitHub's default `bash -e` (no pipefail) swallowed test failures. The step now runs `scripts/ci_pytest_guard.sh` (no pipe, explicit status, `pipefail`, fails on any skip).
- Registry: removed the unsupported statement that the file is a "freeCodeCamp boilerplate extended to 2023"; the origin of the 2014-2023 rows is UNKNOWN and the file is not established to be an unmodified EPA download.
### Added
- `block_bootstrap_slope` (circular block bootstrap, seeded), `overlap_difference_inference` table (Pipeline page, `DATA_QUALITY.md`), `scripts/simulate_overlap_inference.py` and a measured error-rate table in `MODEL_METHODOLOGY.md` (the bootstrap is liberal at n = 21 and is a sensitivity check only).
- Registry `match_attempts` documenting the failed attempts to match the file to published copies.
- 24 tests (statistics, CI guard, provenance); total 216 passed, 2 skipped (author's sandbox). Independent reviewers reported 172/1 and 200/1 for earlier archives; the +8 is consistent with the 8 Plotly tests running there. Real Streamlit, Docker and GitHub Actions remain unexecuted.

## [Unreleased] - Phase 4: data provenance and governance
### Added
- Registry schema v2: `datasets[]` inventory (primary, CSIRO and NOAA components, derived series, provenance record), `licence_notes`, `epa_findings`, `verification_log`; `validate_registry` rejects invented licences, retrieval dates and URLs; `registry_check` in `provenance.json`.
- Publisher pages for EPA, CSIRO and NOAA read on 2026-11-23 (page text only); no data file was downloaded; no Figure 1 CSV URL could be verified, so no downloader.
- Docs: `DATA_GOVERNANCE.md`, `DATA_ACQUISITION_GUIDE.md`; rewritten `DATA_SOURCES.md`; lineage in `DATA_PROVENANCE.md`; generated source-transition trend table in `DATA_QUALITY.md`.
- Dashboard: dataset inventory and registry check on the Pipeline page; one-line data status on the Overview.
- 25 tests (corruption detection, raw preservation, reproducibility, provenance consistency); total 192 passed, 2 skipped.

## [Unreleased] - Phase 3: deployment hardening (version string still 3.0.0; not deployed)
### Changed
- Dockerfile: slim-bookworm base, dependency layer first, `COPY --chown`, non-root user, build-time and start-time dataset checksum check, headless Streamlit, 127.0.0.1 health check. `.dockerignore` now excludes `.env.*`, `.streamlit/secrets.toml`, docs, tests, scripts. Compose binds to localhost with `no-new-privileges` and `cap_drop: ALL`.
- CI: Python 3.10-3.13, read-only permissions, dependency-import guard, checksum verification, derived-data rebuild, certification contract steps, no-skips guard, advisory pip-audit, non-root container check.
- `python -m src.data.pipeline` reports data errors as one `ERROR:` line (exit 2); the dashboard sidebar warns on a dataset checksum mismatch.
- `.env.example` now states that no `.env` file is read automatically.
- New docs: `DEPLOYMENT_GUIDE.md`, `DOCKER_GUIDE.md`, `CI_CD_GUIDE.md`; `SECURITY.md` extended. Tests: 167 passed, 2 skipped (stand-in dashboard tests only; Docker, CI and real Streamlit remain unexecuted).
### Documented
- Streamlit 1.66 (Oct 2026) dropped Python 3.10; pip resolves an older Streamlit on 3.10.

## [3.0.0] - TIDEVISION AI
### Added
- Data layer: validation reports, transparent cleaning log, explicit calibration (fails instead of using a zero offset) with overlap-window sensitivity, machine-readable provenance, pipeline CLI.
- Analytics with autocorrelation-robust inference (HAC and AR(1)), computed insights, acceleration and start-year sensitivity.
- Baselines (persistence, drift), linear / trailing-window / quadratic / tuned ridge models, rolling-origin out-of-sample evaluation with held-out test phase, Diebold-Mariano tests, empirical prediction intervals with back-tested coverage.
- Residual diagnostics, forecast stability, model/parameter/window/calibration sensitivity.
- 10-page dark-themed Streamlit app, chart specs, PDF/Excel/CSV/JSON exports.
- Tests: 164 passed / 2 skipped in the build sandbox; an independent run on the extracted release archive reported 172 passed / 1 skipped (15.45 s; the real-Streamlit test stayed skipped, so no real-Streamlit verification). (Build-sandbox skips are where Plotly/Streamlit are absent; dashboard tests use a stand-in, not real Streamlit), mypy, Ruff, CI workflow (not yet run), Docker image (not yet built), documentation set.
- Acceptance remediation: generated per-horizon validation/test summary with Diebold-Mariano reasons; calibration disclosure on every page and in the PDF; SHA-256 verification (`--verify-only`) and explicit UNKNOWN/UNVERIFIED provenance.
### Fixed
- README claimed drift beat every regression model at all horizons; corrected (test phase at h=10/20 differs and is statistically inconclusive).
- `datetime.UTC` (Python 3.11+) replaced with `timezone.utc` to honour `requires-python >= 3.10`.
- `draw_plot()` produced NaN fit lines on the shipped CSV (H-8).
- Silent zero calibration offset in `src/data_loader.py` (H-6).
- Docker image omitted `.streamlit/`; CI never ran (wrong branch, deleted file).
- README/CHANGELOG test-count and version inconsistencies.
### Changed
- Old dashboard preserved as `legacy_app.py`; `src/visualization.py` is now `src/visualization/legacy.py`.
- Model "best" is no longer chosen by in-sample R-squared.


## [2.2.0] — Continuous dataset & confidence intervals (v2.0 enhancement release)

**Core deliverable: a genuinely continuous 1880-2023 Sea Level series.**
Previously, rows with missing CSIRO values (2014-2023) were dropped
before regression, so the app only modeled 1880-2013. This release
replaces that with `src/data_loader.py::build_continuous_series()`,
which merges CSIRO (1880-2013) and NOAA (2014-2023) into a single `Sea
Level` column.

- **Important deviation from a literal request, documented and justified:**
  a naive CSIRO+NOAA concatenation was evaluated and rejected — verified
  it creates a ~0.2 inch fake discontinuity at the 2013/2014 boundary,
  because the two series use different baselines. Implemented instead: a
  calibration offset (mean CSIRO−NOAA over their 1993-2013 overlap,
  +0.169 in) applied to NOAA before merging. Verified the calibrated
  splice reduces the boundary step to −0.027 in.
- Added 95% prediction intervals to both models — linear via the
  standard OLS prediction-interval formula, polynomial via the fitted
  coefficient covariance matrix (`numpy.polyfit(..., cov=True)`) plus
  residual variance. Cross-checked the covariance-matrix math against an
  independent brute-force implementation (exact match) before shipping it.
- Replaced the Data Quality tab's warning-text UI with a professional
  Dataset Summary metrics grid (observations by source, missing values,
  duplicates, continuity check, calibration offset, modeling-readiness).
- Rewrote the Predictions tab: point estimate, 95% CI, model used, data
  coverage, and explicit assumptions/limitations, per production
  requirements.
- Rewrote the Methodology tab to explain the calibrated merge and to
  document why exponential-trend and piecewise-regression alternatives
  were evaluated and rejected (added complexity without added insight
  for a ~140-point series) rather than added for their own sake.
- Chart upgrades: 95% confidence bands, shaded forecast regions,
  source-colored markers (CSIRO vs. NOAA-calibrated), labeled PNG
  download button on every chart.
- **Two real bugs found and fixed during implementation, each with a
  regression test added:**
  1. `build_quality_report()` crashed (`KeyError`) if passed a DataFrame
     without the raw CSIRO/NOAA columns (e.g. an already-merged frame) —
     found via a new edge-case test, fixed to degrade gracefully.
  2. `build_main_trend_chart()`'s source-coloring fallback duplicated
     every observed point into both source traces when the `Data Source`
     column was absent — found via code review while writing the
     corresponding test, fixed to fall back to a single ungrouped trace.
- **Performance fix:** `main()` was calling `compare_models(df)`, which
  internally re-fits both the linear and polynomial models a second time
  after they'd already been fit individually a few lines above. Fixed by
  building the sorted comparison list directly from the already-computed
  results instead.
- Test suite grew from 19 to 35 tests: new coverage for the calibration
  offset, the continuous-series merge (including a synthetic dataset with
  a known, deliberate offset to verify the math exactly), confidence
  interval correctness (contains point estimate, widens with
  extrapolation distance, collapses to zero for a noiseless perfect fit),
  and the two regression tests above.
- **Explicitly rejected, with reasoning** (see the Methodology tab and
  `src/analysis.py` module docstring): exponential trend model (no
  stronger justification than the existing polynomial fit, which already
  captures acceleration) and piecewise regression (would require choosing
  a breakpoint year with no principled default at this data size).
- `main.py` / `sea_level_predictor.py` (the original freeCodeCamp
  certification solution) reconfirmed unchanged and working throughout —
  re-verified after every major change in this release, not just at the end.

## [2.1.2] — Streamlit 1.60 production compatibility hotfix
- **Fixed a crash**: `st.plotly_chart(..., help="...")` in the Trend Analysis
  tab passed a `help` keyword argument that `st.plotly_chart` has never
  actually supported. Older Streamlit versions silently absorbed it via a
  loose `**kwargs` catch-all; Streamlit 1.57 removed that catch-all
  (tightening the function signature), so on Streamlit Cloud — which
  installs the latest compatible version by default — this raised
  `TypeError: plotly_chart() got an unexpected keyword argument 'help'`
  every time that tab rendered. Fixed by moving the guidance text to
  `st.caption()` instead, which preserves the UX intent without relying on
  a parameter that was never valid.
- Replaced all 6 uses of the deprecated `use_container_width=True`
  (4× `st.plotly_chart`, 2× `st.dataframe`) with the current `width="stretch"`
  parameter. Still functional in 1.60, but officially deprecated —
  addressed now rather than waiting for a future removal to break it again.
- Removed the `[server]` block from `.streamlit/config.toml`
  (`enableCORS`, `enableXsrfProtection`): confirmed these are silently
  overridden by Streamlit Community Cloud's managed reverse proxy, so
  shipping them was dead configuration that misrepresented actual
  production behavior.
- Pinned `requirements.txt` to verified-compatible ranges
  (`streamlit>=1.57,<2.0`, `pandas>=2.0,<4.0`, `plotly>=5.18,<7.0`)
  instead of an open-ended `streamlit>=1.32`, which is what let Streamlit
  Cloud silently install 1.60 and expose the bug above in the first place.
- Verified every other `st.*` call in `app.py` (17 distinct functions)
  against the live Streamlit 1.60.0 API reference; no further
  incompatibilities found.

## [2.1.1] — Final production-readiness pass
- Extracted repeated column-name string literals (`"CSIRO Adjusted Sea
  Level"`, `"Year"` — 13 occurrences across 3 files) into shared constants
  (`YEAR_COLUMN`, `CSIRO_COLUMN`, `NOAA_COLUMN` in `src/data_loader.py`),
  removing a real typo-risk / maintainability hazard
- Verified zero unused imports across the entire codebase (AST-based scan)
- Verified every README command against the actual repo (main.py execution,
  file existence for every Dockerfile COPY target, CI file references,
  pyproject.toml/docker-compose.yml/ci.yml syntax validity)
- Confirmed `best_model()` is intentionally kept as a documented, tested
  convenience function for programmatic use of `src.analysis` outside the
  dashboard (the dashboard itself correctly reuses an already-computed
  `compare_models()` result instead of calling it, to avoid refitting)

## [2.1.0] — P3: Deployment & polish
- Added Dockerfile, docker-compose.yml, .dockerignore
- Added GitHub Actions CI (lint with ruff, test with pytest, matrix on
  Python 3.10/3.11, Docker build verification)
- Split `requirements.txt` (runtime) from `requirements-dev.txt` (test/lint)
- Restructured `app.py` into six tabs: Overview, Trend Analysis,
  Predictions, Model Comparison, Data Quality, Methodology
- Added custom Streamlit theme (`.streamlit/config.toml`) and lightweight
  CSS polish for KPI cards
- Added a full Methodology write-up (dataset, preprocessing, model
  rationale, assumptions, limitations, findings, appropriate use cases)
- Added `tests/test_visualization.py` (previously untested module)
- Fixed a dataclass equality bug in `RegressionResult` (the `predict`
  closure made two structurally-identical results compare unequal)
- Added static preview chart, CONTRIBUTING.md, this changelog

## [2.0.0] — Portfolio layer (P1 + P2)
- Recovered the real EPA/CSIRO/NOAA dataset (original upload was missing it)
- Added `src/data_loader.py`, `src/analysis.py`, `src/visualization.py`
- Added Streamlit dashboard (`app.py`) with interactive Plotly charts,
  KPI cards, model comparison, and auto-generated insights
- Added initial test suite, `requirements.txt`, `.gitignore`, `LICENSE`,
  and a rewritten README

## [1.0.0] — Original certification submission
- `sea_level_predictor.py` / `main.py`: freeCodeCamp Data Analysis with
  Python certification solution (unchanged since)
