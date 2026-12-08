"""Rolling-origin (expanding-window) out-of-sample evaluation.

At every origin year ``t`` each model is fitted on observations up to and
including ``t`` only and asked to predict ``t+1 ... t+H``. Predictions are then
compared with what actually happened. There is no shuffling and no information
from after the origin is ever used (including hyper-parameter tuning, which
happens inside ``fit``).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

from src import config as C
from src.evaluation import metrics as M
from src.models.base import Forecaster

ModelFactory = Callable[[], Forecaster]
PHASE_VALIDATION, PHASE_TEST = "validation", "test"


def _check_annual(years: np.ndarray) -> None:
    if len(years) < 3 or not np.all(np.diff(years) == 1):
        raise ValueError("Rolling-origin evaluation requires consecutive annual years.")


def rolling_origin_errors(
    years, values, factory: ModelFactory, *, min_train: int = C.MIN_TRAIN_YEARS,
    max_horizon: int = C.MAX_FORECAST_HORIZON, step: int = 1, label: str | None = None,
) -> pd.DataFrame:
    """Signed out-of-sample errors (prediction - actual) for every origin and horizon."""
    x = np.asarray(years, dtype=float)
    y = np.asarray(values, dtype=float)
    _check_annual(x)
    n = len(x)
    if min_train < 5 or min_train >= n - 1:
        raise ValueError(f"min_train must be in [5, {n - 2}]; got {min_train}")
    if max_horizon < 1:
        raise ValueError("max_horizon must be >= 1")
    rows: list[tuple] = []
    name = label
    for i in range(min_train - 1, n - 1, step):
        model = factory().fit(x[: i + 1], y[: i + 1])
        name = name or model.name
        horizons = np.arange(1, min(max_horizon, n - 1 - i) + 1)
        preds = model.predict(x[i] + horizons)
        actual = y[i + horizons]
        for h, p, a in zip(horizons, preds, actual, strict=True):
            rows.append((name, int(x[i]), int(h), int(x[i] + h), float(a), float(p), float(p - a)))
    return pd.DataFrame(rows, columns=["model", "origin_year", "horizon", "target_year", "actual", "predicted", "error"])


@dataclass
class EvaluationResult:
    errors: pd.DataFrame
    metrics: pd.DataFrame
    split: dict
    baselines: list[str]


def evaluate_models(
    years, values, factories: dict[str, ModelFactory], *, baselines: list[str],
    min_train: int = C.MIN_TRAIN_YEARS, max_horizon: int = C.MAX_FORECAST_HORIZON,
    horizons: tuple[int, ...] = C.EVAL_HORIZONS, test_years: int = 20, step: int = 1,
) -> EvaluationResult:
    """Evaluate every model with rolling-origin forecasts and a final held-out test period.

    Targets in the last ``test_years`` years form the *test* phase and are never
    used for model selection; earlier targets form the *validation* phase.
    """
    x = np.asarray(years, dtype=float)
    y = np.asarray(values, dtype=float)
    _check_annual(x)
    if test_years < 5 or x[-1] - test_years < x[0] + min_train:
        raise ValueError("test_years leaves too little data for training and validation.")
    unknown = [b for b in baselines if b not in factories]
    if unknown:
        raise ValueError(f"Baseline(s) not among the models: {unknown}")

    frames = [rolling_origin_errors(x, y, f, min_train=min_train, max_horizon=max_horizon, step=step, label=name)
              for name, f in factories.items()]
    errors = pd.concat(frames, ignore_index=True)
    dev_end = int(x[-1]) - test_years
    errors["phase"] = np.where(errors["target_year"] <= dev_end, PHASE_VALIDATION, PHASE_TEST)

    scale = M.naive_scale(y[x <= dev_end])
    rows = []
    for (model, phase, h), g in errors.groupby(["model", "phase", "horizon"]):
        if h not in horizons:
            continue
        rows.append({
            "model": model, "phase": phase, "horizon": int(h), "n": len(g),
            "MAE": M.mae(g["actual"], g["predicted"]), "RMSE": M.rmse(g["actual"], g["predicted"]),
            "Bias": M.bias(g["actual"], g["predicted"]), "MASE": M.mase(g["actual"], g["predicted"], scale),
            "is_baseline": model in baselines,
        })
    metrics = pd.DataFrame(rows).sort_values(["phase", "horizon", "RMSE"]).reset_index(drop=True)
    for (_phase, _h), g in metrics.groupby(["phase", "horizon"]):
        base = g[g["is_baseline"]]["RMSE"].min()
        metrics.loc[g.index, "RMSE vs best baseline"] = g["RMSE"] / base if base and np.isfinite(base) else np.nan

    split = {
        "first_training_year": int(x[0]), "min_training_years": min_train,
        "first_origin_year": int(x[min_train - 1]), "last_observed_year": int(x[-1]),
        "validation_targets": f"{int(x[min_train])}-{dev_end}", "test_targets": f"{dev_end + 1}-{int(x[-1])}",
        "max_horizon": max_horizon, "scheme": "expanding window, refit at every origin",
    }
    return EvaluationResult(errors, metrics, split, list(baselines))
