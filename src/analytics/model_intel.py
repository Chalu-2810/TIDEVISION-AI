"""Model Intelligence: statistical comparison and diagnostics of forecasting models (pure; no Streamlit, no plotting).

Builds on the accepted evaluation outputs (``errors`` and ``metrics`` frames from ``evaluate_models``; the same frames come from
the accepted registry or from the Stage 4 comparison that adds the extension models). It reuses ``diebold_mariano`` (with its
Harvey-Leybourne-Newbold small-sample correction) and ``selection_summary``; it does not change the registry or the Stage 4
selection rule (lowest *validation-phase* RMSE at the chosen horizon, test data never used to choose).

Honest limits that every output carries: forecasts at horizon h from consecutive origins overlap, so the paired errors are
strongly dependent and few in number; the held-out test period is only about 20 years; the record is one annual global-mean
series built by joining CSIRO and processed NOAA values with a constant offset; statistical significance of a loss difference
is not the same as a practically useful forecasting improvement; none of this says anything about physical acceleration, and
the forecasts are statistical extrapolations, not official climate projections.
"""

from __future__ import annotations

from collections.abc import Callable
from itertools import combinations

import numpy as np
import pandas as pd
from scipy import stats

from src import config as C
from src.evaluation import comparison as K
from src.evaluation.validation import evaluate_models

MIN_BIAS_OBS = 8
MIN_ERA_OBS = 8
LIMITATIONS = (
    "Statistical comparisons on one spliced observational record (CSIRO joined to processed NOAA by a constant offset; not shown "
    "to be homogeneous). The held-out test period is only about 20 years, forecasts from consecutive origins overlap, and the "
    "number of independent errors is much smaller than the number of rows, so tests have little power and 'no detectable "
    "difference' is the usual honest outcome. A statistically significant loss difference is not necessarily a practically "
    "useful improvement, and a ranking says nothing about physical climate acceleration. Forecasts are statistical "
    "extrapolations, not official climate projections.")
GLOSSARY = [
    {"Metric": "MAE", "Definition": "mean of |forecast - actual|", "Unit": "inches",
     "Reads as": "typical size of an error; lower is better", "Caution": "treats all errors alike; says nothing about direction"},
    {"Metric": "RMSE", "Definition": "square root of the mean squared error", "Unit": "inches",
     "Reads as": "error size that penalises large misses; the selection criterion (validation phase only)",
     "Caution": "dominated by the largest errors; with few independent errors it is noisy"},
    {"Metric": "MASE", "Definition": "MAE divided by the in-sample one-step naive MAE", "Unit": "dimensionless",
     "Reads as": "below 1 beats the one-step naive forecast's training error", "Caution": "the scale is one-step, so long-horizon MASE above 1 is normal for a trending series"},
    {"Metric": "Bias", "Definition": "mean of (forecast - actual)", "Unit": "inches",
     "Reads as": "negative = systematic under-forecasting, positive = over-forecasting", "Caution": "errors of opposite sign cancel; tested with an autocorrelation-aware standard error"},
    {"Metric": "R2 (out-of-sample, vs best baseline)", "Definition": "1 - MSE(model) / MSE(best validation baseline)", "Unit": "dimensionless",
     "Reads as": "share of the baseline's squared error removed; 0 = no better, negative = worse",
     "Caution": "NOT the usual R2 against the historical mean: the series trends, so the mean is a meaningless benchmark. Not a measure of physical explanation"},
]


class IntelError(ValueError):
    """Invalid parameters or insufficient data."""


def model_origin(name: str, registry_names: list[str] | None = None) -> str:
    """'Accepted registry' or 'Stage 4 extension' (Theil-Sen, Holt)."""
    from src.analytics.predictive import EXTENSION_NAMES
    from src.models import forecasting as F

    reg = registry_names if registry_names is not None else F.available_models()
    if name in EXTENSION_NAMES:
        return "Stage 4 extension"
    return "Accepted registry" if name in reg else "Other"


# ---------------------------------------------------------------- Holm
def holm_adjust(p) -> np.ndarray:
    """Holm step-down adjusted p-values (family-wise error control). NaN entries are ignored (family = finite values)."""
    p = np.asarray(p, dtype=float)
    out = np.full(p.shape, np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out
    if ((p[ok] < 0) | (p[ok] > 1)).any():
        raise IntelError("p-values must lie in [0, 1].")
    vals = p[ok]
    m = len(vals)
    order = np.argsort(vals, kind="stable")
    adj = np.empty(m)
    running = 0.0
    for rank, idx in enumerate(order):
        running = max(running, min(1.0, (m - rank) * vals[idx]))
        adj[idx] = running
    out[ok] = adj
    return out


# ---------------------------------------------------------------- pairwise DM
def _phase_errors(errors: pd.DataFrame, horizon: int, phase: str) -> pd.DataFrame:
    sub = errors[(errors["horizon"] == horizon) & (errors["phase"] == phase)]
    if sub.empty:
        raise IntelError(f"No {phase}-phase errors at horizon {horizon}.")
    return sub


PAIR_COLUMNS = ["Model A", "Model B", "Paired forecasts", "RMSE A (in)", "RMSE B (in)", "DM statistic", "p-value (raw)",
                "p-value (Holm-adjusted)", "Significant after Holm", "Lower RMSE", "Note"]


def pairwise_dm(errors: pd.DataFrame, models: list[str], horizon: int, phase: str, alpha: float = C.ALPHA) -> pd.DataFrame:
    """Diebold-Mariano test for every unordered pair of ``models``; Holm adjustment across all testable pairs.

    A positive statistic means model A has the larger squared-error loss. Pairs that cannot be tested (too few paired
    forecasts, degenerate loss) are listed with the reason and are excluded from the Holm family, whose size is reported.
    """
    if len(set(models)) < 2:
        raise IntelError("At least two models are needed for pairwise comparison.")
    sub = _phase_errors(errors, int(horizon), phase)
    series = {m: sub[sub["model"] == m].set_index("origin_year")["error"] for m in models}
    missing = [m for m, s in series.items() if s.empty]
    if missing:
        raise IntelError(f"No errors for: {missing}.")
    rows = []
    for a, b in combinations(models, 2):
        idx = series[a].index.intersection(series[b].index).sort_values()
        ea, eb = series[a].loc[idx].to_numpy(), series[b].loc[idx].to_numpy()
        dm = K.diebold_mariano(ea, eb, int(horizon))
        ra = float(np.sqrt(np.mean(ea**2))) if len(idx) else float("nan")
        rb = float(np.sqrt(np.mean(eb**2))) if len(idx) else float("nan")
        rows.append({"Model A": a, "Model B": b, "Paired forecasts": len(idx), "RMSE A (in)": ra, "RMSE B (in)": rb,
                     "DM statistic": dm["statistic"], "p-value (raw)": dm["p_value"], "Lower RMSE": a if ra < rb else b,
                     "Note": dm["reason"]})
    out = pd.DataFrame(rows)
    out["p-value (Holm-adjusted)"] = holm_adjust(out["p-value (raw)"].to_numpy())
    out["Significant after Holm"] = out["p-value (Holm-adjusted)"] < alpha
    out.loc[out["p-value (raw)"].isna(), "Significant after Holm"] = False
    out.attrs["family_size"] = int(out["p-value (raw)"].notna().sum())
    out.attrs["alpha"] = alpha
    return out[PAIR_COLUMNS]


def pvalue_matrix(pairs: pd.DataFrame, models: list[str]) -> pd.DataFrame:
    """Symmetric matrix of Holm-adjusted p-values (NaN on the diagonal and for untestable pairs)."""
    mat = pd.DataFrame(np.nan, index=models, columns=models)
    for r in pairs.itertuples(index=False):
        mat.loc[r[0], r[1]] = mat.loc[r[1], r[0]] = r[7]
    return mat


# ---------------------------------------------------------------- skill
SKILL_COLUMNS = ["Model", "Model set", "RMSE (in)", "Reference RMSE (in)", "RMSE skill (%)", "R2 vs best baseline", "DM p-value vs reference",
                 "Detectably different from reference", "Practical note"]


def reference_baseline(metrics: pd.DataFrame, baselines: list[str], horizon: int) -> str:
    """Best baseline by *validation* RMSE (used for every phase, so test data cannot influence the reference)."""
    val = metrics[(metrics["phase"] == "validation") & (metrics["horizon"] == horizon) & (metrics["model"].isin(baselines))]
    if val.empty:
        raise IntelError(f"No validation metrics for the baselines at horizon {horizon}.")
    return str(val.sort_values("RMSE").iloc[0]["model"])


def skill_scores(errors: pd.DataFrame, metrics: pd.DataFrame, baselines: list[str], horizon: int, phase: str,
                 alpha: float = C.ALPHA) -> pd.DataFrame:
    """RMSE skill and out-of-sample R2 against the best-validation baseline, with a DM test and a practical-vs-statistical note."""
    ref = reference_baseline(metrics, baselines, horizon)
    m = metrics[(metrics["phase"] == phase) & (metrics["horizon"] == horizon)]
    if m.empty:
        raise IntelError(f"No {phase} metrics at horizon {horizon}.")
    ref_rmse = float(m[m["model"] == ref]["RMSE"].iloc[0])
    rows = []
    for r in m.itertuples(index=False):
        rmse = float(r.RMSE)
        skill = 100.0 * (1.0 - rmse / ref_rmse) if ref_rmse > 0 else float("nan")
        r2 = 1.0 - (rmse / ref_rmse) ** 2 if ref_rmse > 0 else float("nan")
        if r.model == ref:
            p, det, note = float("nan"), False, "this is the reference"
        else:
            t = K.compare_to_baselines(errors, str(r.model), [ref], horizon, phase=phase, alpha=alpha).iloc[0]
            p = float(t["p-value"])
            det = bool(np.isfinite(p) and p < alpha)
            if not np.isfinite(p):
                note = "test not possible: " + str(t["verdict"]).replace("test not possible: ", "")
            elif det and skill > 0:
                note = "statistically detectable and lower error than the reference"
            elif det:
                note = "statistically detectable but WORSE than the reference"
            elif skill > 0:
                note = "lower RMSE, but not statistically distinguishable: may be chance"
            else:
                note = "no better than the reference"
        rows.append((r.model, model_origin(str(r.model)), rmse, ref_rmse, skill, r2, p, det, note))
    return pd.DataFrame(rows, columns=SKILL_COLUMNS).sort_values("RMSE (in)").reset_index(drop=True)


# ---------------------------------------------------------------- selection trace
def selection_trace(errors: pd.DataFrame, metrics: pd.DataFrame, baselines: list[str], horizon: int, split: dict,
                    alpha: float = C.ALPHA) -> dict:
    """Auditable, step-by-step account of the Stage 4 selection rule. ``consistent_with_stage4`` re-checks it against
    ``selection_summary`` (same selected model and same statement)."""
    stage4 = K.selection_summary(errors, metrics, baselines, horizon, alpha)
    val = metrics[(metrics["phase"] == "validation") & (metrics["horizon"] == horizon)].sort_values("RMSE").reset_index(drop=True)
    test = metrics[(metrics["phase"] == "test") & (metrics["horizon"] == horizon)].sort_values("RMSE").reset_index(drop=True)
    sel = str(val.iloc[0]["model"])
    steps = [
        {"Step": 1, "Rule": "Candidate pool", "Evidence": f"{len(val)} models evaluated by rolling-origin refits ({split.get('scheme', 'expanding window')}).",
         "Outcome": "all models are judged on the same validation targets"},
        {"Step": 2, "Rule": f"Rank by validation RMSE at horizon {horizon}",
         "Evidence": "; ".join(f"{i + 1}. {r.model} {r.RMSE:.3f} in (n={int(r.n)})" for i, r in enumerate(val.itertuples(index=False))),
         "Outcome": f"lowest = {sel}"},
        {"Step": 3, "Rule": "Selected model is the lowest validation RMSE", "Evidence": f"validation targets {split.get('validation_targets', 'n/a')}",
         "Outcome": f"selected = {sel}"},
    ]
    if sel in baselines:
        steps.append({"Step": 4, "Rule": "Is the selected model a baseline?", "Evidence": f"{sel} is a baseline",
                      "Outcome": "no candidate demonstrated value beyond the baselines"})
    else:
        t = stage4["baseline_tests"]
        for r in t.itertuples(index=False):
            steps.append({"Step": len(steps) + 1, "Rule": f"Paired DM test vs {r.baseline} (validation targets)",
                          "Evidence": f"n={r.n_pairs}, statistic {r[6]:.2f}, p {r[7]:.3f}" if np.isfinite(r[7]) else "test not possible",
                          "Outcome": str(r.verdict)})
    steps.append({"Step": len(steps) + 1, "Rule": "Conclusion (Stage 4 wording)", "Evidence": "selection_summary", "Outcome": stage4["statement"]})
    t_best = str(test.iloc[0]["model"]) if len(test) else "n/a"
    steps.append({"Step": len(steps) + 1, "Rule": "Held-out test phase (reported, NEVER used to choose)",
                  "Evidence": f"test targets {split.get('test_targets', 'n/a')}; lowest test RMSE = {t_best}",
                  "Outcome": ("the test ranking agrees with the selection" if t_best == sel else
                              "the test ranking differs from the selection; informational only, selection is not revised")})
    steps.append({"Step": len(steps) + 1, "Rule": "Sample-size caveat", "Evidence": "overlapping multi-step forecasts; about 20 test years",
                  "Outcome": "tests are low-powered; read rankings as indicative"})
    return {"horizon": horizon, "selected": sel, "steps": pd.DataFrame(steps), "statement": stage4["statement"],
            "consistent_with_stage4": bool(sel == stage4["selected"]), "test_lowest": t_best}


# ---------------------------------------------------------------- bias with Newey-West
def newey_west_lags(n: int, horizon: int) -> int:
    """max(h - 1, floor(4 (n/100)^(2/9))): the Newey-West plug-in rule, floored at h-1 because h-step errors overlap by construction."""
    return int(max(horizon - 1, np.floor(4.0 * (n / 100.0) ** (2.0 / 9.0))))


def newey_west_mean_test(x, lags: int) -> dict:
    """Test of mean = 0 with a Bartlett-kernel long-run variance; t reference distribution with n-1 degrees of freedom."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    out = {"n": n, "mean": float("nan"), "se": float("nan"), "t": float("nan"), "p": float("nan"), "lags": lags,
           "ci_low": float("nan"), "ci_high": float("nan"), "reason": ""}
    if n < MIN_BIAS_OBS:
        out["reason"] = f"fewer than {MIN_BIAS_OBS} forecasts"
        return out
    mean = float(x.mean())
    out["mean"] = mean
    xc = x - mean
    lrv = float(xc @ xc) / n
    for k in range(1, min(lags, n - 1) + 1):
        lrv += 2.0 * (1.0 - k / (lags + 1.0)) * float(xc[k:] @ xc[:-k]) / n
    if lrv <= 0:
        out["reason"] = "no variance"
        return out
    se = float(np.sqrt(lrv / n))
    t = mean / se
    crit = float(stats.t.ppf(0.975, n - 1))
    out.update(se=se, t=t, p=float(2 * stats.t.sf(abs(t), n - 1)), ci_low=mean - crit * se, ci_high=mean + crit * se)
    return out


BIAS_COLUMNS = ["Model", "Phase", "Horizon", "Forecasts (n)", "Bias (in)", "NW std. error (in)", "t", "p-value", "95% CI low (in)",
                "95% CI high (in)", "NW lags", "Reading"]


def bias_table(errors: pd.DataFrame, models: list[str], horizons: list[int], phases: tuple[str, ...] = ("validation", "test")) -> pd.DataFrame:
    """Mean signed error (forecast - actual) by model, horizon and phase, with an autocorrelation-aware test."""
    rows = []
    for m in models:
        for ph in phases:
            for h in horizons:
                e = errors[(errors["model"] == m) & (errors["phase"] == ph) & (errors["horizon"] == h)].sort_values("origin_year")["error"]
                t = newey_west_mean_test(e.to_numpy(), newey_west_lags(len(e), h))
                if not np.isfinite(t["p"]):
                    reading = "not testable: " + t["reason"]
                elif t["p"] < C.ALPHA:
                    reading = "systematic " + ("over-forecast" if t["mean"] > 0 else "under-forecast")
                else:
                    reading = "no detectable systematic bias"
                rows.append((m, ph, int(h), t["n"], t["mean"], t["se"], t["t"], t["p"], t["ci_low"], t["ci_high"], t["lags"], reading))
    return pd.DataFrame(rows, columns=BIAS_COLUMNS)


# ---------------------------------------------------------------- era ranking
ERA_COLUMNS = ["Model", "Era", "Targets", "Forecasts (n)", "RMSE (in)", "Rank in era"]


def era_ranking(errors: pd.DataFrame, models: list[str], horizon: int, n_eras: int = 3, phase: str = "validation") -> dict:
    """RMSE and rank of each model in successive eras of target years (validation phase by default, so no test data is used).

    Returns the long table plus summary statistics: the winner per era and the mean pairwise Spearman correlation of the era
    rankings (1 = identical rankings). Eras with fewer than 8 forecasts are flagged and excluded from the summary.
    """
    if not 2 <= n_eras <= 6:
        raise IntelError("n_eras must be between 2 and 6.")
    sub = _phase_errors(errors, int(horizon), phase)
    sub = sub[sub["model"].isin(models)]
    lo, hi = int(sub["target_year"].min()), int(sub["target_year"].max())
    edges = np.linspace(lo, hi + 1, n_eras + 1)
    labels = [f"{int(np.ceil(edges[i]))}-{int(np.ceil(edges[i + 1])) - 1}" for i in range(n_eras)]
    sub = sub.assign(era=pd.cut(sub["target_year"], bins=edges, right=False, labels=labels))
    rows = []
    for (m, era), g in sub.groupby(["model", "era"], observed=True):
        rows.append({"Model": m, "Era": str(era), "Targets": f"{int(g['target_year'].min())}-{int(g['target_year'].max())}",
                     "Forecasts (n)": len(g), "RMSE (in)": float(np.sqrt(np.mean(g["error"] ** 2)))})
    tab = pd.DataFrame(rows)
    usable = [e for e in labels if (tab[tab["Era"] == e]["Forecasts (n)"] >= MIN_ERA_OBS).all() and (tab["Era"] == e).any()]
    tab["Rank in era"] = tab.groupby("Era")["RMSE (in)"].rank(method="min").astype(int)
    tab = tab[ERA_COLUMNS].sort_values(["Era", "Rank in era"]).reset_index(drop=True)
    winners = {e: str(tab[(tab["Era"] == e) & (tab["Rank in era"] == 1)]["Model"].iloc[0]) for e in labels if (tab["Era"] == e).any()}
    rho = float("nan")
    if len(usable) >= 2:
        piv = tab[tab["Era"].isin(usable)].pivot(index="Model", columns="Era", values="RMSE (in)").dropna()
        if len(piv) >= 3:
            vals = [stats.spearmanr(piv[a], piv[b]).statistic for a, b in combinations(usable, 2)]
            rho = float(np.nanmean(vals))
    thin = [e for e in labels if (tab["Era"] == e).any() and (tab[tab["Era"] == e]["Forecasts (n)"] < MIN_ERA_OBS).any()]
    note = (f"Eras with fewer than {MIN_ERA_OBS} forecasts per model ({', '.join(thin)}) are excluded from the summary." if thin else
            "Forecasts within an era overlap, so each era holds far fewer independent errors than rows.")
    return {"table": tab, "eras": labels, "winners": winners, "mean_spearman": rho,
            "winner_changes": len(set(winners.values())) > 1, "note": note, "phase": phase, "horizon": int(horizon)}


# ---------------------------------------------------------------- training-window sensitivity
WINDOW_COLUMNS = ["Minimum training years", "Model", "Validation RMSE (in)", "Rank", "Selected by validation", "Common validation targets (n)",
                  "RMSE on all available targets (in)", "Available targets (n)"]


def window_sensitivity(years, values, factories: dict[str, Callable], baselines: list[str], horizon: int,
                       min_trains: tuple[int, ...] = (30, 40, 50, 60), test_years: int = 20) -> pd.DataFrame:
    """Re-run the rolling-origin evaluation with different minimum training windows and compare on COMMON validation targets.

    A larger minimum window starts the validation period later, so the ranking columns score every setting only on targets that
    all settings share (otherwise RMSE would not be comparable). With an expanding window every refit uses all earlier data, so on
    common targets the settings usually agree exactly: the informative differences are the extra early targets a smaller window
    allows, reported in the "all available targets" columns. Test-phase targets are excluded throughout.
    """
    x, y = np.asarray(years, dtype=float), np.asarray(values, dtype=float)
    if len(min_trains) < 2:
        raise IntelError("Provide at least two minimum training sizes.")
    runs = {}
    for mt in min_trains:
        try:
            runs[mt] = evaluate_models(x, y, factories, baselines=baselines, min_train=int(mt), max_horizon=int(horizon),
                                       horizons=(int(horizon),), test_years=test_years)
        except ValueError:
            continue
    if len(runs) < 2:
        raise IntelError("Fewer than two minimum-window settings leave enough data for validation and a test period.")
    first_common = max(int(r.errors[(r.errors["phase"] == "validation") & (r.errors["horizon"] == horizon)]["target_year"].min())
                       for r in runs.values() if ((r.errors["phase"] == "validation") & (r.errors["horizon"] == horizon)).any())
    rows = []
    for mt, r in runs.items():
        e = r.errors[(r.errors["phase"] == "validation") & (r.errors["horizon"] == horizon) & (r.errors["target_year"] >= first_common)]
        if e.empty:
            continue
        rm = e.groupby("model")["error"].apply(lambda s: float(np.sqrt(np.mean(s**2)))).sort_values()
        n = int(e.groupby("model").size().min())
        allv = r.errors[(r.errors["phase"] == "validation") & (r.errors["horizon"] == horizon)]
        rall = allv.groupby("model")["error"].apply(lambda s: float(np.sqrt(np.mean(s**2))))
        nall = int(allv.groupby("model").size().min())
        for rank, (m, v) in enumerate(rm.items(), start=1):
            rows.append((int(mt), m, v, rank, rank == 1, n, float(rall[m]), nall))
    if not rows:
        raise IntelError("No common validation targets across the settings.")
    return pd.DataFrame(rows, columns=WINDOW_COLUMNS)


# ---------------------------------------------------------------- reporting
def metrics_csv(metrics: pd.DataFrame) -> bytes:
    return metrics.drop(columns=["is_baseline"], errors="ignore").to_csv(index=False, na_rep="", lineterminator="\n").encode("utf-8")


def table_csv(table: pd.DataFrame) -> bytes:
    return table.to_csv(index=False, na_rep="", lineterminator="\n").encode("utf-8")


def _md_table(df: pd.DataFrame, fmt: dict[str, str] | None = None) -> list[str]:
    fmt = fmt or {}
    out = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    for r in df.itertuples(index=False):
        cells = []
        for c, v in zip(df.columns, r, strict=True):
            if isinstance(v, (float, np.floating)):
                cells.append("n/a" if not np.isfinite(v) else format(v, fmt.get(c, ".3f")))
            else:
                cells.append(str(v))
        out.append("| " + " | ".join(cells) + " |")
    return out


def evaluation_report_markdown(*, model_set: str, horizon: int, split: dict, models: list[str], baselines: list[str], metrics: pd.DataFrame,
                               pairs_validation: pd.DataFrame, skill_validation: pd.DataFrame, skill_test: pd.DataFrame,
                               trace: dict, bias: pd.DataFrame, era: dict, window: pd.DataFrame | None, provenance: dict) -> str:
    """Reproducible Markdown model-evaluation report (computed values only; provenance shown as recorded, UNKNOWN stays UNKNOWN)."""
    alpha = pairs_validation.attrs.get("alpha", C.ALPHA)
    fam = pairs_validation.attrs.get("family_size", int(pairs_validation["p-value (raw)"].notna().sum()))
    L = [
        "# TIDEVISION AI - Model evaluation report", "",
        "Statistical comparison of forecasting models on one historical record. Not an official climate projection.", "",
        "## Dataset and provenance",
        f"- Series: {provenance.get('series', 'analytical series')}; units inches relative to the CSIRO 1880 baseline (CSIRO observations joined to processed NOAA values by a constant offset: an assumption, not shown to be homogeneous).",
        f"- Dataset SHA-256: {provenance.get('sha256', 'not available')}",
        f"- Provenance status: {provenance.get('origin', 'Origin URL: UNKNOWN')}; {provenance.get('licence', 'Licence: UNVERIFIED')}", "",
        "## Parameters",
        f"- Model set: {model_set}", f"- Models: {', '.join(f'{m} [{model_origin(m)}]' for m in models)}",
        f"- Baselines: {', '.join(baselines)}", f"- Horizon analysed: {horizon} years", f"- Significance level: {alpha}", "",
        "## Evaluation design",
        f"- Scheme: {split.get('scheme')}; first training year {split.get('first_training_year')}, minimum {split.get('min_training_years')} training years, first origin {split.get('first_origin_year')}.",
        f"- Training/validation: validation targets {split.get('validation_targets')} (used for selection); test targets {split.get('test_targets')} (never used to select); last observed year {split.get('last_observed_year')}.",
        "- Every model is refitted at each origin using only data up to that origin year (no future information).",
        "- The test period is only about 20 years: a major limitation.", "",
        "## Selection decision trace", ""]
    L += _md_table(trace["steps"])
    L += ["", f"Consistent with the Stage 4 selection rule: {'yes' if trace['consistent_with_stage4'] else 'NO'}.", "",
          f"## Skill versus the best baseline (validation, horizon {horizon})", ""]
    L += _md_table(skill_validation[["Model", "Model set", "RMSE (in)", "RMSE skill (%)", "R2 vs best baseline", "DM p-value vs reference", "Practical note"]], {"RMSE skill (%)": ".1f"})
    L += ["", f"## Skill versus the best baseline (held-out test, horizon {horizon}; reported only)", ""]
    L += _md_table(skill_test[["Model", "RMSE (in)", "RMSE skill (%)", "R2 vs best baseline", "DM p-value vs reference"]], {"RMSE skill (%)": ".1f"})
    L += ["", "## Pairwise Diebold-Mariano comparison (validation)",
          f"Harvey-Leybourne-Newbold small-sample correction; Holm step-down adjustment across the family of {fam} testable pairs. Untestable pairs are excluded from the family.", ""]
    L += _md_table(pairs_validation[["Model A", "Model B", "Paired forecasts", "DM statistic", "p-value (raw)", "p-value (Holm-adjusted)", "Significant after Holm", "Lower RMSE"]])
    L += ["", "## Bias (forecast - actual) with Newey-West standard errors",
          "Lags = max(horizon - 1, floor(4 (n/100)^(2/9))); t distribution with n - 1 degrees of freedom.", ""]
    L += _md_table(bias[["Model", "Phase", "Horizon", "Forecasts (n)", "Bias (in)", "p-value", "Reading"]])
    rho = era["mean_spearman"]
    rho_text = "n/a" if not np.isfinite(rho) else f"{rho:.2f}"
    L += ["", f"## Ranking stability across eras (horizon {era['horizon']}, {era['phase']} targets)",
          f"- Winners: {'; '.join(f'{k}: {v}' for k, v in era['winners'].items())}",
          f"- Mean pairwise Spearman correlation of era rankings: {rho_text}",
          f"- {era['note']}", ""]
    L += _md_table(era["table"])
    if window is not None and len(window):
        L += ["", "## Sensitivity to the minimum training window (common validation targets)", ""]
        L += _md_table(window)
    L += ["", "## Metric definitions"] + [f"- **{g['Metric']}**: {g['Definition']} ({g['Unit']}). {g['Reads as']}. Caution: {g['Caution']}." for g in GLOSSARY]
    L += ["", "## Limitations and interpretation", LIMITATIONS,
          "Statistical significance of a loss difference is distinct from practical forecasting improvement; both are shown."]
    return "\n".join(L) + "\n"
