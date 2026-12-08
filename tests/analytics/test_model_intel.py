"""Phase 7, stage 5: model intelligence (pairwise DM, Holm, skill, selection trace, Newey-West bias, eras, window sensitivity).

Real project series for pins and consistency with Stage 4. SYNTHETIC FIXTURE cases are tiny known-truth signals for isolated
checks, never climate data. DM, Holm and Newey-West are recomputed here by independent formulations.
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from src import config as C
from src.analysis_service import build_bundle
from src.analytics import model_intel as M
from src.analytics import predictive as P
from src.evaluation import comparison as K
from src.models import forecasting as F
from src.visualization import charts


@pytest.fixture(scope="module")
def bundle():
    return build_bundle()


@pytest.fixture(scope="module")
def ev(bundle):
    return bundle.evaluation


@pytest.fixture(scope="module")
def models(ev):
    return sorted(ev.metrics["model"].unique())


def _synthetic_errors(seed: int = 1, n: int = 60, h: int = 1) -> pd.DataFrame:
    """SYNTHETIC FIXTURE: three 'models' with known error scales A < B < C, all in the validation phase."""
    rng = np.random.default_rng(seed)
    rows = []
    for name, scale in (("A", 0.2), ("B", 0.5), ("C", 1.0)):
        e = rng.normal(0, scale, n)
        for i, v in enumerate(e):
            rows.append({"model": name, "origin_year": 1950 + i, "horizon": h, "target_year": 1950 + i + h, "actual": 0.0,
                         "predicted": v, "error": v, "phase": "validation"})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ Holm
def holm_reference(p):
    """Independent Holm: explicit loop over ascending order with running maximum."""
    m = len(p)
    order = sorted(range(m), key=lambda i: p[i])
    out = [0.0] * m
    best = 0.0
    for k, i in enumerate(order):
        best = max(best, (m - k) * p[i])
        out[i] = min(1.0, best)
    return out


def test_holm_known_example():
    assert M.holm_adjust([0.01, 0.04, 0.03, 0.005]) == pytest.approx([0.03, 0.06, 0.06, 0.02])


def test_holm_matches_independent_reference_random():
    rng = np.random.default_rng(7)
    for _ in range(25):
        p = rng.uniform(0, 1, rng.integers(1, 15))
        assert M.holm_adjust(p) == pytest.approx(holm_reference(list(p)))


def test_holm_properties_and_nan_and_invalid():
    p = np.array([0.001, 0.2, np.nan, 0.04])
    a = M.holm_adjust(p)
    assert np.isnan(a[2]) and all(a[[0, 1, 3]] >= p[[0, 1, 3]]) and a[~np.isnan(a)].max() <= 1
    assert M.holm_adjust([np.nan, np.nan]).tolist() != [] and np.isnan(M.holm_adjust([np.nan])).all()
    with pytest.raises(M.IntelError):
        M.holm_adjust([0.5, 1.5])


# ------------------------------------------------------------------ pairwise DM
def dm_reference(ea, eb, h):
    """Independent DM+HLN: long-run variance through the explicit autocovariance sum with Bartlett weights."""
    d = ea**2 - eb**2
    n = len(d)
    gam = [np.sum((d[k:] - d.mean()) * (d[: n - k] - d.mean())) / n for k in range(h)]
    lrv = gam[0] + 2 * sum((1 - k / h) * gam[k] for k in range(1, h))
    stat = d.mean() / np.sqrt(lrv / n) * np.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n)
    return stat, 2 * stats.t.sf(abs(stat), n - 1)


def test_pairwise_dm_matches_independent_recomputation_real(ev, models):
    pairs = M.pairwise_dm(ev.errors, models, 10, "validation")
    sub = ev.errors[(ev.errors["horizon"] == 10) & (ev.errors["phase"] == "validation")]
    for r in pairs.itertuples(index=False):
        a = sub[sub["model"] == r[0]].set_index("origin_year")["error"]
        b = sub[sub["model"] == r[1]].set_index("origin_year")["error"]
        idx = a.index.intersection(b.index)
        stat, p = dm_reference(a.loc[idx].to_numpy(), b.loc[idx].to_numpy(), 10)
        assert r[5] == pytest.approx(stat, rel=1e-9) and r[6] == pytest.approx(p, rel=1e-9)
    assert len(pairs) == len(models) * (len(models) - 1) // 2


def test_pairwise_holm_is_over_complete_family_and_never_smaller(ev, models):
    pairs = M.pairwise_dm(ev.errors, models, 10, "validation")
    raw = pairs["p-value (raw)"].to_numpy()
    assert pairs["p-value (Holm-adjusted)"].to_numpy() == pytest.approx(holm_reference(list(raw)))
    assert (pairs["p-value (Holm-adjusted)"] >= pairs["p-value (raw)"] - 1e-15).all()
    assert pairs.attrs["family_size"] == len(pairs)
    mat = M.pvalue_matrix(pairs, models)
    assert np.allclose(mat.to_numpy(), mat.to_numpy().T, equal_nan=True) and np.isnan(np.diag(mat.to_numpy())).all()


def test_pairwise_known_truth_synthetic_fixture():
    pairs = M.pairwise_dm(_synthetic_errors(), ["A", "B", "C"], 1, "validation")
    row = pairs[(pairs["Model A"] == "A") & (pairs["Model B"] == "C")].iloc[0]
    assert row["DM statistic"] < 0 and row["Significant after Holm"] and row["Lower RMSE"] == "A"


def test_pairwise_null_not_rejected_synthetic_fixture():
    rng = np.random.default_rng(2)
    rows = [{"model": m, "origin_year": 1950 + i, "horizon": 1, "target_year": 1951 + i, "actual": 0.0, "predicted": v, "error": v,
             "phase": "validation"} for m in ("A", "B") for i, v in enumerate(rng.normal(0, 0.5, 80))]
    pairs = M.pairwise_dm(pd.DataFrame(rows), ["A", "B"], 1, "validation")  # equal true scale: null is true
    assert pairs["p-value (raw)"].iloc[0] > 0.05 and not pairs["Significant after Holm"].iloc[0]


def test_pairwise_insufficient_and_invalid_inputs(ev, models):
    short = _synthetic_errors(n=5)
    p = M.pairwise_dm(short, ["A", "B"], 1, "validation")
    assert np.isnan(p["p-value (raw)"].iloc[0]) and not p["Significant after Holm"].iloc[0] and "fewer than" in p["Note"].iloc[0]
    assert p.attrs["family_size"] == 0
    with pytest.raises(M.IntelError):
        M.pairwise_dm(ev.errors, ["Linear trend"], 10, "validation")
    with pytest.raises(M.IntelError):
        M.pairwise_dm(ev.errors, models, 99, "validation")
    with pytest.raises(M.IntelError):
        M.pairwise_dm(ev.errors, ["Linear trend", "Nope"], 10, "validation")


# ------------------------------------------------------------------ skill
def test_skill_reference_is_best_validation_baseline_and_formula(ev):
    ref = M.reference_baseline(ev.metrics, ev.baselines, 10)
    val = ev.metrics[(ev.metrics["phase"] == "validation") & (ev.metrics["horizon"] == 10)]
    assert ref == val[val["model"].isin(ev.baselines)].sort_values("RMSE").iloc[0]["model"]
    sk = M.skill_scores(ev.errors, ev.metrics, ev.baselines, 10, "test")
    ref_rmse = float(ev.metrics[(ev.metrics["phase"] == "test") & (ev.metrics["horizon"] == 10) & (ev.metrics["model"] == ref)]["RMSE"].iloc[0])
    for r in sk.itertuples(index=False):
        assert r[4] == pytest.approx(100 * (1 - r[2] / ref_rmse)) and r[5] == pytest.approx(1 - (r[2] / ref_rmse) ** 2)
    assert sk[sk["Model"] == ref]["RMSE skill (%)"].iloc[0] == 0


def test_skill_reference_independent_of_test_data(ev):
    """Leakage: corrupting TEST errors must not change the reference choice or any validation score."""
    errs = ev.errors.copy()
    mets = ev.metrics.copy()
    mets.loc[mets["phase"] == "test", "RMSE"] *= 100
    # make the OTHER baseline look best on test data: a reference chosen from test data would flip
    flip = ev.baselines[0] if M.reference_baseline(ev.metrics, ev.baselines, 10) != ev.baselines[0] else ev.baselines[1]
    mets.loc[(mets["phase"] == "test") & (mets["model"] == flip), "RMSE"] = 1e-9
    errs.loc[errs["phase"] == "test", "error"] *= 100
    assert M.reference_baseline(mets, ev.baselines, 10) == M.reference_baseline(ev.metrics, ev.baselines, 10)
    a = M.skill_scores(ev.errors, ev.metrics, ev.baselines, 10, "validation")
    b = M.skill_scores(errs, mets, ev.baselines, 10, "validation")
    pd.testing.assert_frame_equal(a, b)


def test_skill_notes_distinguish_statistical_and_practical(ev):
    sk = M.skill_scores(ev.errors, ev.metrics, ev.baselines, 10, "validation")
    notes = " ".join(sk["Practical note"])
    assert "reference" in notes
    for r in sk.itertuples(index=False):
        if r[7]:
            assert "statistically detectable" in r[8]


def test_skill_invalid_horizon(ev):
    with pytest.raises(M.IntelError):
        M.skill_scores(ev.errors, ev.metrics, ev.baselines, 7, "validation")


# ------------------------------------------------------------------ selection trace
@pytest.mark.parametrize("h", list(C.EVAL_HORIZONS))
def test_selection_trace_consistent_with_stage4_all_horizons(ev, h):
    t = M.selection_trace(ev.errors, ev.metrics, ev.baselines, h, ev.split)
    s4 = K.selection_summary(ev.errors, ev.metrics, ev.baselines, h)
    assert t["selected"] == s4["selected"] and t["statement"] == s4["statement"] and t["consistent_with_stage4"]
    val = ev.metrics[(ev.metrics["phase"] == "validation") & (ev.metrics["horizon"] == h)]
    assert t["selected"] == val.sort_values("RMSE").iloc[0]["model"]


def test_selection_trace_contains_ordered_steps_and_test_never_selects(ev):
    t = M.selection_trace(ev.errors, ev.metrics, ev.baselines, 10, ev.split)
    steps = t["steps"]
    assert steps["Step"].tolist() == list(range(1, len(steps) + 1))
    assert "NEVER used to choose" in " ".join(steps["Rule"])
    # corrupt test data: selection must not move
    mets = ev.metrics.copy()
    mets.loc[mets["phase"] == "test", "RMSE"] = 1e-9
    assert M.selection_trace(ev.errors, mets, ev.baselines, 10, ev.split)["selected"] == t["selected"]


def test_selection_trace_non_baseline_branch_lists_dm_tests(ev):
    t = M.selection_trace(ev.errors, ev.metrics, ["Persistence (baseline)"], 10, ev.split)
    assert t["consistent_with_stage4"]
    if not t["selected"].startswith("Persistence"):
        assert "Paired DM test vs Persistence (baseline)" in " ".join(t["steps"]["Rule"])


# ------------------------------------------------------------------ Newey-West bias
def nw_reference(x, L):
    """Independent Newey-West: full Bartlett-weighted covariance matrix of the centred series, summed."""
    x = np.asarray(x, float)
    n = len(x)
    xc = x - x.mean()
    W = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            k = abs(i - j)
            if k <= L:
                W[i, j] = 1 - k / (L + 1)
    lrv = xc @ W @ xc / n
    se = np.sqrt(lrv / n)
    return x.mean(), se, x.mean() / se


def test_newey_west_matches_independent_matrix_form_synthetic_fixture():
    rng = np.random.default_rng(3)
    x = 0.5 + np.cumsum(rng.normal(0, 0.1, 40)) * 0.1 + rng.normal(0, 0.3, 40)
    for L in (0, 2, 5):
        t = M.newey_west_mean_test(x, L)
        mean, se, tt = nw_reference(x, L)
        assert t["mean"] == pytest.approx(mean) and t["se"] == pytest.approx(se) and t["t"] == pytest.approx(tt)
        assert t["p"] == pytest.approx(2 * stats.t.sf(abs(tt), len(x) - 1))


def test_newey_west_wider_than_naive_for_autocorrelated_errors_synthetic_fixture():
    rng = np.random.default_rng(11)
    e = rng.normal(0, 1, 400)
    x = np.convolve(e, np.ones(8) / 8, mode="valid") + 0.0  # strongly positively autocorrelated, true mean 0
    naive = x.std(ddof=1) / np.sqrt(len(x))
    assert M.newey_west_mean_test(x, 10)["se"] > 1.5 * naive


def test_newey_west_lag_rule_documented():
    assert M.newey_west_lags(100, 1) == 4 and M.newey_west_lags(100, 10) == 9
    assert M.newey_west_lags(20, 20) == 19 and M.newey_west_lags(1000, 1) == 6


def test_newey_west_insufficient_and_degenerate():
    assert "fewer than" in M.newey_west_mean_test([1.0] * 5, 1)["reason"]
    t = M.newey_west_mean_test([1.0] * 20, 3)
    assert np.isnan(t["p"]) and t["reason"] == "no variance"


def test_bias_table_pins_real_series(ev, models):
    tab = M.bias_table(ev.errors, models, [1, 10])
    assert list(tab.columns) == M.BIAS_COLUMNS and len(tab) == len(models) * 2 * 2
    row = tab[(tab["Model"] == "Linear trend") & (tab["Phase"] == "test") & (tab["Horizon"] == 10)].iloc[0]
    e = ev.errors[(ev.errors["model"] == "Linear trend") & (ev.errors["phase"] == "test") & (ev.errors["horizon"] == 10)]["error"]
    assert row["Bias (in)"] == pytest.approx(float(e.mean())) and row["Forecasts (n)"] == len(e)
    b = ev.metrics[(ev.metrics["model"] == "Linear trend") & (ev.metrics["phase"] == "test") & (ev.metrics["horizon"] == 10)]["Bias"].iloc[0]
    assert row["Bias (in)"] == pytest.approx(b)
    assert row["NW lags"] == 9 and "under-forecast" in row["Reading"]


def test_bias_table_no_data_is_not_testable(ev):
    tab = M.bias_table(ev.errors, ["Linear trend"], [99], phases=("test",))
    assert "not testable" in tab["Reading"].iloc[0]


# ------------------------------------------------------------------ eras
def test_era_ranking_tracks_planted_regime_change_synthetic_fixture():
    rng = np.random.default_rng(5)
    rows = []
    for t in range(1950, 2010):
        for name, early, late in (("A", 0.2, 1.0), ("B", 1.0, 0.2)):
            for rep in range(3):
                v = rng.normal(0, early if t < 1980 else late)
                rows.append({"model": name, "origin_year": t - 1 + rep * 0, "horizon": 1, "target_year": t, "actual": 0, "predicted": v,
                             "error": v, "phase": "validation"})
    e = pd.DataFrame(rows).drop_duplicates(["model", "target_year"])
    r = M.era_ranking(e, ["A", "B"], 1, n_eras=2)
    assert list(r["winners"].values()) == ["A", "B"] and r["winner_changes"]


def test_era_ranking_real_properties(ev, models):
    r = M.era_ranking(ev.errors, models, 10, 3)
    tab = r["table"]
    assert set(tab["Rank in era"]) <= set(range(1, len(models) + 1))
    assert tab.groupby("Era")["Forecasts (n)"].sum().sum() == len(ev.errors[(ev.errors["phase"] == "validation") & (ev.errors["horizon"] == 10)])
    assert -1 <= r["mean_spearman"] <= 1
    for era, w in r["winners"].items():
        sub = tab[tab["Era"] == era]
        assert sub.sort_values("RMSE (in)").iloc[0]["Model"] == w


def test_era_ranking_uses_no_test_targets(ev, models):
    r = M.era_ranking(ev.errors, models, 10, 3)
    assert int(r["table"]["Targets"].str.split("-").str[1].astype(int).max()) <= 2003
    with pytest.raises(M.IntelError):
        M.era_ranking(ev.errors, models, 10, 1)
    with pytest.raises(M.IntelError):
        M.era_ranking(ev.errors, models, 99, 3)


# ------------------------------------------------------------------ window sensitivity
def test_window_sensitivity_common_targets_and_matches_direct_evaluation(bundle):
    df = bundle.series
    x, y = df[C.YEAR_COLUMN].to_numpy(float), df[C.SEA_LEVEL_COLUMN].to_numpy(float)
    w = M.window_sensitivity(x, y, F.model_factories(), F.baseline_names(), 10, (40, 60))
    assert set(w["Minimum training years"]) == {40, 60} and w["Common validation targets (n)"].nunique() == 1  # same targets for every setting
    from src.evaluation.validation import evaluate_models

    r = evaluate_models(x, y, F.model_factories(), baselines=F.baseline_names(), min_train=60, max_horizon=10, horizons=(10,))
    common = int(r.errors[(r.errors["phase"] == "validation") & (r.errors["horizon"] == 10)]["target_year"].min())
    e = r.errors[(r.errors["phase"] == "validation") & (r.errors["horizon"] == 10) & (r.errors["target_year"] >= common)]
    direct = e.groupby("model")["error"].apply(lambda s: float(np.sqrt(np.mean(s**2))))
    got = w[w["Minimum training years"] == 60].set_index("Model")["Validation RMSE (in)"]
    assert got.to_dict() == pytest.approx(direct.to_dict())
    assert (w.groupby("Minimum training years")["Selected by validation"].sum() == 1).all()


def test_window_sensitivity_excludes_test_targets(bundle):
    df = bundle.series
    x, y = df[C.YEAR_COLUMN].to_numpy(float), df[C.SEA_LEVEL_COLUMN].to_numpy(float)
    y2 = y.copy()
    y2[-20:] += 50.0  # corrupt the final 20 target years (the test period)
    a = M.window_sensitivity(x, y, F.model_factories(), F.baseline_names(), 10, (40, 50))
    b = M.window_sensitivity(x[:-0 or None], y2, F.model_factories(), F.baseline_names(), 10, (40, 50))
    pd.testing.assert_frame_equal(a.drop(columns=["Validation RMSE (in)"]), b.drop(columns=["Validation RMSE (in)"]))


def test_window_sensitivity_invalid(bundle):
    df = bundle.series
    x, y = df[C.YEAR_COLUMN].to_numpy(float), df[C.SEA_LEVEL_COLUMN].to_numpy(float)
    with pytest.raises(M.IntelError):
        M.window_sensitivity(x, y, F.model_factories(), F.baseline_names(), 10, (40,))
    with pytest.raises(M.IntelError):
        M.window_sensitivity(x, y, F.model_factories(), F.baseline_names(), 10, (200, 300))


# ------------------------------------------------------------------ labels, glossary, charts
def test_model_origin_labels():
    assert M.model_origin("Linear trend") == "Accepted registry"
    assert M.model_origin("Robust trend (Theil-Sen)") == "Stage 4 extension"
    assert M.model_origin("Something else") == "Other"


def test_extended_set_labels_and_glossary(df=None):
    ext = P.compare_models(build_bundle().series, horizon=10)
    sk = M.skill_scores(ext.errors, ext.metrics, F.baseline_names(), 10, "validation")
    assert set(sk["Model set"]) == {"Accepted registry", "Stage 4 extension"}
    assert [g["Metric"] for g in M.GLOSSARY][:4] == ["MAE", "RMSE", "MASE", "Bias"] and "R2" in M.GLOSSARY[-1]["Metric"]
    assert "NOT the usual R2" in M.GLOSSARY[-1]["Caution"]


def test_chart_factories(ev, models):
    pairs = M.pairwise_dm(ev.errors, models, 10, "validation")
    spec = charts.pairwise_pvalue_chart(M.pvalue_matrix(pairs, models))
    assert spec["data"][0]["type"] == "heatmap" and len(spec["data"][0]["z"]) == len(models)
    assert spec["data"][0]["z"][0][0] is None
    era = M.era_ranking(ev.errors, models, 10)
    assert len(charts.ranking_stability_chart(era["table"])["data"]) == len(models)
    b = charts.bias_by_horizon_chart(M.bias_table(ev.errors, models, list(C.EVAL_HORIZONS)), "test")
    assert len(b["data"]) == len(models) and all(len(t["x"]) == len(C.EVAL_HORIZONS) for t in b["data"])
    import json

    json.dumps([spec, b])


# ------------------------------------------------------------------ reports
@pytest.fixture(scope="module")
def report(ev, models):
    h = 10
    pairs = M.pairwise_dm(ev.errors, models, h, "validation")
    prov = {"series": "analytical series (spliced)", "sha256": "3664535a20c45493a78098c058036a1509b55744bc181c98432bc98ab5249bf5",
            "origin": "Origin URL: UNKNOWN", "licence": "Licence: UNVERIFIED"}
    kw = dict(model_set="Accepted registry (Phase 6)", horizon=h, split=ev.split, models=models, baselines=ev.baselines, metrics=ev.metrics,
              pairs_validation=pairs, skill_validation=M.skill_scores(ev.errors, ev.metrics, ev.baselines, h, "validation"),
              skill_test=M.skill_scores(ev.errors, ev.metrics, ev.baselines, h, "test"),
              trace=M.selection_trace(ev.errors, ev.metrics, ev.baselines, h, ev.split), bias=M.bias_table(ev.errors, models, [1, 10]),
              era=M.era_ranking(ev.errors, models, h), window=None, provenance=prov)
    return M.evaluation_report_markdown(**kw), kw


def test_report_content_and_honesty(report):
    md, _ = report
    for needle in ("3664535a20c45493a78098c058036a1509b55744bc181c98432bc98ab5249bf5", "Origin URL: UNKNOWN", "Licence: UNVERIFIED",
                   "1920-2003", "2004-2023", "Holm step-down", "Harvey-Leybourne-Newbold", "Newey-West", "not official", "about 20 years",
                   "Statistical significance of a loss difference is distinct from practical", "Linear trend", "Accepted registry"):
        assert needle in md, needle
    assert not re.search(r"\bnan\b", md, re.I) and "http" not in md
    assert md.count("# ") >= 1 and "Consistent with the Stage 4 selection rule: yes" in md


def test_report_is_deterministic(report):
    md, kw = report
    assert M.evaluation_report_markdown(**kw) == md


def test_csv_integrity(ev, models):
    import io

    mc = pd.read_csv(io.BytesIO(M.metrics_csv(ev.metrics)))
    assert len(mc) == len(ev.metrics) and "is_baseline" not in mc.columns
    pairs = M.pairwise_dm(ev.errors, models, 10, "validation")
    pc = pd.read_csv(io.BytesIO(M.table_csv(pairs)))
    assert list(pc.columns) == list(pairs.columns) and len(pc) == len(pairs)
    assert pc["p-value (Holm-adjusted)"].to_numpy() == pytest.approx(pairs["p-value (Holm-adjusted)"].to_numpy())
    assert M.table_csv(pairs).endswith(b"\n") and b"\r" not in M.table_csv(pairs)


def test_window_sensitivity_expanding_window_agrees_on_common_targets_but_differs_on_available(bundle):
    df = bundle.series
    x, y = df[C.YEAR_COLUMN].to_numpy(float), df[C.SEA_LEVEL_COLUMN].to_numpy(float)
    w = M.window_sensitivity(x, y, F.model_factories(), F.baseline_names(), 10, (30, 60))
    lin = w[w["Model"] == "Linear trend"].set_index("Minimum training years")
    assert lin.loc[30, "Validation RMSE (in)"] == pytest.approx(lin.loc[60, "Validation RMSE (in)"])  # identical refits on shared targets
    assert lin.loc[30, "Available targets (n)"] > lin.loc[60, "Available targets (n)"]
    assert lin.loc[30, "RMSE on all available targets (in)"] != pytest.approx(lin.loc[60, "RMSE on all available targets (in)"])
