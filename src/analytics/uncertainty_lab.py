"""Uncertainty & Sensitivity Laboratory: pure computations behind page 08 (no Streamlit, no plotting).

It builds on, and does not replace, existing code: the empirical-interval rule in ``src.evaluation.uncertainty`` (quantiles of past
signed errors at the same horizon; only errors whose target year is already observed at the forecast origin), the rolling-origin
errors of ``evaluate_models`` / ``predictive.compare_models``, ``predictive.training_start_sensitivity`` and
``diagnostics.sensitivity``. New here: walk-forward coverage and width with sample-size-aware uncertainty about the coverage
itself, calibration across nominal levels, error-distribution and tail diagnostics, a residual block bootstrap of the *parameter*
uncertainty of one model, and a side-by-side decomposition of four different kinds of uncertainty.

Vocabulary kept apart everywhere (never "confidence interval" for a forecast band):
* parameter uncertainty  - how much the model's own forecast would move if the fitted noise were re-drawn (conditional on the model
  being right); a *bootstrap range of the point forecast*;
* forecast-error uncertainty - the *prediction interval*: empirical quantiles of real past forecast errors;
* model-choice sensitivity - the spread of point forecasts across candidate models;
* training-window sensitivity - the spread when the same model is trained from different start years.
These are not additive, are not probabilities of physical outcomes, and describe statistical behaviour on one spliced record only.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd
from scipy import stats

from src import config as C
from src.analytics import predictive as P
from src.evaluation import uncertainty as U

LEVELS = (0.5, 0.8, 0.9, 0.95)
MIN_TAIL_OBS = 20
MIN_SHAPE_OBS = 8
PARAMETERLESS = ("Persistence", "Drift")  # no estimated parameters worth bootstrapping
LIMITATIONS = (
    "These are statistical properties of forecast errors on one spliced record (CSIRO joined to processed NOAA by a constant "
    "offset; not shown to be homogeneous), not physical climate uncertainty and not scenario uncertainty. Forecasts from consecutive "
    "origins overlap, so the number of independent errors is far smaller than the number of rows, and the held-out test period is "
    "only about 20 years; coverage estimates therefore carry wide uncertainty of their own. Prediction intervals assume future "
    "errors resemble past ones. A prediction interval is not a confidence interval for any parameter, and nominal coverage is "
    "never assumed: it is checked against realised coverage. Forecasts are statistical extrapolations, not official projections.")


class UncertaintyError(ValueError):
    """Invalid parameters or insufficient data."""


# ------------------------------------------------------------------ walk-forward intervals
WF_COLUMNS = ["origin_year", "target_year", "predicted", "actual", "lower", "upper", "hit", "width", "prior_errors"]


def walk_forward_intervals(errors: pd.DataFrame, model: str, horizon: int, level: float = C.CONFIDENCE_LEVEL) -> pd.DataFrame:
    """Empirical prediction interval for every back-tested forecast, built ONLY from errors whose target year is <= the origin year.

    Same rule as ``uncertainty.backtest_empirical_coverage`` (which is the aggregate of this table). Origins with fewer than
    ``MIN_ERRORS`` prior errors are skipped, so no interval ever uses an outcome that was unknown at its forecast origin.
    """
    if not 0.0 < level < 1.0:
        raise UncertaintyError("level must lie strictly between 0 and 1.")
    sub = errors[(errors["model"] == model) & (errors["horizon"] == horizon)].sort_values("origin_year")
    if sub.empty:
        raise UncertaintyError(f"No back-tested errors for {model!r} at horizon {horizon}.")
    rows = []
    for r in sub.itertuples(index=False):
        prior = sub[sub["target_year"] <= r.origin_year]["error"].to_numpy()
        if len(prior) < U.MIN_ERRORS:
            continue
        q_lo, q_hi = U.empirical_offsets(prior, level)
        lo, hi = r.predicted - q_hi, r.predicted - q_lo
        rows.append((int(r.origin_year), int(r.target_year), float(r.predicted), float(r.actual), float(lo), float(hi),
                     bool(lo <= r.actual <= hi), float(hi - lo), len(prior)))
    return pd.DataFrame(rows, columns=WF_COLUMNS)


def interval_score(lower, upper, actual, level: float) -> np.ndarray:
    """Gneiting-Raftery interval score (lower is better): width plus a 2/alpha penalty for every inch the outcome falls outside."""
    lo, hi, y = (np.asarray(a, dtype=float) for a in (lower, upper, actual))
    alpha = 1.0 - level
    return (hi - lo) + (2.0 / alpha) * np.maximum(lo - y, 0.0) + (2.0 / alpha) * np.maximum(y - hi, 0.0)


def wilson_interval(hits: float, n: float, z: float = 1.959963984540054) -> tuple[float, float]:
    """Wilson score interval for a proportion; ``n`` may be a (fractional) effective sample size."""
    if n <= 0:
        return float("nan"), float("nan")
    p = hits / n if n else float("nan")
    p = min(max(p, 0.0), 1.0)
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return float(centre - half), float(centre + half)


COVERAGE_COLUMNS = ["Model", "Horizon", "Nominal level", "Back-tested forecasts", "Effective independent forecasts", "Realised coverage",
                    "Coverage 95% range low", "Coverage 95% range high", "Mean width (in)", "Mean interval score (in)", "Reading"]


def coverage_table(errors: pd.DataFrame, models: list[str], horizons: list[int], levels: tuple[float, ...] = LEVELS) -> pd.DataFrame:
    """Realised walk-forward coverage and width by model, horizon and nominal level, with the uncertainty of the coverage itself.

    Overlapping h-step forecasts are strongly dependent, so the effective number of independent forecasts is approximated by
    n / h (at least 1) and used for a Wilson range around the realised coverage. That range is approximate and deliberately wide.
    """
    rows = []
    for m in models:
        for h in horizons:
            for lv in levels:
                try:
                    wf = walk_forward_intervals(errors, m, int(h), lv)
                except UncertaintyError:
                    wf = pd.DataFrame(columns=WF_COLUMNS)
                n = len(wf)
                if n == 0:
                    rows.append((m, int(h), lv, 0, 0.0, np.nan, np.nan, np.nan, np.nan, np.nan,
                                 f"not evaluable: fewer than {U.MIN_ERRORS} prior errors at this horizon"))
                    continue
                cov = float(wf["hit"].mean())
                n_eff = max(1.0, n / h)
                lo, hi = wilson_interval(cov * n_eff, n_eff)
                if lv < lo:
                    reading = "over-covers (conservative)"
                elif lv > hi:
                    reading = "under-covers (over-confident)"
                else:
                    reading = "consistent with nominal (low power)"
                rows.append((m, int(h), lv, n, n_eff, cov, lo, hi, float(wf["width"].mean()),
                             float(interval_score(wf["lower"], wf["upper"], wf["actual"], lv).mean()), reading))
    return pd.DataFrame(rows, columns=COVERAGE_COLUMNS)


# ------------------------------------------------------------------ error distribution and tails
DIST_COLUMNS = ["Model", "Phase", "Horizon", "Errors (n)", "Mean (in)", "Std dev (in)", "Skewness", "Excess kurtosis", "5th pct (in)",
                "Median (in)", "95th pct (in)", "Worst under-forecast (in)", "Worst over-forecast (in)", "Mean of worst 10% under-forecasts (in)",
                "Reading"]


def error_distribution(errors: pd.DataFrame, models: list[str], horizons: list[int], phase: str = "validation") -> pd.DataFrame:
    """Shape and tails of signed forecast errors (forecast - actual; negative = under-forecast) by model and horizon.

    Skewness and kurtosis need at least 8 errors; the tail mean needs at least 20 (so that 10% is at least two errors).
    These are descriptive: overlapping errors are not independent draws.
    """
    if phase not in ("validation", "test"):
        raise UncertaintyError("phase must be 'validation' or 'test'.")
    rows = []
    for m in models:
        for h in horizons:
            e = errors[(errors["model"] == m) & (errors["phase"] == phase) & (errors["horizon"] == h)]["error"].to_numpy(dtype=float)
            n = len(e)
            if n == 0:
                rows.append((m, phase, int(h), 0) + (np.nan,) * 10 + ("no errors",))
                continue
            sd = float(e.std(ddof=1)) if n > 1 else float("nan")
            shape = n >= MIN_SHAPE_OBS and sd > 0
            skew = float(stats.skew(e, bias=False)) if shape else float("nan")
            kurt = float(stats.kurtosis(e, bias=False)) if shape else float("nan")
            tail = float(np.sort(e)[: int(np.ceil(0.1 * n))].mean()) if n >= MIN_TAIL_OBS else float("nan")
            if n < MIN_SHAPE_OBS:
                reading = f"fewer than {MIN_SHAPE_OBS} errors: shape not estimated"
            elif np.isfinite(sd) and sd > 0 and abs(float(e.mean())) > sd:
                reading = "dominated by a systematic offset (mean error exceeds the spread); shape is secondary"
            elif np.isfinite(skew) and skew < -0.5:
                reading = "long under-forecast tail"
            elif np.isfinite(skew) and skew > 0.5:
                reading = "long over-forecast tail"
            else:
                reading = "roughly symmetric"
            rows.append((m, phase, int(h), n, float(e.mean()), sd, skew, kurt, float(np.quantile(e, 0.05)), float(np.median(e)),
                         float(np.quantile(e, 0.95)), float(e.min()), float(e.max()), tail, reading))
    return pd.DataFrame(rows, columns=DIST_COLUMNS)


# ------------------------------------------------------------------ residual block bootstrap of parameter uncertainty
def default_block_length(n: int) -> int:
    """n^(1/3), rounded, at least 2: the usual rate for the block length of a dependent-data bootstrap."""
    return max(2, int(round(n ** (1.0 / 3.0))))


def block_bootstrap_forecast(years, values, factory: Callable, horizon: int, *, n_boot: int = 200, block: int | None = None,
                             seed: int = 20240601, level: float = C.CONFIDENCE_LEVEL) -> dict:
    """Parameter-uncertainty range of one model's point forecast by a residual circular-block bootstrap.

    The model is fitted; its residuals are centred and resampled in circular blocks (preserving short-range dependence); the
    fitted values plus resampled residuals form a new series; the model is refitted and forecasts the same target year. The
    percentile range of these refits describes how much the *point forecast* would move if the noise were re-drawn **assuming this
    model structure is right**. It is not a prediction interval (it omits the noise of the future observation itself) and not a
    confidence interval for a physical quantity. Models with no estimated parameters are rejected.
    """
    x, y = np.asarray(years, dtype=float), np.asarray(values, dtype=float)
    if len(x) != len(y) or len(x) < C.MIN_TRAIN_YEARS:
        raise UncertaintyError(f"Need at least {C.MIN_TRAIN_YEARS} aligned observations.")
    if n_boot < 50:
        raise UncertaintyError("n_boot must be at least 50.")
    if not 0.0 < level < 1.0:
        raise UncertaintyError("level must lie strictly between 0 and 1.")
    base = factory().fit(x, y)
    name = getattr(base, "name", type(base).__name__)
    if any(name.startswith(p) for p in PARAMETERLESS):
        raise UncertaintyError(f"{name} has no estimated parameters to bootstrap.")
    fitted = np.asarray(base.fitted_values(), dtype=float)
    k = len(fitted)
    resid = y[-k:] - fitted
    resid = resid - resid.mean()
    L = default_block_length(k) if block is None else int(block)
    if not 1 <= L <= k:
        raise UncertaintyError("block length must be between 1 and the number of residuals.")
    target = float(x[-1]) + horizon
    point = float(base.predict([target])[0])
    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(k / L))
    draws, failed = [], 0
    for _ in range(n_boot):
        starts = rng.integers(0, k, n_blocks)
        idx = (starts[:, None] + np.arange(L)[None, :]) % k
        r_star = resid[idx.ravel()[:k]]
        y_star = y.copy()
        y_star[-k:] = fitted + r_star
        try:
            draws.append(float(factory().fit(x, y_star).predict([target])[0]))
        except Exception:  # noqa: BLE001 - a failed refit is counted, never hidden
            failed += 1
    d = np.asarray(draws)
    if len(d) < 0.9 * n_boot:
        raise UncertaintyError(f"{failed} of {n_boot} bootstrap refits failed.")
    tail = (1.0 - level) / 2.0
    return {"model": name, "target_year": int(target), "point": point, "boot_mean": float(d.mean()), "boot_sd": float(d.std(ddof=1)),
            "low": float(np.quantile(d, tail)), "high": float(np.quantile(d, 1 - tail)), "n_boot": int(n_boot), "block_length": L,
            "seed": seed, "level": level, "failed": failed, "draws": d}


# ------------------------------------------------------------------ decomposition
DECOMP_COLUMNS = ["Source of uncertainty", "Range (in)", "Lower (in)", "Upper (in)", "What it measures", "What it is NOT"]


def decomposition(df: pd.DataFrame, model: str, horizon: int, errors: pd.DataFrame, factories: dict[str, Callable], *,
                  level: float = C.CONFIDENCE_LEVEL, n_boot: int = 200, seed: int = 20240601) -> pd.DataFrame:
    """Four separate uncertainty ranges around the same target year, using data up to the last observed year only.

    The ranges answer different questions and must not be added together or read as probabilities.
    """
    if model not in factories:
        raise UncertaintyError(f"Unknown model {model!r}.")
    x, y = df[C.YEAR_COLUMN].to_numpy(float), df[C.SEA_LEVEL_COLUMN].to_numpy(float)
    end = int(x[-1])
    target = end + horizon
    rows = []
    # 1 parameter uncertainty (bootstrap)
    try:
        b = block_bootstrap_forecast(x, y, factories[model], horizon, n_boot=n_boot, seed=seed, level=level)
        rows.append(("Parameter uncertainty (residual block bootstrap)", b["high"] - b["low"], b["low"], b["high"],
                     f"movement of this model's point forecast for {target} if the fitted noise were re-drawn, assuming the model is right",
                     "not a prediction interval, not a confidence interval for a physical quantity"))
    except UncertaintyError as exc:
        rows.append(("Parameter uncertainty (residual block bootstrap)", np.nan, np.nan, np.nan, f"not available: {exc}", "-"))
    # 2 forecast-error uncertainty (prediction interval; only errors with target <= last observed year)
    e = errors[(errors["model"] == model) & (errors["horizon"] == horizon) & (errors["target_year"] <= end)]["error"].to_numpy()
    point = float(factories[model]().fit(x, y).predict([target])[0])
    if len(e) >= U.MIN_ERRORS:
        lo, hi = U.interval_from_errors([point], e, level)
        rows.append((f"Forecast-error uncertainty ({int(level * 100)}% prediction interval)", float(hi[0] - lo[0]), float(lo[0]), float(hi[0]),
                     f"empirical quantiles of {len(e)} past {horizon}-year-ahead errors of this model", "not a confidence interval; assumes future errors resemble past ones"))
    else:
        rows.append((f"Forecast-error uncertainty ({int(level * 100)}% prediction interval)", np.nan, np.nan, np.nan,
                     f"not available: only {len(e)} past errors (need {U.MIN_ERRORS})", "-"))
    # 3 model-choice sensitivity
    pts = {n: float(f().fit(x, y).predict([target])[0]) for n, f in factories.items()}
    rows.append(("Model-choice sensitivity (spread across models)", max(pts.values()) - min(pts.values()), min(pts.values()), max(pts.values()),
                 f"range of the point forecasts for {target} over {len(pts)} candidate models", "not an error bar: models are alternatives, not draws"))
    # 4 training-window sensitivity
    try:
        tw = P.training_start_sensitivity(df, model, end, horizon)
    except P.PredictiveError as exc:
        raise UncertaintyError(str(exc)) from exc
    if len(tw) >= 2:
        v = tw.iloc[:, 2].to_numpy(dtype=float)
        rows.append(("Training-window sensitivity (spread across start years)", float(v.max() - v.min()), float(v.min()), float(v.max()),
                     f"range of this model's point forecast when trained from {', '.join(str(int(s)) for s in tw['Training start'])}", "not included in the prediction interval"))
    else:
        rows.append(("Training-window sensitivity (spread across start years)", np.nan, np.nan, np.nan, "not available: fewer than two usable windows", "-"))
    return pd.DataFrame(rows, columns=DECOMP_COLUMNS)


def interpret_decomposition(tab: pd.DataFrame) -> str:
    """Plain-language reading; names the largest available source without implying the ranges add up."""
    ok = tab.dropna(subset=["Range (in)"])
    if ok.empty:
        return "No uncertainty source could be evaluated for these settings."
    top = ok.sort_values("Range (in)", ascending=False).iloc[0]
    return (f"The widest of the available ranges is {top['Source of uncertainty'].split(' (')[0].lower()} ({top['Range (in)']:.2f} in). "
            "The four ranges answer different questions and do not add up; none of them is a probability of a physical outcome.")


# ------------------------------------------------------------------ horizon sensitivity
HORIZON_COLUMNS = ["Horizon", "Past errors used", "Point forecast (in)", "Prediction interval width (in)", "Model spread (in)"]


def horizon_profile(df: pd.DataFrame, model: str, errors: pd.DataFrame, factories: dict[str, Callable], horizons: list[int],
                    level: float = C.CONFIDENCE_LEVEL) -> pd.DataFrame:
    """Prediction-interval width and model spread at each horizon (errors up to the last observed year only)."""
    if model not in factories:
        raise UncertaintyError(f"Unknown model {model!r}.")
    x, y = df[C.YEAR_COLUMN].to_numpy(float), df[C.SEA_LEVEL_COLUMN].to_numpy(float)
    end = int(x[-1])
    fitted = {n: f().fit(x, y) for n, f in factories.items()}
    rows = []
    for h in horizons:
        t = end + int(h)
        pts = np.array([float(m.predict([t])[0]) for m in fitted.values()])
        e = errors[(errors["model"] == model) & (errors["horizon"] == h) & (errors["target_year"] <= end)]["error"].to_numpy()
        pt = float(fitted[model].predict([t])[0])
        if len(e) >= U.MIN_ERRORS:
            lo, hi = U.interval_from_errors([pt], e, level)
            width = float(hi[0] - lo[0])
        else:
            width = float("nan")
        rows.append((int(h), len(e), pt, width, float(pts.max() - pts.min())))
    return pd.DataFrame(rows, columns=HORIZON_COLUMNS)


# ------------------------------------------------------------------ reporting
def table_csv(table: pd.DataFrame) -> bytes:
    return table.to_csv(index=False, na_rep="", lineterminator="\n").encode("utf-8")


def _md_table(df: pd.DataFrame) -> list[str]:
    out = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    for r in df.itertuples(index=False):
        cells = []
        for v in r:
            if isinstance(v, (float, np.floating)):
                cells.append("n/a" if not np.isfinite(v) else f"{v:.3f}")
            else:
                cells.append(str(v))
        out.append("| " + " | ".join(cells) + " |")
    return out


def uncertainty_report_markdown(*, model: str, model_set: str, horizon: int, level: float, split: dict, coverage: pd.DataFrame,
                                distribution: pd.DataFrame, decomp: pd.DataFrame, horizons: pd.DataFrame, bootstrap: dict | None,
                                provenance: dict) -> str:
    """Reproducible Markdown report (computed values only; provenance as recorded, UNKNOWN stays UNKNOWN)."""
    L = [
        "# TIDEVISION AI - Uncertainty and sensitivity report", "",
        "Statistical properties of forecast errors on one historical record. Not an official climate projection and not physical climate uncertainty.", "",
        "## Dataset and provenance",
        f"- Series: {provenance.get('series', 'analytical series')}; units inches relative to the CSIRO 1880 baseline (CSIRO joined to processed NOAA by a constant offset: an assumption, not shown to be homogeneous).",
        f"- Dataset SHA-256: {provenance.get('sha256', 'not available')}",
        f"- Provenance status: {provenance.get('origin', 'Origin URL: UNKNOWN')}; {provenance.get('licence', 'Licence: UNVERIFIED')}", "",
        "## Parameters",
        f"- Model: {model}; model set: {model_set}", f"- Horizon analysed: {horizon} years; prediction interval level: {int(level * 100)}%",
        f"- Scheme: {split.get('scheme')}; validation targets {split.get('validation_targets')}; test targets {split.get('test_targets')}; last observed year {split.get('last_observed_year')}.",
        "- Every interval is built only from errors whose target year was already observed at the forecast origin (no future information).", "",
        "## Four different uncertainties (not additive)", ""]
    L += _md_table(decomp)
    L += ["", interpret_decomposition(decomp), "", "## Realised coverage and width (walk-forward)",
          "Effective independent forecasts are approximated by n / horizon; the coverage range is a Wilson interval on that effective size and is approximate and wide. Nominal coverage is checked, never assumed.", ""]
    L += _md_table(coverage[["Model", "Horizon", "Nominal level", "Back-tested forecasts", "Effective independent forecasts", "Realised coverage",
                             "Coverage 95% range low", "Coverage 95% range high", "Mean width (in)", "Reading"]])
    L += ["", "## Error distribution and tails (forecast - actual; negative = under-forecast)", ""]
    L += _md_table(distribution)
    L += ["", "## Horizon profile", ""] + _md_table(horizons)
    if bootstrap is not None:
        L += ["", "## Block-bootstrap parameter sensitivity",
              f"- {bootstrap['model']}: point forecast for {bootstrap['target_year']} = {bootstrap['point']:.3f} in; {int(bootstrap['level'] * 100)}% bootstrap range {bootstrap['low']:.3f} to {bootstrap['high']:.3f} in "
              f"({bootstrap['n_boot']} draws, circular blocks of {bootstrap['block_length']}, seed {bootstrap['seed']}).",
              "- Conditional on the model structure being right; it omits the noise of the future observation, so it is narrower than a prediction interval."]
    L += ["", "## Limitations and interpretation", LIMITATIONS]
    return "\n".join(L) + "\n"
