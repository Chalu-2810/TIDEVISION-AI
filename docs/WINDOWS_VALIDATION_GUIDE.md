# Windows validation guide - all 12 dashboard pages, Stages 1-4 (real-browser acceptance)

Purpose: obtain the genuine evidence this project could not produce in its build environment (no PyPI access, so Streamlit and
Plotly were never installed or launched). **Until you complete this guide and record the results, stages 1 to 4 remain NOT
ACCEPTED.** Do not use static HTML, mock-ups or edited images as substitutes. Commands are PowerShell; the repository root is
the folder that contains `app.py`.

## 1. Prerequisites
* Windows 10/11, internet access, Python 3.10-3.13 from python.org (tick "Add python.exe to PATH") or via the `py` launcher.
* Git for Windows (provides Git Bash, needed for the CI guard script `scripts/ci_pytest_guard.sh`).
* Chrome or Edge (any current version). Record its version: `chrome://version` or `edge://version`.

## 2. Unpack and verify the archive
```powershell
Get-FileHash .\tidevision-ai-phase7-stage4.3.zip -Algorithm SHA256   # compare with the checksum in the delivery message
Expand-Archive .\tidevision-ai-phase7-stage4.3.zip -DestinationPath .
cd .\tidevision-ai
```

## 3. Isolated environment and dependencies
```powershell
py -3.12 -m venv .venv            # or: python -m venv .venv
.\.venv\Scripts\Activate.ps1      # if blocked: Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
python -c "import streamlit, plotly; print(streamlit.__version__, plotly.__version__)"
pip freeze > validation-environment.txt      # keep: this is the dependency record
```
Record `python --version` and `$PSVersionTable.PSVersion`.

## 4. Regression suite (expect 0 skips once Streamlit and Plotly import)
```powershell
python -m pytest -rs
echo "pytest exit: $LASTEXITCODE"
& "C:\Program Files\Git\bin\bash.exe" scripts/ci_pytest_guard.sh
echo "guard exit: $LASTEXITCODE"
ruff check .
mypy
python -m src.data.pipeline --verify-only
python main.py
```
Expected in the build environment: 685 passed, 2 skipped, guard exit 1 (the skips were the missing Plotly/Streamlit). On your
machine those two skips should disappear and the previously hidden Plotly chart tests and the real-Streamlit test will run: the
author *predicts* 693 passed / 1 skipped with Plotly only and 694 / 0 with both (counts derived from the 8 Plotly tests and the 1 real-Streamlit test being the only skips; the build environment measured 685 / 2) - **a prediction, not a result**. If any test
fails, keep the full output (`pytest.log`) and report it; do not edit tests to make them pass.

## 5. Launch
```powershell
python -m src.data.pipeline            # optional: writes git-ignored data/processed/ and a provenance timestamp
streamlit run app.py 2>&1 | Tee-Object -FilePath streamlit.log
```
Open http://localhost:8501. Keep `streamlit.log` and open DevTools (F12) > Console and note every error/warning.

## 6. ONE consolidated checklist (all 12 pages, stages 1-7)
Record **PASS / FAIL / NOT RUN** and a one-line note per row in the results table at the end of this section. Screenshot every
FAIL and one representative PASS per page at 1440 px. Checks are grouped so each kind of check is done once across all pages.

### A. Navigation and page loading (all pages)
* A1. Open each of the 12 sidebar entries in order: Global Intelligence Overview, Historical Sea Level Explorer, OceanData Pipeline & Lineage, Climate Data Laboratory, Analytics & Statistical Intelligence, TideCast Forecasting Engine, Model Intelligence & Diagnostics, Uncertainty & Sensitivity Lab, Insights & Reports, Methodology & Limitations, Climate Analytics Laboratory, Predictive Climate Intelligence. Each loads without a red Streamlit error box or traceback, with its title and the status/scope strip.
* A2. Browser back/forward and a reload of a page keep working. The sidebar controls (analytical series, calibration overlap window, held-out test years) apply across pages.
* A3. Units "inches relative to the CSIRO 1880 baseline" are stated; the statistical-not-physical and not-a-projection wording appears wherever forecasts or trends do; the calibration banner says the CSIRO-NOAA join is an assumption-based splice, not a homogeneous record; provenance shows origin/retrieval **UNKNOWN** and licence **UNVERIFIED**.

### B. Interactive controls (change each; the outputs on that page must change and nothing else breaks)
* Explorer (2): Series (full / CSIRO observations / processed NOAA), period slider, rolling window, rolling / trend / transition toggles, comparison Period A and B.
* Data Lab (4): dataset radio, columns, years, data source, sort column, ascending.
* Analytics (5): rolling-trend window.
* Forecast (6): model, horizon, forecast start (last training year), interval level.
* Models (7): candidate model, phase (validation/test), model to diagnose.
* Reports (9): forecast model, horizon, generate the PDF.
* Climate Analytics Laboratory (11): analysis period, Ljung-Box lags, ACF/PACF lags, bootstrap draws, trimming, acceleration start/end years.
* Predictive Climate Intelligence (12): horizon (1-30), training start year, last training year, interval level 80/90/95%, model multiselect, displayed model, metrics horizon.
* Overview (1) and Pipeline (3), Uncertainty (8), Methodology (10): confirm they load and read correctly (few or no page controls).

### C. Charts and statistical outputs
* C1. Every chart renders (no blank frame); axis titles carry units; legends readable; hover shows values; no annotation collides with data (e.g. the CSIRO-NOAA transition label).
* C2. Explorer: net change = end value minus start value after changing the period; the decadal chart greys partial decades (1880s, 2020s); outliers (1882 and 1884 at the defaults) are marked but kept; the histogram is of annual changes.
* C3. Laboratory: ACF/PACF bars with the dashed band; six-method inference table (classical interval narrowest); change-point chart with the located break and F profile; acceleration grid with the "not evidence of physical acceleration" note.
* C4. Predictive (full record, horizon 10): validation-selected model Drift (baseline), validation RMSE 0.372 in (n = 75); 2033 forecasts drift 11.10 in, linear 9.52, Theil-Sen 9.11 (independently re-derived; any difference is a finding); forecast and comparison charts; validation and test metrics separate; the band is called a **prediction** interval, never a confidence interval; sensitivity spread note.
* C5. Forecast, Models and Uncertainty pages (earlier phases): charts and tables render and respond to their controls.

### D. CSV, Excel, PDF, JSON and Markdown downloads (open every file you download)
* D1. Pipeline provenance JSON; Data Lab CSV and Excel; Forecast CSV; Reports PDF, Excel workbook, model-evaluation CSV, analytical-series CSV.
* D2. Explorer selected-period CSV: rows equal the on-screen table, units in the headers, empty cells (not zeros) for missing values.
* D3. Laboratory: Markdown report, trend-inference CSV, acceleration-grid CSV.
* D4. Predictive: forecasts CSV, model-comparison CSV, backtest-errors CSV, Markdown report; the report contains SHA-256 `3664535a20c45493a78098c058036a1509b55744bc181c98432bc98ab5249bf5`, UNKNOWN/UNVERIFIED provenance, the training window, horizon, methodology and limitations.

### E. Error and empty states (none may crash the app or leave a stale chart)
* E1. Explorer: Series = processed NOAA with a period ending before 2014 -> empty state; Period A overlapping B -> "cannot be compared" while the page continues.
* E2. Laboratory: period under 15 years -> empty state; 15-29 years -> diagnostics yes, change-point empty state; clear the start-year multiselect -> grid empty/error state.
* E3. Predictive: clear the model multiselect -> "No models chosen"; start 1950 with a last year about 2010 or earlier -> "cannot be evaluated"; horizon 30 -> beyond-20-years warning; last training year 2000 (hindcast) -> held-out actuals on the chart and text 1880-2000 / 2001-2010.

### F. Responsive layouts (repeat A1 quickly at 1440, 1280, 768, 640 and 390 px)
KPI cards wrap rather than clip; charts fit the width with no horizontal page scroll; wide tables scroll inside their own area; the sidebar collapses and reopens; text stays readable; control labels align; long model names do not overflow.

### G. Keyboard accessibility (once, on pages 2, 11 and 12)
Tab order follows reading order; every control shows a visible focus ring (teal outline); sliders move with arrow keys; selectboxes with arrow/Enter; download buttons activate with Enter/Space; no keyboard trap. With DevTools "prefers-reduced-motion: reduce" nothing animates.

### H. Console and application logs
* H1. DevTools Console (F12): copy every error/warning seen during A-G (none expected; a Plotly or deprecation warning is still a finding).
* H2. `streamlit.log`: copy any traceback or "Exception" lines.
* H3. Keep `pytest.log` and `validation-environment.txt`.

### I. Stage 5 - Model Intelligence (page 7, "Model Intelligence & Diagnostics")
* I1. Open the page: sections appear in order (Controls, Executive comparison, Pairwise matrix, Decision trace, Bias, Eras, Window sensitivity, Metric definitions, Downloadable report, Detailed diagnostics). No error box.
* I2. "Model set": switch between the accepted registry and the registry + Stage 4 extensions; the model list, tables and charts change; skill tables label each model "Accepted registry" or "Stage 4 extension".
* I3. "Horizon (years)": 1, 5, 10, 20; the selected model and trace update; the trace's Stage 4 statement matches the callout. A baseline selected means "no candidate demonstrated value beyond it".
* I4. Pairwise matrix: heatmap readable at 1440 and 390 px (labels not clipped, diagonal blank); switch "Phase for pairwise tests" validation/test; the callout counts significant pairs after Holm; the table lists raw and Holm-adjusted p-values.
* I5. Bias: chart shows intervals per horizon; "Phase for bias" switches; table shows NW lags and a reading.
* I6. Eras: change the number of eras (2/3/4); ranking lines and the era table update; the Spearman summary is shown.
* I7. Window sensitivity: toggle off/on; with it on, the table has 30/40/50/60-year rows and the caption about the expanding window.
* I8. Downloads (open each file): metrics CSV, pairwise tests CSV, bias tests CSV, Markdown report. The report must show the dataset SHA-256, "Origin URL: UNKNOWN", "Licence: UNVERIFIED", the Holm note and the limitations, and its numbers must match the on-screen tables for the same settings.
* I9. The warning callout "Statistical comparisons on one spliced record; not official projections" is visible on load; the ~20-year test limitation is mentioned.
* I10. Responsive/keyboard/console: repeat F, G and H for this page.

### J. Stage 6 - Uncertainty & Sensitivity Laboratory (page 8, "Uncertainty & Sensitivity Laboratory")
* J1. Open the page: sections appear in order (Controls, Executive uncertainty summary, Prediction interval diagnostics, Coverage and interval-width analysis, Model and training-window sensitivity, Bootstrap sensitivity, Scientific interpretation and limitations, Reproducible report). No error box; the warning "Statistical uncertainty on one spliced record; not physical climate uncertainty" is visible on load.
* J2. Controls: change Model set, Model, Horizon, Prediction interval level, Bootstrap draws; every section updates and nothing else breaks. With "Drift (baseline)" the bootstrap shows "Bootstrap not applicable".
* J3. Executive summary: four ranges (parameter, forecast-error, model-choice, training-window) in a bar chart and table; the text says they do not add up and are not probabilities.
* J4. Calibration chart: dashed diagonal, markers for 50/80/90/95%, vertical bars readable at 1440 and 390 px; the callout states realised coverage, the approximate independent sample size and a reading. Wording says "prediction interval", never "confidence interval" for the forecast band.
* J5. Coverage table, interval-width chart (width and model spread by horizon) and error-distribution table (switch "Phase for error distribution" validation/test).
* J6. Sensitivity tables and charts: model spread, parameter sensitivity, training-start table, calibration-window table, start-year trend intervals.
* J7. Bootstrap: histogram with the point forecast and percentile range marked; switch it off with the toggle and confirm the empty state.
* J8. Downloads (open each file): coverage CSV, decomposition CSV, error-distribution CSV, Markdown report. The report must show the dataset SHA-256, "Origin URL: UNKNOWN", "Licence: UNVERIFIED", the bootstrap seed and block length and the limitations, and its numbers must match the on-screen tables for the same settings.
* J9. Responsive/keyboard/console: repeat F, G and H for this page.

### K. Stage 7 - Report Centre (page 9, "Insights & Reports")
* K1. Open the page: warning callout (statistical analysis; UNKNOWN origin, UNVERIFIED licence; derived statistics only), insights, "Report configuration", and the message "No report generated yet". No download buttons for a report exist before generating.
* K2. "Report type": all six types are listed. Only supported controls appear: provenance shows none; historical shows only the period slider; executive shows horizon, model and interval level; model comparison shows period, horizon (1/5/10/20) and model set; predictive and uncertainty add model, level and model set.
* K3. For each of the six types select "Generate report": a status line (title, timestamp, hashes), summary callouts, an expanded preview, a tables list and four download buttons appear. A deliberately invalid choice (historical with a period under 10 years) shows "This report cannot be generated" and no downloads.
* K4. Change a setting after generating: the "settings have changed" warning appears; generate again and the preview updates.
* K5. Download and open every file: the Markdown matches the preview; the PDF opens in a real viewer, is readable (tables not clipped, page numbers and footer present) and shows the dataset SHA-256, "Origin URL: UNKNOWN", "Licence: UNVERIFIED" and the limitations; the CSV ZIP unpacks to one CSV per table plus manifest.json; the manifest is valid JSON.
* K6. Reproducibility: generate the same configuration twice and compare the manifests: `content_sha256` and every `csv_sha256` are identical; only `generated_at_utc` differs.
* K7. Parameter consistency: for a predictive report set a period (for example 1900-2010), horizon 5, level 90%, extended model set, then confirm the preview, PDF and manifest all show those values and the forecast years 2011-2015.
* K8. Derived-result exports: the Excel workbook has no "Series" sheet and there is no analytical-series CSV; the workbook opens without a repair prompt.
* K9. Responsive/keyboard/console: repeat F, G and H for this page; the Generate and download buttons are reachable and operable by keyboard.

### Results table to return
| ID | PASS / FAIL / NOT RUN | Note and screenshot file |
|---|---|---|
| A1 ... K9 | | |

Return: this table, the screenshots, `streamlit.log`, the Console text, `pytest.log` and `validation-environment.txt`. Confirmed
defects are then fixed one by one with their regression tests; nothing else is changed.

## 7. Screenshots
Save genuine PNGs (Windows: Win+Shift+S, or DevTools "Capture screenshot") to `assets/screenshots/` named
`<page>_<width>px.png`, e.g. `predictive_1440px.png`, `predictive_390px.png`, plus one per failure. Do not crop out or retouch
defects. Then add a table of the files to `docs/PHASE7_ACCEPTANCE.md` and change each status from BLOCKED to PASSED/FAILED
**only for checks you actually observed**.

## 8. Troubleshooting installation
* `pip` cannot reach PyPI (SSL/proxy): `pip install -r requirements-dev.txt --trusted-host pypi.org --trusted-host files.pythonhosted.org`, or set `HTTPS_PROXY`; corporate TLS inspection may need `pip config set global.cert <path-to-company-CA.pem>`. Do not disable TLS verification permanently.
* "No matching distribution found for streamlit>=1.57": your Python is too old/new or 32-bit. Check `python --version` and `python -c "import struct;print(struct.calcsize('P')*8)"` (need 64). Use Python 3.10-3.13 64-bit.
* `Activate.ps1 cannot be loaded`: use the Set-ExecutionPolicy line above for this session only, or run `.\.venv\Scripts\python.exe -m pip ...` directly.
* Build errors for scipy/numpy: upgrade pip first; use a Python with prebuilt wheels (3.11-3.13); avoid pre-release Pythons.
* Port 8501 busy: `streamlit run app.py --server.port 8502`.
* Browser shows a blank page or "Please wait": see `streamlit.log` and the DevTools Console; do not interpret a blank page as a pass.
* `bash` not found for the guard: install Git for Windows or run inside WSL (`wsl bash scripts/ci_pytest_guard.sh`).
* Line-ending errors in `ci_pytest_guard.sh` (`\r`): `git config core.autocrlf input` before cloning, or `dos2unix scripts/ci_pytest_guard.sh`. Do not edit the guard logic.
* If something genuinely cannot run, record it as BLOCKED with the exact error text.

## 9. Release steps that could not be run in the build environment
Run these on a machine with internet access, record real output, and mark each BLOCKED row PASSED/FAILED only if you observed it.
```bash
# Docker build and smoke test
docker build -t tidevision-ai .
docker run -d --name tv -p 8501:8501 tidevision-ai
curl -fs http://localhost:8501/_stcore/health          # expect: ok
docker inspect --format '{{.State.Health.Status}}' tv   # expect: healthy
docker exec tv id -u                                    # expect: 10001
docker logs tv ; docker rm -f tv
docker compose up --build                               # then the same health check

# Vulnerability scan and lock file
pip install pip-audit pip-tools
pip-audit -r requirements.txt                           # record findings verbatim; do not claim clean unless it says so
pip-compile requirements.txt -o requirements.lock       # optional: reproducible pins

# Full suite with every dependency (expect 0 skips) and the CI guard (expect exit 0)
pytest -rs ; bash scripts/ci_pytest_guard.sh ; echo $?
```
Then push to GitHub and follow "How to trigger and review a run" in `CI_CD_GUIDE.md`. Deployment checklist: licence of the dataset decided first; open all twelve pages; generate all six reports and open the PDF; confirm no page presents forecasts as official projections; confirm provenance shows origin UNKNOWN / licence UNVERIFIED until a real source is established.
