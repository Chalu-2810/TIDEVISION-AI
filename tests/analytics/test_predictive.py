"""Phase 7, stage 4: predictive module, extension models, leakage prevention, intervals and exports.

Real project series for pins; SYNTHETIC FIXTURE cases are tiny known-truth signals for isolated checks, never climate data.
"""

from __future__ import annotations

import io
import json
import re

import numpy as np
import pandas as pd
import pytest

from src import config as C
from src.analysis_service import build_bundle
from src.analytics import predictive as P
from src.evaluation.uncertainty import empirical_offsets
from src.models.extensions import HoltLinear, RobustTrend
from src.visualization import charts


@pytest.fixture(scope="module")
def df() -> pd.DataFrame:
    return build_bundle().series


@pytest.fixture(scope="module")
def cmp(df):
    return P.compare_models(df, horizon=10)


# ---- extension models
def test_robust_trend_recovers_exact_line_and_resists_outlier_synthetic_fixture():
    x = np.arange(1900, 1960.0)
    y = 0.1 * (x - 1900) + 2.0
    m = RobustTrend().fit(x, y)
    assert m.slope_ == pytest.approx(0.1) and m.predict([1970])[0] == pytest.approx(0.1 * 70 + 2.0)
    y2 = y.copy()
    y2[-1] += 50
    assert RobustTrend().fit(x, y2).slope_ == pytest.approx(0.1, abs=0.01)  # one wild point barely moves it


def test_holt_exact_on_linear_series_and_fitted_values_use_no_future_synthetic_fixture():
    x = np.arange(1900, 1960.0)
    y = 0.2 * (x - 1900) + 1.0
    m = HoltLinear().fit(x, y)
    assert m.predict([1965])[0] == pytest.approx(0.2 * 65 + 1.0, abs=1e-6)
    noisy = y + np.random.default_rng(0).normal(size=len(y)) * 0.1
    a = HoltLinear._run(noisy, 0.3, 0.2)[2]
    pert = noisy.copy()
    pert[30] += 5.0
    b = HoltLinear._run(pert, 0.3, 0.2)[2]
    assert a[30] == b[30] and a[31] != b[31]  # the fitted value at t cannot depend on y[t]
    with pytest.raises(ValueError):
        HoltLinear().fit(np.array([1900, 1901, 1903] + list(range(1904, 1915)), float), np.arange(14.0))
    with pytest.raises(ValueError):
        RobustTrend().fit([1, 2, 3], [1, 2, 3])


def test_extensions_not_in_accepted_registry():
    from src.models import forecasting as F

    assert RobustTrend.name not in F.available_models() and HoltLinear.name not in F.available_models()
    assert set(P.model_factories()) == set(F.available_models()) | set(P.EXTENSION_NAMES)
    assert set(P.model_factories(False)) == set(F.available_models())


# ---- leakage prevention
def test_nothing_after_train_end_influences_any_output(df):
    base = P.compare_models(df, train_end=2000, horizon=10)
    tampered = df.copy()
    tampered.loc[tampered[C.YEAR_COLUMN] > 2000, C.SEA_LEVEL_COLUMN] += 100.0
    other = P.compare_models(tampered, train_end=2000, horizon=10)
    pd.testing.assert_frame_equal(base.forecasts, other.forecasts)
    pd.testing.assert_frame_equal(base.metrics, other.metrics)
    pd.testing.assert_frame_equal(base.errors, other.errors)
    assert base.selection["selected"] == other.selection["selected"]
    truncated = P.compare_models(df[df[C.YEAR_COLUMN] <= 2000], train_end=2000, horizon=10)
    pd.testing.assert_frame_equal(base.forecasts, truncated.forecasts)
    assert base.errors["target_year"].max() <= 2000


def test_selection_uses_validation_only_and_matches_independent_argmin(cmp):
    m = cmp.metrics
    val = m[(m["phase"] == "validation") & (m["horizon"] == cmp.selection_horizon)]
    assert cmp.selection["selected"] == val.sort_values("RMSE").iloc[0]["model"]
    ph = cmp.errors.groupby("phase")["target_year"].agg(["min", "max"])
    assert ph.loc["validation", "max"] < ph.loc["test", "min"]  # chronological separation
    # tampering with *test* targets cannot change the selection
    e = cmp.errors
    assert (e[e["phase"] == "test"]["target_year"] > int(cmp.split["validation_targets"].split("-")[1])).all()


def test_test_phase_values_cannot_change_selection(df):
    a = P.compare_models(df, horizon=10)
    t = df.copy()
    t.loc[t[C.YEAR_COLUMN] > 2003, C.SEA_LEVEL_COLUMN] += 3.0  # inside the last-20-year test targets only
    b = P.compare_models(t, horizon=10)
    assert a.selection["selected"] == b.selection["selected"] or b.split["validation_targets"] != a.split["validation_targets"]
    assert a.split["validation_targets"] == b.split["validation_targets"] == "1920-2003"


def test_selection_horizon_mapping():
    assert [P.selection_horizon(h) for h in (1, 4, 5, 9, 10, 19, 20, 30)] == [1, 1, 5, 5, 10, 10, 20, 20]


# ---- invalid input and edge cases
@pytest.mark.parametrize("kw", [{"horizon": 0}, {"horizon": 31}, {"horizon": 2.5}, {"level": 0.99}, {"train_start": 2000, "train_end": 1990},
                                {"train_start": 1990, "train_end": 2023}, {"models": ["No such model"]}, {"models": []}])
def test_invalid_inputs_raise_predictive_error(df, kw):
    with pytest.raises(P.PredictiveError):
        P.compare_models(df, **kw)


def test_gap_in_years_rejected_synthetic_fixture(df):
    holed = df[df[C.YEAR_COLUMN] != 1950]
    with pytest.raises(P.PredictiveError):
        P.compare_models(holed)


def test_short_window_reports_insufficient_validation_and_missing_intervals(df):
    c = P.compare_models(df, train_start=1950, train_end=2023, horizon=30)  # 74 years: few backtest errors at long horizons
    assert c.forecasts.iloc[:, 3].isna().any() and any("Fewer than" in w for w in c.warnings)
    assert any("beyond 20 years" in w for w in c.warnings)
    assert c.selection_horizon < 20 and any("not the requested" in w or "selected using" in w for w in c.warnings)  # no validation errors at h=20 here


# ---- forecasts and intervals
def test_forecast_table_shape_years_and_determinism(df, cmp):
    assert cmp.train_end == 2023 and len(cmp.forecasts) == len(cmp.models) * 10
    for _, g in cmp.forecasts.groupby("Model"):
        assert g["Year"].tolist() == list(range(2024, 2034))
    assert cmp.forecasts["Selected by validation"].sum() == 10
    again = P.compare_models(df, horizon=10)
    pd.testing.assert_frame_equal(cmp.forecasts, again.forecasts)
    assert P.compare_models(df, horizon=10, models=["Linear trend"]).models.count("Linear trend") == 1


def test_interval_equals_independent_empirical_quantiles(df, cmp):
    for model, h in (("Drift (baseline)", 5), ("Quadratic trend", 10)):
        e = cmp.errors[(cmp.errors["model"] == model) & (cmp.errors["horizon"] == h) & (cmp.errors["target_year"] <= cmp.train_end)]["error"]
        q_lo, q_hi = empirical_offsets(e.to_numpy(), 0.95)
        row = cmp.forecasts[(cmp.forecasts["Model"] == model) & (cmp.forecasts["Year"] == cmp.train_end + h)].iloc[0]
        assert row.iloc[3] == pytest.approx(row["Forecast (in)"] - q_hi) and row.iloc[4] == pytest.approx(row["Forecast (in)"] - q_lo)
        assert row["Backtest errors used"] == len(e)


def test_interval_width_grows_with_level(df):
    w = {}
    for lv in P.LEVELS:
        f = P.compare_models(df, horizon=5, level=lv, models=["Drift (baseline)"]).forecasts
        f = f[f["Model"] == "Drift (baseline)"]
        w[lv] = float((f.iloc[:, 4] - f.iloc[:, 3]).mean())
    assert w[0.80] < w[0.90] < w[0.95]


def test_metrics_recomputed_from_backtest_errors(cmp):
    row = cmp.metrics[(cmp.metrics["model"] == "Linear trend") & (cmp.metrics["phase"] == "validation") & (cmp.metrics["horizon"] == 10)].iloc[0]
    e = cmp.errors[(cmp.errors["model"] == "Linear trend") & (cmp.errors["phase"] == "validation") & (cmp.errors["horizon"] == 10)]["error"]
    assert row["n"] == len(e) and row["MAE"] == pytest.approx(e.abs().mean()) and row["RMSE"] == pytest.approx(np.sqrt((e**2).mean()))
    assert row["Bias"] == pytest.approx(e.mean())  # forecast - actual
    assert (cmp.metrics[cmp.metrics["is_baseline"]]["RMSE vs best baseline"] >= 1 - 1e-12).all()


def test_validation_table_columns_units_and_errors(cmp):
    t = P.validation_table(cmp)
    assert list(t.columns) == ["Model", "Phase", "Backtest forecasts (n)", "MAE (in)", "RMSE (in)", "MASE", "Bias (in, forecast - actual)",
                               "RMSE / best baseline RMSE"]
    assert set(t["Phase"]) == {"validation", "test"} and len(P.validation_table(cmp, 20)) > 0
    with pytest.raises(P.PredictiveError):
        P.validation_table(cmp, 7)


# ---- diagnostics and sensitivity
def test_residual_summary_and_training_start_sensitivity(df, cmp):
    r = P.residual_summary(df, cmp, "Linear trend")
    assert len(r["residuals"]) == 144 and r["diagnostics"].lag1 > 0.7 and r["n_effective"] < 144
    s = P.training_start_sensitivity(df, "Linear trend", 2023, 10)
    assert s["Training start"].tolist() == [1880, 1920, 1950, 1980] and s["Training years"].tolist() == [144, 104, 74, 44]
    assert s.iloc[:, 2].is_monotonic_increasing  # later training starts imply a steeper line and a higher forecast
    assert P.training_start_sensitivity(df, "Linear trend", 2000, 10, starts=(1980,)).empty
    with pytest.raises(P.PredictiveError):
        P.training_start_sensitivity(df, "nope", 2023, 10)


# ---- exports, immutability, charts
def test_csv_exports_round_trip(cmp):
    for blob, key in ((P.forecast_csv(cmp), "Forecast (in)"), (P.comparison_csv(cmp), "RMSE"), (P.backtest_csv(cmp), "error")):
        back = pd.read_csv(io.BytesIO(blob))
        assert key in back.columns and len(back) > 0
    f = pd.read_csv(io.BytesIO(P.forecast_csv(cmp, ["Drift (baseline)"])))
    assert set(f["Model"]) == {"Drift (baseline)"} and len(f) == 10
    assert len(pd.read_csv(io.BytesIO(P.backtest_csv(cmp)))) == len(cmp.errors)


def test_report_contents_and_determinism(df, cmp):
    prov = {"series": "analytical series (spliced)", "sha256": "3664535a", "origin": "Origin URL: UNKNOWN", "licence": "Licence: UNVERIFIED"}
    md = P.report_markdown(cmp, df, cmp.selection["selected"], provenance=prov)
    for needle in ("3664535a", "UNKNOWN", "UNVERIFIED", "1880-2023", "2024-2033", "95%", "validation", "prediction interval",
                   "not a confidence interval", "Not an official climate projection", "homogeneous", "Limitations", "Drift (baseline)",
                   "MASE", "Bias"):
        assert needle in md, needle
    assert not re.search(r"\bnan\b", md.lower())
    assert md == P.report_markdown(cmp, df, cmp.selection["selected"], provenance=prov)


def test_source_data_not_mutated(df):
    before = df.copy(deep=True)
    P.compare_models(df, horizon=5)
    pd.testing.assert_frame_equal(df, before)


def test_forecast_result_and_chart_specs_json_safe(df, cmp):
    fr = P.forecast_result(cmp, df, "Drift (baseline)")
    assert fr.train_end == 2023 and len(fr.point) == 10 and np.isnan(fr.actual).all()
    hind = P.compare_models(df, train_end=2010, horizon=5)
    assert not np.isnan(P.forecast_result(hind, df, "Drift (baseline)").actual).any()  # held-out actuals available in a hindcast
    for sp in (charts.forecast_chart(df, fr), charts.forecast_comparison_chart(df, cmp.forecasts, 2023, cmp.selection["selected"])):
        json.dumps(sp)
        assert sp["data"] and sp["layout"]["yaxis"]["title"] is not None
    assert sum("selected by validation" in t["name"] for t in charts.forecast_comparison_chart(df, cmp.forecasts, 2023, cmp.selection["selected"])["data"]) == 1
    with pytest.raises(P.PredictiveError):
        P.forecast_result(cmp, df, "nope")
