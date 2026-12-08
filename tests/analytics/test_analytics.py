import numpy as np
import pandas as pd
import pytest

from src import config as C
from src.analytics import descriptive as D
from src.analytics import insights as I
from src.analytics import statistical as S
from src.analytics import trends as T


def series(slope=0.07, n=100, noise=0.0, seed=1, start=1900):
    rng = np.random.default_rng(seed)
    years = np.arange(start, start + n)
    return pd.DataFrame({"Year": years, C.SEA_LEVEL_COLUMN: slope * (years - start) + rng.normal(0, noise, n)})


def test_descriptive_known_values():
    df = pd.DataFrame({"Year": [2000, 2001, 2002, 2003, 2004], C.SEA_LEVEL_COLUMN: [0.0, 1.0, 2.0, 3.0, 4.0]})
    d = D.describe_series(df)
    assert (d["n"], d["mean"], d["median"], d["min"], d["max"], d["range"], d["iqr"]) == (5, 2.0, 2.0, 0.0, 4.0, 4.0, 2.0)
    assert d["total_change"] == 4.0 and d["mean_annual_change"] == 1.0 and d["min_year"] == 2000


def test_descriptive_input_validation():
    with pytest.raises(ValueError):
        D.describe_series(pd.DataFrame({"Year": [1]}))
    with pytest.raises(ValueError):
        D.describe_series(pd.DataFrame({"Year": [], C.SEA_LEVEL_COLUMN: []}))


def test_pct_change_in_rate_guard():
    assert D.pct_change_in_rate(1.0, 2.0) == 100.0
    assert D.pct_change_in_rate(0.0, 2.0) is None and D.pct_change_in_rate(-1.0, 2.0) is None


def test_decadal_and_rolling():
    df = series(n=35, start=1905)
    dec = D.decadal_summary(df)
    assert dec.loc[dec["Decade"] == 1910, "Years"].iloc[0] == 10
    assert not dec.loc[dec["Decade"] == 1900, "Complete Decade"].iloc[0]
    assert np.isclose(dec["Mean Annual Change (in/yr)"].dropna(), 0.07).all()
    with pytest.raises(ValueError):
        D.rolling_statistics(df, 1)


def test_anomaly_detected():
    df = series(noise=0.02)
    df.loc[50:, C.SEA_LEVEL_COLUMN] += 3.0
    an = D.detect_anomalies(df)
    assert 1950 in an["Year"].tolist()


def test_trend_recovers_slope_and_ci_covers():
    t = S.fit_trend(*series(noise=0.1).T.values)
    assert t.slope == pytest.approx(0.07, abs=0.003)
    assert t.ci_ols[0] < 0.07 < t.ci_ols[1]


def test_exact_line_gives_exact_slope():
    df = series(noise=0.0)
    t = S.fit_trend(df.Year, df[C.SEA_LEVEL_COLUMN])
    assert t.slope == pytest.approx(0.07) and t.r_squared == pytest.approx(1.0)


def test_autocorrelated_noise_makes_conservative_interval_wider():
    rng = np.random.default_rng(3)
    e = np.zeros(120)
    for i in range(1, 120):
        e[i] = 0.9 * e[i - 1] + rng.normal(0, 0.1)
    yrs = np.arange(120)
    t = S.fit_trend(yrs, 0.02 * yrs + e)
    assert t.residual_lag1 > 0.5
    width = lambda ci: ci[1] - ci[0]  # noqa: E731
    assert width(t.ci_conservative) > 1.5 * width(t.ci_ols)
    assert t.n_effective < 40


def test_ols_ci_coverage_for_iid_noise():
    hits = 0
    for seed in range(200):
        d = series(noise=0.3, n=60, seed=seed)
        t = S.fit_trend(d.Year, d[C.SEA_LEVEL_COLUMN])
        hits += t.ci_ols[0] <= 0.07 <= t.ci_ols[1]
    assert 0.90 <= hits / 200 <= 0.99


def test_trend_input_validation():
    with pytest.raises(ValueError):
        S.fit_trend([1, 2, 3], [1, 2, 3])
    with pytest.raises(ValueError):
        S.fit_trend(range(10), [1.0] * 9)
    with pytest.raises(ValueError):
        S.fit_trend([2000.0] * 10, range(10))
    with pytest.raises(ValueError):
        S.fit_trend(range(10), [np.nan] + [1.0] * 9)


def test_constant_series_has_zero_slope_not_significant():
    t = S.fit_trend(range(30), [5.0] * 30)
    assert t.slope == 0 and t.p_ols == 1.0


def test_acceleration_recovered_and_absent_for_linear():
    yrs = np.arange(1900, 2000)
    rng = np.random.default_rng(2)
    quad = 0.0004 * (yrs - 1900) ** 2 + rng.normal(0, 0.05, 100)
    a = S.fit_acceleration(yrs, quad)
    assert a.acceleration == pytest.approx(0.0008, rel=0.05) and a.significant
    lin = S.fit_acceleration(yrs, 0.05 * (yrs - 1900) + rng.normal(0, 0.3, 100))
    assert not lin.significant
    with pytest.raises(ValueError):
        S.fit_acceleration(range(10), range(10))


def test_compare_trends_detects_change():
    a = S.fit_trend(*series(slope=0.03, noise=0.05, n=60).T.values)
    b = S.fit_trend(*series(slope=0.10, noise=0.05, n=60, start=1960).T.values)
    assert S.compare_trends(a, b)["p_value"] < 0.001


def test_theil_sen_robust_to_outlier():
    df = series(noise=0.01)
    df.loc[10, C.SEA_LEVEL_COLUMN] = 50
    assert S.theil_sen(df.Year, df[C.SEA_LEVEL_COLUMN])["slope"] == pytest.approx(0.07, abs=0.002)


def test_source_agreement_real(real_raw):
    a = S.source_agreement(real_raw)
    assert a["n_overlap"] == 21 and a["level_correlation"] > 0.95 and a["change_correlation"] < a["level_correlation"]
    with pytest.raises(ValueError):
        S.source_agreement(real_raw.assign(**{C.NOAA_COLUMN: np.nan}))


def test_period_table_and_rolling_trend(pipeline):
    tab = T.standard_period_table(pipeline.analytical)
    assert tab.iloc[0]["Period"] == "Full record" and (tab["95% CI low"] < tab["Trend (in/decade)"]).all()
    rt = T.rolling_trend(pipeline.analytical, 30)
    assert rt["Trend (in/decade)"].iloc[-1] > rt["Trend (in/decade)"].iloc[0]
    with pytest.raises(ValueError):
        T.rolling_trend(pipeline.analytical, 5)
    with pytest.raises(ValueError):
        T.recent_vs_earlier(pipeline.analytical, split_year=1885)


# ---- insights are data-driven, never hard-coded -------------------------
def test_insights_follow_the_data():
    rising = I.generate_insights(series(slope=0.07, noise=0.05))
    falling = I.generate_insights(series(slope=-0.07, noise=0.05))
    flat = I.generate_insights(series(slope=0.0, noise=0.2))
    assert "positive (rising)" in rising[0].text and "negative (falling)" in falling[0].text
    assert "not statistically distinguishable" in flat[0].text
    assert rising[0].text != falling[0].text


def test_insights_never_claim_acceleration_unconditionally():
    for ins in I.generate_insights(series(slope=0.03, noise=0.05)):
        assert "true rise is accelerating" not in ins.text


def test_insight_evidence_matches_text(pipeline):
    first = I.generate_insights(pipeline.analytical)[0]
    assert f"{first.evidence['slope_per_decade']:+.2f}" in first.text


def test_selection_baseline_message_propagates():
    sel = {"statement": "The lowest validation RMSE belongs to a baseline (Drift).", "selected": "Drift"}
    out = I.generate_insights(series(noise=0.05), selection=sel)
    assert out[-1].level == "caution"
