"""Phase 7, stage 2: pure Historical Explorer analytics, tested on the real project series.

Cases marked SYNTHETIC FIXTURE build tiny hand-made frames to isolate an edge case; they are never analytical data.
"""

from __future__ import annotations

import io

import numpy as np
import pandas as pd
import pytest

from src import config as C
from src.analysis_service import build_bundle
from src.analytics import explorer as X
from src.visualization import charts


@pytest.fixture(scope="module")
def series() -> pd.DataFrame:
    return build_bundle().series


def _synthetic(years, values, source=C.SOURCE_CSIRO) -> pd.DataFrame:
    """SYNTHETIC FIXTURE (not data): exact arithmetic for edge cases."""
    return pd.DataFrame({C.YEAR_COLUMN: list(years), C.SEA_LEVEL_COLUMN: list(values), C.SOURCE_COLUMN: source})


# ---- 1/2/3 range filtering, invalid ranges, empty periods
def test_select_period_is_inclusive_sorted_and_a_copy(series):
    before = series.copy(deep=True)
    sel = X.select_period(series.sample(frac=1, random_state=1), 1990, 2000)
    assert sel[C.YEAR_COLUMN].tolist() == list(range(1990, 2001))
    pd.testing.assert_frame_equal(series, before)  # 11 source immutability
    sel.loc[:, C.SEA_LEVEL_COLUMN] = 0.0
    pd.testing.assert_frame_equal(series, before)


def test_normalise_range_clamps_with_notes_and_rejects_bad_input():
    assert X.normalise_range(1800, 1900, 1880, 2023)[:2] == (1880, 1900)
    assert len(X.normalise_range(1800, 3000, 1880, 2023)[2]) == 2
    for bad in ((2000, 1990), (1700, 1800), (2030, 2040)):
        with pytest.raises(X.ExplorerError):
            X.normalise_range(*bad, 1880, 2023)
    with pytest.raises(X.ExplorerError):
        X.normalise_range("abc", 2000, 1880, 2023)


def test_empty_period_and_views(series):
    assert X.select_period(series, 1700, 1800).empty
    with pytest.raises(X.ExplorerError):
        X.select_period(series, 2000, 1990)
    obs, proc = X.apply_view(series, X.VIEW_OBSERVED), X.apply_view(series, X.VIEW_PROCESSED)
    assert set(obs[C.SOURCE_COLUMN]) == {C.SOURCE_CSIRO} and set(proc[C.SOURCE_COLUMN]) == {C.SOURCE_NOAA_CALIBRATED}
    assert len(obs) + len(proc) == len(series) and X.apply_view(series, X.VIEW_FULL).equals(series)
    with pytest.raises(X.ExplorerError):
        X.apply_view(series, "nonsense")
    with pytest.raises(X.ExplorerError):
        X.period_stats(X.select_period(series, 2000, 2000))


# ---- 4 KPI calculations against independent numpy
def test_period_stats_match_independent_calculation(series):
    sel = X.select_period(series, 1950, 2000)
    v, y = sel[C.SEA_LEVEL_COLUMN].to_numpy(), sel[C.YEAR_COLUMN].to_numpy()
    s = X.period_stats(sel)
    assert (s.start_year, s.end_year, s.n) == (1950, 2000, 51)
    assert s.first_value == v[0] and s.last_value == v[-1]
    assert s.net_change == pytest.approx(v[-1] - v[0]) and s.mean == pytest.approx(v.mean())
    assert s.std == pytest.approx(v.std(ddof=1)) and s.minimum == v.min() and s.maximum == v.max()
    assert s.minimum_year == y[v.argmin()] and s.maximum_year == y[v.argmax()]
    assert s.mean_annual_change == pytest.approx(np.diff(v).mean()) == pytest.approx((v[-1] - v[0]) / 50)


def test_kpis_recalculate_when_range_changes(series):
    from src.visualization.dashboard_components import explorer_kpis

    a = explorer_kpis(X.period_stats(X.select_period(series, 1880, 1950)), view_label="x")
    b = explorer_kpis(X.period_stats(X.select_period(series, 1951, 2023)), view_label="x")
    assert [k["label"] for k in a] == [k["label"] for k in b] and len(a) == 8
    assert all(k["period"] and k["definition"] for k in a)
    assert "1880-1950" in a[0]["period"] and "1951-2023" in b[0]["period"]
    assert [k["value"] for k in a] != [k["value"] for k in b]
    assert all(("in" in k["value"]) for k in a)  # unit on every metric


# ---- 5 missing values
def test_missing_values_synthetic_fixture():
    df = _synthetic([2000, 2001, 2002, 2003, 2004], [1.0, np.nan, 3.0, 4.0, 5.0])
    t = X.explorer_table(df)
    assert pd.isna(t["Annual change (in)"].iloc[0]) and pd.isna(t["Sea level (in)"].iloc[1])
    csv = X.to_csv_bytes(t).decode()
    assert "2001,," in csv and "nan" not in csv.lower()  # empty cell, never filled or text 'nan'


# ---- 6 rolling averages
def test_rolling_mean_exact_and_edges_are_empty_synthetic_fixture():
    df = _synthetic(range(2000, 2009), [0, 1, 2, 3, 4, 5, 6, 7, 8])
    r = X.rolling_mean(df, 3)
    assert r.isna().tolist() == [True] + [False] * 7 + [True]
    assert r.iloc[1:-1].tolist() == [1, 2, 3, 4, 5, 6, 7]
    assert r.notna().sum() == len(df) - 2  # no new observations
    for bad in (2, 4, 1, 3.5, 99):
        with pytest.raises(X.ExplorerError):
            X.rolling_mean(df, bad)


def test_rolling_mean_real_data_equals_manual_window(series):
    sel = X.select_period(series, 1900, 2000)
    r = X.rolling_mean(sel, 11)
    i = 40
    assert r.iloc[i] == pytest.approx(sel[C.SEA_LEVEL_COLUMN].iloc[i - 5:i + 6].mean())
    assert r.isna().sum() == 10


# ---- 7/8 decades
def test_decadal_table_real_data_complete_and_partial(series):
    t = X.decadal_table(series)
    assert list(t.columns) == X.DECADE_COLUMNS
    assert t["Decade"].iloc[0] == "1880s" and t["Decade"].iloc[-1] == "2020s"
    assert t["Years in selection"].sum() == len(series)
    last = t.iloc[-1]
    assert not last["Complete decade"] and last["Years in selection"] == 4 and "partial" in last["Coverage"]
    assert pd.isna(last["Change in mean vs previous decade (in)"])  # no change computed from a partial decade
    d1990 = series[(series[C.YEAR_COLUMN] // 10) == 199][C.SEA_LEVEL_COLUMN]
    row = t[t["Decade"] == "1990s"].iloc[0]
    assert row["Mean level (in)"] == pytest.approx(d1990.mean()) and row["Min (in)"] == d1990.min() and row["Max (in)"] == d1990.max()
    prev = t[t["Decade"] == "1980s"].iloc[0]["Mean level (in)"]
    assert row["Change in mean vs previous decade (in)"] == pytest.approx(row["Mean level (in)"] - prev)


def test_selection_creates_partial_edge_decades():
    sel = _synthetic(range(1995, 2016), np.arange(21, dtype=float))  # SYNTHETIC FIXTURE: 1990s(5) 2000s(10) 2010s(6)
    t = X.decadal_table(sel)
    assert t["Complete decade"].tolist() == [False, True, False]
    assert t["Years in selection"].tolist() == [5, 10, 6]
    assert t["Change in mean vs previous decade (in)"].isna().all()  # neighbours of a partial decade are never differenced
    assert X.decadal_table(sel.iloc[0:0]).empty


# ---- 9 comparisons
def test_compare_periods_real_data(series):
    c = X.compare_periods(series, (1880, 1949), (1950, 2023))
    a, b = X.select_period(series, 1880, 1949), X.select_period(series, 1950, 2023)
    assert (c["a"]["n"], c["b"]["n"]) == (len(a), len(b))
    assert c["difference_of_means"] == pytest.approx(b[C.SEA_LEVEL_COLUMN].mean() - a[C.SEA_LEVEL_COLUMN].mean())
    assert c["pct_difference_of_means"] is None and "baseline" in c["pct_reason"]
    assert c["rate_b"] > c["rate_a"] and c["rate_test"]["p_value"] < 0.05
    assert "do not establish a cause" in c["interpretation"]


@pytest.mark.parametrize("a,b", [((1880, 1960), (1950, 2023)), ((1900, 1950), (1950, 2000)), ((1900, 2000), (1930, 1940)),
                                 ((1950, 1900), (1960, 2000)), ((1880, 1890), (1700, 1750))])
def test_compare_periods_rejects_invalid_windows(series, a, b):
    with pytest.raises(X.ExplorerError):
        X.compare_periods(series, a, b)


def test_compare_short_periods_has_no_rate_synthetic_fixture():
    df = _synthetic(range(2000, 2012), np.arange(12, dtype=float))
    c = X.compare_periods(df, (2000, 2003), (2008, 2011))
    assert c["rate_difference"] is None and c["difference_of_means"] == pytest.approx(8.0)
    assert "at least 8 years" in c["interpretation"]


# ---- 10 annual changes / outliers
def test_annual_changes_and_outliers_not_removed(series):
    sel = X.select_period(series, 1880, 2023)
    out = X.annual_change_outliers(sel)
    assert set(out[C.YEAR_COLUMN]) == {1882, 1884}
    assert len(sel) == len(series)  # flagging never drops rows
    tab = X.explorer_table(sel)
    assert tab["Annual change (in)"].iloc[1:].to_numpy() == pytest.approx(np.diff(sel[C.SEA_LEVEL_COLUMN].to_numpy()))
    assert X.annual_change_outliers(sel.head(4)).empty


# ---- 12 table + CSV round trip
def test_csv_round_trip_matches_selection(series):
    sel = X.select_period(series, 1990, 2023)
    t = X.explorer_table(sel, 5)
    assert list(t.columns) == ["Year", "Sea level (in)", "Data source", "Series type", "Annual change (in)", "5-yr rolling mean (in)"]
    back = pd.read_csv(io.BytesIO(X.to_csv_bytes(t)))
    assert back.shape == t.shape and list(back.columns) == list(t.columns)
    assert back["Year"].tolist() == sel[C.YEAR_COLUMN].tolist()
    assert back["Sea level (in)"].to_numpy() == pytest.approx(sel[C.SEA_LEVEL_COLUMN].to_numpy())
    assert back["Year"].is_monotonic_increasing and back["Annual change (in)"].isna().sum() == 1
    assert back["5-yr rolling mean (in)"].isna().sum() == 4
    assert X.csv_filename(1990, 2023, "full") == "tidevision_sea_level_full_1990-2023.csv"
    assert not any(c.startswith("_") for c in t.columns)


# ---- 13 trend
def test_trend_summary_reuses_project_estimator(series):
    from src.analytics import statistical as S

    sel = X.select_period(series, 1970, 2023)
    ts = X.trend_summary(sel)
    ref = S.fit_trend(sel[C.YEAR_COLUMN], sel[C.SEA_LEVEL_COLUMN])
    assert ts["slope_per_decade"] == ref.slope_per_decade and (ts["ci_low"], ts["ci_high"]) == ref.ci_conservative_per_decade
    assert ts["ci_low"] < ts["slope_per_decade"] < ts["ci_high"] and ts["n_effective"] <= ts["n"]
    assert ts["p_conservative"] >= ts["p_ols"] and "autocorrelated" in ts["limits"] and "HAC" in ts["method"]
    assert X.trend_summary(sel.head(X.MIN_TREND_YEARS - 1)) is None
    assert X.has_enough_for_trend(8) and not X.has_enough_for_trend(7)


# ---- 14 chart specifications
def test_chart_specs_are_json_safe_and_labelled(series):
    import json

    sel = X.select_period(series, 1950, 2023)
    out = X.annual_change_outliers(series)
    specs = {
        "decadal": charts.decadal_levels_chart(X.decadal_table(sel)),
        "change": charts.annual_change_explorer_chart(sel, out, 5),
        "compare": charts.period_comparison_chart(X.compare_periods(series, (1880, 1949), (1950, 2023))),
        "history": charts.history_chart(sel, rolling_window=11, show_trend=True, mark_source_transition=True),
    }
    for name, sp in specs.items():
        json.dumps(sp)  # NaN/numpy would raise or produce invalid JSON
        assert sp["data"] and sp["layout"]["yaxis"]["title"] is not None, name
    d = specs["decadal"]["data"][0]
    assert d["x"][-1].endswith("(partial)") and d["marker"]["color"][-1] != d["marker"]["color"][0]
    assert any("outlier" in t["name"].lower() for t in charts.annual_change_explorer_chart(series, out)["data"])
    assert not any("outlier" in t["name"].lower() for t in charts.annual_change_explorer_chart(sel, out.iloc[0:0])["data"])
    assert specs["history"]["layout"]["annotations"]  # source transition annotated within 1950-2023


def test_history_chart_without_rolling_or_trend(series):
    sp = charts.history_chart(X.select_period(series, 1990, 2023), rolling_window=0, show_trend=False)
    assert [t["name"] for t in sp["data"]] == [C.SOURCE_CSIRO, C.SOURCE_NOAA_CALIBRATED]
