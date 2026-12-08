"""Phase 7, stage 3: Climate Analytics Laboratory (pure analytics).

Real project series for reproducibility pins; cases marked SYNTHETIC FIXTURE are generated, seeded, known-truth signals used
only to check that a method recovers what was put in. They are never presented as climate observations.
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
from src.analytics import laboratory as L
from src.analytics import statistical as S
from src.visualization import charts


@pytest.fixture(scope="module")
def df() -> pd.DataFrame:
    return build_bundle().series


def _frame(years, values) -> pd.DataFrame:
    """SYNTHETIC FIXTURE (not data)."""
    return pd.DataFrame({C.YEAR_COLUMN: years, C.SEA_LEVEL_COLUMN: values, C.SOURCE_COLUMN: C.SOURCE_CSIRO})


def _ar1(n, phi, seed=1):
    rng = np.random.default_rng(seed)
    e = rng.normal(size=n)
    x = np.zeros(n)
    for i in range(1, n):
        x[i] = phi * x[i - 1] + e[i]
    return x


# ---- PACF
def test_pacf_matches_yule_walker_solution_synthetic_fixture():
    from scipy.linalg import toeplitz

    from src.diagnostics.residuals import acf

    x = _ar1(400, 0.7)
    p = L.pacf(x, 6)
    r = acf(x, 6)
    for k in range(1, 7):
        phi = np.linalg.solve(toeplitz(r[:k]), r[1:k + 1])
        assert p[k] == pytest.approx(phi[-1], abs=1e-9)
    assert p[1] == pytest.approx(r[1]) and p[0] == 1.0
    big = L.pacf(_ar1(6000, 0.7, seed=4), 4)  # long sample: AR(1) has PACF phi at lag 1 and ~0 beyond
    assert big[1] == pytest.approx(0.7, abs=0.05) and all(abs(v) < 0.05 for v in big[2:])


def test_pacf_rejects_too_short_series():
    with pytest.raises(L.LabError):
        L.pacf([1.0, 2.0, 3.0], 5)


# ---- diagnostics
def test_diagnostics_real_data_find_strong_autocorrelation(df):
    r = L.diagnostic_suite(df, 1880, 2023)
    d = r["diagnostics"]
    assert r["n"] == 144 and d.ljung_box_p < 0.001 and d.durbin_watson < 0.5 and d.lag1 > 0.7
    assert r["pacf"][1] == pytest.approx(r["acf"][1]) and r["white_noise_band"] == pytest.approx(1.96 / 12)
    assert len(r["findings"]) >= 3 and any("serially correlated" in f for f in r["findings"])
    resid = r["residuals"]
    z = r["years"] - r["years"].mean()
    assert resid.mean() == pytest.approx(0, abs=1e-9) and abs(resid @ z) < 1e-6  # OLS residuals orthogonal to regressors


def test_diagnostics_white_noise_not_flagged_synthetic_fixture():
    x = np.arange(1900, 2000)
    r = L.diagnostic_suite(_frame(x, 0.02 * (x - 1900) + np.random.default_rng(3).normal(size=100) * 0.3), 1900, 1999)
    assert r["diagnostics"].ljung_box_p > 0.05 and 1.5 < r["diagnostics"].durbin_watson < 2.5


def test_diagnostics_invalid_inputs(df):
    for args in ((2000, 2010), (2000, 1990)):
        with pytest.raises(L.LabError):
            L.diagnostic_suite(df, *args)
    with pytest.raises(L.LabError):
        L.diagnostic_suite(df, 1900, 2000, lags=0)
    with pytest.raises(L.LabError):
        L.diagnostic_suite(df, 1700, 1800)  # empty period


# ---- inference comparison
def test_inference_comparison_real_data_orders_intervals(df):
    t = L.inference_comparison(df, 1880, 2023, n_boot=500)
    assert list(t.columns) == L.INFERENCE_COLUMNS and len(t) == 6
    width = (t["95% CI high"] - t["95% CI low"]).to_numpy()
    classical, hac, ar1, cons, ts, boot = width
    assert classical < hac < ar1 and cons == pytest.approx(max(hac, ar1)) and classical < boot
    ref = S.fit_trend(df[C.YEAR_COLUMN], df[C.SEA_LEVEL_COLUMN])
    assert t["Slope (in/decade)"].iloc[:4].to_numpy() == pytest.approx(ref.slope_per_decade)
    assert t["Slope (in/decade)"].iloc[0] > 0 and pd.isna(t["p-value"].iloc[4])  # Theil-Sen reports no p
    assert t.attrs["period"] == (1880, 2023)


def test_inference_is_deterministic_and_seed_sensitive(df):
    a = L.inference_comparison(df, 1900, 2023, n_boot=300, seed=7)
    b = L.inference_comparison(df, 1900, 2023, n_boot=300, seed=7)
    c = L.inference_comparison(df, 1900, 2023, n_boot=300, seed=8)
    pd.testing.assert_frame_equal(a, b)
    assert a["95% CI low"].iloc[5] != c["95% CI low"].iloc[5]
    with pytest.raises(L.LabError):
        L.inference_comparison(df, 2010, 2015)


# ---- change point
def test_changepoint_recovers_known_break_synthetic_fixture():
    x = np.arange(1900, 2020)
    y = 0.01 * (x - 1900) + 0.06 * np.maximum(0, x - 1970) + np.random.default_rng(5).normal(size=len(x)) * 0.1
    cp = L.changepoint_scan(_frame(x, y), 1900, 2019, n_boot=200)
    assert abs(cp["break_year"] - 1970) <= 3 and cp["p_bootstrap"] < 0.05 and cp["bic_prefers_break"]
    assert cp["slope_before_per_decade"] == pytest.approx(0.1, abs=0.05) and cp["slope_after_per_decade"] == pytest.approx(0.7, abs=0.1)
    assert cp["slope_change_per_decade"] == pytest.approx(cp["slope_after_per_decade"] - cp["slope_before_per_decade"])


def test_changepoint_does_not_reject_straight_line_synthetic_fixture():
    x = np.arange(1900, 2020)
    y = 0.02 * (x - 1900) + np.random.default_rng(11).normal(size=len(x)) * 0.2
    cp = L.changepoint_scan(_frame(x, y), 1900, 2019, n_boot=200)
    assert cp["p_bootstrap"] > 0.05


def test_changepoint_real_data_is_deterministic_and_flagged_exploratory(df):
    a = L.changepoint_scan(df, 1880, 2023, n_boot=200)
    b = L.changepoint_scan(df, 1880, 2023, n_boot=200)
    assert a["break_year"] == b["break_year"] and a["p_bootstrap"] == b["p_bootstrap"] and a["sup_f"] == b["sup_f"]
    assert 1960 <= a["break_year"] <= 2005  # regression pin of the current computation on the shipped data (1990 at time of writing)
    assert a["slope_after_per_decade"] > a["slope_before_per_decade"] > 0
    assert "Exploratory" in a["note"] and "not proof" in a["note"]
    assert len(a["profile"]) == a["candidates"] and a["profile"]["F"].idxmax() == (a["profile"]["Candidate year"] == a["break_year"]).idxmax()


@pytest.mark.parametrize("kw", [{"trim": 0.01}, {"trim": 0.5}, {"n_boot": 10}, {"block_length": 0}])
def test_changepoint_invalid_parameters(df, kw):
    with pytest.raises(L.LabError):
        L.changepoint_scan(df, 1880, 2023, **kw)


def test_changepoint_short_sample_rejected(df):
    with pytest.raises(L.LabError):
        L.changepoint_scan(df, 2000, 2023)


# ---- acceleration sensitivity
def test_acceleration_recovers_known_quadratic_synthetic_fixture():
    x = np.arange(1900, 2000)
    z = x - x.mean()
    y = 0.5 + 0.02 * z + 0.0004 * z**2 + np.random.default_rng(2).normal(size=100) * 0.02
    g = L.acceleration_sensitivity(_frame(x, y), [1900], [1999])
    assert len(g) == 1 and g["Acceleration (in/yr^2)"].iloc[0] == pytest.approx(0.0008, rel=0.2)
    assert g["95% CI low"].iloc[0] < 0.0008 < g["95% CI high"].iloc[0]


def test_acceleration_grid_real_data_skips_short_windows_and_summarises(df):
    g = L.acceleration_sensitivity(df, [1880, 1950, 2000], [1990, 2023])
    assert set(zip(g["Start year"], g["End year"], strict=True)) == {(1880, 1990), (1880, 2023), (1950, 1990), (1950, 2023)}  # 2000 starts and the inverted window are < 30 years
    assert list(g.columns) == L.ACCEL_COLUMNS
    s = L.acceleration_summary(g)
    assert s["n_windows"] == 4 and 0 <= s["share_significant"] <= 1 and "not by itself evidence of physical acceleration" in s["text"]
    assert L.acceleration_summary(g.iloc[0:0])["n_windows"] == 0
    with pytest.raises(L.LabError):
        L.acceleration_sensitivity(df, [], [2023])


def test_end_year_sensitivity(df):
    t = L.end_year_sensitivity(df, 1950, [1980, 2000, 2023, 1955])
    assert t["End year"].tolist() == [1980, 2000, 2023] and (t["95% CI low"] < t["Trend (in/decade)"]).all()


# ---- outputs, immutability, charts
def test_source_data_not_mutated(df):
    before = df.copy(deep=True)
    L.diagnostic_suite(df, 1900, 2023)
    L.inference_comparison(df, 1900, 2023, n_boot=100)
    L.changepoint_scan(df, 1900, 2023, n_boot=60)
    L.acceleration_sensitivity(df, [1900], [2023])
    pd.testing.assert_frame_equal(df, before)


def test_report_contains_parameters_provenance_units_and_limits(df):
    diag, inf = L.diagnostic_suite(df, 1900, 2023), L.inference_comparison(df, 1900, 2023, n_boot=200)
    cp = L.changepoint_scan(df, 1900, 2023, n_boot=100)
    gs = L.acceleration_summary(L.acceleration_sensitivity(df, [1900], [2023]))
    prov = {"series": "analytical series (spliced)", "sha256": "3664535a", "origin": "Origin URL: UNKNOWN", "licence": "Licence: UNVERIFIED"}
    md = L.lab_report_markdown(start=1900, end=2023, params={"random seed": C.RANDOM_SEED, "bootstrap draws": 200}, diag=diag,
                               inference=inf, change=cp, accel_summary=gs, provenance=prov)
    for needle in ("1900-2023", "inches", "in/decade", "random seed: 42", "3664535a", "UNKNOWN", "UNVERIFIED", "Limitations",
                   "not proof", "official projection", "homogeneous", "Residual diagnostics", "Change-point"):
        assert needle in md, needle
    assert not re.search(r"\bnan\b", md.lower())
    md2 = L.lab_report_markdown(start=1900, end=2023, params={"random seed": C.RANDOM_SEED, "bootstrap draws": 200}, diag=diag,
                                inference=inf, change=cp, accel_summary=gs, provenance=prov)
    assert md == md2  # deterministic


def test_results_csv_round_trip(df):
    inf = L.inference_comparison(df, 1900, 2023, n_boot=100)
    back = pd.read_csv(io.BytesIO(L.results_csv(inf)))
    assert list(back.columns) == L.INFERENCE_COLUMNS and back.shape == inf.shape
    assert back["Slope (in/decade)"].to_numpy() == pytest.approx(inf["Slope (in/decade)"].to_numpy())
    assert back["p-value"].isna().sum() == 1  # Theil-Sen p stays an empty cell, not zero


def test_lab_chart_specs_json_safe(df):
    diag = L.diagnostic_suite(df, 1880, 2023)
    cp = L.changepoint_scan(df, 1880, 2023, n_boot=60)
    g = L.acceleration_sensitivity(df, [1880, 1920], [2000, 2023])
    for sp in (charts.pacf_chart(diag["pacf"], diag["n"]), charts.changepoint_chart(df, cp), charts.changepoint_profile_chart(cp),
               charts.acceleration_grid_chart(g)):
        json.dumps(sp)
        assert sp["data"] and sp["layout"]["yaxis"]["title"] is not None
    sh = charts.changepoint_chart(df, cp)["layout"]["shapes"][0]
    assert sh["x0"] == sh["x1"] == cp["break_year"]


def test_sup_f_equals_independent_nested_model_f_test(df):
    """Recompute F at the reported break with plain least squares (independent of the module's projection code)."""
    cp = L.changepoint_scan(df, 1880, 2023, n_boot=50)
    x = df[C.YEAR_COLUMN].to_numpy(float)
    y = df[C.SEA_LEVEL_COLUMN].to_numpy(float)
    X0 = np.column_stack([np.ones_like(x), x])
    X1 = np.column_stack([X0, np.maximum(0, x - cp["break_year"])])
    rss = lambda X: float(np.sum((y - X @ np.linalg.lstsq(X, y, rcond=None)[0]) ** 2))  # noqa: E731
    f = (rss(X0) - rss(X1)) / (rss(X1) / (len(y) - 3))
    assert cp["sup_f"] == pytest.approx(f, rel=1e-6)
    assert cp["rss_break"] == pytest.approx(rss(X1), rel=1e-9) and cp["rss_line"] == pytest.approx(rss(X0), rel=1e-9)
