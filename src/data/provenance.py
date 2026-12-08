"""Machine-readable provenance record for the analytical dataset."""

from __future__ import annotations

import json
import re
import platform
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src import config as C
from src.data.calibration import CalibrationResult
from src.data.cleaning import CleaningLog
from src.data.errors import DataLoadError
from src.data.ingestion import file_sha256
from src.data.validation import ValidationReport


def load_source_registry(path: str | Path = C.SOURCE_REGISTRY_PATH) -> dict:
    """Load the hand-curated registry of verified source facts."""
    path = Path(path)
    if not path.is_file():
        raise DataLoadError(f"Source registry not found: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise DataLoadError(f"Source registry is not valid JSON: {exc}") from exc


REQUIRED_DATASET_FIELDS = (
    "dataset_id", "dataset_name", "publisher", "official_source_url", "download_url", "retrieval_timestamp", "local_filename",
    "file_format", "sha256", "licence", "measurement_units", "temporal_coverage", "geographic_coverage",
    "methodology_reference", "transformation_history", "verification_status",
)
_UNKNOWN_PREFIXES = ("UNKNOWN", "UNVERIFIED", "NOT RETRIEVED", "NOT TRACKED", "n/a")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def validate_registry(registry: dict) -> list[str]:
    """Return a list of problems with the provenance registry (empty list = consistent).

    Guards against invented provenance: a licence may not be asserted for third-party data without
    an explicit evidence URL, a retrieval timestamp must be an ISO date or an explicit unknown marker, and
    a recorded download URL for the primary dataset requires a real retrieval timestamp.
    """
    problems: list[str] = []
    datasets = registry.get("datasets")
    if not isinstance(datasets, list) or not datasets:
        return ["registry has no 'datasets' list"]
    seen: set[str] = set()
    for i, d in enumerate(datasets):
        did = str(d.get("dataset_id", f"#{i}"))
        for f in REQUIRED_DATASET_FIELDS:
            if f not in d or d[f] in (None, "", []):
                problems.append(f"{did}: missing field '{f}'")
        if did in seen:
            problems.append(f"{did}: duplicate dataset_id")
        seen.add(did)
        sha = str(d.get("sha256", ""))
        if not (_HEX64.match(sha) or sha.startswith(_UNKNOWN_PREFIXES)):
            problems.append(f"{did}: sha256 is neither a 64-hex digest nor an explicit marker")
        ts = str(d.get("retrieval_timestamp", ""))
        if not (ts.startswith(_UNKNOWN_PREFIXES) or re.match(r"^\d{4}-\d{2}-\d{2}", ts)):
            problems.append(f"{did}: retrieval_timestamp must be an ISO date or an explicit UNKNOWN/NOT RETRIEVED marker")
        role = str(d.get("role", ""))
        third_party = role.startswith(("primary", "component"))
        lic = str(d.get("licence", ""))
        if third_party and not lic.startswith(("UNVERIFIED", "UNKNOWN")) and not d.get("licence_evidence_url"):
            problems.append(f"{did}: third-party licence asserted without 'licence_evidence_url'")
        url = str(d.get("download_url", ""))
        if role.startswith("primary") and url.startswith("http") and ts.startswith(_UNKNOWN_PREFIXES):
            problems.append(f"{did}: a download URL is recorded but the retrieval timestamp is unknown")
        if role.startswith("primary"):
            exp = registry.get("dataset", {}).get("expected_sha256")
            if exp and sha != exp:
                problems.append(f"{did}: sha256 differs from dataset.expected_sha256")
    return problems


def verify_dataset_checksum(raw_path: str | Path = C.RAW_DATA_PATH, registry: dict | None = None) -> dict:
    """Compare the file's SHA-256 with the value recorded in the source registry.

    A match shows the file is unchanged since release; it does not establish where the file came from.
    Status is ``match``, ``mismatch``, ``no_expected_hash`` or ``missing_file``.
    """
    registry = registry if registry is not None else load_source_registry()
    expected = registry.get("dataset", {}).get("expected_sha256")
    try:
        actual = file_sha256(raw_path)
    except OSError:
        return {"status": "missing_file", "expected": expected, "actual": None}
    if not expected:
        status = "no_expected_hash"
    else:
        status = "match" if actual.lower() == str(expected).lower() else "mismatch"
    return {"status": status, "expected": expected, "actual": actual}


def build_provenance(
    *,
    raw_path: str | Path,
    raw: pd.DataFrame,
    raw_validation: ValidationReport,
    cleaning: CleaningLog,
    calibration: CalibrationResult | None,
    calibration_error: str | None,
    analytical: pd.DataFrame,
    analytical_validation: ValidationReport,
    registry: dict | None = None,
) -> dict:
    """Assemble the provenance dictionary (JSON-serialisable)."""
    registry = registry if registry is not None else load_source_registry()
    years = analytical[C.YEAR_COLUMN]
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "software": {"app": C.APP_NAME, "version": C.VERSION, "python": platform.python_version(),
                     "pandas": pd.__version__},
        "input_file": {
            "path": Path(raw_path).name,
            "sha256": file_sha256(raw_path),
            "rows": int(len(raw)),
            "columns": list(raw.columns),
            "retrieval_date": "UNKNOWN (file supplied with the repository)",
            "integrity": verify_dataset_checksum(raw_path, registry),
        },
        "source_registry": registry,
        "registry_check": {"problems": validate_registry(registry)},
        "validation": {"raw": raw_validation.to_dict(), "analytical": analytical_validation.to_dict()},
        "cleaning_steps": cleaning.to_list(),
        "calibration": calibration.to_dict() if calibration else {"status": "unavailable", "reason": calibration_error},
        "analytical_dataset": {
            "rows": int(len(analytical)),
            "year_range": [int(years.min()), int(years.max())],
            "unit": C.UNIT,
            "source_counts": analytical[C.SOURCE_COLUMN].value_counts().to_dict(),
        },
        "transformation_history": [
            "load raw CSV unchanged",
            "clean (see cleaning_steps)",
            "validate raw",
            "calibrate NOAA onto CSIRO baseline (see calibration)",
            "splice: CSIRO through its last year, calibrated NOAA afterwards",
            "validate analytical series",
        ],
    }


def write_provenance(record: dict, path: str | Path = C.PROVENANCE_PATH) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2, default=str), encoding="utf-8")
    return path
