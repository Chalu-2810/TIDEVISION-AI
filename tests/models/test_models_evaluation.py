import numpy as np
import pandas as pd
import pytest

from src import config as C
from src.evaluation import comparison as K
from src.evaluation import metrics as M
from src.evaluation import uncertainty as U
from src.evaluation.validation import evaluate_models, rolling_origin_errors
from src.models import forecasting as F
from src.models.baselines import Drift, Persistence
from src.models.regression import PolynomialRegression, TunedRidgePolynomial


def line(n=100, slope=0.1, noise=0.0, seed=0, start=1900):
    rng = np.random.default_rng(seed)
    x = np.arange(start, start + n, dtype=float)
    return x, slope * (x - start) + rng.normal(0, noise, n)


# ---- metrics ------------------------------------------------------------
def test_metrics_hand_computed():
    a, p = [1.0, 2.0, 3.0], [2.0, 2.0, 5.0]
    assert M.mae(a, p) == pytest.approx(1.0)
    assert M.rmse(a, p) == pytest.approx(np.sqrt(5 / 3))
    assert M.bias(a, p) == pytest.approx(1.0)
    assert M.r2_score(a, a) == 1.0 and np.isnan(M.r2_score([1, 1, 1], [1, 2, 3]))
    assert M.mase(a, p, 2.0) == pytest.approx(0.5) and np.isnan(M.mase(a, p, 0.0))
    assert M.naive_scale([1, 3, 6]) == pytest.approx(2.5)


def test_mape_guard_zero_values():
    assert np.isnan(M.mape([0.0, 1.0], [1.0, 1.0]))
    assert M.mape([2.0, 4.0], [1.0, 4.0]) == pytest.approx(25.0)
    with pytest.raises(ValueError):
        M.mae([1, 2], [1])


# ---- models ---------------------------------------------------------------
def test_baselines_exact():
    x, y = line(50)
    assert Persistence().fit(x, y).predict([2000, 2001]).tolist() == [y[-1], y[-1]]
    d = Drift().fit(x, y)
    assert d.predict([x[-1] + 5])[0] == pytest.approx(y[-1] + 0.5)


def test_polynomial_recovers_exact_quadratic():
    x = np.arange(1900.0, 2000.0)
    y = 3 + 0.2 * (x - 1950) + 0.003 * (x - 1950) ** 2
    m = PolynomialRegression(2).fit(x, y)
    assert m.predict([2010.0])[0] == pytest.approx(3 + 0.2 * 60 + 0.003 * 3600)
    assert m.rate_at(1950.0) == pytest.approx(0.2)
    assert m.condition_number() < 50  # centred/scaled design is well conditioned


def test_window_uses_only_recent_years():
    x, y = line(100)
    y = y.copy()
    y[:50] += 100  # wild early history
    assert PolynomialRegression(1, window=30).fit(x, y).predict([x[-1] + 1])[0] == pytest.approx(y[-1] + 0.1, abs=1e-6)


def test_ridge_shrinks_and_analytic_interval_refused():
    x, y = line(80, noise=0.1)
    ols, ridge = PolynomialRegression(3).fit(x, y), PolynomialRegression(3, ridge_alpha=10).fit(x, y)
    assert np.abs(ridge.coef_[1:]).sum() < np.abs(ols.coef_[1:]).sum()
    with pytest.raises(ValueError):
        ridge.analytic_interval([2000])


def test_model_input_validation():
    with pytest.raises(ValueError):
        PolynomialRegression(0)
    with pytest.raises(ValueError):
        PolynomialRegression(2).fit([1, 2], [1, 2])
    with pytest.raises(ValueError):
        PolynomialRegression(1).fit([3, 2, 1, 0], [1, 2, 3, 4])
    with pytest.raises(ValueError):
        Drift().fit([1.0], [1.0])
    with pytest.raises(ValueError):
        PolynomialRegression(1).fit(range(10), [np.nan] * 10)


def test_tuned_ridge_does_not_peek_at_future():
    x, y = line(90, noise=0.2)
    y2 = y.copy()
    y2[70:] += 50
    a = TunedRidgePolynomial(3).fit(x[:70], y[:70]).predict([1990.0])
    b = TunedRidgePolynomial(3).fit(x[:70], y2[:70]).predict([1990.0])
    assert a == pytest.approx(b)


# ---- rolling origin: chronology and leakage ------------------------------------
def test_rolling_origin_structure_and_error_sign():
    x, y = line(60)
    e = rolling_origin_errors(x, y, Persistence, min_train=20, max_horizon=3)
    assert (e["target_year"] == e["origin_year"] + e["horizon"]).all()
    assert e["origin_year"].min() == 1919 and e["origin_year"].max() == 1958
    row = e[(e.origin_year == 1930) & (e.horizon == 2)].iloc[0]
    assert row.predicted == pytest.approx(0.1 * 30) and row.actual == pytest.approx(0.1 * 32)
    assert row.error == pytest.approx(row.predicted - row.actual)


def test_no_future_leakage_in_rolling_origin():
    x, y = line(80, noise=0.2, seed=4)
    y_mod = y.copy()
    y_mod[60:] += 25.0  # change data strictly after origin index 59
    f = lambda: PolynomialRegression(2)  # noqa: E731
    a = rolling_origin_errors(x, y, f, min_train=30, max_horizon=3, label="m")
    b = rolling_origin_errors(x, y_mod, f, min_train=30, max_horizon=3, label="m")
    early = a["origin_year"] <= x[59] - 1
    # predictions made at origins before the change must be identical
    pd.testing.assert_series_equal(a[early]["predicted"], b[early]["predicted"])
    assert not a[~early]["predicted"].equals(b[~early]["predicted"])  # later origins do see the change


def test_rolling_origin_requires_annual_consecutive_years():
    with pytest.raises(ValueError):
        rolling_origin_errors([1900, 1902, 1903, 1904, 1905, 1906, 1907], range(7), Persistence, min_train=5)
    x, y = line(30)
    with pytest.raises(ValueError):
        rolling_origin_errors(x, y, Persistence, min_train=29)


def test_evaluate_models_phases_and_split(pipeline):
    df = pipeline.analytical
    ev = evaluate_models(df.Year, df[C.SEA_LEVEL_COLUMN], F.model_factories(), baselines=F.baseline_names(), test_years=20)
    dev_end = 2023 - 20
    assert (ev.errors[ev.errors.phase == "validation"]["target_year"] <= dev_end).all()
    assert (ev.errors[ev.errors.phase == "test"]["target_year"] > dev_end).all()
    assert set(ev.metrics["phase"]) == {"validation", "test"}
    assert ev.split["validation_targets"] == f"1920-{dev_end}" and ev.split["test_targets"] == "2004-2023"
    with pytest.raises(ValueError):
        evaluate_models(df.Year, df[C.SEA_LEVEL_COLUMN], F.model_factories(), baselines=["nope"])
    with pytest.raises(ValueError):
        evaluate_models(df.Year, df[C.SEA_LEVEL_COLUMN], F.model_factories(), baselines=F.baseline_names(), test_years=120)


def test_evaluation_is_reproducible(pipeline):
    df = pipeline.analytical
    run = lambda: evaluate_models(df.Year, df[C.SEA_LEVEL_COLUMN], F.model_factories(), baselines=F.baseline_names()).metrics  # noqa: E731
    pd.testing.assert_frame_equal(run(), run())


def test_linear_model_beats_persistence_on_trending_data_and_selection_says_so():
    x, y = line(120, noise=0.05, seed=9)
    ev = evaluate_models(x, y, F.model_factories(), baselines=F.baseline_names(), test_years=20)
    h10 = ev.metrics[(ev.metrics.horizon == 10) & (ev.metrics.phase == "validation")].set_index("model")
    assert h10.loc["Linear trend", "RMSE"] < h10.loc["Persistence (baseline)", "RMSE"]
    s = K.selection_summary(ev.errors, ev.metrics, ev.baselines, 10)
    assert s["selected"] in F.available_models() and isinstance(s["statement"], str)


def test_no_superiority_claim_when_baseline_is_best_on_real_data(bundle):
    sel = bundle.selection
    if sel["selected"] in bundle.evaluation.baselines:
        assert "baseline" in sel["statement"] and "no candidate" in sel["statement"]


# ---- Diebold-Mariano ---------------------------------------------------------
def test_dm_identical_models_undefined_and_clear_winner_detected():
    e = np.random.default_rng(0).normal(0, 1, 60)
    assert np.isnan(K.diebold_mariano(e, e, 1)["p_value"])
    rng = np.random.default_rng(1)
    good, bad = rng.normal(0, 0.2, 80), rng.normal(0, 1.0, 80)
    r = K.diebold_mariano(bad, good, 1)
    assert r["statistic"] > 0 and r["p_value"] < 0.001
    assert np.isnan(K.diebold_mariano(e[:5], e[:5] * 2, 1)["p_value"])
    with pytest.raises(ValueError):
        K.diebold_mariano(e, e[:-1], 1)


# ---- uncertainty ---------------------------------------------------------------
def test_empirical_interval_offsets_and_minimum_errors():
    err = np.linspace(-1, 1, 101)
    lo, hi = U.empirical_offsets(err, 0.9)
    assert lo == pytest.approx(-0.9) and hi == pytest.approx(0.9)
    with pytest.raises(ValueError):
        U.empirical_offsets(err[:5])
    lower, upper = U.interval_from_errors(10.0, err, 0.9)
    assert lower == pytest.approx(9.1) and upper == pytest.approx(10.9)


def test_empirical_coverage_close_to_nominal_for_stationary_iid_errors():
    x, y = line(200, noise=0.5, seed=11)
    e = rolling_origin_errors(x, y, lambda: PolynomialRegression(1), min_train=40, max_horizon=2, label="L")
    cov = U.backtest_empirical_coverage(e, "L", 1)
    assert cov["n"] > 50 and 0.88 <= cov["coverage"] <= 1.0


def test_ols_interval_overconfident_on_real_data(pipeline):
    df = pipeline.analytical
    cov = U.backtest_ols_coverage(df.Year, df[C.SEA_LEVEL_COLUMN], 10)
    assert cov["coverage"] < 0.80  # documented finding: nominal 95% is not achieved


def test_intervals_use_only_errors_known_at_train_end(bundle):
    df = bundle.series
    errs = bundle.evaluation.errors
    pt = np.array([8.0])
    _, _, n_all = U.intervals_for_horizons(errs, "Drift (baseline)", [1], pt, 2023)
    _, _, n_early = U.intervals_for_horizons(errs, "Drift (baseline)", [1], pt, 1990)
    assert n_early[0] < n_all[0]
    assert len(df) == 144


# ---- forecast API -----------------------------------------------------------------
def test_forecast_validations(pipeline):
    df = pipeline.analytical
    for bad in (0, 31, -1, 2.5):
        with pytest.raises(ValueError):
            F.forecast(df, "Drift (baseline)", bad)
    with pytest.raises(ValueError):
        F.forecast(df, "Nope", 5)
    with pytest.raises(ValueError):
        F.forecast(df, "Drift (baseline)", 5, train_end_year=1900)
    with pytest.raises(ValueError):
        F.forecast(df, "Drift (baseline)", 5, train_end_year=2030)
    with pytest.raises(ValueError):
        F.forecast(df, "Drift (baseline)", 5, level=1.2)


def test_forecast_output_consistent(bundle):
    df = bundle.series
    fc = F.forecast(df, "Quadratic trend", 12, error_table=bundle.evaluation.errors)
    assert fc.years.tolist() == list(range(2024, 2036)) and len(fc.point) == 12
    assert (fc.lower < fc.point).all() or np.isnan(fc.lower).any()
    assert np.isnan(fc.actual).all() and "not a climate projection" in fc.label
    f = fc.to_frame()
    assert {"Forecast (in)", "Label", "Model"} <= set(f.columns)
    assert fc.analytic_lower is not None


def test_hindcast_has_actuals_and_ignores_future(bundle):
    df = bundle.series
    fc = F.forecast(df, "Linear trend", 5, train_end_year=2010, error_table=bundle.evaluation.errors)
    assert not np.isnan(fc.actual).any()
    altered = df.copy()
    altered.loc[altered.Year > 2010, C.SEA_LEVEL_COLUMN] += 100
    fc2 = F.forecast(altered, "Linear trend", 5, train_end_year=2010, error_table=bundle.evaluation.errors)
    assert fc.point == pytest.approx(fc2.point)


def test_long_horizon_warning(bundle):
    fc = F.forecast(bundle.series, "Drift (baseline)", 25, error_table=bundle.evaluation.errors)
    assert any("20 years" in w for w in fc.warnings)


def test_registry():
    assert set(F.baseline_names()) == {"Persistence (baseline)", "Drift (baseline)"}
    with pytest.raises(ValueError):
        F.make_model("zzz")
