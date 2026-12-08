# Phase 7 - audit, design proposal and implementation sequence

Baseline: commit `653661c` (Phase 6.1). Status labels: PASSED, FAILED, BLOCKED, NOT RUN, NEEDS REVIEW, NOT STARTED.

## 1. Environment (re-checked at the start of Phase 7)
Python 3.13.18; pandas, NumPy, SciPy, scikit-learn, matplotlib, reportlab, openpyxl, pytest, Ruff, mypy present. **Plotly, Streamlit, statsmodels, pip-audit are not installed and cannot be installed** (no PyPI access from the shell). No Docker daemon, `gh` token invalid. A Chrome binary and Playwright exist, but there is no Streamlit app or Plotly.js for them to open (no network). Consequence: **no real page rendering, screenshots, AppTest, UI downloads, Docker, vulnerability scan or Actions run is possible here.** Everything below is built so that its *logic and structure* are tested for real, and its *appearance* is explicitly NEEDS REVIEW until someone runs it.

## 2. Audit findings (inspected, not assumed)
| Area | Finding |
|---|---|
| Architecture | Layered and clean: `src/*` computes, `streamlit_app/*` is thin. Chart factories return **plain dict specs**; only `show_chart` needs Plotly (`go.Figure(spec)`). HTML components are pure functions. So specs, KPI logic, CSS and components are testable without Streamlit/Plotly. |
| Design tokens | Colours, fonts in `src/config.py`; layout/CSS in `src/visualization/themes.py`. Reasonable, but spacing/typography scale is implicit and **responsive and focus styles are absent** (no media queries, no `:focus-visible`). |
| Contrast | The comment claims >= 4.5:1; **measured** (WCAG 2.x relative luminance): lowest pair 5.49:1 (danger on deep ocean); muted text 7.83:1; KPI note 8.88:1. The claim holds but was unguarded; now tested. |
| KPI cards | Label, value, one-line note only. **No definition, period or source** (required by the Phase 7 brief). Six cards in a single `st.columns(6)` row, which crushes on narrow widths. |
| Overview | Calibration limits and scope note are prominent (good). No annotation on the history chart explaining the CSIRO to NOAA transition; no provenance/quality status strip; "forecast horizon" and recent-trend context missing; model-evaluation summary shows only the selected model name, not what it was selected against. |
| Duplicated UI code | `common.callout/badge` wrap `dashboard_components`; acceptable. No significant duplication found. |
| Performance | Bundle is cached with `st.cache_data` keyed by series, window, test years and the raw-file checksum (safe: an altered file invalidates the cache). Charts are rebuilt per rerun (cheap dict construction). No large tables. No change proposed. |
| Tests | 259 pass / 2 skip. UI page tests run the *real page scripts* against a stand-in Streamlit (`fake_streamlit.py`): they prove page code executes and does not call `st.error`, **not** that Streamlit renders it. `tests/test_visualization.py` (8 tests) covers the legacy chart builders and is hidden by a module-level `importorskip("plotly")` although the new spec factories do not need Plotly. |
| Certification, raw data, checksums, governance, CI guard | Untouched and must stay so. |

## 3. Design proposal
**Direction:** keep the existing brand (deep ocean #071827, teal/cyan accents, Space Grotesk/Inter/JetBrains Mono with system fallbacks, **no external font loading**). Restrained: no animations beyond a `prefers-reduced-motion`-safe default, no decorative cards, at most six KPIs, status carried by a compact badge strip.

**Page structure (twelve pages as of stage 4):** Overview -> Historical Explorer -> Pipeline & Lineage -> Data Lab -> Analytics -> Forecast -> Models -> Uncertainty -> Reports -> Methodology -> Climate Analytics Laboratory (stage 3) -> Predictive Climate Intelligence (stage 4). Stages were requested one at a time and the original ten-page plan was extended with pages 11 and 12.

**Component architecture (extend `src/visualization/dashboard_components.py`, no new framework):**
`kpi_card_html` (label, value, definition, period, source, note) -> `section_header_html` -> `provenance_badges(bundle)` (derived from the registry and checksum result, never hard-coded) -> `callout_html` (insight panel) -> `empty_state_html` / `error_state_html`. Tokens and CSS stay in `themes.py`, adding a spacing scale, responsive rules, focus ring and reduced-motion handling.

**Implementation sequence (each stage is small, tested, then reported):**
| Stage | Scope | Status |
|---|---|---|
| 1 | Design-system foundation + executive Overview (KPI definitions, provenance strip, transition annotation, responsive CSS, contrast tests) | done in this iteration (see acceptance report) |
| 2 | Historical Explorer (range, rolling, trend options, period comparison, downloads) | implemented and tested at logic level (see acceptance report); browser rendering BLOCKED; awaiting independent review |
| 3 | Climate Data Laboratory (page 4 as redesign) | NOT STARTED (the separately requested Stage 3 "Climate Analytics Laboratory", a new 11th page, is implemented - see acceptance report) |
| 4 | Forecast centre | the separately requested Stage 4 "Predictive Climate Intelligence" (page 12) is implemented and tested at logic level; browser rendering BLOCKED |
| 5 | Model intelligence (metric explanations incl. MAE, RMSE, R2) | implemented and tested at logic level in page 07 (`src/analytics/model_intel.py`); browser rendering BLOCKED; authorised without Stage 1-4 browser evidence (see acceptance report) |
| 6 | Uncertainty and sensitivity laboratory | implemented and tested at logic level in page 08 (`src/analytics/uncertainty_lab.py`); browser rendering BLOCKED; Stages 1-5 still without browser evidence |
| 7 | Report centre | implemented and tested at logic level in page 09 (`src/reporting/report_centre.py`); browser rendering and real downloads BLOCKED; Stages 1-6 still without browser evidence |
| 8 | Final validation and release | Local checks executed and documented; Docker, pip-audit, Actions, browser, deployment BLOCKED / NOT RUN; handoff in `PHASE7_ACCEPTANCE.md` and `WINDOWS_VALIDATION_GUIDE.md` section 9 |

## 4. Data-provenance workstream
Nothing new could be retrieved in this environment beyond Phase 6. The EPA 1880-2023 CSV, the local file's download URL/date and its licence terms stay UNKNOWN/UNVERIFIED; the raw file is not replaced. See `DATA_ACQUISITION_GUIDE.md`.
