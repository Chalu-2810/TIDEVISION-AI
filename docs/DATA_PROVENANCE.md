# Data Provenance

`python -m src.data.pipeline` writes `data/metadata/provenance.json` (also downloadable from the *OceanData Pipeline* page).

Contents: generation timestamp (UTC), software versions, input file name/SHA-256/row count/columns, the source registry (publishers, citations, URLs, limitations, licence status),
both validation reports, every cleaning step with rows affected, the full calibration record (method, offset, years used, std, difference-trend slope and p-value, boundary mismatch,
caveats - or `unavailable` with the reason), the analytical dataset summary and an ordered transformation history.

## Lineage as implemented

```
EPA indicator (compilation of CSIRO + NOAA)         [origin URL of the local file: UNKNOWN]
  -> epa-sea-level.csv                               raw, read-only, SHA-256 verified (verify_dataset_checksum)
  -> load_raw            (src/data/ingestion.py)     parse; missing/empty/unparseable file or missing columns -> DataLoadError
  -> clean_raw           (src/data/cleaning.py)      strip headers, sort by Year, cast Year to int; no row dropped, no value changed, duplicates raise; logged
  -> validate_raw        (src/data/validation.py)    schema, years, values, units, overlap, errors raise ValidationError
  -> calibrate           (src/data/calibration.py)   additive NOAA offset = mean(CSIRO - NOAA) over the chosen overlap window; fails rather than using a zero offset
  -> build_analytical_series (src/data/transformation.py)  CSIRO to its last year, NOAA + offset afterwards ("spliced") or CSIRO only
  -> validate_analytical                              no NaN/inf, annual spacing, boundary step reported
  -> data/processed/sea_level_analytical.csv         generated, git-ignored (only written by the pipeline CLI)
  -> src/analysis_service.build_bundle               trend statistics, model evaluation, diagnostics, sensitivity, insights (all in memory)
  -> src/models/forecasting                           forecasts labelled as model output
  -> streamlit_app (12 pages) and src/reporting       dashboard, PDF, Excel, CSV, JSON exports
```
Other data consumers: `sea_level_predictor.py` (certification) reads `epa-sea-level.csv` directly with `pd.read_csv`; `src/data_loader.py` + `legacy_app.py` (v2 dashboard) use a separate legacy loader on the same file. Neither writes data. The dashboard computes everything from the raw file; it never reads `data/processed/`. The registry's `datasets` list carries one entry per dataset above (all fields, including the unknowns), and `validate_registry` rejects incomplete or invented metadata.

## Verification status (explicit)

| Item | Status |
|---|---|
| Exact CSV download URL | **UNKNOWN** - not recorded; no official direct CSV endpoint has been verified |
| CSV retrieval date | **UNKNOWN** |
| Licence of the file | **UNVERIFIED** - not stated on the EPA pages/documentation retrieved; EPA material may be US-government work but this was not confirmed |
| Values vs the EPA published figure data | **UNVERIFIED** against EPA's own 1880-2023 file (not retrievable). **Equal to a third-party copy** (DataHub `epa-sea-level.csv`): 433/433 numeric cells, compared 2026-11-28 from a text transcription (no checksum). **Not equal** to EPA's August 2016 edition (CSIRO differs from 1990, NOAA throughout). See `DATA_SOURCES.md` section 1a |
| Source organisations, series definitions, units, coverage | Verified against the EPA indicator page and documentation PDF (documentation fetched 2026-11-21; publisher pages read 2026-11-23; these are page-reading dates, not CSV retrieval dates) |
| File integrity | SHA-256 recorded in `data/metadata/source_registry.json` (`expected_sha256`) and checked on every pipeline run; it shows the file is unchanged since release, **not** where it came from |
| Automated downloader | **Not provided**: no official Figure 1 CSV endpoint could be verified (see `DATA_ACQUISITION_GUIDE.md`) |

## Reproducing the pipeline locally
```bash
python -m src.data.pipeline --verify-only   # SHA-256 of epa-sea-level.csv vs registry (exit 0 = match)
python -m src.data.pipeline                 # validate, calibrate, write data/metadata/provenance.json
python -m src.data.pipeline --series csiro_only            # splice-free series
python -m src.data.pipeline --window 10                    # calibrate on the last 10 overlap years
python -m scripts.generate_docs                            # regenerate MODEL_EVALUATION.md and DATA_QUALITY.md
```
To use a newer EPA file, replace `epa-sea-level.csv`, check the column names, update `expected_sha256` in the registry deliberately, and record the URL and date you obtained it from.
If the file changes, the app's cache key (its SHA-256) changes and all results are recomputed.

Lineage: raw CSV -> `clean_raw` (strip headers, cast Year, sort; no row removed, no value changed) -> `validate_raw` -> `calibrate` -> `build_analytical_series` -> `validate_analytical`.
