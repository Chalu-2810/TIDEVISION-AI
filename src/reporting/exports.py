"""Safe export helpers. Cell values that could be interpreted as spreadsheet formulas are neutralised."""

from __future__ import annotations

import io
import json
import re

import pandas as pd

_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def _neutralise(value):
    if isinstance(value, str) and value.startswith(_FORMULA_START):
        return "'" + value
    return value


def sanitise_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Copy of ``df`` with formula-like strings prefixed by an apostrophe (CSV/Excel injection guard)."""
    out = df.copy()
    for col in out.columns:
        if out[col].dtype == object or str(out[col].dtype).startswith("str"):
            out[col] = out[col].map(_neutralise)
    return out


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    return sanitise_frame(df).to_csv(index=False).encode("utf-8")


def _sheet_name(name: str, used: set[str]) -> str:
    base = re.sub(r"[\[\]:*?/\\]", "_", name)[:31] or "Sheet"
    candidate, i = base, 1
    while candidate in used:
        suffix = f"_{i}"
        candidate = base[: 31 - len(suffix)] + suffix
        i += 1
    used.add(candidate)
    return candidate


def to_excel_bytes(sheets: dict[str, pd.DataFrame]) -> bytes:
    """Write several frames to an .xlsx workbook (openpyxl) and return its bytes."""
    if not sheets:
        raise ValueError("At least one sheet is required")
    buffer = io.BytesIO()
    used: set[str] = set()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for name, frame in sheets.items():
            sanitise_frame(frame).to_excel(writer, sheet_name=_sheet_name(name, used), index=False)
    return buffer.getvalue()


def to_json_bytes(obj: dict) -> bytes:
    return json.dumps(obj, indent=2, default=str).encode("utf-8")
