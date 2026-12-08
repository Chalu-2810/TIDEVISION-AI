"""Ingestion: local loading, checksums, and a guarded optional downloader.

The application always works from the last verified local file. Downloading is
an explicit, opt-in operation; on any failure the existing local file is left
untouched and the failure is reported (never silently substituted).
"""

from __future__ import annotations

import hashlib
import logging
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd

from src import config as C
from src.data.errors import DataLoadError
from src.data.schema import REQUIRED_COLUMNS

logger = logging.getLogger(__name__)

_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def file_sha256(path: str | Path) -> str:
    """Return the SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_raw(path: str | Path = C.RAW_DATA_PATH) -> pd.DataFrame:
    """Load the raw CSV exactly as stored (no cleaning, no type coercion by us).

    Raises:
        DataLoadError: missing/empty/unparseable file, or required columns missing.
    """
    path = Path(path)
    if not path.is_file():
        raise DataLoadError(f"Data file not found: {path}")
    try:
        df = pd.read_csv(path)
    except pd.errors.EmptyDataError as exc:
        raise DataLoadError(f"Data file is empty: {path}") from exc
    except (pd.errors.ParserError, UnicodeDecodeError, OSError) as exc:
        raise DataLoadError(f"Failed to parse {path}: {exc}") from exc
    if df.empty:
        raise DataLoadError(f"Data file has no rows: {path}")
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise DataLoadError(f"Missing required column(s): {missing}")
    logger.info("Loaded %d rows from %s", len(df), path)
    return df


def download_file(
    url: str,
    dest: str | Path,
    *,
    timeout: float = 30.0,
    retries: int = 3,
    backoff: float = 1.0,
    max_bytes: int = 5_000_000,
) -> str:
    """Download ``url`` to ``dest`` atomically and return the SHA-256 of the result.

    Only https URLs are accepted (plain http only for localhost, used by tests).
    The destination is replaced only after a complete, size-limited download.

    Raises:
        DataLoadError: invalid URL, HTTP/network failure after retries, or oversized body.
    """
    parsed = urlparse(url)
    if parsed.scheme != "https" and not (parsed.scheme == "http" and parsed.hostname in _LOCAL_HOSTS):
        raise DataLoadError(f"Refusing non-https URL: {url!r}")
    if not parsed.hostname:
        raise DataLoadError(f"URL has no host: {url!r}")
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)

    last_error: Exception | None = None
    for attempt in range(1, max(retries, 1) + 1):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:  # noqa: S310 - scheme checked above
                body = response.read(max_bytes + 1)
            if len(body) > max_bytes:
                raise DataLoadError(f"Download exceeds {max_bytes} bytes: {url}")
            if not body:
                raise DataLoadError(f"Download returned an empty body: {url}")
            with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
                tmp.write(body)
                tmp_path = Path(tmp.name)
            tmp_path.replace(dest)
            return file_sha256(dest)
        except DataLoadError:
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            logger.warning("Download attempt %d/%d failed: %s", attempt, retries, exc)
            if attempt < retries:
                time.sleep(backoff * attempt)
    raise DataLoadError(f"Could not download {url} after {retries} attempt(s): {last_error}")
