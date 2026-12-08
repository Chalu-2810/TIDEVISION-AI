import numpy as np
import pandas as pd
import pytest

from src import config as C
from src.diagnostics import residuals as R
from src.diagnostics import sensitivity as X


def ar1(n=200, phi=0.9, seed=0):
    rng = np.random.default_rng(seed)
    e = np.zeros(n)
    for i in range(1, n):
        e[i] = phi * e[i - 1] + rng.normal()
    return e


def test_durbin_watson_white_vs_autocorrelated():
    white = np.random.default_rng(1).normal(size=500)
    assert 1.8 < R.durbin_watson(white) < 2.2
    assert R.durbin_watson(ar1()) < 0.5


def test_ljung_box_detects_autocorrelation_not_noise():
    assert R.ljung_box(np.random.default_rng(2).normal(size=300))[1] > 0.01
    assert R.ljung_box(ar1())[1] < 1e-6


def test_breusch_pagan_detects_growing_variance():
    t = np.arange(300.0)
    het = np.random.default_rng(3).normal(size=300) * (1 + t / 50)
    assert R.breusch_pagan(het, t)[1] < 0.001
    assert R.breusch_pagan(np.random.default_rng(4).normal(size=300), t)[1] > 0.01


def test_acf_properties():
    a = R.acf(ar1(), 10)
    assert a[0] == 1.0 and a[1] > 0.7 and len(a) == 11


def test_residual_diagnostics_and_interpretation():
    d = R.residual_diagnostics(np.arange(200), ar1())
    txt = " ".join(R.interpret(d))
    assert "serially correlated" in txt and f"{d.durbin_watson:.2f}" in txt
    clean = R.residual_diagnostics(np.arange(200), np.random.default_rng(5).normal(size=200))
    assert "No significant residual autocorrelation" in " ".join(R.interpret(clean))
    with pytest.raises(ValueError):
        R.residual_diagnostics(np.arange(5), np.arange(5))


def test_error_tables(bundle):
    e = R.error_over_time(bundle.evaluation.errors, "Drift (baseline)", 10)
    assert e["target_year"].is_monotonic_increasing and e["rolling_mae"].notna().any()
    h = R.error_by_horizon(bundle.evaluation.errors, "Drift (baseline)")
    assert h["horizon"].min() == 1 and h["horizon"].max() == C.MAX_FORECAST_HORIZON


def test_acceleration_false_positive_rate_is_near_nominal_for_linear_data():
    """Measured during development: ~4% (iid noise) and ~8% (AR(1) 0.8) against a nominal 5%."""
    yrs = np.arange(1880, 2024)
    hits = 0
    for seed in range(100):
        y = 0.07 * (yrs - 1880) + np.random.default_rng(seed).normal(0, 0.2, len(yrs))
        hits += X.acceleration_analysis(pd.DataFrame({"Year": yrs, C.SEA_LEVEL_COLUMN: y}))["quadratic"].significant
    assert hits / 100 <= 0.12


def test_acceleration_detected_for_curved_data_with_caveat():
    yrs = np.arange(1880, 2024)
    rng = np.random.default_rng(6)
    curved = pd.DataFrame({"Year": yrs, C.SEA_LEVEL_COLUMN: 0.0005 * (yrs - 1880) ** 2 + rng.normal(0, 0.2, len(yrs))})
    res = X.acceleration_analysis(curved)
    assert res["quadratic"].significant and "not by itself proof of physical acceleration" in " ".join(res["notes"])


def test_sensitivity_tables(bundle, pipeline):
    s = X.start_year_sensitivity(bundle.series)
    assert (s["95% CI low"] < s["Trend (in/decade)"]).all() and len(s) >= 5
    cs = X.calibration_sensitivity_analysis(pipeline.cleaned)
    assert cs["Series"].iloc[-1].startswith("CSIRO only") and len(cs) == 5
    assert cs["Latest level (in)"].iloc[:4].is_monotonic_increasing
    assert len(X.model_spread(bundle.series, 10)) == 6
    ps = X.parameter_sensitivity(bundle.series, 10)
    assert ps.iloc[:, 2].max() - ps.iloc[:, 2].min() > 0
    assert len(X.training_window_sensitivity(bundle.series, "Linear trend")) >= 3
    rev = X.forecast_revisions(bundle.series, "Quadratic trend", 2033)
    assert rev["Revision vs latest (in)"].iloc[0] == 0
    assert X.spread_summary([1, 3, np.nan])["range"] == 2
