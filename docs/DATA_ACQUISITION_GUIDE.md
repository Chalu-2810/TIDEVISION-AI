# Data Acquisition Guide

## Using the shipped data (default, reproducible offline)
```bash
python -m src.data.pipeline --verify-only    # expect: checksum match ... (exit 0)
python -m src.data.pipeline                  # validate, clean, calibrate, write data/processed + data/metadata/provenance.json
python -m scripts.generate_docs              # regenerate MODEL_EVALUATION.md and DATA_QUALITY.md from the data
```
`epa-sea-level.csv` stays at the repository root (the certification code reads it by that relative name). The pipeline reads it and never writes to it. Derived data (`data/processed/`) are regenerated, never committed.

## Why there is no downloader
A downloader is only justified by a verified official endpoint and file format. Established on 2026-11-23: the current EPA indicator page offers no Figure 1 CSV link; EPA's ROE page lists a CSV for an earlier edition (1880-2021) that could not be retrieved; CSIRO and NOAA list their own component files, which are different products from the EPA compilation (different formats, units not stated). Replacing the EPA file with any of them would change the dataset, so nothing automated is provided.

## Manual refresh procedure (when you obtain a newer EPA file)
1. Download the file yourself from the EPA indicator page (Figure 1 data) or the EPA Report on the Environment page, and **write down the exact URL and the date/time** you downloaded it.
2. Keep the current file: copy `epa-sea-level.csv` to a dated backup outside the repository.
3. Validate the candidate *without replacing anything*: `python -m src.data.pipeline --raw /path/to/candidate.csv --series csiro_only` (any schema, unit, duplicate, chronology or implausible-value problem is reported; exit code 2 for unreadable files). This writes `data/processed/` and also rewrites `data/metadata/provenance.json` with the candidate's checksum, so run `git checkout -- data/metadata/provenance.json` if you abandon the candidate. It does not touch `epa-sea-level.csv`.
4. If it passes, replace `epa-sea-level.csv`, compute `sha256sum epa-sea-level.csv`, and update in `data/metadata/source_registry.json`: `dataset.expected_sha256`, the primary dataset's `sha256`, `download_url`, and `retrieval_timestamp` (ISO date). Do **not** record a URL or date you did not actually use; the registry validator rejects a recorded URL with an unknown retrieval date.
5. Re-run `pytest`, `python -m scripts.generate_docs` and review the changed numbers in the docs. Tests that pin values for the shipped file (for example the 144-row count and the 1880-2023 range) are expected to need review for a new edition.
6. Update `DATA_SOURCES.md` (SHA-256, coverage) and `CHANGELOG.md`.

## Component source pages (for reference, not retrieved by this project)
* CSIRO: https://research.csiro.au/slrwavescoast/sea-level/measurements-and-data/sea-level-data
* NOAA STAR: https://www.star.nesdis.noaa.gov/sod/lsa/SeaLevelRise/LSA_SLR_timeseries_global.php
* NOAA NCEI catalogue: https://www.ncei.noaa.gov/archive/accession/LSA-SLR
* EPA indicator page and documentation: see `DATA_SOURCES.md`.

## Settling the provenance question (needs a machine with ordinary internet access)
Status on 2026-11-28: the local file's parsed contents are **identical** to DataHub's `epa-sea-level.csv`; EPA origin and byte-level identity are **not established** (see `DATA_SOURCES.md` 1a). To finish:
1. With a normal browser or `curl`, download (a) the DataHub file https://datahub.io/core/sea-level-rise/_r/-/data/epa-sea-level.csv and (b) EPA's official Figure 1 data for the current edition (use the "download data" link on https://epa.gov/climate-indicators/climate-change-indicators-sea-level or the EPA Report on the Environment page). Write down each exact URL and the UTC time you downloaded it.
2. Run `sha256sum` on each downloaded file and compare with the local `3664535a...bf5`. Equal checksums = byte-identical.
3. Run `python -m scripts.compare_with_reference <downloaded.csv>` for each file. It prints both checksums and a cell-by-cell comparison (exit 0 identical, 1 differences, 2 unreadable).
4. Only if a downloaded official file matches may you fill `download_url`, `retrieval_timestamp` (your own download time, not ours) and the provenance text in `data/metadata/source_registry.json`; keep the licence UNVERIFIED until you have read the data owners' terms (see `licence_notes`; note the CSIRO "unaltered" condition reported by DataHub).
5. If an official file differs, do **not** overwrite `epa-sea-level.csv`: record the difference, assess the scientific impact (CSIRO and NOAA vintages change the calibration offset and the forecasts) and follow the manual refresh procedure above.
