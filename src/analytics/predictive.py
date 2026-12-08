"""Predictive Climate Intelligence: leakage-safe model comparison, forecasts and exports (pure; no Streamlit).

Reuses the accepted forecasters (``src.models.forecasting.MODEL_SPECS``), the rolling-origin evaluator
(``evaluate_models``), validation-only selection (``selection_summary``), empirical intervals (``intervals_for_horizons``)
and residual diagnostics. Adds two extension models, the training-window controls and the exports.

Leakage rules enforced here: every quantity (fits, backtest errors, selection, intervals) is computed from data with
``Year <= train_end`` only; the selected model is the lowest *validation-phase* RMSE (held-out test targets never choose);
the final ``test_years`` targets inside the training window are reported separately.

Everything is a statistical extrapolation of one historical record, not a climate projection. Empirical intervals are
*prediction* intervals for future annual values (quantiles of past out-of-sample errors), not confidence intervals for a
model parameter.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

from src import config as C
from src.analytics import statistical as S
from src.diagnostics import residuals as R
from src.evaluation import comparison as K
from src.evaluation.uncertainty import MIN_ERRORS, intervals_for_horizons
from src.evaluation.validation import evaluate_models
from src.models import forecasting as F
from src.models.base import Forecaster
from src.models.extensions import HoltLinear, RobustTrend

EXTENSION_NAMES = (RobustTrend.name, HoltLinear.name)
EXTENSION_DESCRIPTIONS = {
    RobustTrend.name: "Theil-Sen line (median of pairwise slopes) through the whole training window; robust to outliers, not autocorrelation-aware.",
    HoltLinear.name: "Additive-trend exponential smoothing; constants tuned on training data only; extrapolates the latest estimated level and slope.",
}
LEVELS = (0.80, 0.90, 0.95)
LIMITATIONS = (
    "A statistical extrapolation of one annual global-mean record built by joining CSIRO and processed NOAA values with a constant "
    "offset (an assumption; the record is not shown to be homogeneous). It assumes the pattern in the training window continues; it "
    "does not model ice-sheet dynamics, emissions, regional effects or structural change, and it is not an official climate "
    "projection. Prediction intervals are empirical quantiles of past backtest errors for this record and horizon; they are not "
    "confidence intervals for model parameters, and they widen in reliability only as the number of backtest errors grows. "
    "A fitted polynomial's curvature is not evidence of physical acceleration.")


class PredictiveError(ValueError):
    """Invalid selection or insufficient data for a leakage-safe evaluation."""


def model_factories(include_extensions: bool = True) -> dict[str, Callable[[], Forecaster]]:
    f = dict(F.model_factories())
    if include_extensions:
        f[RobustTrend.name] = RobustTrend
        f[HoltLinear.name] = HoltLinear
    return f


def model_description(name: str) -> str:
    return EXTENSION_DESCRIPTIONS.get(name) or F.MODEL_SPECS[name].description


def selection_horizon(horizon: int) -> int:
    """Largest evaluated horizon not exceeding the requested one (metrics exist only at ``C.EVAL_HORIZONS``)."""
    ok = [h for h in C.EVAL_HORIZONS if h <= horizon]
    return max(ok) if ok else min(C.EVAL_HORIZONS)


@dataclass
class Comparison:
    train_start: int
    train_end: int
    horizon: int
    level: float
    test_years: int
    models: list[str]
    metrics: pd.DataFrame
    errors: pd.DataFrame
    split: dict
    selection: dict
    forecasts: pd.DataFrame  # long: Model, Year, Forecast, lower, upper, errors used, Selected
    selection_horizon: int
    warnings: list[str]


def _train_slice(df: pd.DataFrame, start: int, end: int) -> pd.DataFrame:
    if start > end:
        raise PredictiveError(f"The training start ({start}) is after the training end ({end}).")
    sub = df[(df[C.YEAR_COLUMN] >= start) & (df[C.YEAR_COLUMN] <= end)].sort_values(C.YEAR_COLUMN)
    if sub.empty or not np.all(np.diff(sub[C.YEAR_COLUMN].to_numpy()) == 1):
        raise PredictiveError("The training window must contain consecutive annual values.")
    return sub


def compare_models(df: pd.DataFrame, *, train_start: int | None = None, train_end: int | None = None, horizon: int = 10,
                   level: float = C.CONFIDENCE_LEVEL, test_years: int = 20, models: list[str] | None = None,
                   include_extensions: bool = True) -> Comparison:
    first, last = int(df[C.YEAR_COLUMN].min()), int(df[C.YEAR_COLUMN].max())
    start = first if train_start is None else int(train_start)
    end = last if train_end is None else int(train_end)
    if not isinstance(horizon, (int, np.integer)) or not 1 <= horizon <= C.MAX_FORECAST_HORIZON:
        raise PredictiveError(f"The horizon must be an integer from 1 to {C.MAX_FORECAST_HORIZON}; got {horizon!r}.")
    if level not in LEVELS:
        raise PredictiveError(f"The interval level must be one of {LEVELS}.")
    sub = _train_slice(df, start, end)
    need = C.MIN_TRAIN_YEARS + test_years + 1
    if len(sub) < need:
        raise PredictiveError(
            f"The training window {start}-{end} has {len(sub)} years; a leakage-safe evaluation needs at least {need} "
            f"({C.MIN_TRAIN_YEARS} to train, a validation period and a {test_years}-year test period). Widen the window.")
    factories = model_factories(include_extensions)
    chosen = list(factories) if models is None else list(models)
    unknown = [m for m in chosen if m not in factories]
    if unknown or not chosen:
        raise PredictiveError(f"Unknown or empty model selection: {unknown or 'none chosen'}.")
    base = F.baseline_names()
    # always evaluate baselines too: they are the reference every model is judged against
    run = {n: factories[n] for n in dict.fromkeys(base + chosen)}
    x, y = sub[C.YEAR_COLUMN].to_numpy(float), sub[C.SEA_LEVEL_COLUMN].to_numpy(float)
    ev = evaluate_models(x, y, run, baselines=base, test_years=test_years)
    avail = sorted(int(h) for h in ev.metrics.loc[ev.metrics["phase"] == "validation", "horizon"].unique())
    usable = [h for h in avail if h <= selection_horizon(int(horizon))]
    if not usable:
        raise PredictiveError("The training window is too short to have validation backtests at any evaluated horizon. Widen the window.")
    sh = max(usable)  # long horizons may have no validation-phase errors in a short window; fall back to the longest that does
    sel = K.selection_summary(ev.errors, ev.metrics[ev.metrics["model"].isin(run)], base, sh)
    # forecasts: fit each model on the training window only
    fy = end + np.arange(1, horizon + 1)
    rows = []
    for name in run:
        m = factories[name]().fit(x, y)
        pt = m.predict(fy)
        lo, hi, cnt = intervals_for_horizons(ev.errors, name, list(range(1, horizon + 1)), pt, end, level)
        for yr, p, a, b, c in zip(fy, pt, lo, hi, cnt, strict=True):
            rows.append({"Model": name, "Year": int(yr), "Forecast (in)": float(p), f"{int(level * 100)}% prediction lower (in)": float(a),
                         f"{int(level * 100)}% prediction upper (in)": float(b), "Backtest errors used": int(c),
                         "Selected by validation": name == sel["selected"], "Baseline": name in base})
    fc = pd.DataFrame(rows)
    warns: list[str] = []
    if fc.iloc[:, 3].isna().any():
        warns.append(f"Fewer than {MIN_ERRORS} backtest errors exist for some horizons; no prediction interval is shown there.")
    if horizon > 20:
        warns.append("Horizons beyond 20 years rest on very few independent backtest errors; treat them as illustrative.")
    if sel["selected"] in base:
        warns.append("The best validation RMSE belongs to a baseline: no candidate demonstrated value beyond it.")
    if sh < horizon:
        warns.append(f"Validation metrics exist only at horizons {C.EVAL_HORIZONS} (and only where the training window allows); "
                     f"the model was selected using the {sh}-year horizon, not the requested {horizon}-year horizon.")
    return Comparison(start, end, int(horizon), level, test_years, list(run), ev.metrics, ev.errors, ev.split, sel, fc, sh, warns)


def forecast_result(cmp: Comparison, df: pd.DataFrame, model: str) -> F.ForecastResult:
    """A ``ForecastResult`` (for the existing chart) for one model from a comparison."""
    f = cmp.forecasts[cmp.forecasts["Model"] == model]
    if f.empty:
        raise PredictiveError(f"{model!r} is not in this comparison.")
    lo_c, hi_c = f.columns[3], f.columns[4]
    years = f["Year"].to_numpy(float)
    obs = df.set_index(C.YEAR_COLUMN)[C.SEA_LEVEL_COLUMN]
    actual = np.array([obs.get(int(y), np.nan) for y in years], dtype=float)
    return F.ForecastResult(model, cmp.train_start, cmp.train_end, years, f["Forecast (in)"].to_numpy(float), f[lo_c].to_numpy(float),
                            f[hi_c].to_numpy(float), f["Backtest errors used"].to_numpy(int), cmp.level, actual, None, None,
                            list(cmp.warnings))


def validation_table(cmp: Comparison, horizon: int | None = None) -> pd.DataFrame:
    """Metrics at one evaluated horizon, validation and test phases side by side (documented columns only)."""
    h = cmp.selection_horizon if horizon is None else horizon
    m = cmp.metrics[cmp.metrics["horizon"] == h]
    if m.empty:
        raise PredictiveError(f"No metrics at horizon {h}; evaluated horizons are {C.EVAL_HORIZONS}.")
    out = m[["model", "phase", "n", "MAE", "RMSE", "MASE", "Bias", "RMSE vs best baseline"]].copy()
    out.columns = ["Model", "Phase", "Backtest forecasts (n)", "MAE (in)", "RMSE (in)", "MASE", "Bias (in, forecast - actual)",
                   "RMSE / best baseline RMSE"]
    return out.sort_values(["Phase", "RMSE (in)"], ascending=[False, True]).reset_index(drop=True)


def residual_summary(df: pd.DataFrame, cmp: Comparison, model: str) -> dict:
    """In-sample residual diagnostics of ``model`` fitted on the training window (describes fit, not forecast skill)."""
    sub = _train_slice(df, cmp.train_start, cmp.train_end)
    x, y = sub[C.YEAR_COLUMN].to_numpy(float), sub[C.SEA_LEVEL_COLUMN].to_numpy(float)
    m = model_factories()[model]().fit(x, y)
    fit = m.fitted_values()
    resid = y - fit
    diag = R.residual_diagnostics(x, resid)
    return {"years": x, "residuals": resid, "diagnostics": diag, "findings": R.interpret(diag),
            "n_effective": S.effective_sample_size(resid)}


def training_start_sensitivity(df: pd.DataFrame, model: str, train_end: int, horizon: int,
                               starts: tuple[int, ...] = (1880, 1920, 1950, 1980)) -> pd.DataFrame:
    """Forecast of the final horizon year when the model is trained from different start years (same end, no later data)."""
    fac = model_factories()
    if model not in fac:
        raise PredictiveError(f"Unknown model {model!r}.")
    rows = []
    for s in starts:
        sub = df[(df[C.YEAR_COLUMN] >= s) & (df[C.YEAR_COLUMN] <= train_end)]
        if len(sub) < C.MIN_TRAIN_YEARS or not np.all(np.diff(sub[C.YEAR_COLUMN].to_numpy()) == 1):
            continue
        m = fac[model]().fit(sub[C.YEAR_COLUMN].to_numpy(float), sub[C.SEA_LEVEL_COLUMN].to_numpy(float))
        rows.append({"Training start": int(s), "Training years": len(sub), f"Forecast {train_end + horizon} (in)": float(m.predict([train_end + horizon])[0])})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- exports
def forecast_csv(cmp: Comparison, models: list[str] | None = None) -> bytes:
    f = cmp.forecasts if models is None else cmp.forecasts[cmp.forecasts["Model"].isin(models)]
    return f.to_csv(index=False, na_rep="", lineterminator="\n").encode("utf-8")


def comparison_csv(cmp: Comparison) -> bytes:
    return cmp.metrics.drop(columns=["is_baseline"]).to_csv(index=False, na_rep="", lineterminator="\n").encode("utf-8")


def backtest_csv(cmp: Comparison) -> bytes:
    cols = ["model", "phase", "origin_year", "horizon", "target_year", "actual", "predicted", "error"]
    return cmp.errors[cols].to_csv(index=False, na_rep="", lineterminator="\n").encode("utf-8")


def report_markdown(cmp: Comparison, df: pd.DataFrame, model: str, *, provenance: dict) -> str:
    """Reproducible Markdown report: dataset, provenance, parameters, methodology, metrics, uncertainty, limitations."""
    sel, sp = cmp.selection, cmp.split
    vt = validation_table(cmp)
    f = cmp.forecasts[cmp.forecasts["Model"] == model]
    lines = [
        "# TIDEVISION AI - Predictive Climate Intelligence report", "",
        "Statistical extrapolation of the available historical record. Not an official climate projection.", "",
        "## Dataset and provenance",
        f"- Series: {provenance.get('series', 'analytical series')}; units inches relative to the CSIRO 1880 baseline; observations: CSIRO source values; processed: NOAA shifted by a constant offset (assumption-based splice, not shown to be homogeneous); derived: all forecasts.",
        f"- Dataset SHA-256: {provenance.get('sha256', 'not available')}",
        f"- Provenance status: {provenance.get('origin', 'Origin URL: UNKNOWN')}; {provenance.get('licence', 'Licence: UNVERIFIED')}", "",
        "## Parameters",
        f"- Displayed model: {model}", f"- Model selected by validation: {sel['selected']}",
        f"- Training window: {cmp.train_start}-{cmp.train_end} ({cmp.train_end - cmp.train_start + 1} years)",
        f"- Forecast horizon: {cmp.horizon} years ({cmp.train_end + 1}-{cmp.train_end + cmp.horizon})",
        f"- Prediction interval level: {int(cmp.level * 100)}%", f"- Test period inside the training window: last {cmp.test_years} years", "",
        "## Evaluation methodology",
        f"- Scheme: {sp['scheme']}; first origin {sp['first_origin_year']}; validation targets {sp['validation_targets']}; test targets {sp['test_targets']}.",
        f"- Models are selected by lowest validation-phase RMSE at the {cmp.selection_horizon}-year horizon; the test phase and all data after {cmp.train_end} are never used to choose or to fit.",
        f"- {sel['statement']}", "",
        f"## Metrics at the {cmp.selection_horizon}-year horizon (inches)", "",
        "| Model | Phase | n | MAE | RMSE | MASE | Bias |", "|---|---|---|---|---|---|---|"]
    for r in vt.itertuples(index=False):
        lines.append(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]:.3f} | {r[4]:.3f} | {r[5]:.2f} | {r[6]:+.3f} |")
    lines += ["", "## Forecast", "", "| Year | Forecast (in) | Prediction interval (in) |", "|---|---|---|"]
    for r in f.itertuples(index=False):
        lo, hi = r[3], r[4]
        band = "not available (too few backtest errors)" if pd.isna(lo) else f"{lo:.2f} to {hi:.2f}"
        lines.append(f"| {r.Year} | {r[2]:.2f} | {band} |")
    lines += ["", "## Uncertainty methodology",
              f"The band is a *prediction interval* for a future annual value: empirical quantiles of the signed rolling-origin errors of this model at the same horizon, using only errors observable by {cmp.train_end}. It is not a confidence interval for a parameter, and it assumes future errors resemble past ones.",
              "", "## Limitations and interpretation", LIMITATIONS]
    if cmp.warnings:
        lines += ["", "Run-specific warnings:"] + [f"- {w}" for w in cmp.warnings]
    return "\n".join(lines) + "\n"
