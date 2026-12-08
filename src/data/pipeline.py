"""End-to-end data pipeline: raw CSV -> cleaned -> validated -> calibrated -> analytical.

Run ``python -m src.data.pipeline`` to (re)build ``data/processed`` and
``data/metadata/provenance.json``.
"""

from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src import config as C
from src.data import calibration as cal
from src.data.cleaning import CleaningLog, clean_raw
from src.data.errors import CalibrationError, DataLoadError
from src.data.ingestion import load_raw
from src.data.provenance import build_provenance, write_provenance
from src.data.transformation import SERIES_CSIRO_ONLY, SERIES_SPLICED, build_analytical_series
from src.data.validation import ValidationReport, validate_analytical, validate_raw

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    raw: pd.DataFrame
    cleaned: pd.DataFrame
    cleaning_log: CleaningLog
    raw_validation: ValidationReport
    calibration: cal.CalibrationResult | None
    calibration_error: str | None
    analytical: pd.DataFrame
    analytical_validation: ValidationReport
    series: str
    provenance: dict


def run_pipeline(
    raw_path: str | Path = C.RAW_DATA_PATH,
    *,
    series: str = SERIES_SPLICED,
    calibration_window: int | None = None,
    registry: dict | None = None,
) -> PipelineResult:
    """Execute the full pipeline. Blocking validation errors raise ``ValidationError``.

    If calibration is impossible, ``series="spliced"`` raises ``CalibrationError``
    (never a silent zero offset); ``series="csiro_only"`` needs no calibration.
    """
    raw = load_raw(raw_path)
    cleaned, log = clean_raw(raw)
    raw_validation = validate_raw(cleaned)
    raw_validation.raise_if_failed()

    calibration: cal.CalibrationResult | None = None
    cal_error: str | None = None
    try:
        calibration = cal.calibrate(cleaned, window_years=calibration_window)
    except CalibrationError as exc:
        cal_error = str(exc)
        if series == SERIES_SPLICED:
            raise

    analytical = build_analytical_series(cleaned, calibration, series=series)
    analytical_validation = validate_analytical(analytical)
    analytical_validation.raise_if_failed()

    provenance = build_provenance(
        raw_path=raw_path, raw=raw, raw_validation=raw_validation, cleaning=log,
        calibration=calibration, calibration_error=cal_error,
        analytical=analytical, analytical_validation=analytical_validation, registry=registry,
    )
    provenance["analytical_dataset"]["series"] = series
    return PipelineResult(raw, cleaned, log, raw_validation, calibration, cal_error,
                          analytical, analytical_validation, series, provenance)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point. Data problems are reported as one clear line (exit code 2) instead of a traceback."""
    try:
        return _main(argv)
    except DataLoadError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the TIDEVISION AI analytical dataset.")
    parser.add_argument("--raw", default=str(C.RAW_DATA_PATH))
    parser.add_argument("--series", choices=[SERIES_SPLICED, SERIES_CSIRO_ONLY], default=SERIES_SPLICED)
    parser.add_argument("--window", type=int, default=None, help="use only the last N overlap years for calibration")
    parser.add_argument("--verify-only", action="store_true", help="only compare the raw file's SHA-256 with the registry and exit")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    if args.verify_only:
        from src.data.provenance import verify_dataset_checksum

        res = verify_dataset_checksum(args.raw)
        print(f"checksum {res['status']}: expected={res['expected']} actual={res['actual']}")
        return 0 if res["status"] == "match" else 1

    result = run_pipeline(args.raw, series=args.series, calibration_window=args.window)
    C.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    result.analytical.to_csv(C.ANALYTICAL_DATA_PATH, index=False)
    out = write_provenance(result.provenance)
    print(f"Raw validation: {result.raw_validation.status}; analytical validation: {result.analytical_validation.status}")
    if result.calibration:
        print(f"Calibration offset {result.calibration.offset:+.4f} in "
              f"(boundary step {result.calibration.boundary_gap:+.3f} in)")
    print(f"Wrote {C.ANALYTICAL_DATA_PATH} ({len(result.analytical)} rows) and {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
