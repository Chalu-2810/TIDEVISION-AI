# Security

* No secrets are used or stored. `.env` and variants are git-ignored; `.env.example` contains no credentials.
* No file upload and no execution of user-supplied content. The only inputs are widget selections, validated in `forecast()` (model name, horizon 1-30, train-end year, level) and in the pipeline (calibration window).
* Downloader (`ingestion.download_file`): https only (http only for localhost in tests), timeout, bounded retries, size cap, atomic replace; a failed download never alters the existing file.
* HTML injected into the page (`unsafe_allow_html`) is limited to static CSS and components that escape every dynamic string (tested).
* Exports neutralise spreadsheet formula injection (cells starting with `= + - @`).
* Container runs as an unprivileged user (uid 10001); compose adds `no-new-privileges` and drops all capabilities (unverified at runtime). `.dockerignore` keeps `.env*` and `.streamlit/secrets.toml` out of the image; the compose file publishes the port on localhost only.
* Data integrity: SHA-256 of `epa-sea-level.csv` is verified at build, at container start and in CI; a mismatch fails the build/start and shows a sidebar warning in the app. A checksum proves the file is unchanged, not where it came from.
* Static review (grep of `src`, `streamlit_app`, entry points): no `eval`/`exec`, `pickle`, `subprocess`, `os.system`, file uploads, credentials, tokens or secrets; environment variables are read in one place (`src/config.py`).
* Dependencies are version-ranged, not pinned by hash; no vulnerability scan has been run by the author (`pip-audit` is not installed and the network is blocked in the build environment): BLOCKED. CI has an advisory `pip-audit` job that has not yet run.
* Streamlit's default CORS/XSRF protections are left on; usage statistics are disabled.

## Genuine limitations
No authentication, rate limiting, request logging or monitoring (acceptable for a public portfolio demo, not for sensitive use). No lock file or image-digest pinning, so supply-chain exposure is that of floating version ranges. `unsafe_allow_html` is used for static CSS and escaped components only (tested), but a future change that inserts unescaped text there would be an XSS risk. Dependency and image vulnerability scans, penetration testing and a real-browser review have not been done. Streamlit and the base image are third-party code that receive security fixes independently of this repository.
