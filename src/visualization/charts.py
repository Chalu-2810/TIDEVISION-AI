"""Chart *specifications* as plain dicts (Plotly figure JSON). No plotly import is needed to build or test them;
the dashboard wraps a spec with ``plotly.graph_objects.Figure(spec)``. NaN/inf are converted to ``None``."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from src import config as C
from src.models.forecasting import ForecastResult
from src.visualization.themes import MUTED, PAPER, SERIES, TEXT, base_layout

Spec = dict


def _clean(values) -> list:
    out: list = []
    for v in np.asarray(values, dtype=object).tolist():
        if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
            out.append(None)
        elif isinstance(v, (np.generic,)):
            out.append(v.item())
        else:
            out.append(v)
    return out


def _line(x, y, name, color, *, dash=None, width=2, mode="lines", hover="%{y:.2f} in", **extra) -> dict:
    tr = {"type": "scatter", "mode": mode, "x": _clean(x), "y": _clean(y), "name": name,
          "line": {"color": color, "width": width, **({"dash": dash} if dash else {})},
          "hovertemplate": f"{name}: {hover}<extra></extra>"}
    tr.update(extra)
    return tr


def _markers(x, y, name, color, size=6, symbol="circle") -> dict:
    return {"type": "scatter", "mode": "markers", "x": _clean(x), "y": _clean(y), "name": name,
            "marker": {"color": color, "size": size, "symbol": symbol, "opacity": 0.85},
            "hovertemplate": f"{name}: %{{y:.2f}} in<extra></extra>"}


def _band(x, lo, hi, name, color) -> list[dict]:
    xs = list(x)
    return [{"type": "scatter", "mode": "lines", "x": _clean(list(xs) + list(xs)[::-1]),
             "y": _clean(list(hi) + list(lo)[::-1]), "fill": "toself", "fillcolor": color,
             "line": {"width": 0}, "name": name, "hoverinfo": "skip"}]


def _bar(x, y, name, color, **extra) -> dict:
    return {"type": "bar", "x": _clean(x), "y": _clean(y), "name": name, "marker": {"color": color}, **extra}


def history_chart(df: pd.DataFrame, *, rolling_window: int = 11, show_trend: bool = True,
                  title: str = "Observed and processed sea level", mark_source_transition: bool = False) -> Spec:
    data = []
    for src, color in ((C.SOURCE_CSIRO, SERIES["csiro"]), (C.SOURCE_NOAA_CALIBRATED, SERIES["noaa"])):
        part = df[df[C.SOURCE_COLUMN] == src] if C.SOURCE_COLUMN in df.columns else df
        if len(part):
            data.append(_markers(part[C.YEAR_COLUMN], part[C.SEA_LEVEL_COLUMN], src, color))
    if rolling_window and rolling_window <= len(df):
        data.append(_line(df[C.YEAR_COLUMN], df[C.SEA_LEVEL_COLUMN].rolling(rolling_window, center=True).mean(),
                          f"{rolling_window}-yr rolling mean", SERIES["primary"], width=2.5))
    if show_trend and len(df) >= 8:
        z = np.polyfit(df[C.YEAR_COLUMN] - df[C.YEAR_COLUMN].mean(), df[C.SEA_LEVEL_COLUMN], 1)
        fit = np.polyval(z, df[C.YEAR_COLUMN] - df[C.YEAR_COLUMN].mean())
        data.append(_line(df[C.YEAR_COLUMN], fit, "Linear trend (fitted estimate)", SERIES["trend"], dash="dash"))
    layout = base_layout(title)
    boundary = _source_boundary(df) if mark_source_transition else None
    if boundary is not None:
        layout["shapes"] = [{"type": "line", "xref": "x", "yref": "paper", "x0": boundary, "x1": boundary, "y0": 0, "y1": 1,
                             "line": {"color": SERIES["baseline"], "width": 1, "dash": "dot"}}]
        layout["annotations"] = [{"x": boundary, "xref": "x", "y": 1.0, "yref": "paper", "xanchor": "right", "yanchor": "bottom",
                                  "showarrow": False, "font": {"size": 11, "color": SERIES["baseline"]},
                                  "text": f"Source changes {int(boundary - 0.5)}/{int(boundary + 0.5)}: CSIRO to NOAA (processed)"}]
    return {"data": data, "layout": layout}


def _source_boundary(df: pd.DataFrame) -> float | None:
    """x position between the last CSIRO year and the first NOAA (calibrated) year, or None if the series has one source."""
    if C.SOURCE_COLUMN not in df.columns:
        return None
    csiro = df.loc[df[C.SOURCE_COLUMN] == C.SOURCE_CSIRO, C.YEAR_COLUMN]
    noaa = df.loc[df[C.SOURCE_COLUMN] == C.SOURCE_NOAA_CALIBRATED, C.YEAR_COLUMN]
    if csiro.empty or noaa.empty:
        return None
    return (float(csiro.max()) + float(noaa.min())) / 2.0


def annual_change_chart(changes: pd.DataFrame, rolling_std: pd.Series | None = None) -> Spec:
    data = [_bar(changes[C.YEAR_COLUMN], changes["Annual Change"], "Annual change", SERIES["primary"])]
    layout = base_layout("Year-over-year change", ytitle="Change (inches)")
    return {"data": data, "layout": layout}


def histogram_chart(values, title: str, xtitle: str, bins: int = 20) -> Spec:
    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v)]
    data = [{"type": "histogram", "x": v.tolist(), "nbinsx": bins, "marker": {"color": SERIES["primary"]},
             "name": xtitle, "hovertemplate": "%{x}: %{y}<extra></extra>"}]
    layout = base_layout(title, xtitle=xtitle, ytitle="Count")
    layout["hovermode"] = "closest"
    return {"data": data, "layout": layout}


def decadal_chart(decadal: pd.DataFrame) -> Spec:
    colors = [SERIES["primary"] if c else SERIES["baseline"] for c in decadal["Complete Decade"]]
    data = [_bar(decadal["Decade"], decadal["Mean Annual Change (in/yr)"] * 10, "Mean annual change x 10",
                 colors)]
    data[0]["marker"] = {"color": colors}
    layout = base_layout("Mean rate by decade (grey = incomplete decade)", xtitle="Decade", ytitle="in per decade")
    return {"data": data, "layout": layout}


def decadal_levels_chart(table: pd.DataFrame) -> Spec:
    """Mean level per decade with min-max whiskers. Partial decades are grey and labelled '(partial)' (never shown as complete)."""
    labels = [d if c else f"{d} (partial)" for d, c in zip(table["Decade"], table["Complete decade"], strict=True)]
    colors = [SERIES["primary"] if c else SERIES["baseline"] for c in table["Complete decade"]]
    mean = table["Mean level (in)"].to_numpy(dtype=float)
    bar = _bar(labels, mean, "Decade mean", colors,
               error_y={"type": "data", "symmetric": False, "array": _clean(table["Max (in)"].to_numpy(dtype=float) - mean),
                        "arrayminus": _clean(mean - table["Min (in)"].to_numpy(dtype=float)), "color": SERIES["baseline"]},
               customdata=_clean(table["Years in selection"]),
               hovertemplate="%{x}<br>mean %{y:.2f} in<br>%{customdata} of 10 years<extra></extra>")
    bar["marker"] = {"color": colors}
    layout = base_layout("Mean level by decade (whiskers = min to max; grey = partial decade)", xtitle="Decade",
                         ytitle="Sea level (inches, relative to 1880 baseline)")
    layout["hovermode"] = "closest"
    return {"data": [bar], "layout": layout}


def annual_change_explorer_chart(sel: pd.DataFrame, outliers: pd.DataFrame, window: int | None = None) -> Spec:
    """Year-over-year changes for the selection; flagged years are marked (not removed); optional rolling mean of the changes."""
    ch = sel[C.SEA_LEVEL_COLUMN].diff()
    data = [_bar(sel[C.YEAR_COLUMN], ch, "Annual change", SERIES["primary"],
                 hovertemplate="%{x}: %{y:+.2f} in<extra></extra>")]
    if window and 3 <= window <= len(sel):
        data.append(_line(sel[C.YEAR_COLUMN], ch.rolling(int(window), center=True).mean(), f"{int(window)}-yr rolling mean of change",
                          SERIES["trend"], hover="%{y:+.3f} in/yr"))
    if len(outliers):
        data.append(_markers(outliers[C.YEAR_COLUMN], outliers["Annual Change"], "Statistical outlier (kept in data)",
                             SERIES["danger"], size=10, symbol="diamond-open"))
    return {"data": data, "layout": base_layout("Year-over-year change", xtitle="Year", ytitle="Change (inches)")}


def period_comparison_chart(cmp: dict) -> Spec:
    a, b = cmp["a"], cmp["b"]
    labels = [f"A: {a['start']}-{a['end']} (n={a['n']})", f"B: {b['start']}-{b['end']} (n={b['n']})"]
    bar = _bar(labels, [a["mean"], b["mean"]], "Mean level", [SERIES["baseline"], SERIES["primary"]],
               hovertemplate="%{x}<br>mean %{y:.2f} in<extra></extra>")
    bar["marker"] = {"color": [SERIES["baseline"], SERIES["primary"]]}
    layout = base_layout("Mean level in each period", ytitle="Sea level (inches, relative to 1880 baseline)")
    layout["hovermode"] = "closest"
    return {"data": [bar], "layout": layout}


def rolling_trend_chart(rt: pd.DataFrame, window: int) -> Spec:
    data = [_line(rt["End Year"], rt["Trend (in/decade)"], f"{window}-yr trend", SERIES["trend"], width=2.5,
                  hover="%{y:.2f} in/decade")]
    return {"data": data, "layout": base_layout(f"Rolling {window}-year trend (by end year)", xtitle="End year",
                                                 ytitle="in per decade")}


def source_comparison_chart(cleaned: pd.DataFrame, analytical: pd.DataFrame, offset: float | None) -> Spec:
    data = [_line(cleaned[C.YEAR_COLUMN], cleaned[C.CSIRO_COLUMN], "CSIRO (raw)", SERIES["csiro"], mode="lines+markers"),
            _line(cleaned[C.YEAR_COLUMN], cleaned[C.NOAA_COLUMN], "NOAA (raw baseline)", SERIES["baseline"], dash="dot")]
    if offset is not None:
        data.append(_line(cleaned[C.YEAR_COLUMN], cleaned[C.NOAA_COLUMN] + offset, "NOAA + offset", SERIES["noaa"]))
    return {"data": data, "layout": base_layout("Source comparison: CSIRO vs NOAA")}


def calibration_difference_chart(overlap: pd.DataFrame, offset: float | None) -> Spec:
    data = [_markers(overlap[C.YEAR_COLUMN], overlap["Difference"], "CSIRO - NOAA", SERIES["primary"], size=8)]
    if len(overlap) >= 3:
        z = np.polyfit(overlap[C.YEAR_COLUMN] - overlap[C.YEAR_COLUMN].mean(), overlap["Difference"], 1)
        data.append(_line(overlap[C.YEAR_COLUMN], np.polyval(z, overlap[C.YEAR_COLUMN] - overlap[C.YEAR_COLUMN].mean()),
                          "Trend of difference", SERIES["trend"], dash="dash"))
    if offset is not None:
        data.append(_line(overlap[C.YEAR_COLUMN], [offset] * len(overlap), "Constant offset applied", SERIES["analytic"],
                          dash="dot"))
    return {"data": data, "layout": base_layout("Is a constant offset adequate? (overlap years)", ytitle="Difference (inches)")}


def forecast_chart(df: pd.DataFrame, fc: ForecastResult, history_years: int = 60) -> Spec:
    hist = df[df[C.YEAR_COLUMN] >= fc.train_end - history_years + 1]
    data: list[dict] = []
    if not np.isnan(fc.lower).all():
        data += _band(fc.years, fc.lower, fc.upper, f"Empirical {int(fc.level * 100)}% interval", SERIES["band"])
    if fc.analytic_lower is not None:
        data.append(_line(fc.years, fc.analytic_lower, "Classical OLS interval (optimistic)", SERIES["analytic"], dash="dash", width=1))
        data.append(_line(fc.years, fc.analytic_upper, "Classical OLS interval (optimistic)", SERIES["analytic"], dash="dash",
                          width=1, showlegend=False))
    data.append(_line(hist[C.YEAR_COLUMN], hist[C.SEA_LEVEL_COLUMN], "Observed / processed", SERIES["csiro"], width=2))
    data.append(_line(fc.years, fc.point, f"Forecast: {fc.model}", SERIES["forecast"], width=3))
    if not np.isnan(fc.actual).all():
        data.append(_markers(fc.years, fc.actual, "Held-out actuals", SERIES["trend"], size=7, symbol="diamond"))
    layout = base_layout("Model-generated statistical forecast (not a climate projection)")
    layout["shapes"] = [{"type": "line", "x0": fc.train_end + 0.5, "x1": fc.train_end + 0.5, "yref": "paper", "y0": 0, "y1": 1,
                         "line": {"color": SERIES["baseline"], "dash": "dot", "width": 1}},
                        {"type": "rect", "xref": "x", "yref": "paper", "x0": fc.train_end + 0.5, "x1": float(fc.years[-1]) + 0.5, "y0": 0, "y1": 1,
                         "fillcolor": "rgba(123,158,175,0.07)", "line": {"width": 0}, "layer": "below"}]
    layout["annotations"] = [{"x": fc.train_end + 0.5, "xref": "x", "y": 1.0, "yref": "paper", "xanchor": "left", "yanchor": "bottom",
                              "showarrow": False, "font": {"size": 11, "color": SERIES["baseline"]},
                              "text": f"Forecast region: after {fc.train_end} (statistical extrapolation)"}]
    return {"data": data, "layout": layout}


def model_comparison_chart(metrics: pd.DataFrame, horizon: int) -> Spec:
    sub = metrics[metrics["horizon"] == horizon]
    order = list(dict.fromkeys(sub[sub["phase"] == "validation"].sort_values("RMSE")["model"]))
    data = []
    for phase, color in (("validation", SERIES["csiro"]), ("test", SERIES["forecast"])):
        p = sub[sub["phase"] == phase].set_index("model")
        data.append(_bar(order, [float(p.loc[m, "RMSE"]) if m in p.index else None for m in order],
                         f"{phase} RMSE", color))
    layout = base_layout(f"Out-of-sample RMSE at {horizon}-year horizon", xtitle="Model", ytitle="RMSE (inches)")
    layout["barmode"] = "group"
    layout["hovermode"] = "closest"
    return {"data": data, "layout": layout}


def horizon_chart(metrics: pd.DataFrame, phase: str) -> Spec:
    sub = metrics[metrics["phase"] == phase]
    data = [_line(g.sort_values("horizon")["horizon"], g.sort_values("horizon")["RMSE"], m,
                  SERIES["baseline"] if g["is_baseline"].iloc[0] else None or SERIES["primary"], mode="lines+markers",
                  hover="%{y:.2f} in") for m, g in sub.groupby("model")]
    palette = ["#35D6CE", "#F2B84B", "#B7C9D3", "#E5675A", "#7B9EAF", "#16B8B0"]
    for tr, col in zip(data, palette * 2, strict=False):
        tr["line"]["color"] = col
    return {"data": data, "layout": base_layout(f"RMSE by forecast horizon ({phase} phase)", xtitle="Horizon (years)",
                                                 ytitle="RMSE (inches)")}


def forecast_comparison_chart(df: pd.DataFrame, forecasts: pd.DataFrame, train_end: int, selected: str, history_years: int = 40) -> Spec:
    """Point forecasts of every model after the training end (selected model emphasised); no interval bands here."""
    hist = df[(df[C.YEAR_COLUMN] > train_end - history_years) & (df[C.YEAR_COLUMN] <= train_end)]
    data = [_line(hist[C.YEAR_COLUMN], hist[C.SEA_LEVEL_COLUMN], "Observed / processed (training window)", SERIES["csiro"], width=2)]
    palette = ["#B7C9D3", "#7B9EAF", "#F2B84B", "#E5675A", "#16B8B0", "#9AA9F0", "#C8A2E8", "#8FD694"]
    for i, (name, g) in enumerate(forecasts.groupby("Model", sort=False)):
        g = g.sort_values("Year")
        sel = name == selected
        data.append(_line(g["Year"], g["Forecast (in)"], f"{name}{' (selected by validation)' if sel else ''}",
                          SERIES["forecast"] if sel else palette[i % len(palette)], width=3.5 if sel else 1.5, dash=None if sel else "dot"))
    layout = base_layout("Forecast comparison (statistical extrapolations, not climate projections)")
    layout["shapes"] = [{"type": "line", "x0": train_end + 0.5, "x1": train_end + 0.5, "yref": "paper", "y0": 0, "y1": 1,
                         "line": {"color": SERIES["baseline"], "dash": "dot", "width": 1}}]
    return {"data": data, "layout": layout}


def residual_time_chart(years, resid) -> Spec:
    data = [_bar(years, resid, "Residual", SERIES["primary"])]
    return {"data": data, "layout": base_layout("In-sample residuals over time", ytitle="Residual (inches)")}


def acf_chart(acf_values, n: int) -> Spec:
    lags = list(range(1, len(acf_values)))
    band = 1.96 / math.sqrt(n)
    data = [_bar(lags, list(acf_values[1:]), "Residual autocorrelation", SERIES["primary"]),
            _line([0, len(acf_values)], [band, band], "Approx. 95% white-noise band", SERIES["trend"], dash="dash"),
            _line([0, len(acf_values)], [-band, -band], "Approx. 95% white-noise band", SERIES["trend"], dash="dash",
                  showlegend=False)]
    layout = base_layout("Residual autocorrelation (ACF)", xtitle="Lag (years)", ytitle="Correlation")
    layout["hovermode"] = "closest"
    return {"data": data, "layout": layout}


def pacf_chart(pacf_values, n: int) -> Spec:
    lags = list(range(1, len(pacf_values)))
    band = 1.96 / math.sqrt(n)
    data = [_bar(lags, list(pacf_values[1:]), "Partial autocorrelation", SERIES["primary"]),
            _line([0, len(pacf_values)], [band, band], "Approx. 95% white-noise band", SERIES["trend"], dash="dash"),
            _line([0, len(pacf_values)], [-band, -band], "Approx. 95% white-noise band", SERIES["trend"], dash="dash", showlegend=False)]
    layout = base_layout("Residual partial autocorrelation (PACF)", xtitle="Lag (years)", ytitle="Correlation")
    layout["hovermode"] = "closest"
    return {"data": data, "layout": layout}


def changepoint_chart(df: pd.DataFrame, cp: dict) -> Spec:
    """Data, straight line and the best broken-line fit, with the located break marked (exploratory, not a verdict)."""
    sel = df[(df[C.YEAR_COLUMN] >= cp["start"]) & (df[C.YEAR_COLUMN] <= cp["end"])].sort_values(C.YEAR_COLUMN)
    x = sel[C.YEAR_COLUMN].to_numpy(dtype=float)
    y = sel[C.SEA_LEVEL_COLUMN].to_numpy(dtype=float)
    line = np.polyval(np.polyfit(x - x.mean(), y, 1), x - x.mean())
    data = [_markers(x, y, "Annual values", SERIES["csiro"], size=5),
            _line(x, line, "Single straight line", SERIES["baseline"], dash="dash"),
            _line(x, cp["fitted_break"], f"Broken line (best break {cp['break_year']})", SERIES["primary"], width=2.5)]
    layout = base_layout("Single-break search (exploratory)")
    layout["shapes"] = [{"type": "line", "xref": "x", "yref": "paper", "x0": cp["break_year"], "x1": cp["break_year"], "y0": 0, "y1": 1,
                         "line": {"color": SERIES["trend"], "width": 1, "dash": "dot"}}]
    return {"data": data, "layout": layout}


def changepoint_profile_chart(cp: dict) -> Spec:
    pr = cp["profile"]
    data = [_line(pr["Candidate year"], pr["F"], "F statistic", SERIES["primary"], hover="%{y:.1f}")]
    layout = base_layout("How well-determined is the break year? (F by candidate year)", xtitle="Candidate break year", ytitle="F statistic")
    return {"data": data, "layout": layout}


def acceleration_grid_chart(grid: pd.DataFrame) -> Spec:
    """Estimated quadratic term (with conservative 95% interval) for each start/end window."""
    labels = [f"{s}-{e}" for s, e in zip(grid["Start year"], grid["End year"], strict=True)]
    est = grid["Acceleration (in/yr^2)"].to_numpy(dtype=float)
    return interval_chart(labels, est, grid["95% CI low"].to_numpy(dtype=float), grid["95% CI high"].to_numpy(dtype=float),
                          "Quadratic term by window (conservative 95% interval)", "Acceleration (in/yr^2)", "Window")


def error_time_chart(err: pd.DataFrame, horizon: int, model: str) -> Spec:
    data = [_bar(err["target_year"], err["error"], "Forecast error (pred - actual)", SERIES["csiro"]),
            _line(err["target_year"], err["rolling_mae"], "Rolling MAE", SERIES["trend"], width=2.5)]
    return {"data": data, "layout": base_layout(f"{model}: {horizon}-year-ahead errors by target year", xtitle="Target year",
                                                 ytitle="Error (inches)")}


def coverage_chart(rows: list[dict], nominal: float) -> Spec:
    labels = [r["label"] for r in rows]
    data = [_bar(labels, [r["coverage"] * 100 for r in rows], "Realised coverage (%)", SERIES["primary"]),
            _line(labels, [nominal * 100] * len(labels), "Nominal level", SERIES["trend"], dash="dash")]
    layout = base_layout("Do the intervals contain the truth as often as claimed?", xtitle="Interval method",
                         ytitle="Coverage (%)")
    layout["yaxis"]["range"] = [0, 100]
    layout["hovermode"] = "closest"
    return {"data": data, "layout": layout}


def bar_chart(labels, values, title: str, ytitle: str, xtitle: str = "") -> Spec:
    layout = base_layout(title, xtitle=xtitle, ytitle=ytitle)
    layout["hovermode"] = "closest"
    return {"data": [_bar([str(label) for label in labels], values, ytitle, SERIES["primary"])], "layout": layout}


def interval_chart(labels, centre, low, high, title: str, ytitle: str, xtitle: str = "") -> Spec:
    centre, low, high = np.asarray(centre, float), np.asarray(low, float), np.asarray(high, float)
    data = [{"type": "scatter", "mode": "markers", "x": [str(label) for label in labels], "y": _clean(centre),
             "name": "Estimate", "marker": {"color": SERIES["primary"], "size": 9},
             "error_y": {"type": "data", "symmetric": False, "array": _clean(high - centre),
                         "arrayminus": _clean(centre - low), "color": SERIES["trend"]}}]
    layout = base_layout(title, xtitle=xtitle, ytitle=ytitle)
    layout["hovermode"] = "closest"
    return {"data": data, "layout": layout}


def pairwise_pvalue_chart(matrix: pd.DataFrame, alpha: float = C.ALPHA) -> Spec:
    """Heatmap of Holm-adjusted pairwise Diebold-Mariano p-values (blank = diagonal or untestable pair)."""
    z = [[None if not np.isfinite(v) else float(v) for v in row] for row in matrix.to_numpy(dtype=float)]
    text = [["" if v is None else f"{v:.3f}" for v in row] for row in z]
    labels = [str(m) for m in matrix.index]
    trace = {"type": "heatmap", "x": labels, "y": labels, "z": z, "text": text, "texttemplate": "%{text}", "zmin": 0, "zmax": 1,
             "colorscale": [[0, SERIES["danger"]], [min(max(alpha, 0.001), 0.999), SERIES["forecast"]], [1, SERIES["baseline"]]],
             "colorbar": {"title": "Holm p"}, "hovertemplate": "%{y} vs %{x}<br>adjusted p = %{z:.3f}<extra></extra>"}
    layout = base_layout(f"Pairwise loss comparison: Holm-adjusted p-values (significant below {alpha})")
    layout["hovermode"] = "closest"
    layout["yaxis"]["autorange"] = "reversed"
    return {"data": [trace], "layout": layout}


def ranking_stability_chart(era_table: pd.DataFrame) -> Spec:
    """Rank of each model in each era of target years (1 = lowest RMSE)."""
    palette = ["#35D6CE", "#F2B84B", "#B7C9D3", "#E5675A", "#7B9EAF", "#16B8B0", "#9AA9F0", "#8FD694"]
    eras = list(dict.fromkeys(era_table.sort_values("Era")["Era"]))
    data = []
    for i, (m, g) in enumerate(era_table.groupby("Model", sort=True)):
        g = g.set_index("Era").reindex(eras)
        data.append(_line(eras, g["Rank in era"].to_numpy(dtype=float), str(m), palette[i % len(palette)], mode="lines+markers",
                          hover="rank %{y:.0f}"))
    layout = base_layout("Model ranking by era of target years (1 = lowest RMSE)", xtitle="Era (target years)", ytitle="Rank")
    layout["yaxis"]["autorange"] = "reversed"
    return {"data": data, "layout": layout}


def bias_by_horizon_chart(bias: pd.DataFrame, phase: str) -> Spec:
    """Mean signed error (forecast - actual) by horizon for each model, with Newey-West 95% intervals."""
    sub = bias[bias["Phase"] == phase]
    palette = ["#35D6CE", "#F2B84B", "#B7C9D3", "#E5675A", "#7B9EAF", "#16B8B0", "#9AA9F0", "#8FD694"]
    data = []
    for i, (m, g) in enumerate(sub.groupby("Model", sort=True)):
        g = g.sort_values("Horizon")
        y = g["Bias (in)"].to_numpy(dtype=float)
        tr = _markers(g["Horizon"], y, str(m), palette[i % len(palette)], size=8)
        lo, hi = g["95% CI low (in)"].to_numpy(dtype=float), g["95% CI high (in)"].to_numpy(dtype=float)
        tr["error_y"] = {"type": "data", "symmetric": False, "array": _clean(hi - y), "arrayminus": _clean(y - lo),
                         "color": palette[i % len(palette)]}
        tr["mode"] = "lines+markers"
        data.append(tr)
    layout = base_layout(f"Bias by forecast horizon ({phase} phase; negative = under-forecast)", xtitle="Horizon (years)",
                         ytitle="Mean error (inches)")
    layout["shapes"] = [{"type": "line", "xref": "paper", "yref": "y", "x0": 0, "x1": 1, "y0": 0, "y1": 0,
                         "line": {"color": SERIES["baseline"], "dash": "dot", "width": 1}}]
    return {"data": data, "layout": layout}


def calibration_chart(cov: pd.DataFrame, model: str, horizon: int) -> Spec:
    """Realised walk-forward coverage against nominal level (with the approximate range), diagonal = perfect calibration."""
    sub = cov[(cov["Model"] == model) & (cov["Horizon"] == horizon)].dropna(subset=["Realised coverage"]).sort_values("Nominal level")
    nom = [float(v) * 100 for v in sub["Nominal level"]]
    lo, hi = sub["Coverage 95% range low"].to_numpy(dtype=float) * 100, sub["Coverage 95% range high"].to_numpy(dtype=float) * 100
    real = sub["Realised coverage"].to_numpy(dtype=float) * 100
    data = [_line([0, 100], [0, 100], "Perfect calibration", SERIES["baseline"], dash="dash", hover="%{y:.0f}%"),
            _markers(nom, real, "Realised coverage", SERIES["primary"], size=9)]
    data[1]["error_y"] = {"type": "data", "symmetric": False, "array": _clean(hi - real), "arrayminus": _clean(real - lo), "color": SERIES["trend"]}
    data[1]["mode"] = "lines+markers"
    layout = base_layout(f"{model}: realised vs nominal coverage at {horizon} years (bars: approximate range)", xtitle="Nominal level (%)",
                         ytitle="Realised coverage (%)")
    layout["yaxis"]["range"] = [0, 100]
    layout["hovermode"] = "closest"
    return {"data": data, "layout": layout}


def interval_width_chart(profile: pd.DataFrame) -> Spec:
    """Prediction-interval width and model spread by forecast horizon."""
    h = profile["Horizon"]
    data = [_line(h, profile["Prediction interval width (in)"], "Prediction interval width", SERIES["primary"], mode="lines+markers"),
            _line(h, profile["Model spread (in)"], "Spread of point forecasts across models", SERIES["trend"], mode="lines+markers", dash="dash")]
    return {"data": data, "layout": base_layout("Interval width and model spread by horizon", xtitle="Horizon (years)", ytitle="Inches")}


def uncertainty_decomposition_chart(decomp: pd.DataFrame) -> Spec:
    """Ranges of four different uncertainties side by side (they do not add up)."""
    ok = decomp.dropna(subset=["Range (in)"])
    labels = [str(s).split(" (")[0] for s in ok["Source of uncertainty"]]
    layout = base_layout("Four different uncertainties (ranges in inches; not additive)", ytitle="Range (in)")
    layout["hovermode"] = "closest"
    return {"data": [_bar(labels, ok["Range (in)"].to_numpy(dtype=float), "Range (in)", SERIES["primary"])], "layout": layout}


def bootstrap_distribution_chart(draws, point: float, low: float, high: float) -> Spec:
    """Distribution of bootstrap point forecasts with the fitted point forecast and percentile range marked."""
    d = [float(v) for v in draws]
    data = [{"type": "histogram", "x": d, "name": "Bootstrap point forecasts", "marker": {"color": SERIES["primary"]}, "opacity": 0.85}]
    layout = base_layout("Bootstrap distribution of the point forecast (parameter uncertainty only)", xtitle="Forecast (in)", ytitle="Draws")
    layout["shapes"] = [{"type": "line", "x0": v, "x1": v, "yref": "paper", "y0": 0, "y1": 1,
                         "line": {"color": c, "width": 2 if c == SERIES["forecast"] else 1, "dash": "solid" if c == SERIES["forecast"] else "dot"}}
                        for v, c in ((point, SERIES["forecast"]), (low, SERIES["trend"]), (high, SERIES["trend"]))]
    layout["hovermode"] = "closest"
    return {"data": data, "layout": layout}


# ---------------------------------------------------------------------------------------------------------------------
# Executive dashboard charts (Step B). Chart titles live in the page (chart_header), so these specs carry no title and use a
# transparent paper colour so they sit on a dashboard panel.
# ---------------------------------------------------------------------------------------------------------------------
def compact_chart(spec: Spec, height: int = 300) -> Spec:
    """Return a copy of ``spec`` sized for a dashboard panel: no in-chart title, tighter margins, transparent paper.
    The data are not touched."""
    out = {"data": spec["data"], "layout": {**spec["layout"]}}
    lay = out["layout"]
    lay["title"] = {"text": ""}
    lay["height"] = height
    lay["paper_bgcolor"] = "rgba(0,0,0,0)"
    lay["margin"] = {"l": 52, "r": 14, "t": 14, "b": 64}
    return out


def donut_chart(labels, values, *, centre_title: str, centre_sub: str = "", colors=None, unit: str = "years", height: int = 300) -> Spec:
    """Donut with a centre label. Slice sizes are the supplied values (counts); the percentages shown are computed by Plotly from them."""
    vals = [float(v) for v in values]
    marker: dict = {"line": {"color": PAPER, "width": 2}}
    if colors:
        marker["colors"] = list(colors)
    trace = {"type": "pie", "labels": [str(x) for x in labels], "values": vals, "hole": 0.62, "sort": False, "direction": "clockwise",
             "marker": marker, "textinfo": "percent", "textfont": {"color": PAPER, "size": 12},
             "hovertemplate": f"%{{label}}: %{{value:.0f}} {unit} (%{{percent}})<extra></extra>"}
    centre = f"<b>{centre_title}</b>" + (f"<br><span style='font-size:11px'>{centre_sub}</span>" if centre_sub else "")
    layout = {"paper_bgcolor": "rgba(0,0,0,0)", "plot_bgcolor": "rgba(0,0,0,0)", "height": height,
              "font": {"family": base_layout("")["font"]["family"], "color": TEXT, "size": 12},
              "margin": {"l": 10, "r": 10, "t": 10, "b": 40}, "showlegend": True,
              "legend": {"orientation": "h", "y": -0.05, "x": 0.5, "xanchor": "center", "font": {"color": TEXT}},
              "hoverlabel": base_layout("")["hoverlabel"],
              "annotations": [{"text": centre, "x": 0.5, "y": 0.5, "xref": "paper", "yref": "paper", "showarrow": False,
                               "font": {"size": 16, "color": TEXT}, "align": "center"}]}
    return {"data": [trace], "layout": layout}


def executive_trend_chart(df: pd.DataFrame, fc: ForecastResult | None = None, *, rolling_window: int = 11, height: int = 470) -> Spec:
    """Dominant overview chart: full record (observed/processed by source), rolling mean, fitted linear trend and, when given,
    the statistical forecast with its empirical prediction interval. The forecast region is shaded and labelled."""
    data: list[dict] = []
    if fc is not None and not np.isnan(fc.lower).all():
        data += _band(fc.years, fc.lower, fc.upper, f"Empirical {int(fc.level * 100)}% prediction interval", SERIES["band"])
    for src, color in ((C.SOURCE_CSIRO, SERIES["csiro"]), (C.SOURCE_NOAA_CALIBRATED, SERIES["noaa"])):
        part = df[df[C.SOURCE_COLUMN] == src] if C.SOURCE_COLUMN in df.columns else df
        if len(part):
            data.append(_markers(part[C.YEAR_COLUMN], part[C.SEA_LEVEL_COLUMN], src, color, size=5))
    if rolling_window and rolling_window <= len(df):
        data.append(_line(df[C.YEAR_COLUMN], df[C.SEA_LEVEL_COLUMN].rolling(rolling_window, center=True).mean(),
                          f"{rolling_window}-yr rolling mean", SERIES["primary"], width=2.5))
    if len(df) >= 8:
        z = np.polyfit(df[C.YEAR_COLUMN] - df[C.YEAR_COLUMN].mean(), df[C.SEA_LEVEL_COLUMN], 1)
        data.append(_line(df[C.YEAR_COLUMN], np.polyval(z, df[C.YEAR_COLUMN] - df[C.YEAR_COLUMN].mean()),
                          "Linear trend (fitted estimate)", SERIES["trend"], dash="dash", width=1.5))
    layout = base_layout("", height=height)
    layout["title"] = {"text": ""}
    layout["paper_bgcolor"] = "rgba(0,0,0,0)"
    layout["margin"] = {"l": 56, "r": 18, "t": 14, "b": 70}
    shapes: list[dict] = []
    notes: list[dict] = []
    boundary = _source_boundary(df)
    if boundary is not None:
        shapes.append({"type": "line", "xref": "x", "yref": "paper", "x0": boundary, "x1": boundary, "y0": 0, "y1": 1,
                       "line": {"color": SERIES["baseline"], "width": 1, "dash": "dot"}})
        notes.append({"x": boundary, "xref": "x", "y": 0.02, "yref": "paper", "xanchor": "right", "yanchor": "bottom", "showarrow": False,
                      "font": {"size": 11, "color": SERIES["baseline"]}, "text": "Source changes: CSIRO to NOAA (processed)"})
    if fc is not None:
        data.append(_line(fc.years, fc.point, f"Forecast: {fc.model} (statistical extrapolation)", SERIES["forecast"], width=3))
        x0, x1 = fc.train_end + 0.5, float(fc.years[-1]) + 0.5
        shapes.append({"type": "rect", "xref": "x", "yref": "paper", "x0": x0, "x1": x1, "y0": 0, "y1": 1,
                       "fillcolor": "rgba(123,158,175,0.10)", "line": {"width": 0}, "layer": "below"})
        notes.append({"x": x1, "xref": "x", "y": 1.0, "yref": "paper", "xanchor": "right", "yanchor": "bottom", "showarrow": False,
                      "font": {"size": 11, "color": SERIES["baseline"]}, "text": f"Forecast region after {fc.train_end}"})
    layout["shapes"], layout["annotations"] = shapes, notes
    layout["xaxis"]["title"] = {"text": "Year", "font": {"color": MUTED}}
    return {"data": data, "layout": layout}

