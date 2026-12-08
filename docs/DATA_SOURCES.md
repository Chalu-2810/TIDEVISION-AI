# Data Sources

Machine-readable counterpart: `data/metadata/source_registry.json` (validated by `validate_registry`, embedded in `provenance.json`).
Public source pages were read on **2026-11-23** (EPA documentation PDF on 2026-11-21) and again on **2026-11-28** with an automated fetch tool that returns page summaries or text. **No data file was saved** from any publisher or mirror: the build environment has no shell network access. On 2026-11-28 two published CSVs were *read as text* through the fetch tool and compared with the local file (section 1a); that is a transcription, not a byte-exact download. Anything not established is marked **UNKNOWN** or **UNVERIFIED**.

## 1. The local file (primary dataset)

| Field | Value |
|---|---|
| Local file | `epa-sea-level.csv` (144 rows x 5 columns, repository root, never modified) |
| SHA-256 | `3664535a20c45493a78098c058036a1509b55744bc181c98432bc98ab5249bf5` (checked by `python -m src.data.pipeline --verify-only`) |
| Compiled by | US Environmental Protection Agency (EPA), *Climate Change Indicators: Sea Level*, Figure 1 "Global Average Absolute Sea Level Change, 1880-2023" |
| Indicator page | https://epa.gov/climate-indicators/climate-change-indicators-sea-level |
| Methodology / documentation | https://www.epa.gov/system/files/documents/2024-06/sea-level_documentation.pdf |
| Geography | global mean (not a station or region) |
| Coverage | 1880-2023 annual; CSIRO 1880-2013, NOAA 1993-2023 |
| Unit | inches (anomaly; CSIRO series = 0 in 1880) |
| Update frequency | not stated by EPA; the page footers show 2025 revision dates, the figure notes a June 2024 web update |
| **Download URL of this exact file** | **UNKNOWN** - the file was supplied with the repository. The current EPA indicator page exposes a download link only for Figure 2, not Figure 1 |
| **Retrieval date** | **UNKNOWN** |
| **Licence** | **UNVERIFIED** - see section 4 |
| Values compared with an official EPA download | **No** (EPA's own 1880-2023 CSV could not be retrieved) - see section 1a |
| Values compared with a third-party public copy | **Yes, 2026-11-28: identical** (DataHub `epa-sea-level.csv`, 433/433 numeric cells; text transcription, not a checksum) |
| Is it an unmodified EPA download? | **NOT ESTABLISHED** |

### 1a. Attempts to match the file against published copies (2026-11-23, 2026-11-26, 2026-11-28)
**Result: PARTIAL.** The file's contents equal a third-party public copy; the EPA origin is not established. Details:
* **DataHub `core/sea-level-rise` -> `epa-sea-level.csv`** (page https://datahub.io/core/sea-level-rise; file served from https://r2.datahub.io/clt98oxmx0008jm0844bz4jv0/main/raw/data/epa-sea-level.csv, reached by redirect from https://datahub.io/core/sea-level-rise/_r/-/data/epa-sea-level.csv). Read 2026-11-28 and compared with pandas: **identical header and column order, 144 rows, years 1880-2023, identical missing-value pattern, and 433 of 433 numeric cells equal (maximum absolute difference 0)** - CSIRO 134/134 in each of the three CSIRO columns, NOAA 31/31. DataHub's package title says 1880-2014, but the file holds 1880-2023.
* **EPA Figure 1 CSV, August 2016 edition** (https://www.epa.gov/sites/default/files/2016-08/sea-level_fig-1.csv, 1880-2015) was also compared. CSIRO values equal the local file for all 110 years 1880-1989, but 1990-2013 differ (up to 0.09 in) and all 23 NOAA values differ (up to 0.26 in). **The local file is therefore not the 2016 edition**; its CSIRO 1990-2013 and NOAA values come from a later vintage. EPA's June 2024 documentation describes Figure 1 as 1880-2023 with NOAA data retrieved 2024-03-01, which is consistent with the local file's coverage but is not proof of identity.
* **What this does not establish:** (1) *byte-level* equality - the reference text came from a fetch tool, so no checksum of the reference was computed; (2) that DataHub's file is an unmodified EPA download - DataHub is a third party; (3) when or from where the *local* file was obtained. EPA's own 1880-2023 CSV could not be found (the indicator page text has no Figure 1 link; the ROE 2021-edition CSV is robots-blocked; the 2016 URL is a different edition).
* An older freeCodeCamp public repository (`a-mt/fcc-sea-level-predictor`) holds an `epa-sea-level.csv` with the identical header and 135 lines (1880-2013); its raw file was not retrievable, so it was not compared.
Do not describe the local file as a verified EPA download. `data/metadata/source_registry.json` -> `match_attempts` records each attempt and `content_comparisons` the numbers; `python -m scripts.compare_with_reference <file>` lets you repeat the comparison on files you download yourself and prints SHA-256 values; `DATA_ACQUISITION_GUIDE.md` explains how to finish the job.

An *earlier edition* of this figure's data (1880-2021) is listed on EPA's Report on the Environment page as `https://cfpub.epa.gov/roe/download/317_sea-level_exh-1.csv`. It was not retrieved and is **not** claimed to be the origin of the local 1880-2023 file; do not substitute it silently, as values and coverage differ by edition.

## 2. Component series (inside the EPA file)

**CSIRO Adjusted Sea Level** (+ Lower/Upper Error Bound), 1880-2013
* Publisher: CSIRO (Australia). Reconstruction of global mean sea level from tide gauges; EPA cites Church & White (2011), *Surveys in Geophysics* 32(4), 585-602, and the CSIRO 2017 update.
* Official page: https://research.csiro.au/slrwavescoast/sea-level/measurements-and-data/sea-level-data (EPA cites the legacy URL http://www.cmar.csiro.au/sealevel/sl_data_cmar.html).
* Download listed by CSIRO: "Update of Reconstructed GMSL from 1880 to 2013", https://research.csiro.au/slrwavescoast/?ddownload=327 (379.6 KB, format not stated). **Not downloaded; not compared with the EPA file.**
* Units/reference level on the CSIRO page: UNKNOWN (not stated). GIA correction: described by EPA documentation as GIA-corrected; not stated on the CSIRO page. Error bounds are +/-1 standard deviation (EPA).
* Update frequency: "updated regularly" (no schedule). Licence: none stated; "Please acknowledge the appropriate source if you use any of these data sets."

**NOAA Adjusted Sea Level**, 1993-2023
* Publisher: NOAA NESDIS STAR, Laboratory for Satellite Altimetry. Satellite altimetry (TOPEX/Poseidon, Jason-1/-2/-3, Sentinel-6 MF); latitudes 66S-66N; inverted-barometer correction applied; **not GIA-corrected**; EPA computed annual means (EPA retrieved the source 1 March 2024).
* Official page: https://www.star.nesdis.noaa.gov/sod/lsa/SeaLevelRise/LSA_SLR_timeseries_global.php ; catalogue record (NCEI): https://www.ncei.noaa.gov/archive/accession/LSA-SLR.
* Files listed by NOAA (CSV/NetCDF) are under https://www.star.nesdis.noaa.gov/sod/lsa/SeaLevelRise/slr/ ; which of the four global series EPA used is **UNVERIFIED**. **Not downloaded.**
* Units on the STAR page: UNKNOWN. Update frequency: quarterly per the NCEI catalogue record; not stated on the STAR page.
* Terms: "provided for experimental use only and are not official operational NOAA products"; no warranty; acknowledgment requested: "Altimetry data are provided by the NOAA Laboratory for Satellite Altimetry."

## 3. Attribution
Data: US EPA (Climate Change Indicators: Sea Level) using CSIRO (Church & White 2011, updated) and NOAA Laboratory for Satellite Altimetry data.

## 4. Licence and usage status: UNVERIFIED
No file-specific licence was found. What the pages say:
* EPA web disclaimer (Jan 2025 snapshot): documents "may be freely distributed and used for non-commercial, scientific and educational purposes"; commercial use "may be protected under the U.S. and Foreign Copyright Laws"; permission for non-EPA copyrighted items must come from the owner; non-EPA data are not verified by EPA. This is a general site statement, not a licence for this CSV.
* CSIRO: acknowledge the source; no formal terms. NOAA: experimental, non-operational product, no warranty, acknowledgment requested.
Practical reading, not legal advice: use for non-commercial scientific/educational work with attribution; obtain written confirmation before commercial redistribution.

## 5. Known limitations of the sources
CSIRO is GIA-corrected and NOAA is not; the satellite record is short; the EPA documentation does not describe how to merge the series; no baseline year is documented for the anomaly; the file carries uncertainty bounds for CSIRO only. See `DATA_QUALITY.md` (generated) and `FORECAST_LIMITATIONS.md`.

## 6. Refreshing the data
There is **no automated downloader**: no official direct URL for the EPA Figure 1 CSV could be verified, and the publisher component files are in different formats and are not the EPA compilation. See `DATA_ACQUISITION_GUIDE.md` for the manual procedure.
