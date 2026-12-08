# 🌊 TIDEVISION AI
### *See the Change. Predict the Future.*

**Global Climate Intelligence & Predictive Sea Level Analytics Platform** 🛰️ — a reproducible, tested analytics and forecasting project built on the global mean sea-level record (1880-2023) compiled by the US EPA from CSIRO and NOAA series.
It grew out of a freeCodeCamp "Sea Level Predictor" solution 🎓, which is preserved and still works.

🐍 Python 3.10-3.13 · 🎈 Streamlit · 📊 Plotly · 🐳 Docker (not yet built) · 🚧 release candidate · 📜 code MIT

DEMO: https://tidevision-ai-tuomvmjs3jjgqhxq2n87fh.streamlit.app/

> ⚠️ **Verification status (read this first).** The analysis library, tests, PDF/Excel exports and docs were executed and pass in the author's build environment (numbers in [Testing](#-testing)). The Streamlit dashboard, real Plotly rendering, Docker image, GitHub Actions workflow and vulnerability scan have **not been executed by anyone in this record**; there is **no live deployment and no screenshots**. The dataset's download URL and retrieval date are **UNKNOWN** and its licence is **UNVERIFIED**; its values equal a third-party copy but are not verified against EPA's own file. This is a portfolio project, not a production-ready or peer-reviewed climate product. Full record: [`docs/PHASE7_ACCEPTANCE.md`](docs/PHASE7_ACCEPTANCE.md) (Phase 7: stages 1-7 implemented and tested at logic level, **none accepted** because no real-browser evidence exists; stage 8 final validation executed locally, release candidate only; plan in [`docs/PHASE7_PLAN.md`](docs/PHASE7_PLAN.md); browser-validation procedure in [`docs/WINDOWS_VALIDATION_GUIDE.md`](docs/WINDOWS_VALIDATION_GUIDE.md)), [`docs/PHASE6_ACCEPTANCE.md`](docs/PHASE6_ACCEPTANCE.md) (Phase 5: [`docs/PHASE5_ACCEPTANCE.md`](docs/PHASE5_ACCEPTANCE.md)).

---

## 🧭 At a glance
| | |
|---|---|
| 🎯 **What it is** | A careful, honest sea-level analytics and forecasting lab |
| 📈 **Data** | Global mean sea level, 1880-2023 (CSIRO tide gauges + NOAA satellite altimetry) |
| 🧪 **Tests** | pytest, Ruff, mypy, a CI guard that fails on any failure *and* any skip |
| 🖥️ **App** | 12-page Streamlit dashboard with Plotly charts and a Report Centre |
| 🔁 **Reproducible** | SHA-256 checked data, fixed seeds, provenance record |
| 🚧 **Maturity** | Release candidate — **not production-ready** |

## 🧩 Problem statement
Sea-level series look simple but are easy to analyse badly: two measurement systems are spliced, residuals are strongly autocorrelated, and in-sample fit is mistaken for forecasting skill.
TIDEVISION AI demonstrates doing it carefully: validated data, an explicit and sensitivity-tested calibration, robust statistics, baselines, chronological out-of-sample evaluation, honest intervals, and a clear separation of observation, estimate, forecast and interpretation.

## ✨ Key capabilities
* 🗄️ **Data engineering:** schema and range validation, logged cleaning, SHA-256 integrity check against a source registry, provenance record, reproducible derived dataset (`python -m src.data.pipeline`).
* 🔧 **Calibration with disclosed limits:** CSIRO to NOAA additive offset over the 1993-2013 overlap, with window sensitivity and a conservative serial-correlation-robust test of whether a constant offset is adequate (it is not).
* 📊 **Statistics:** OLS, Newey-West HAC and AR(1) effective-sample inference, Theil-Sen, circular-block bootstrap sensitivity check, period comparison, quadratic ("curvature") analysis with caveats.
* 🔮 **Forecasting and evaluation:** persistence and drift baselines versus linear, windowed-linear, quadratic and tuned ridge-polynomial models; rolling-origin evaluation with separate validation and held-out test phases; Diebold-Mariano comparison; empirical prediction intervals from real out-of-sample errors.
* 🩺 **Diagnostics:** residual autocorrelation (Durbin-Watson, Ljung-Box), heteroscedasticity (Breusch-Pagan) and normality (Jarque-Bera) checks; calibration-window, start-year and training-window sensitivity.
* 🖥️ **Dashboard and reports:** 12-page Streamlit app with Plotly charts, filters, provenance visibility, derived-result downloads and a Report Centre (six report types as Markdown, PDF, CSV bundle and JSON manifest; no dataset rows are redistributed).
* 🛠️ **Engineering:** pytest suite, Ruff, mypy, a CI guard that cannot swallow failures or skips, Docker image with start-up integrity check.

## 🔬 What the data say (reproduced by the code; checked by a test)
* 📈 Estimated linear trend 1880-2023: **+0.67 in/decade** (conservative 95 % CI +0.57 to +0.77); 2000-2023: **+1.38 in/decade**; the difference between 1880-1999 and 2000-2023 is statistically detectable (z = 10.7).
* 🧵 The CSIRO-NOAA offset is not constant (the difference trends **+0.037 in/yr** over 1993-2013): the latest level varies by **0.43 in** with the calibration window.
* 🎯 Forecast evaluation (rolling-origin, expanding window; per-horizon table in [`docs/MODEL_EVALUATION.md`](docs/MODEL_EVALUATION.md)):
  * **Validation phase** (used for model selection): the drift baseline has the lowest RMSE at h = 1, 5, 10 and 20. It is detectably better than the candidates only at h = 1.
  * **Held-out test phase** (only 20 overlapping forecast cases per horizon): drift is best at h = 1 and 5, but at h = 10 and 20 the quadratic and ridge models have lower RMSE. Those gaps are not statistically conclusive, so **no regression model is shown to beat drift and drift is not shown to beat them**. Drift is the default because of the validation evidence, not because the test phase proves it wins everywhere.
* 🎲 The classical 95 % OLS prediction interval covered only about 54 % of 10-year-ahead outcomes in back-testing, which is why the dashboard uses empirical intervals.
* 🌀 A fitted quadratic term is positive and statistically distinguishable from zero. That describes the *shape of this spliced statistical record*; it is **not proof of physical acceleration**.

## 🏗️ Architecture
```mermaid
flowchart LR
    A[epa-sea-level.csv<br/>raw, immutable] --> B[SHA-256 check<br/>vs source registry]
    B --> C[validate and clean<br/>src/data]
    C --> D[calibrate CSIRO/NOAA<br/>additive offset]
    D --> E[analytical series<br/>assumption-based splice]
    E --> F[analytics, models, evaluation, diagnostics]
    F --> G[AnalysisBundle<br/>src/analysis_service]
    G --> H[Streamlit dashboard<br/>streamlit_app, 12 pages]
    G --> I[PDF / Excel / CSV exports<br/>src/reporting]
```
Details: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md). Stack: Python, pandas, NumPy, SciPy, matplotlib, reportlab, openpyxl, Streamlit, Plotly, pytest, Ruff, mypy, GitHub Actions, Docker.

## 🗺️ Data sources and provenance status
| Item | Status |
|---|---|
| Content | Global mean sea level, inches: CSIRO tide-gauge reconstruction (1880-2013) and NOAA satellite altimetry (1993-2023), as compiled in the EPA *Climate Change Indicators: Sea Level* figure |
| Local file | `epa-sea-level.csv`, SHA-256 `3664535a20c45493a78098c058036a1509b55744bc181c98432bc98ab5249bf5`, verified at start-up and in CI |
| Download URL, retrieval date of the local file | **UNKNOWN** (not recorded) |
| Content check (2026-11-28) | Parsed values **identical** to a third-party copy, DataHub `core/sea-level-rise` `epa-sea-level.csv` (144 rows, 433/433 numeric cells). Compared from a text transcription, so **no checksum comparison**. **Not** equal to EPA's August 2016 edition |
| Whether it is an unmodified EPA download | **NOT ESTABLISHED** (EPA's own 1880-2023 CSV could not be retrieved) |
| Licence of the data | **UNVERIFIED** (no file-specific terms found); data remain subject to the publishers' terms |

Attribution: US EPA (Climate Change Indicators: Sea Level), using CSIRO (Church & White 2011, updated) and NOAA Laboratory for Satellite Altimetry data. Details: [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md), [`docs/DATA_GOVERNANCE.md`](docs/DATA_GOVERNANCE.md), [`docs/DATA_ACQUISITION_GUIDE.md`](docs/DATA_ACQUISITION_GUIDE.md), [`docs/DATA_PROVENANCE.md`](docs/DATA_PROVENANCE.md).

## 📖 Data dictionary
| Column | Unit | Meaning | Missing |
|---|---|---|---|
| `Year` | calendar year | annual observation, 1880-2023 | never |
| `CSIRO Adjusted Sea Level` | inches | CSIRO global mean sea level relative to 1880 | 2014-2023 |
| `Lower Error Bound`, `Upper Error Bound` | inches | CSIRO value minus/plus one standard deviation | 2014-2023 |
| `NOAA Adjusted Sea Level` | inches | NOAA altimetry global mean, own baseline | 1880-1992 |
| `Sea Level` (derived) | inches | **processed** analytical series: CSIRO to 2013, then NOAA plus the calibration offset | never |
| `Data Source` (derived) | text | `CSIRO` (source measurement) or `NOAA (calibrated)` (processed) | never |

Full dictionary: [`docs/DATA_DICTIONARY.md`](docs/DATA_DICTIONARY.md). Terms used throughout: *observed* (source column), *processed* (NOAA shifted by the offset), *estimate* (fitted statistic), *forecast* (model output). The spliced series is an analytical construction, **not a homogeneous measurement record**.

## 🧠 Methodology
Chronological splitting only; model selection on a validation phase, final assessment on a held-out test phase never used for selection; baselines always shown; seeded randomness. Metrics are MAE, RMSE, bias and MASE, each with limits stated in the docs (RMSE is dominated by large errors; overlapping multi-year horizons make test cases non-independent).
Forecasts are **model-generated statistical extrapolations, not climate projections**, and the data are global means, not any coast.
Read: [`docs/MODEL_METHODOLOGY.md`](docs/MODEL_METHODOLOGY.md), [`docs/MODEL_EVALUATION.md`](docs/MODEL_EVALUATION.md), [`docs/FORECAST_LIMITATIONS.md`](docs/FORECAST_LIMITATIONS.md), [`docs/DATA_QUALITY.md`](docs/DATA_QUALITY.md).

## 🚀 Installation and setup
Python 3.10-3.13 is declared; CI is configured for all four, but only 3.13 has been exercised by the author.
```bash
python -m venv .venv && source .venv/bin/activate        # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```
Dependencies are version *ranges* (no lock file); see [`docs/LOCAL_SETUP.md`](docs/LOCAL_SETUP.md).

## 🔁 Reproducibility
```bash
python -m src.data.pipeline --verify-only   # exit 0 = checksum matches the registry, 1 = mismatch, 2 = data error
python -m src.data.pipeline                 # validate, clean, calibrate, write data/processed/ + provenance record
python -m scripts.generate_docs             # regenerate the computed docs
```
`data/processed/` is generated and git-ignored; the raw CSV is never modified. Seeds are fixed in the code and tested for determinism.

## 🖥️ Dashboard launch
```bash
streamlit run app.py
```
All twelve pages share one dashboard design (Phase 9): a status bar with checksum, data-quality and origin/retrieval/licence chips (UNKNOWN/UNVERIFIED are shown as such), icon KPI cards whose values and sparklines are computed from the data and each state a definition, period and source, bordered panels, and multi-column layouts. The Overview adds a dominant history-and-forecast chart, an insights column and a dataset-provenance panel. No KPI is invented: there are no percentage changes, live feeds, accuracy scores or regional panels. Layout and appearance are **not yet visually verified**; see [`docs/WINDOWS_VALIDATION_GUIDE.md`](docs/WINDOWS_VALIDATION_GUIDE.md) for the procedure to validate them in a real browser.

### 🗂️ The twelve pages
| # | Page | # | Page |
|---|---|---|---|
| 01 | 🌍 Overview | 07 | 🩺 Model Intelligence & Diagnostics |
| 02 | 🕰️ Historical Explorer | 08 | 🎚️ Uncertainty & Sensitivity Lab |
| 03 | 🔗 OceanData Pipeline & Lineage | 09 | 📑 Insights & Reports (Report Centre) |
| 04 | 🧪 Climate Data Laboratory | 10 | 📚 Methodology |
| 05 | 📊 Analytics & Statistical Intelligence | 11 | 🔭 Climate Analytics Laboratory |
| 06 | 🔮 TideCast Forecasting | 12 | 🧭 Predictive Climate Intelligence |

Screenshots are not included because none have been captured from a running instance ([`assets/screenshots/README.md`](assets/screenshots/README.md) explains how to add them).

## 🐳 Docker
```bash
docker build -t tidevision-ai .
docker run --rm -p 8501:8501 tidevision-ai      # then open http://localhost:8501
curl -fs http://localhost:8501/_stcore/health    # "ok" when healthy
```
Non-root user, build-time and start-time checksum check, no secrets. **Never built or run by the author**: the base-image pull is blocked in the build environment (a `docker compose config` syntax check and a container-filesystem simulation passed; neither is a Docker build). See [`docs/DOCKER_GUIDE.md`](docs/DOCKER_GUIDE.md).

## 🧪 Testing
```bash
pytest -rs                      # full suite
bash scripts/ci_pytest_guard.sh # what CI runs: fails on any failure AND on any skipped test
ruff check . && mypy
```
Evidence categories (see `docs/PHASE7_ACCEPTANCE.md`): logic-level verification and independently executed tests are real here; real-environment, browser and deployment checks are BLOCKED/NOT RUN.

**Executed by the author (build sandbox, Python 3.13.18; Plotly and Streamlit not installed)**
| Check | Result |
|---|---|
| `pytest -rs` | **685 passed, 2 skipped** |
| Skipped | `tests/test_visualization.py` (module-level skip: needs Plotly; holds **8 tests**) and the real `streamlit.testing` AppTest (needs Streamlit) |
| Dashboard tests that ran | 19, against a **stand-in** Streamlit (`tests/application/fake_streamlit.py`): they exercise our page code, **not** real Streamlit rendering |
| `ruff check .` / `mypy` (45 source files) | passed / passed |
| Dataset checksum (`--verify-only`), pipeline rebuild | match / exit 0 |
| Certification tests and `python main.py` | passed / exit 0 |
| CI guard `scripts/ci_pytest_guard.sh` | its 37 tests pass (including real-pytest and forced-colour cases); on this environment's real suite it correctly **fails** (exit 1) because of the 2 skips, under normal, `FORCE_COLOR=1` and `CLICOLOR_FORCE=1` environments. (Before Phase 6.1 it wrongly exited 0 under `FORCE_COLOR=1`.) |
| Docker build/run, health endpoint | **BLOCKED** (Docker CLI present; base-image pull refused by the sandbox proxy) |
| GitHub Actions | **NOT RUN** (no usable GitHub credentials; workflow YAML parses, guard tested locally) |
| Real Streamlit, real Plotly rendering, browser, export download from the UI | **BLOCKED** (packages cannot be installed) |
| Vulnerability scan (`pip-audit`) | **BLOCKED** (no network) |
| Python 3.10 / 3.11 / 3.12 | 3.11 and 3.12 syntax compile only; 3.10 **NOT RUN** (not installed); full tests on 3.13 only |

Earlier independent reviewers reported 172 passed / 1 skipped (Phase 3 archive) and 200 passed / 1 skipped (Phase 4 archive); the +8 versus the author's counts is consistent with the Plotly tests having run there (inference, not verified). By the same arithmetic the current code is **predicted** to give 693 passed / 1 skipped with Plotly only and 694 passed / 0 skipped with Plotly and Streamlit installed (a pre-redesign Windows run with both installed gave 653 passed / 0 skipped apart from the environment-caused Bash-guard failures). These are predictions, not results; a clean run in a fully equipped environment is the next verification step.

## 🌐 Deployment
No deployment has been performed. Streamlit Community Cloud or any container host can run `app.py`; step-by-step instructions and a post-deploy checklist are in [`docs/DEPLOYMENT_GUIDE.md`](docs/DEPLOYMENT_GUIDE.md). Publishing to GitHub: [`docs/GITHUB_PUBLICATION.md`](docs/GITHUB_PUBLICATION.md). Security notes: [`docs/SECURITY.md`](docs/SECURITY.md).

## 🎨 Design system
Shared tokens, components and Plotly theme (Phase 9, phase 1; browser rendering NOT VERIFIED): [`docs/DESIGN_SYSTEM.md`](docs/DESIGN_SYSTEM.md).

## ⚖️ Limitations and scientific caveats
* 🧵 The spliced series assumes a constant CSIRO-to-NOAA offset that the overlap data contradict; results depend on the calibration window (shown in the app).
* 🌍 Global mean only; no regional or coastal data; no ARIMA; no automatic data refresh.
* 🔬 Short held-out test phase (20 overlapping cases per horizon): long-horizon rankings are suggestive, not conclusive.
* 🔮 Forecasts are statistical extrapolations and say nothing about future emissions, ice-sheet behaviour or local sea level.
* 📉 Inference p-values are approximate (small effective sample, strong autocorrelation); simulated error rates are in `docs/MODEL_METHODOLOGY.md`.
* 🚧 Browser rendering, Docker, CI, vulnerability scan, deployment: not executed (see status above). The project is a release candidate, and is not production-ready.

## 📁 Project structure
```
app.py, legacy_app.py        Streamlit entry points (v3 dashboard / preserved v2 dashboard)
sea_level_predictor.py, main.py   original freeCodeCamp certification solution (kept intact)
epa-sea-level.csv            raw dataset (immutable, checksum-verified)
src/data/                    ingestion, cleaning, validation, calibration, provenance, pipeline CLI
src/analytics/, diagnostics/ descriptive, trend and statistical inference, residual and sensitivity analysis
src/models/, evaluation/     forecasting models, baselines, rolling-origin evaluation, uncertainty
src/reporting/, visualization/   PDF/Excel/CSV exports, Plotly chart specs and theme
streamlit_app/               shared UI helpers and the 12 pages
data/metadata/               source registry and generated provenance record
scripts/                     doc generator, CI guard, error-rate simulation
tests/                       pytest suite (unit, data, models, integration, CI guard, certification)
docs/                        methodology, data governance, deployment, acceptance report
Dockerfile, docker-compose.yml, .github/workflows/ci.yml, .streamlit/
```

## 📜 Licence and attribution
Code: MIT ([`LICENSE`](LICENSE)). Data: see provenance table above; licence UNVERIFIED. Original exercise: freeCodeCamp Data Analysis with Python certification project.
History: [`CHANGELOG.md`](CHANGELOG.md), [`RELEASE_NOTES.md`](RELEASE_NOTES.md), [`CONTRIBUTING.md`](CONTRIBUTING.md). Portfolio descriptions: [`docs/PORTFOLIO.md`](docs/PORTFOLIO.md).

---
<p align="center">🌊 <b>TIDEVISION AI</b> — measure carefully, forecast honestly. 🌊</p>
