"""Model registry and the user-facing forecast function."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src import config as C
from src.evaluation.uncertainty import MIN_ERRORS, intervals_for_horizons
from src.evaluation.validation import rolling_origin_errors
from src.models.base import Forecaster
from src.models.baselines import Drift, Persistence
from src.models.regression import PolynomialRegression, TunedRidgePolynomial

RECENT_WINDOW = 30


@dataclass(frozen=True)
class ModelSpec:
    name: str
    factory: Callable[[], Forecaster]
    is_baseline: bool
    description: str


def _specs() -> dict[str, ModelSpec]:
    items = [
        ModelSpec(Persistence.name, Persistence, True, "Repeats the last observed value (no-change forecast)."),
        ModelSpec(Drift.name, Drift, True, "Last value plus the average annual change over the training record."),
        ModelSpec("Linear trend", lambda: PolynomialRegression(1), False,
                  "Ordinary least-squares straight line through the whole training record."),
        ModelSpec(f"Linear trend (last {RECENT_WINDOW} yrs)",
                  lambda: PolynomialRegression(1, window=RECENT_WINDOW, label=f"Linear trend (last {RECENT_WINDOW} yrs)"),
                  False, "Straight line fitted only to the most recent years (captures a changed recent rate)."),
        ModelSpec("Quadratic trend", lambda: PolynomialRegression(2), False,
                  "Degree-2 polynomial; curvature is a statistical shape, not proof of physical acceleration."),
        ModelSpec(TunedRidgePolynomial(3).name, lambda: TunedRidgePolynomial(3), False,
                  "Degree-3 polynomial with ridge penalty tuned on training data only (inner rolling-origin search)."),
    ]
    return {s.name: s for s in items}


MODEL_SPECS: dict[str, ModelSpec] = _specs()
# Static fallback only: the dashboard pre-selects the model chosen by validation-phase evaluation.
DEFAULT_MODEL = "Drift (baseline)"


def available_models() -> list[str]:
    return list(MODEL_SPECS)


def baseline_names() -> list[str]:
    return [n for n, s in MODEL_SPECS.items() if s.is_baseline]


def model_factories() -> dict[str, Callable[[], Forecaster]]:
    return {n: s.factory for n, s in MODEL_SPECS.items()}


def make_model(name: str) -> Forecaster:
    try:
        return MODEL_SPECS[name].factory()
    except KeyError:
        raise ValueError(f"Unknown model {name!r}. Available: {available_models()}") from None


@dataclass
class ForecastResult:
    model: str
    train_start: int
    train_end: int
    years: np.ndarray
    point: np.ndarray
    lower: np.ndarray  # empirical out-of-sample interval (NaN where unavailable)
    upper: np.ndarray
    n_errors: np.ndarray
    level: float
    actual: np.ndarray  # NaN beyond the observed record
    analytic_lower: np.ndarray | None = None  # classical OLS PI (optimistic)
    analytic_upper: np.ndarray | None = None
    warnings: list[str] = field(default_factory=list)
    label: str = "Model-generated statistical forecast (not a climate projection)"

    def to_frame(self) -> pd.DataFrame:
        out = pd.DataFrame({"Year": self.years.astype(int), "Forecast (in)": self.point,
                            f"Empirical {int(self.level * 100)}% lower (in)": self.lower,
                            f"Empirical {int(self.level * 100)}% upper (in)": self.upper,
                            "Out-of-sample errors used": self.n_errors, "Observed (in)": self.actual})
        if self.analytic_lower is not None:
            out["Classical OLS lower (in, optimistic)"] = self.analytic_lower
            out["Classical OLS upper (in, optimistic)"] = self.analytic_upper
        out["Model"] = self.model
        out["Label"] = self.label
        return out


def forecast(df: pd.DataFrame, model_name: str = DEFAULT_MODEL, horizon: int = 10, *,
             train_end_year: int | None = None, level: float = C.CONFIDENCE_LEVEL,
             error_table: pd.DataFrame | None = None) -> ForecastResult:
    """Fit on data up to ``train_end_year`` and forecast ``horizon`` years ahead.

    Raises:
        ValueError: unknown model, horizon outside ``1..MAX_FORECAST_HORIZON``, or an invalid train end.
    """
    if model_name not in MODEL_SPECS:
        raise ValueError(f"Unknown model {model_name!r}. Available: {available_models()}")
    if not isinstance(horizon, (int, np.integer)) or not (1 <= horizon <= C.MAX_FORECAST_HORIZON):
        raise ValueError(f"horizon must be an integer between 1 and {C.MAX_FORECAST_HORIZON}; got {horizon!r}")
    if not (0.5 < level < 1.0):
        raise ValueError("level must be between 0.5 and 1")
    years = df[C.YEAR_COLUMN].to_numpy(dtype=float)
    values = df[C.SEA_LEVEL_COLUMN].to_numpy(dtype=float)
    first, last = int(years[0]), int(years[-1])
    end = last if train_end_year is None else int(train_end_year)
    if not (first + C.MIN_TRAIN_YEARS - 1 <= end <= last):
        raise ValueError(f"train_end_year must be between {first + C.MIN_TRAIN_YEARS - 1} and {last}; got {end}.")

    mask = years <= end
    model = make_model(model_name).fit(years[mask], values[mask])
    fyears = end + np.arange(1, horizon + 1)
    point = model.predict(fyears)

    warnings: list[str] = []
    if error_table is None:
        errs = rolling_origin_errors(years[mask], values[mask], MODEL_SPECS[model_name].factory,
                                     max_horizon=horizon, label=model_name)
    else:
        errs = error_table
    lower, upper, counts = intervals_for_horizons(errs, model_name, list(range(1, horizon + 1)), point, end, level)
    if np.isnan(lower).any():
        warnings.append(f"Fewer than {MIN_ERRORS} out-of-sample errors exist for some horizons; "
                        "no empirical interval is shown there.")
    if horizon > 20:
        warnings.append("Horizons beyond 20 years rest on very few independent out-of-sample errors.")

    a_lo = a_hi = None
    if isinstance(model, PolynomialRegression) and model.ridge_alpha == 0:
        a_lo, a_hi = model.analytic_interval(fyears, level)
    actual = np.full(horizon, np.nan)
    for i, y in enumerate(fyears):
        hit = np.where(years == y)[0]
        if len(hit):
            actual[i] = values[hit[0]]
    return ForecastResult(model_name, int(years[0]), end, fyears, point, lower, upper, counts, level, actual,
                          a_lo, a_hi, warnings)
