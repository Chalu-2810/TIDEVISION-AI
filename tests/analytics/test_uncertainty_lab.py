"""Phase 7, stage 6: uncertainty laboratory (walk-forward coverage, calibration, tails, block bootstrap, decomposition, reports).

Real project series for pins and consistency with the existing interval rule. SYNTHETIC FIXTURE cases are tiny known-truth signals
for isolated checks, never climate data. Coverage, Wilson ranges and interval scores are recomputed here independently.
"""

from __future__ import annotations

import io
import json
import re

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from src import config as C
from src.analysis_service import build_bundle
from src.analytics import uncertainty_lab as UL
from src.evaluation import uncertainty as U
from src.models import forecasting as F
from src.visualization import charts


@pytest.fixture(scope="module")
def bundle():
    return build_bundle()


@pytest.fixture(scope="module")
def ev(bundle):
    return bundle.evaluation


@pytest.fixture(scope="module")
def df(bundle):
    return bundle.series


def _errors(n=80, h=1, seed=0, scale=1.0, model="M") -> pd.DataFrame:
    """SYNTHETIC FIXTURE: iid normal signed errors for one 'model'; actual = 0, predicted = error."""
    e = np.random.default_rng(seed).normal(0, scale, n)
    return pd.DataFrame({"model": model, "origin_year": 1900 + np.arange(n), "horizon": h, "target_year": 1900 + np.arange(n) + h,
                         "actual": 0.0, "predicted": e, "error": e, "phase": "validation"})


# ------------------------------------------------------------------ walk-forward intervals
def test_walk_forward_matches_independent_loop_and_existing_aggregate(ev):
    wf = UL.walk_forward_intervals(ev.errors, "Quadratic trend", 10, 0.95)
    sub = ev.errors[(ev.errors["model"] == "Quadratic trend") & (ev.errors["horizon"] == 10)].sort_values("origin_year")
    hits = []
    for r in sub.itertuples(index=False):
        prior = sub.loc[sub["target_year"] <= r.origin_year, "error"].to_numpy()
        if len(prior) < 20:
            continue
        lo_q, hi_q = np.quantile(prior, 0.025), np.quantile(prior, 0.975)
        hits.append((r.predicted - hi_q) <= r.actual <= (r.predicted - lo_q))
    assert len(wf) == len(hits) and wf["hit"].tolist() == hits
    agg = U.backtest_empirical_coverage(ev.errors, "Quadratic trend", 10)
    assert wf["hit"].mean() == pytest.approx(agg["coverage"]) and wf["width"].mean() == pytest.approx(agg["mean_width"]) and len(wf) == agg["n"]


def test_walk_forward_never_uses_unobserved_outcomes(ev):
    """Leakage: corrupt every error whose target year is AFTER a chosen origin; intervals up to that origin must not change."""
    cut = 1975
    bad = ev.errors.copy()
    mask = (bad["model"] == "Linear trend") & (bad["horizon"] == 10) & (bad["target_year"] > cut)
    bad.loc[mask, "error"] += 99.0
    bad.loc[mask, "predicted"] += 99.0
    a = UL.walk_forward_intervals(ev.errors, "Linear trend", 10)
    b = UL.walk_forward_intervals(bad, "Linear trend", 10)
    pa, pb = a[a["origin_year"] <= cut - 10], b[b["origin_year"] <= cut - 10]
    assert len(pa) > 0
    pd.testing.assert_frame_equal(pa[["lower", "upper", "prior_errors"]], pb[["lower", "upper", "prior_errors"]])
    assert (a["prior_errors"] == a.apply(lambda r: int((ev.errors[(ev.errors["model"] == "Linear trend") & (ev.errors["horizon"] == 10)]["target_year"] <= r["origin_year"]).sum()), axis=1)).all()


def test_walk_forward_chronology_and_invalid(ev):
    wf = UL.walk_forward_intervals(ev.errors, "Linear trend", 10)
    assert (wf["origin_year"].diff().dropna() > 0).all() and (wf["target_year"] > wf["origin_year"]).all() and (wf["prior_errors"] >= 20).all()
    with pytest.raises(UL.UncertaintyError):
        UL.walk_forward_intervals(ev.errors, "Nope", 10)
    with pytest.raises(UL.UncertaintyError):
        UL.walk_forward_intervals(ev.errors, "Linear trend", 10, level=1.0)
    with pytest.raises(UL.UncertaintyError):
        UL.walk_forward_intervals(ev.errors, "Linear trend", 99)


def test_short_sample_yields_no_intervals_not_fake_ones():
    wf = UL.walk_forward_intervals(_errors(n=15), "M", 1)
    assert len(wf) == 0 and list(wf.columns) == UL.WF_COLUMNS
    ct = UL.coverage_table(_errors(n=15), ["M"], [1], (0.95,))
    assert np.isnan(ct["Realised coverage"].iloc[0]) and "not evaluable" in ct["Reading"].iloc[0]


# ------------------------------------------------------------------ coverage known truth, Wilson, score
def test_iid_normal_fixture_is_calibrated_synthetic_fixture():
    e = _errors(n=900, seed=4)
    ct = UL.coverage_table(e, ["M"], [1], (0.8, 0.95))
    for r in ct.itertuples(index=False):
        assert abs(r[5] - r[2]) < 0.05 and "consistent" in r[10]


def test_planted_overconfidence_is_flagged_synthetic_fixture():
    """Errors whose scale triples after the interval has been calibrated on calm history: coverage must fall below nominal."""
    rng = np.random.default_rng(8)
    n = 200
    e = np.concatenate([rng.normal(0, 0.2, 60), rng.normal(0, 0.8, n - 60)])
    df_ = pd.DataFrame({"model": "M", "origin_year": 1900 + np.arange(n), "horizon": 1, "target_year": 1901 + np.arange(n), "actual": 0.0,
                        "predicted": e, "error": e, "phase": "validation"})
    r = UL.coverage_table(df_, ["M"], [1], (0.95,)).iloc[0]
    assert r["Realised coverage"] < 0.85 and "under-covers" in r["Reading"]


def test_wilson_matches_scipy_for_integer_samples():
    for hits, n in ((0, 10), (7, 10), (10, 10), (45, 60)):
        ours = UL.wilson_interval(hits, n)
        ref = stats.binomtest(hits, n).proportion_ci(confidence_level=0.95, method="wilson")
        assert ours == pytest.approx((ref.low, ref.high), abs=1e-9)
    assert np.isnan(UL.wilson_interval(0, 0)[0])


def test_interval_score_known_values():
    s = UL.interval_score([0.0, 0.0, 0.0], [1.0, 1.0, 1.0], [0.5, 2.0, -1.0], 0.9)
    assert s == pytest.approx([1.0, 1.0 + 20.0 * 1.0, 1.0 + 20.0 * 1.0])  # 2/alpha = 20


def test_coverage_table_effective_n_and_ranges(ev):
    ct = UL.coverage_table(ev.errors, ["Linear trend"], [1, 10], (0.95,))
    r10 = ct[ct["Horizon"] == 10].iloc[0]
    assert r10["Effective independent forecasts"] == pytest.approx(r10["Back-tested forecasts"] / 10)
    assert r10["Coverage 95% range low"] <= r10["Realised coverage"] <= r10["Coverage 95% range high"]
    hits = r10["Realised coverage"] * r10["Effective independent forecasts"]
    assert (r10["Coverage 95% range low"], r10["Coverage 95% range high"]) == pytest.approx(UL.wilson_interval(hits, r10["Effective independent forecasts"]))
    assert list(ct.columns) == UL.COVERAGE_COLUMNS


def test_coverage_width_monotone_in_level(ev):
    ct = UL.coverage_table(ev.errors, ["Quadratic trend"], [10], UL.LEVELS).sort_values("Nominal level")
    assert ct["Mean width (in)"].is_monotonic_increasing and ct["Realised coverage"].is_monotonic_increasing


# ------------------------------------------------------------------ error distribution
def test_error_distribution_matches_independent_statistics(ev):
    d = UL.error_distribution(ev.errors, ["Linear trend"], [10], "validation").iloc[0]
    e = ev.errors[(ev.errors["model"] == "Linear trend") & (ev.errors["phase"] == "validation") & (ev.errors["horizon"] == 10)]["error"].to_numpy()
    assert d["Errors (n)"] == len(e) and d["Mean (in)"] == pytest.approx(e.mean()) and d["Std dev (in)"] == pytest.approx(e.std(ddof=1))
    assert d["Worst under-forecast (in)"] == e.min() and d["Worst over-forecast (in)"] == e.max()
    k = int(np.ceil(0.1 * len(e)))
    assert d["Mean of worst 10% under-forecasts (in)"] == pytest.approx(np.sort(e)[:k].mean())
    n = len(e)
    m3 = np.mean((e - e.mean()) ** 3)
    g1 = m3 / np.mean((e - e.mean()) ** 2) ** 1.5
    assert d["Skewness"] == pytest.approx(g1 * np.sqrt(n * (n - 1)) / (n - 2))


def test_error_distribution_short_and_invalid(ev):
    d = UL.error_distribution(_errors(n=5), ["M"], [1])
    assert np.isnan(d["Skewness"].iloc[0]) and "not estimated" in d["Reading"].iloc[0] and np.isnan(d["Mean of worst 10% under-forecasts (in)"].iloc[0])
    assert UL.error_distribution(ev.errors, ["Linear trend"], [99])["Errors (n)"].iloc[0] == 0
    with pytest.raises(UL.UncertaintyError):
        UL.error_distribution(ev.errors, ["Linear trend"], [10], "train")


def test_long_tail_flagged_synthetic_fixture():
    e = _errors(n=200, seed=2)
    e.loc[:9, "error"] = -8.0  # planted heavy under-forecast tail
    r = UL.error_distribution(e, ["M"], [1]).iloc[0]
    assert r["Skewness"] < -0.5 and "under-forecast tail" in r["Reading"] and r["Mean of worst 10% under-forecasts (in)"] < -3


# ------------------------------------------------------------------ bootstrap
def _line_fixture(n=100, sigma=0.3, seed=1):
    """SYNTHETIC FIXTURE: straight line with iid noise (true slope 0.1 in/yr)."""
    x = np.arange(1900.0, 1900.0 + n)
    return x, 0.1 * (x - 1900) + np.random.default_rng(seed).normal(0, sigma, n)


def test_bootstrap_sd_matches_analytic_ols_forecast_se_synthetic_fixture():
    x, y = _line_fixture()
    h = 10
    bb = UL.block_bootstrap_forecast(x, y, F.model_factories()["Linear trend"], h, n_boot=1500, block=1, seed=3)
    X = np.column_stack([np.ones_like(x), x - x.mean()])
    beta, res, *_ = np.linalg.lstsq(X, y, rcond=None)
    s2 = res[0] / (len(x) - 2)
    x0 = np.array([1.0, x[-1] + h - x.mean()])
    se = float(np.sqrt(s2 * x0 @ np.linalg.inv(X.T @ X) @ x0))
    assert bb["boot_sd"] == pytest.approx(se, rel=0.12) and bb["point"] == pytest.approx(float(x0 @ beta))


def test_bootstrap_is_reproducible_and_seed_sensitive():
    x, y = _line_fixture()
    f = F.model_factories()["Quadratic trend"]
    a = UL.block_bootstrap_forecast(x, y, f, 10, n_boot=100, seed=5)
    b = UL.block_bootstrap_forecast(x, y, f, 10, n_boot=100, seed=5)
    c = UL.block_bootstrap_forecast(x, y, f, 10, n_boot=100, seed=6)
    assert np.array_equal(a["draws"], b["draws"]) and not np.array_equal(a["draws"], c["draws"])
    assert a["low"] < a["point"] < a["high"] and a["block_length"] == UL.default_block_length(100)


def test_bootstrap_noiseless_line_is_degenerate_synthetic_fixture():
    x = np.arange(1900.0, 1960.0)
    y = 0.1 * (x - 1900)
    bb = UL.block_bootstrap_forecast(x, y, F.model_factories()["Linear trend"], 10, n_boot=60)
    assert bb["boot_sd"] == pytest.approx(0, abs=1e-9) and bb["high"] - bb["low"] == pytest.approx(0, abs=1e-9)


def test_bootstrap_invalid_inputs_and_parameterless_models(df):
    x, y = df[C.YEAR_COLUMN].to_numpy(float), df[C.SEA_LEVEL_COLUMN].to_numpy(float)
    fac = F.model_factories()
    with pytest.raises(UL.UncertaintyError, match="no estimated parameters"):
        UL.block_bootstrap_forecast(x, y, fac["Drift (baseline)"], 10)
    with pytest.raises(UL.UncertaintyError, match="no estimated parameters"):
        UL.block_bootstrap_forecast(x, y, fac["Persistence (baseline)"], 10)
    with pytest.raises(UL.UncertaintyError):
        UL.block_bootstrap_forecast(x, y, fac["Linear trend"], 10, n_boot=10)
    with pytest.raises(UL.UncertaintyError):
        UL.block_bootstrap_forecast(x[:10], y[:10], fac["Linear trend"], 10)
    with pytest.raises(UL.UncertaintyError):
        UL.block_bootstrap_forecast(x, y, fac["Linear trend"], 10, block=0)
    with pytest.raises(UL.UncertaintyError):
        UL.block_bootstrap_forecast(x, y, fac["Linear trend"], 10, level=1.5)


def test_bootstrap_windowed_model_uses_its_window_only(df):
    bb = UL.block_bootstrap_forecast(df[C.YEAR_COLUMN], df[C.SEA_LEVEL_COLUMN], F.model_factories()["Linear trend (last 30 yrs)"], 10, n_boot=100)
    assert bb["block_length"] == UL.default_block_length(30)


# ------------------------------------------------------------------ decomposition and horizon profile
def test_decomposition_components_match_independent_recomputation(df, ev):
    fac = F.model_factories()
    d = UL.decomposition(df, "Quadratic trend", 10, ev.errors, fac, n_boot=100).set_index("Source of uncertainty")
    x, y = df[C.YEAR_COLUMN].to_numpy(float), df[C.SEA_LEVEL_COLUMN].to_numpy(float)
    end = int(x[-1])
    pts = {n: float(f().fit(x, y).predict([end + 10])[0]) for n, f in fac.items()}
    mc = d.loc["Model-choice sensitivity (spread across models)"]
    assert mc["Range (in)"] == pytest.approx(max(pts.values()) - min(pts.values()))
    e = ev.errors[(ev.errors["model"] == "Quadratic trend") & (ev.errors["horizon"] == 10) & (ev.errors["target_year"] <= end)]["error"].to_numpy()
    pi = d.loc["Forecast-error uncertainty (95% prediction interval)"]
    assert pi["Range (in)"] == pytest.approx(np.quantile(e, 0.975) - np.quantile(e, 0.025))
    assert pi["Lower (in)"] == pytest.approx(pts["Quadratic trend"] - np.quantile(e, 0.975))
    for lo, hi, rg in zip(d["Lower (in)"], d["Upper (in)"], d["Range (in)"], strict=True):
        assert rg == pytest.approx(hi - lo)
    assert len(d) == 4 and (d["Range (in)"] >= 0).all()


def test_decomposition_excludes_errors_after_last_observed_year(df, ev):
    """Leakage: errors whose target year lies beyond the observed record must not enter the prediction interval."""
    fac = F.model_factories()
    extra = ev.errors[(ev.errors["model"] == "Quadratic trend") & (ev.errors["horizon"] == 10)].head(30).copy()
    extra["target_year"] = int(df[C.YEAR_COLUMN].max()) + 5
    extra["error"] = 50.0
    both = pd.concat([ev.errors, extra], ignore_index=True)
    a = UL.decomposition(df, "Quadratic trend", 10, ev.errors, fac, n_boot=60)
    b = UL.decomposition(df, "Quadratic trend", 10, both, fac, n_boot=60)
    pd.testing.assert_frame_equal(a, b)
    pa = UL.horizon_profile(df, "Quadratic trend", ev.errors, fac, [10])
    pb = UL.horizon_profile(df, "Quadratic trend", both, fac, [10])
    pd.testing.assert_frame_equal(pa, pb)


def test_decomposition_degrades_honestly(df, ev):
    fac = F.model_factories()
    d = UL.decomposition(df, "Drift (baseline)", 10, ev.errors, fac, n_boot=60)
    assert np.isnan(d["Range (in)"].iloc[0]) and "not available" in d["What it measures"].iloc[0]
    few = ev.errors[ev.errors["target_year"] < 1935]
    d2 = UL.decomposition(df, "Linear trend", 10, few, fac, n_boot=60)
    assert np.isnan(d2["Range (in)"].iloc[1]) and "not available" in d2["What it measures"].iloc[1]
    with pytest.raises(UL.UncertaintyError):
        UL.decomposition(df, "Nope", 10, ev.errors, fac)
    assert "No uncertainty source" in UL.interpret_decomposition(d2.assign(**{"Range (in)": np.nan}))


def test_interpretation_never_calls_it_a_confidence_interval(df, ev):
    d = UL.decomposition(df, "Quadratic trend", 10, ev.errors, F.model_factories(), n_boot=60)
    txt = UL.interpret_decomposition(d)
    assert "do not add up" in txt and "probability of a physical outcome" in txt
    assert "confidence interval" not in " ".join(d["What it measures"]).lower()
    assert "NOT" not in " ".join(d["What it measures"])


def test_horizon_profile_width_grows_with_horizon(df, ev):
    p = UL.horizon_profile(df, "Quadratic trend", ev.errors, F.model_factories(), [1, 5, 10, 20])
    assert p["Prediction interval width (in)"].is_monotonic_increasing and p["Model spread (in)"].is_monotonic_increasing
    with pytest.raises(UL.UncertaintyError):
        UL.horizon_profile(df, "Nope", ev.errors, F.model_factories(), [1])


# ------------------------------------------------------------------ charts
def test_chart_factories(df, ev):
    fac = F.model_factories()
    ct = UL.coverage_table(ev.errors, ["Quadratic trend"], [10])
    cal = charts.calibration_chart(ct, "Quadratic trend", 10)
    assert len(cal["data"]) == 2 and cal["data"][0]["x"] == [0, 100] and len(cal["data"][1]["x"]) == len(UL.LEVELS)
    d = UL.decomposition(df, "Quadratic trend", 10, ev.errors, fac, n_boot=60)
    dec = charts.uncertainty_decomposition_chart(d)
    assert len(dec["data"][0]["x"]) == 4
    bb = UL.block_bootstrap_forecast(df[C.YEAR_COLUMN], df[C.SEA_LEVEL_COLUMN], fac["Linear trend"], 10, n_boot=60)
    bs = charts.bootstrap_distribution_chart(bb["draws"], bb["point"], bb["low"], bb["high"])
    assert len(bs["layout"]["shapes"]) == 3
    w = charts.interval_width_chart(UL.horizon_profile(df, "Quadratic trend", ev.errors, fac, [1, 5, 10, 20]))
    assert len(w["data"]) == 2
    json.dumps([cal, dec, bs, w])


# ------------------------------------------------------------------ reports and CSV
@pytest.fixture(scope="module")
def report(df, ev):
    fac = F.model_factories()
    prov = {"series": "analytical series (spliced)", "sha256": "3664535a20c45493a78098c058036a1509b55744bc181c98432bc98ab5249bf5",
            "origin": "Origin URL: UNKNOWN", "licence": "Licence: UNVERIFIED"}
    hz = [1, 5, 10, 20]
    kw = dict(model="Quadratic trend", model_set="Accepted registry (Phase 6)", horizon=10, level=0.95, split=ev.split,
              coverage=UL.coverage_table(ev.errors, ["Quadratic trend"], hz), distribution=UL.error_distribution(ev.errors, ["Quadratic trend"], hz),
              decomp=UL.decomposition(df, "Quadratic trend", 10, ev.errors, fac, n_boot=100),
              horizons=UL.horizon_profile(df, "Quadratic trend", ev.errors, fac, hz),
              bootstrap=UL.block_bootstrap_forecast(df[C.YEAR_COLUMN], df[C.SEA_LEVEL_COLUMN], fac["Quadratic trend"], 10, n_boot=100), provenance=prov)
    return UL.uncertainty_report_markdown(**kw), kw


def test_report_content_and_honesty(report):
    md, _ = report
    for needle in ("3664535a20c45493a78098c058036a1509b55744bc181c98432bc98ab5249bf5", "Origin URL: UNKNOWN", "Licence: UNVERIFIED", "1920-2003",
                   "2004-2023", "not additive", "Wilson", "never assumed", "not physical climate uncertainty", "about 20 years",
                   "seed 20240601", "circular blocks", "Not an official climate projection", "not a confidence interval"):
        assert needle in md, needle
    assert not re.search(r"\bnan\b", md, re.I) and "http" not in md


def test_report_is_deterministic(report):
    md, kw = report
    assert UL.uncertainty_report_markdown(**kw) == md


def test_report_without_bootstrap_omits_section(report):
    _, kw = report
    md = UL.uncertainty_report_markdown(**{**kw, "bootstrap": None})
    assert "Block-bootstrap parameter sensitivity" not in md


def test_csv_integrity(report):
    _, kw = report
    for key in ("coverage", "distribution", "decomp", "horizons"):
        t = kw[key]
        raw = UL.table_csv(t)
        back = pd.read_csv(io.BytesIO(raw))
        assert list(back.columns) == list(t.columns) and len(back) == len(t) and raw.endswith(b"\n") and b"\r" not in raw
        num = t.select_dtypes("number").columns
        assert back[num].to_numpy() == pytest.approx(t[num].to_numpy(), nan_ok=True)


def test_bootstrap_range_is_the_requested_percentiles_of_the_draws():
    x, y = _line_fixture()
    for lv in (0.8, 0.95):
        bb = UL.block_bootstrap_forecast(x, y, F.model_factories()["Quadratic trend"], 10, n_boot=200, level=lv, seed=9)
        t = (1 - lv) / 2
        assert bb["low"] == pytest.approx(np.quantile(bb["draws"], t)) and bb["high"] == pytest.approx(np.quantile(bb["draws"], 1 - t))
        assert len(bb["draws"]) == 200 - bb["failed"]


def test_bootstrap_residuals_are_centred_for_a_robust_fit_with_skewed_noise_synthetic_fixture():
    """Theil-Sen residuals do not average to zero on skewed noise; without centring the bootstrap mean drifts away from the point forecast."""
    from src.models.extensions import RobustTrend

    x = np.arange(1900.0, 2000.0)
    y = 0.1 * (x - 1900) + np.random.default_rng(12).exponential(0.8, len(x))
    bb = UL.block_bootstrap_forecast(x, y, RobustTrend, 10, n_boot=400, block=1, seed=2)
    assert abs(bb["boot_mean"] - bb["point"]) < 0.6 * bb["boot_sd"]


def test_systematic_offset_is_named_before_tail_shape(ev):
    r = UL.error_distribution(ev.errors, ["Linear trend"], [10], "test").iloc[0]
    assert abs(r["Mean (in)"]) > r["Std dev (in)"] and "systematic offset" in r["Reading"]
