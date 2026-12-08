"""Compare the repository's raw CSV with a reference file you downloaded yourself.

Usage:  python -m scripts.compare_with_reference path/to/reference.csv [--local epa-sea-level.csv] [--tol 1e-6]

Prints SHA-256 of both files (byte-level evidence), then a parsed, cell-by-cell comparison (header, years, missing-value
pattern, numeric differences).  Exit codes: 0 parsed values identical, 1 differences found, 2 a file could not be read.
Byte-identical files have equal SHA-256; files that differ only in line endings or number formatting can still be
value-identical, which is why both checks are shown.  The tool never modifies either file.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from src import config as C


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def compare_frames(local: pd.DataFrame, ref: pd.DataFrame, tol: float = 1e-6) -> dict:
    """Parsed comparison of two sea-level tables; pure function so it can be tested."""
    out: dict = {
        "columns_identical_in_order": list(local.columns) == list(ref.columns),
        "rows_local": len(local),
        "rows_reference": len(ref),
    }
    if not out["columns_identical_in_order"] or "Year" not in local.columns or "Year" not in ref.columns:
        out["identical"] = False
        return out
    out["years_identical"] = local["Year"].tolist() == ref["Year"].tolist()
    if out["rows_local"] != out["rows_reference"] or not out["years_identical"]:
        out["identical"] = False
        return out
    out["missing_pattern_identical"] = bool((local.isna().to_numpy() == ref.isna().to_numpy()).all())
    per_col: dict = {}
    compared = equal = 0
    maxdiff = 0.0
    for col in local.columns[1:]:
        d = (pd.to_numeric(local[col], errors="coerce") - pd.to_numeric(ref[col], errors="coerce")).abs()
        n, k = int(d.notna().sum()), int((d <= tol).sum())
        per_col[col] = {"compared": n, "equal": k, "mismatch_years": local.loc[d > tol, "Year"].tolist()}
        compared, equal = compared + n, equal + k
        if n:
            maxdiff = max(maxdiff, float(np.nanmax(d.to_numpy())))
    out.update(per_column=per_col, numeric_cells_compared=compared, numeric_cells_equal=equal, max_abs_difference=maxdiff)
    out["identical"] = bool(out["missing_pattern_identical"] and compared == equal)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("reference", type=Path)
    ap.add_argument("--local", type=Path, default=C.RAW_DATA_PATH)
    ap.add_argument("--tol", type=float, default=1e-6)
    args = ap.parse_args(argv)
    try:
        local, ref = pd.read_csv(args.local), pd.read_csv(args.reference)
        print(f"local     sha256 {sha256_file(args.local)}  {args.local}")
        print(f"reference sha256 {sha256_file(args.reference)}  {args.reference}")
    except (OSError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    res = compare_frames(local, ref, args.tol)
    for k, v in res.items():
        print(f"{k}: {v}")
    print("RESULT:", "parsed values IDENTICAL" if res["identical"] else "DIFFERENCES FOUND")
    return 0 if res["identical"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
