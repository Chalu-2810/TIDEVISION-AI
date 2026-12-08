"""Sensitivity of trends, acceleration and forecasts to analyst choices."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src import config as C
from src.analytics import statistical as S
from src.analytics import trends as T
from src.data.calibration import calibrate
from src.data.errors import CalibrationError
from src.data.transformation import SERIES_CSIRO_ONLY, SERIES_SPLICED, build_analytical_series
from src.models.forecasting import available_models, make_model
from src.models.regression import PolynomialRegression


def start_year_sensitivity(df: pd.DataFrame, starts: list[int] | None = None, min_years: int = 30) -> pd.DataFrame:
    """Linear trend through the end of the record for different start years."""
    last = int(df[C.YEAR_COLUMN].max())
    first = int(df[C.YEAR_COLUMN].min())
    starts = starts or list(range(first, last - min_years + 1, 10))
    rows = []
    for s in starts:
        if last - s + 1 < min_years:
            continue
        t = T.trend_for_period(df, s, last)
        lo, hi = t.ci_conservative_per_decade
        rows.append({"Start year": s, "Years": t.n, "Trend (in/decade)": t.slope_per_decade,
                     "95% CI low": lo, "95% CI high": hi})
    return pd.DataFrame(rows)


def acceleration_analysis(df: pd.DataFrame, starts: list[int] | None = None) -> dict:
    """Quadratic-term analysis with sensitivity to the start year and an interpretation derived from it."""
    last = int(df[C.YEAR_COLUMN].max())
    first = int(df[C.YEAR_COLUMN].min())
    quad = S.fit_acceleration(df[C.YEAR_COLUMN], df[C.SEA_LEVEL_COLUMN])
    starts = starts or list(range(first, last - 59, 10))
    rows = []
    for s in starts:
        part = df[df[C.YEAR_COLUMN] >= s]
        if len(part) < 40:
            continue
        a = S.fit_acceleration(part[C.YEAR_COLUMN], part[C.SEA_LEVEL_COLUMN])
        rows.append({"Start year": s, "Years": a.n, "Acceleration (in/yr^2)": a.acceleration,
                     "95% CI low": a.ci_conservative[0], "95% CI high": a.ci_conservative[1],
                     "p (conservative)": a.p_conservative, "Significant": a.significant})
    table = pd.DataFrame(rows)
    mid = (first + last) // 2
    halves = T.recent_vs_earlier(df, split_year=mid)
    n_pos = int((table["Acceleration (in/yr^2)"] > 0).sum()) if len(table) else 0
    n_sig = int(table["Significant"].sum()) if len(table) else 0
    notes = [
        f"A quadratic term fitted to {first}-{last} implies a rate that grows by {quad.acceleration * 100:+.3f} in/decade each decade "
        f"(fitted rate {quad.rate_at_start * 10:.2f} -> {quad.rate_at_end * 10:.2f} in/decade across the record; conservative 95% CI "
        f"{quad.ci_conservative[0] * 100:+.3f} to {quad.ci_conservative[1] * 100:+.3f}); it is "
        f"{'statistically distinguishable from zero' if quad.significant else 'not statistically distinguishable from zero'} "
        f"(p = {quad.p_conservative:.2g}).",
        f"Splitting at {mid}: trend {halves['earlier'].slope_per_decade:.2f} -> {halves['recent'].slope_per_decade:.2f} in/decade "
        f"(difference z = {halves['comparison']['z']:.1f}).",
        f"Across {len(table)} alternative start years the estimated acceleration is positive in {n_pos} and "
        f"significant in {n_sig}.",
        "This is evidence about the *shape of this statistical record*. Curvature of a fitted polynomial is not by itself "
        "proof of physical acceleration, and the CSIRO-to-NOAA splice, serial correlation and the short altimetry era all "
        "limit what can be concluded.",
    ]
    return {"quadratic": quad, "halves": halves, "start_sensitivity": table, "notes": notes}


def calibration_sensitivity_analysis(cleaned_raw: pd.DataFrame, model: str = "Drift (baseline)", horizon: int = 10,
                                     windows: tuple[int | None, ...] = (None, 15, 10, 5)) -> pd.DataFrame:
    """Re-run the splice under alternative overlap windows (and CSIRO-only) and compare headline results."""
    rows = []
    for w in windows:
        try:
            cal = calibrate(cleaned_raw, window_years=w)
        except CalibrationError:
            continue
        series = build_analytical_series(cleaned_raw, cal, series=SERIES_SPLICED)
        rows.append(_headline(series, f"Spliced: {'all overlap years' if w is None else f'last {w} overlap years'}",
                              cal.offset, model, horizon))
    csiro = build_analytical_series(cleaned_raw, None, series=SERIES_CSIRO_ONLY)
    rows.append(_headline(csiro, "CSIRO only (no calibration, ends 2013)", float("nan"), model, horizon))
    return pd.DataFrame(rows)


def _headline(series: pd.DataFrame, label: str, offset: float, model: str, horizon: int) -> dict:
    last = int(series[C.YEAR_COLUMN].max())
    full = S.fit_trend(series[C.YEAR_COLUMN], series[C.SEA_LEVEL_COLUMN])
    out = {"Series": label, "Offset (in)": offset, "Last year": last,
           "Latest level (in)": float(series[C.SEA_LEVEL_COLUMN].iloc[-1]),
           "Full-record trend (in/decade)": full.slope_per_decade}
    if last - C.RECENT_START_YEAR >= 12:
        out["Trend since 2000 (in/decade)"] = T.trend_for_period(series, C.RECENT_START_YEAR, last).slope_per_decade
    else:
        out["Trend since 2000 (in/decade)"] = float("nan")
    m = make_model(model).fit(series[C.YEAR_COLUMN], series[C.SEA_LEVEL_COLUMN])
    out["Forecast year"] = last + horizon
    out[f"Forecast {horizon} yrs ahead (in)"] = float(m.predict([last + horizon])[0])
    return out


def model_spread(df: pd.DataFrame, horizon: int = 10) -> pd.DataFrame:
    """Forecast at ``horizon`` from every registered model (structural model uncertainty)."""
    x, y = df[C.YEAR_COLUMN].to_numpy(float), df[C.SEA_LEVEL_COLUMN].to_numpy(float)
    target = x[-1] + horizon
    return pd.DataFrame([{"Model": n, f"Forecast {int(target)} (in)": float(make_model(n).fit(x, y).predict([target])[0])}
                         for n in available_models()])


def training_window_sensitivity(df: pd.DataFrame, model: str, horizon: int = 10,
                                train_starts: tuple[int, ...] = (1880, 1920, 1950, 1980)) -> pd.DataFrame:
    """Forecast when the model is trained only on data from different start years."""
    rows = []
    for s in train_starts:
        part = df[df[C.YEAR_COLUMN] >= s]
        if len(part) < C.MIN_TRAIN_YEARS:
            continue
        m = make_model(model).fit(part[C.YEAR_COLUMN], part[C.SEA_LEVEL_COLUMN])
        t = float(part[C.YEAR_COLUMN].iloc[-1]) + horizon
        rows.append({"Training start": s, "Training years": len(part), f"Forecast {int(t)} (in)": float(m.predict([t])[0])})
    return pd.DataFrame(rows)


def parameter_sensitivity(df: pd.DataFrame, horizon: int = 10) -> pd.DataFrame:
    """Forecast spread across polynomial degree and trailing-window choices."""
    x, y = df[C.YEAR_COLUMN].to_numpy(float), df[C.SEA_LEVEL_COLUMN].to_numpy(float)
    t = x[-1] + horizon
    rows = []
    for degree in (1, 2, 3):
        for window in (20, 30, 40, 60, None):
            if window is not None and window < degree + 2:
                continue
            m = PolynomialRegression(degree, window=window).fit(x, y)
            rows.append({"Degree": degree, "Window (years)": "all" if window is None else window,
                         f"Forecast {int(t)} (in)": float(m.predict([t])[0])})
    return pd.DataFrame(rows)


def forecast_revisions(df: pd.DataFrame, model: str, target_year: int, n_origins: int = 10) -> pd.DataFrame:
    """Forecast of one fixed target year as the forecast origin moves back year by year (stability)."""
    last = int(df[C.YEAR_COLUMN].max())
    rows = []
    for k in range(n_origins):
        end = last - k
        part = df[df[C.YEAR_COLUMN] <= end]
        if len(part) < C.MIN_TRAIN_YEARS or target_year <= end:
            continue
        m = make_model(model).fit(part[C.YEAR_COLUMN], part[C.SEA_LEVEL_COLUMN])
        rows.append({"Origin year": end, "Forecast (in)": float(m.predict([target_year])[0])})
    out = pd.DataFrame(rows)
    if len(out):
        out["Revision vs latest (in)"] = out["Forecast (in)"] - out["Forecast (in)"].iloc[0]
    return out


def spread_summary(values) -> dict:
    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v)]
    return {"min": float(v.min()), "max": float(v.max()), "range": float(v.max() - v.min())} if len(v) else {}


def overlap_difference_inference(cleaned_raw: pd.DataFrame, block_lengths: tuple[int, ...] = (3, 5), n_boot: int = 4000) -> pd.DataFrame:
    """Is the CSIRO-NOAA difference trending over the overlap? The same question under several inference methods.

    Only the *conservative* row (larger of HAC and AR(1)-adjusted p) drives decisions in this project. OLS is shown to
    illustrate how optimistic it is; the bootstrap rows are a sensitivity check and are liberal for n ~ 20 (see
    ``docs/MODEL_METHODOLOGY.md`` for the simulation that measured this).
    """
    from src.data.calibration import overlap_frame

    ov = overlap_frame(cleaned_raw)
    yr = ov[C.YEAR_COLUMN].to_numpy(float)
    d = ov["Difference"].to_numpy(float)
    t = S.fit_trend(yr, d)
    rows = [
        {"Method": "OLS (classical)", "Slope (in/yr)": t.slope, "CI low": t.ci_ols[0], "CI high": t.ci_ols[1], "p-value": t.p_ols,
         "Role": "comparison only; ignores serial correlation"},
        {"Method": "Newey-West HAC", "Slope (in/yr)": t.slope, "CI low": t.ci_hac[0], "CI high": t.ci_hac[1], "p-value": t.p_hac,
         "Role": f"component of the conservative rule ({t.hac_lags} lags)"},
        {"Method": "AR(1) effective sample size", "Slope (in/yr)": t.slope, "CI low": t.ci_ar1[0], "CI high": t.ci_ar1[1], "p-value": t.p_ar1,
         "Role": f"component of the conservative rule (n_eff ~ {t.n_effective:.1f} of {t.n})"},
        {"Method": "Conservative (decision rule)", "Slope (in/yr)": t.slope, "CI low": t.ci_conservative[0], "CI high": t.ci_conservative[1],
         "p-value": t.p_conservative, "Role": "used for 'constant offset adequate?'"},
    ]
    for L in block_lengths:
        b = S.block_bootstrap_slope(yr, d, block_length=L, n_boot=n_boot)
        rows.append({"Method": f"Circular block bootstrap (L={L})", "Slope (in/yr)": b["slope"], "CI low": b["ci"][0], "CI high": b["ci"][1],
                     "p-value": b["p_value"], "Role": f"sensitivity only; {n_boot} resamples, smallest possible p = {1 / (n_boot + 1):.1e}"})
    ts = S.theil_sen(yr, d)
    rows.append({"Method": "Theil-Sen (robust slope)", "Slope (in/yr)": ts["slope"], "CI low": ts["ci"][0], "CI high": ts["ci"][1],
                 "p-value": float("nan"), "Role": "robust to outliers; interval assumes independence"})
    return pd.DataFrame(rows)
