"""Statistical comparison of forecasters (so 'better' is never claimed from a point estimate)."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

MIN_DM_OBS = 8


def diebold_mariano(err_a, err_b, horizon: int) -> dict:
    """Diebold-Mariano test of equal squared-error loss, with the Harvey-Leybourne-Newbold correction.

    Positive ``statistic`` means model A has the *larger* loss (is worse). The
    long-run variance uses Bartlett weights up to lag ``horizon - 1`` because
    multi-step errors overlap. Returns NaNs when fewer than 8 paired errors exist.
    """
    a, b = np.asarray(err_a, dtype=float), np.asarray(err_b, dtype=float)
    if a.shape != b.shape:
        raise ValueError("error arrays must be aligned (same length)")
    n = len(a)
    out = {"n": n, "mean_loss_diff": float("nan"), "statistic": float("nan"), "p_value": float("nan"), "reason": ""}
    if n < MIN_DM_OBS:
        out["reason"] = f"fewer than {MIN_DM_OBS} paired forecasts"
        return out
    d = a**2 - b**2
    dbar = float(d.mean())
    out["mean_loss_diff"] = dbar
    lags = max(int(horizon) - 1, 0)
    dc = d - dbar
    lrv = float(dc @ dc) / n
    for k in range(1, min(lags, n - 1) + 1):
        lrv += 2.0 * (1.0 - k / (lags + 1.0)) * float(dc[k:] @ dc[:-k]) / n
    if lrv <= 0:
        out["reason"] = "loss differential has no variance (identical or degenerate errors)"
        return out
    stat = dbar / np.sqrt(lrv / n)
    hln = np.sqrt((n + 1 - 2 * horizon + horizon * (horizon - 1) / n) / n)
    if not np.isfinite(hln) or hln <= 0:
        out["reason"] = (f"small-sample correction undefined: {n} paired forecasts is too few for a {horizon}-year horizon "
                         "(overlapping multi-step errors)")
        return out
    stat *= hln
    out["statistic"] = float(stat)
    out["p_value"] = float(2 * stats.t.sf(abs(stat), n - 1))
    return out


def compare_to_baselines(errors: pd.DataFrame, model: str, baselines: list[str], horizon: int,
                         phase: str | None = None, alpha: float = 0.05) -> pd.DataFrame:
    """Paired comparison of ``model`` against each baseline at one horizon."""
    sub = errors[errors["horizon"] == horizon]
    if phase is not None:
        sub = sub[sub["phase"] == phase]
    mine = sub[sub["model"] == model].set_index("origin_year")["error"]
    rows = []
    for base in baselines:
        theirs = sub[sub["model"] == base].set_index("origin_year")["error"]
        idx = mine.index.intersection(theirs.index)
        dm = diebold_mariano(mine.loc[idx].to_numpy(), theirs.loc[idx].to_numpy(), horizon)
        rmse_m = float(np.sqrt(np.mean(mine.loc[idx] ** 2))) if len(idx) else float("nan")
        rmse_b = float(np.sqrt(np.mean(theirs.loc[idx] ** 2))) if len(idx) else float("nan")
        if not np.isfinite(dm["p_value"]):
            verdict = f"test not possible: {dm['reason']}"
        elif dm["p_value"] >= alpha:
            verdict = "no statistically detectable difference"
        else:
            verdict = "better than baseline" if rmse_m < rmse_b else "worse than baseline"
        rows.append({"model": model, "baseline": base, "horizon": horizon, "n_pairs": len(idx),
                     "RMSE model": rmse_m, "RMSE baseline": rmse_b, "DM statistic": dm["statistic"],
                     "p-value": dm["p_value"], "verdict": verdict})
    return pd.DataFrame(rows)


def selection_summary(errors: pd.DataFrame, metrics: pd.DataFrame, baselines: list[str],
                      horizon: int, alpha: float = 0.05) -> dict:
    """Pick the model with the lowest *validation-phase* RMSE at ``horizon`` and test it against baselines.

    Selection uses validation targets only; the held-out test metrics are
    reported alongside but never used to choose.
    """
    val = metrics[(metrics["phase"] == "validation") & (metrics["horizon"] == horizon)]
    if val.empty:
        raise ValueError(f"No validation metrics for horizon {horizon}.")
    best = val.sort_values("RMSE").iloc[0]["model"]
    best_base = val[val["is_baseline"]].sort_values("RMSE").iloc[0]["model"]
    chosen = best
    tests = compare_to_baselines(errors, chosen, [b for b in baselines if b != chosen], horizon,
                                 phase="validation", alpha=alpha) if chosen not in baselines else pd.DataFrame()
    if chosen in baselines:
        statement = (f"The lowest validation RMSE at horizon {horizon} belongs to a baseline ({chosen}); "
                     "no candidate model demonstrated value beyond it.")
    else:
        beats = tests[tests["verdict"] == "better than baseline"]
        if len(beats) == len(tests) and len(tests) > 0:
            statement = (f"{chosen} has the lowest validation RMSE at horizon {horizon} and is statistically "
                         f"better than every baseline (DM test, alpha={alpha}).")
        else:
            statement = (f"{chosen} has the lowest validation RMSE at horizon {horizon}, but the paired tests do not "
                         "show it is reliably better than every baseline; treat the ranking as indicative only.")
    return {"horizon": horizon, "selected": chosen, "best_baseline": best_baseline_name(val),
            "baseline_tests": tests, "statement": statement, "best_baseline_by_rmse": best_base}


def best_baseline_name(val_metrics: pd.DataFrame) -> str:
    return str(val_metrics[val_metrics["is_baseline"]].sort_values("RMSE").iloc[0]["model"])


def horizon_summary(errors: pd.DataFrame, metrics: pd.DataFrame, baselines: list[str], alpha: float = 0.05) -> pd.DataFrame:
    """One row per (horizon, phase): who has the lowest RMSE, and is the best *candidate* detectably different from the best baseline?

    Combines the simple RMSE ranking with the Diebold-Mariano test so point-estimate rankings are never read as evidence of superiority.
    ``n`` is the number of forecast cases (origins) behind each metric; they overlap for multi-year horizons, so they are not independent.
    """
    rows = []
    for (h, phase), g in metrics.groupby(["horizon", "phase"]):
        ranked = g.sort_values("RMSE")
        best_base = ranked[ranked["model"].isin(baselines)].iloc[0]
        cands = ranked[~ranked["model"].isin(baselines)]
        best_cand = cands.iloc[0]
        t = compare_to_baselines(errors, str(best_cand["model"]), [str(best_base["model"])], int(h), phase=str(phase), alpha=alpha).iloc[0]
        rows.append({
            "Horizon": int(h), "Phase": phase, "Forecast cases": int(ranked["n"].iloc[0]),
            "Lowest RMSE": ranked.iloc[0]["model"], "Lowest-RMSE is baseline": bool(ranked.iloc[0]["model"] in baselines),
            "Best baseline": best_base["model"], "Best baseline RMSE": float(best_base["RMSE"]),
            "Best candidate": best_cand["model"], "Best candidate RMSE": float(best_cand["RMSE"]),
            "Candidate/baseline RMSE": float(best_cand["RMSE"] / best_base["RMSE"]),
            "DM p-value": float(t["p-value"]), "Interpretation": t["verdict"],
        })
    return pd.DataFrame(rows).sort_values(["Horizon", "Phase"], ascending=[True, False]).reset_index(drop=True)
