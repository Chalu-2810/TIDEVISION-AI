import io
import json

import openpyxl
import pandas as pd
import pytest

from src import config as C
from src.analysis_service import build_bundle
from src.models import forecasting as F
from src.reporting import exports as E
from src.reporting.report_generator import generate_pdf_report


def test_dataset_canary_values(pipeline):
    """If the shipped CSV changes, this fails loudly (values verified from the file during the audit)."""
    df = pipeline.analytical
    assert len(df) == 144 and (df.Year.min(), df.Year.max()) == (1880, 2023)
    assert pipeline.raw[C.CSIRO_COLUMN].notna().sum() == 134 and pipeline.raw[C.NOAA_COLUMN].notna().sum() == 31
    assert df[C.SEA_LEVEL_COLUMN].iloc[0] == 0 and df[C.SEA_LEVEL_COLUMN].iloc[-1] == pytest.approx(10.3736, abs=1e-3)


def test_full_pipeline_to_forecast_and_report(bundle):
    assert bundle.pipeline.raw_validation.ok and bundle.pipeline.analytical_validation.ok
    fc = F.forecast(bundle.series, bundle.selection["selected"], 10, error_table=bundle.evaluation.errors)
    pdf = generate_pdf_report(bundle, fc)
    assert pdf.startswith(b"%PDF") and len(pdf) > 20_000
    assert len(bundle.insights) >= 5 and all(i.text for i in bundle.insights)


def test_csiro_only_bundle_runs():
    b = build_bundle(series="csiro_only")
    assert b.series.Year.max() == 2013 and b.pipeline.analytical[C.SOURCE_COLUMN].eq("CSIRO").all()


@pytest.mark.parametrize("window", [15, 10, 5])
def test_calibration_window_changes_series(window, bundle):
    other = build_bundle(calibration_window=window)
    assert other.series[C.SEA_LEVEL_COLUMN].iloc[-1] > bundle.series[C.SEA_LEVEL_COLUMN].iloc[-1]


def test_bundle_deterministic():
    a, b = build_bundle(), build_bundle()
    pd.testing.assert_frame_equal(a.evaluation.metrics, b.evaluation.metrics)


def test_excel_csv_json_exports(bundle):
    xlsx = E.to_excel_bytes({"Series": bundle.series, "A:very/long*name" * 4: bundle.period_table})
    wb = openpyxl.load_workbook(io.BytesIO(xlsx))
    assert wb.sheetnames[0] == "Series" and all(len(n) <= 31 and ":" not in n for n in wb.sheetnames)
    assert wb["Series"].max_row == 145
    assert json.loads(E.to_json_bytes({"a": 1})) == {"a": 1}
    with pytest.raises(ValueError):
        E.to_excel_bytes({})


def test_csv_formula_injection_neutralised():
    df = pd.DataFrame({"a": ["=HYPERLINK(1)", "+1", "ok"], "b": [1, 2, 3]})
    csv = E.to_csv_bytes(df).decode()
    assert "'=HYPERLINK" in csv and "'+1" in csv and ",ok," not in "x" and "ok,3" in csv


def test_unique_sheet_names():
    out = E.to_excel_bytes({"x" * 40: pd.DataFrame({"a": [1]}), "x" * 31: pd.DataFrame({"a": [1]})})
    assert len(set(openpyxl.load_workbook(io.BytesIO(out)).sheetnames)) == 2
