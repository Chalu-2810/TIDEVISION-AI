# Phase 6 - real-environment validation, provenance resolution, controlled release

Status labels: **PASSED** (executed, succeeded) - **FAILED** - **BLOCKED** (environment prevented it) - **NOT RUN** - **REVIEWED** (read, not executed) - **PARTIAL**.
Baseline: Phase 5 candidate (`8af7e4b`). Reported Phase 5 results were not assumed; the checks below were re-executed.

## 1. Execution plan (written before changes) and what happened
| Step | Plan | Outcome |
|---|---|---|
| Audit | `git status`, read Phase 5 report and provenance/governance/deployment docs, list open items | clean tree; 13 open items carried over (below) |
| Environment | try the declared dev install | **BLOCKED**: Bash has no PyPI access (`pip download plotly` -> "no matching distribution"), Plotly/Streamlit/statsmodels/pip-audit absent, no Docker daemon, `gh` token fails. Nothing here can change this, so steps 3-7 and 9 stay blocked |
| Provenance | the only work that can proceed with the web tools | **PARTIAL** (section 2) |
| Docs, tests, release | update only with verified evidence | done (section 4) |

## 2. Dataset provenance (highest priority) - PARTIAL, one criterion still BLOCKED
Method: published CSVs were read as text with the fetch tool on 2026-11-28, parsed with pandas and compared cell by cell with `epa-sea-level.csv`. A text transcription is not a byte-exact download.

| Reference | Result |
|---|---|
| DataHub `core/sea-level-rise` `epa-sea-level.csv` (third party) | **Identical**: same header and column order, 144 rows, years 1880-2023, same missing-value pattern, **433/433 numeric cells equal, max difference 0** |
| EPA Figure 1 CSV, August 2016 edition (publisher file, 1880-2015) | **Not the same edition**: CSIRO equal for 1880-1989 (110/110 rows) but differs 1990-2013 (up to 0.09 in); all 23 NOAA values differ (up to 0.26 in) |
| EPA Figure 1 CSV, 1880-2023 edition (the likely true source; EPA June 2024 documentation describes 1880-2023, NOAA retrieved 2024-03-01) | **Could not be located or retrieved** |
| freeCodeCamp public repo copy (1880-2013) | not retrievable (robots) |

What is now established: the local file's *values* equal a public third-party copy, and the file is a later data vintage than EPA's 2016 file. What is **not** established, and stays UNKNOWN/UNVERIFIED/NOT ESTABLISHED: byte-level identity (no reference checksum), that DataHub's file is an unmodified EPA download, the URL/date from which the local file was obtained, and its file-specific licence.
Licence evidence collected (details in the registry `licence_notes`): EPA pages and documentation state no licence; NOAA LSA policy (2008) - free for research, attribution sentence; DataHub labels the package ODC-PDDL-1.0 but, as summarised by the fetch tool, notes CSIRO copyright and an "unaltered, acknowledged" use condition (not independently read by a person). **Verdict: licence UNVERIFIED; the CSIRO condition is a possible restriction on redistributing the raw file or derived calibrated series and should be cleared with the data owners before a public release.**
No data was replaced; the existing file is unchanged (SHA-256 verified). Added: registry `content_comparisons` and attempts, `scripts/compare_with_reference.py` (prints SHA-256 and a cell-by-cell comparison of any downloaded reference; synthetic-copy tests), docs and a stepwise procedure for closing the gap. **Acceptance criterion "dataset provenance": BLOCKED** (EPA's own file not obtainable here; closing steps in `DATA_ACQUISITION_GUIDE.md`).

## 3. Acceptance matrix
| Area | Status | Evidence |
|---|---|---|
| Dataset provenance | **BLOCKED** (partial progress, section 2) | content equals third-party copy; EPA origin, byte identity, retrieval date, licence not established |
| Data integrity | **PASSED** | `--verify-only` exit 0, checksum `3664535a...bf5`; pipeline rebuild exit 0; raw file unmodified; determinism tests pass |
| Automated testing | **PASSED with documented skips** | 259 passed, 0 failed, 2 skipped (Python 3.13.18). Skips: `tests/test_visualization.py` (needs Plotly; 8 tests) and the real-Streamlit AppTest (needs Streamlit). Neither skip was removed or mocked |
| CI guard | **PASSED** (tests; defect found and corrected in Phase 6.1, section 7) | 37 guard tests pass; on this environment the guard correctly exits 1 because of the 2 skips, with and without forced colour |
| Ruff / mypy | **PASSED** | all checks passed / no issues in 38 source files |
| Certification | **PASSED** | certification tests pass, `python main.py` exit 0, files unmodified |
| Real Streamlit launch, ten-page review, console/layout checks | **BLOCKED** | Streamlit not installable |
| Plotly rendering | **BLOCKED** | Plotly not installable |
| Real AppTest | **BLOCKED** | skipped test needs Streamlit |
| Screenshots | **BLOCKED** | none captured; none fabricated; guide in `assets/screenshots/README.md` |
| Export validation from the dashboard (CSV/Excel/JSON/PDF) | **BLOCKED** | UI cannot run. Generators are exercised by integration tests, which is **not** claimed as UI download verification |
| Docker build/start/health/non-root/shutdown | **BLOCKED** | Docker CLI present, daemon unavailable |
| Dependency vulnerability scan | **BLOCKED** | `pip-audit` not installed, no network. No clean scan is claimed. A credential-pattern scan of tracked files (Phase 5) found none |
| GitHub Actions | **NOT RUN** | no usable credentials/remote; workflow YAML parses; no run ID exists. Handoff: `docs/GITHUB_PUBLICATION.md` |
| Python compatibility | **PARTIAL** | **tested:** 3.13.18 (full suite). **syntax-compiled only:** 3.11, 3.12. **declared, untested:** 3.10 (and all of 3.10-3.13 in CI, not run) |
| Scientific integrity | **REVIEWED + tests PASSED** | no methodology change; splice described as assumption-based, HAC/AR(1) inference, chronological validation, baselines, separate validation/test, no acceleration or official-projection or local-coast claims (README, docs, tests) |
| Documentation | **PASSED** (consistency tests) | README, registry, provenance docs and tests agree; no statement exceeds evidence |
| Deployment | **BLOCKED** | no deployment performed, no URL exists; handoff in `docs/DEPLOYMENT_GUIDE.md` |

## 4. Changes in this phase
* `data/metadata/source_registry.json` (+ regenerated `provenance.json`): comparison results, new attempts, licence evidence; the match result changed from "NO MATCH ESTABLISHED" to "PARTIAL: ... EPA ORIGIN NOT ESTABLISHED".
* `scripts/compare_with_reference.py`, `tests/data/test_reference_comparison.py` (6 tests); two older assertions were **updated, not weakened**: they asserted the superseded "NO MATCH" wording and now assert the new PARTIAL result, the explicit non-claims, and that origin/URL/date/licence stay UNKNOWN/UNVERIFIED.
* Docs: `DATA_SOURCES.md`, `DATA_PROVENANCE.md`, `DATA_ACQUISITION_GUIDE.md`, `DATA_GOVERNANCE.md`, `README.md`, `CHANGELOG.md`, `RELEASE_NOTES.md`, `IMPLEMENTATION_PROGRESS.md`, `GITHUB_PUBLICATION.md`.
* No application or scientific code changed; no defect was found in this phase.

## 5. Verdict
**Phase 6 is not fully accepted.** Provenance is partially resolved but BLOCKED on EPA's own file; real-environment validation (Streamlit, Plotly, AppTest, screenshots, exports, Docker, vulnerability scan, CI, deployment) was impossible here and remains BLOCKED/NOT RUN. The repository is a credible, tested release candidate and is **not claimed production-ready**.

## 6. What you need to run (in order) on a machine with internet, Docker and Python 3.10-3.13
1. `python -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt && pytest -rs && bash scripts/ci_pytest_guard.sh` - with Plotly and Streamlit installed the real AppTest and the 8 Plotly tests run; record the true counts (not predictions).
2. `streamlit run app.py`; visit all ten pages; capture screenshots into `assets/screenshots/`; click every download button and open the files.
3. `docker build -t tidevision-ai . && docker run --rm -p 8501:8501 tidevision-ai` and `curl -fs localhost:8501/_stcore/health`.
4. `pip install pip-audit && pip-audit -r requirements.txt`.
5. Provenance: follow `docs/DATA_ACQUISITION_GUIDE.md` ("Settling the provenance question").
6. Push to GitHub and read the real Actions result (`docs/GITHUB_PUBLICATION.md`). Report anything that fails; do not weaken the guard.

## 7. Phase 6.1 - CI guard robustness remediation (defect found by independent review)
**Defect (reproduced before fixing).** `scripts/ci_pytest_guard.sh` detected skips with `grep -q "^SKIPPED"`. With `FORCE_COLOR=1`, pytest prints `ESC[33mSKIPPED ESC[0m ...`, so the anchored pattern never matched. Measured on the Phase 6 commit `947479d`: a fake coloured skip -> guard exit **0**; the **real** suite (2 genuine skips) with `FORCE_COLOR=1` -> guard exit **0** (should be 1). Plain output and `CLICOLOR_FORCE=1` (which pytest does not colour) were already caught. Impact: CI configured with forced colour could have reported success despite skipped tests.
**Correction (guard only; no application code).** (1) pytest now runs with `--color=no` (an explicit command-line choice overrides `FORCE_COLOR`, `PY_COLORS` and `PYTEST_ADDOPTS`); (2) independently, a copy of the log has ANSI CSI sequences and carriage returns stripped (`sed -E`) before inspection, and the guard refuses to report success if that normalisation fails; (3) skips are detected from both the `SKIPPED [n]` detail lines and the `N skipped` summary count. Preserved: exit-code propagation (including crashes/signals), full raw output on the console and in the log, failure detection, `pipefail`/errexit-independence, and the unchanged workflow step (`bash scripts/ci_pytest_guard.sh`, matrix 3.10-3.13).
**Regression tests** (27 added to `tests/test_ci_guard.py`; the 10 original tests untouched): plain skip (detail and summary-only); ANSI-coloured skip; colour codes splitting the count from the word; multiple skips (plain and coloured); clean runs with and without colour (no false positive); failing run with colour; crash exit codes and a real `SIGSEGV` (139); six forced-colour environment combinations (`FORCE_COLOR`, `CLICOLOR_FORCE`, `PY_COLORS`, `PYTEST_ADDOPTS=--color=yes`, all together) against an env-aware fake; the same combinations against a stubborn fake that ignores `--color=no` (proves the stripping defence alone suffices); the guard passes `--color=no -rs`; raw log is preserved; and three tests using the **real pytest** on throw-away test files (skip under `FORCE_COLOR`/`CLICOLOR_FORCE`/plain, clean run under forced colour, failing run under forced colour). **Evidence that the tests detect the defect:** run against the old guard from `947479d`, 18 of the new tests fail (including the real-pytest `FORCE_COLOR` case); against the corrected guard all 37 pass.
**Executed verification (Python 3.13.18):**
| Check | Result |
|---|---|
| Full pytest | 259 passed, 0 failed, 2 skipped (Plotly module; real Streamlit AppTest) - same 2 environment skips as before |
| `tests/test_ci_guard.py` | 37 passed |
| Real-suite guard, normal environment | exit 1 (2 genuine skips) - correct |
| Real-suite guard, `FORCE_COLOR=1` | exit 1 - correct (was exit 0 before the fix) |
| Real-suite guard, `CLICOLOR_FORCE=1` | exit 1 - correct |
| Ruff / mypy (38 source files) | passed / passed |
| Dataset checksum, pipeline rebuild, certification tests, `python main.py` | match / exit 0 / 30 passed / exit 0 |
The guard cannot be shown to *pass* on the real suite here, because this environment lacks Plotly and Streamlit; passing behaviour is covered by the clean-run tests and by the real-pytest clean run on a throw-away file. **Not executed:** GitHub Actions (the workflow was not changed and was never run), Docker, real Streamlit, security scan, deployment - all still BLOCKED/NOT RUN as in sections 3 and 5.
