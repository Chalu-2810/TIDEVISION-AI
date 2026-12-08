"""One-call orchestration of the whole analytical workflow (pure Python, no UI).

The dashboard caches :func:`build_bundle`; tests call it directly. Keeping this
outside ``streamlit_app`` guarantees the numbers shown in the UI are exactly the
numbers produced by the tested library code.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src import config as C
from src.analytics import insights as I
from src.analytics import statistical as S
from src.analytics import trends as T
from src.data.pipeline import PipelineResult, run_pipeline
from src.data.transformation import SERIES_SPLICED
from src.diagnostics import residuals as R
from src.diagnostics import sensitivity as X
from src.evaluation import comparison as K
from src.evaluation.validation import EvaluationResult, evaluate_models
from src.models import forecasting as F
from src.models.regression import PolynomialRegression


@dataclass
class AnalysisBundle:
    pipeline: PipelineResult
    series: pd.DataFrame
    evaluation: EvaluationResult
    selection: dict
    selection_horizon: int
    period_table: pd.DataFrame
    linear_diagnostics: R.ResidualDiagnostics
    calibration_sensitivity: pd.DataFrame
    agreement: dict | None
    acceleration: dict
    insights: list[I.Insight]


def build_bundle(*, series: str = SERIES_SPLICED, calibration_window: int | None = None, test_years: int = 20,
                 selection_horizon: int = 10, raw_path: str | Path = C.RAW_DATA_PATH) -> AnalysisBundle:
    """Run pipeline -> analytics -> evaluation -> diagnostics -> insights for one configuration."""
    pipe = run_pipeline(raw_path, series=series, calibration_window=calibration_window)
    df = pipe.analytical
    x, y = df[C.YEAR_COLUMN].to_numpy(float), df[C.SEA_LEVEL_COLUMN].to_numpy(float)

    evaluation = evaluate_models(x, y, F.model_factories(), baselines=F.baseline_names(), test_years=test_years)
    selection = K.selection_summary(evaluation.errors, evaluation.metrics, evaluation.baselines, selection_horizon)

    lin = PolynomialRegression(1).fit(x, y)
    diag = R.residual_diagnostics(x, y - lin.fitted_values())
    cal_sens = X.calibration_sensitivity_analysis(pipe.cleaned)
    try:
        agreement = S.source_agreement(pipe.cleaned)
    except ValueError:
        agreement = None
    insights = I.generate_insights(df, calibration_sensitivity=cal_sens, agreement=agreement,
                                   selection=selection, diag=diag)
    return AnalysisBundle(pipe, df, evaluation, selection, selection_horizon, T.standard_period_table(df), diag,
                          cal_sens, agreement, X.acceleration_analysis(df), insights)
