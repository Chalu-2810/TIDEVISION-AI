"""Climate Analytics & Statistical Diagnostics Laboratory: pure analytics (no Streamlit, no plotting).

Reuses the project's existing estimators (``fit_trend``, ``fit_acceleration``, ``theil_sen``, ``block_bootstrap_slope``,
``residual_diagnostics``); adds only what was missing: PACF, a conventional-vs-robust inference table, a change-point scan
with a dependence-aware bootstrap p-value, an acceleration-sensitivity grid and a reproducible text report.

Everything is *statistical* evidence about an annual global-mean series on an assumption-based CSIRO-NOAA splice. None of it
is a physical attribution or an official projection, and sensitivity results are exploratory.
All randomised procedures take an explicit seed and are deterministic for it.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src import config as C
from src.analytics import statistical as S
from src.diagnostics import residuals as R

MIN_DIAG_YEARS = 15
MIN_CHANGEPOINT_YEARS = 30
SCIENTIFIC_CAUTION = (
    "These are statistical results for one annual global-mean series built by joining CSIRO and processed NOAA values with a "
    "constant offset (an assumption, not a homogeneous record). A detected change in slope or a significant quadratic term is "
    "not proof of a physical cause or of physical acceleration, sensitivity results are exploratory, and nothing here is an "
    "official projection.")


class LabError(ValueError):
    """Invalid laboratory parameters or too little data."""


def _xy(df: pd.DataFrame, start: int, end: int) -> tuple[np.ndarray, np.ndarray]:
    if start > end:
        raise LabError(f"The start year ({start}) is after the end year ({end}).")
    sel = df[(df[C.YEAR_COLUMN] >= start) & (df[C.YEAR_COLUMN] <= end)].sort_values(C.YEAR_COLUMN)
    x = sel[C.YEAR_COLUMN].to_numpy(dtype=float)
    y = sel[C.SEA_LEVEL_COLUMN].to_numpy(dtype=float)
    if not (np.isfinite(x).all() and np.isfinite(y).all()):
        raise LabError("Non-finite values in the selected period.")
    return x, y


# ---------------------------------------------------------------- PACF
def pacf(x, nlags: int = 20) -> np.ndarray:
    """Partial autocorrelation for lags 0..nlags by the Durbin-Levinson recursion on the sample ACF."""
    v = np.asarray(x, dtype=float)
    nlags = min(int(nlags), len(v) // 2 - 1)
    if nlags < 1:
        raise LabError("Series too short for a partial autocorrelation.")
    r = R.acf(v, nlags)
    if not np.isfinite(r).all():
        return np.r_[1.0, np.full(nlags, np.nan)]
    out = np.zeros(nlags + 1)
    out[0] = 1.0
    phi_prev = np.array([r[1]])
    out[1] = r[1]
    for k in range(2, nlags + 1):
        num = r[k] - float(phi_prev @ r[1:k][::-1])
        den = 1.0 - float(phi_prev @ r[1:k])
        phi_kk = num / den if abs(den) > 1e-12 else float("nan")
        phi = np.r_[phi_prev - phi_kk * phi_prev[::-1], phi_kk]
        out[k] = phi_kk
        phi_prev = phi
    return out


# ---------------------------------------------------------------- diagnostics
def diagnostic_suite(df: pd.DataFrame, start: int, end: int, *, lags: int = 10, max_lag: int = 20) -> dict:
    """Linear-trend residual diagnostics for one period: ACF, PACF, Ljung-Box, Durbin-Watson, Jarque-Bera, Breusch-Pagan.

    Residuals come from the OLS line (the same line ``fit_trend`` uses), so findings apply to that model only.
    """
    x, y = _xy(df, start, end)
    if len(x) < MIN_DIAG_YEARS:
        raise LabError(f"At least {MIN_DIAG_YEARS} years are needed for residual diagnostics; the period {start}-{end} has {len(x)}.")
    if not 1 <= lags <= len(x) - 2:
        raise LabError(f"Ljung-Box lags must be between 1 and {len(x) - 2}; got {lags}.")
    z = x - x.mean()
    slope, intercept = np.polyfit(z, y, 1)
    resid = y - (intercept + slope * z)
    diag = R.residual_diagnostics(x, resid, lags)
    pa = pacf(resid, max_lag)
    n = len(x)
    return {"start": int(x[0]), "end": int(x[-1]), "n": n, "years": x, "residuals": resid, "diagnostics": diag,
            "findings": R.interpret(diag), "acf": np.asarray(diag.acf_values), "pacf": pa,
            "white_noise_band": float(1.96 / np.sqrt(n)),
            "note": "Bars outside the dashed band suggest dependence at that lag; the band is approximate (about 95% under independence)."}


# ---------------------------------------------------------------- conventional vs robust inference
INFERENCE_COLUMNS = ["Method", "Slope (in/decade)", "95% CI low", "95% CI high", "p-value", "Assumes / handles"]


def inference_comparison(df: pd.DataFrame, start: int, end: int, *, n_boot: int = 2000, seed: int = C.RANDOM_SEED) -> pd.DataFrame:
    """Same slope, different uncertainty methods, side by side (inches per decade)."""
    x, y = _xy(df, start, end)
    if len(x) < 8:
        raise LabError(f"At least 8 years are needed; the period {start}-{end} has {len(x)}.")
    t = S.fit_trend(x, y)
    ts = S.theil_sen(x, y)
    bb = S.block_bootstrap_slope(x, y, n_boot=n_boot, seed=seed)
    d = 10.0
    cons_lo, cons_hi = t.ci_conservative_per_decade
    rows = [
        ("OLS, classical", t.slope * d, t.ci_ols[0] * d, t.ci_ols[1] * d, t.p_ols, "independent, equal-variance errors (violated if residuals are autocorrelated)"),
        ("OLS + Newey-West (HAC)", t.slope * d, t.ci_hac[0] * d, t.ci_hac[1] * d, t.p_hac, f"autocorrelation and heteroskedasticity, {t.hac_lags} lags"),
        ("OLS + AR(1) effective n", t.slope * d, t.ci_ar1[0] * d, t.ci_ar1[1] * d, t.p_ar1, f"AR(1) residuals, effective n = {t.n_effective:.1f}"),
        ("Conservative (wider of HAC and AR(1))", t.slope * d, cons_lo, cons_hi, t.p_conservative, "the project's quoted interval"),
        ("Theil-Sen (robust slope)", ts["slope"] * d, ts["ci"][0] * d, ts["ci"][1] * d, float("nan"),
         "robust to outliers; its interval assumes independent errors, so it is likely too narrow here"),
        (f"Circular block bootstrap (block {bb['block_length']}, {bb['n_boot']} draws, seed {bb['seed']})", bb["slope"] * d,
         bb["ci"][0] * d, bb["ci"][1] * d, bb["p_value"], "short-range dependence; blocks shorter than the dependence still understate uncertainty"),
    ]
    out = pd.DataFrame(rows, columns=INFERENCE_COLUMNS)
    out.attrs["period"] = (int(x[0]), int(x[-1]))
    return out


# ---------------------------------------------------------------- change-point scan
def _hinge_rss(Y: np.ndarray, x: np.ndarray, tau: float) -> tuple[np.ndarray, np.ndarray]:
    """RSS (per row of Y) and coefficient matrix for y = a + b z + c max(0, x - tau)."""
    z = x - x.mean()
    X = np.column_stack([np.ones_like(z), z, np.maximum(0.0, x - tau)])
    P = np.linalg.pinv(X)  # (3, n)
    beta = Y @ P.T
    resid = Y - beta @ X.T
    return np.sum(resid**2, axis=1), beta


def changepoint_scan(df: pd.DataFrame, start: int, end: int, *, trim: float = 0.15, n_boot: int = 300,
                     block_length: int | None = None, seed: int = C.RANDOM_SEED) -> dict:
    """Search for one change in slope (continuous broken line) and test it against a straight line.

    For every candidate year tau (excluding the outer ``trim`` fraction) the broken-line model
    ``y = a + b z + c max(0, year - tau)`` is fitted; the sup-F statistic is the largest F for c = 0.
    Because the maximum over many taus and the autocorrelated residuals invalidate the textbook F distribution, the p-value
    comes from a residual circular-block bootstrap under the straight-line null (the whole search is repeated each draw).
    Exploratory: the located year is uncertain, one break is assumed, and a small p does not identify a physical cause.
    """
    x, y = _xy(df, start, end)
    n = len(x)
    if n < MIN_CHANGEPOINT_YEARS:
        raise LabError(f"At least {MIN_CHANGEPOINT_YEARS} years are needed for a change-point scan; the period {start}-{end} has {n}.")
    if not 0.05 <= trim <= 0.40:
        raise LabError(f"trim must be between 0.05 and 0.40; got {trim}.")
    if n_boot < 50:
        raise LabError("n_boot must be at least 50.")
    lo_i, hi_i = int(np.ceil(trim * n)), int(np.floor((1 - trim) * n)) - 1
    taus = x[lo_i:hi_i + 1]
    if len(taus) < 3:
        raise LabError("The trimming leaves fewer than 3 candidate years; widen the period or reduce trim.")
    z = x - x.mean()
    X0 = np.column_stack([np.ones_like(z), z])
    b0 = np.linalg.lstsq(X0, y, rcond=None)[0]
    fitted0 = X0 @ b0
    rss0 = float(np.sum((y - fitted0) ** 2))

    def sup_f(Y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Per-row sup-F and arg-max index over taus."""
        beta0 = np.linalg.lstsq(X0, Y.T, rcond=None)[0].T
        r0 = np.sum((Y - beta0 @ X0.T) ** 2, axis=1)
        fs = np.empty((Y.shape[0], len(taus)))
        for j, tau in enumerate(taus):
            r1, _ = _hinge_rss(Y, x, tau)
            fs[:, j] = (r0 - r1) / np.maximum(r1 / (n - 3), 1e-300)
        return fs.max(axis=1), fs.argmax(axis=1)

    fstat, arg = sup_f(y[None, :])
    j = int(arg[0])
    tau_hat = float(taus[j])
    rss1, beta = _hinge_rss(y[None, :], x, tau_hat)
    b, c = float(beta[0, 1]), float(beta[0, 2])
    # bootstrap null: straight line + resampled circular-block residuals
    block = int(block_length) if block_length is not None else max(2, int(np.ceil(n ** (1 / 3))))
    if not 1 <= block <= n:
        raise LabError(f"block_length must be between 1 and {n}; got {block}.")
    resid = (y - fitted0 - (y - fitted0).mean()) * np.sqrt(n / (n - 2))
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(n_boot, nb))
    idx = ((starts[:, :, None] + np.arange(block)[None, None, :]) % n).reshape(n_boot, -1)[:, :n]
    boot_f, _ = sup_f(fitted0[None, :] + resid[idx])
    p_boot = float((np.sum(boot_f >= fstat[0]) + 1) / (n_boot + 1))
    bic_line = n * np.log(rss0 / n) + 3 * np.log(n)  # 2 mean params + variance
    bic_break = n * np.log(float(rss1[0]) / n) + 5 * np.log(n)  # + slope change + break year
    profile = pd.DataFrame({"Candidate year": taus.astype(int), "F": list(_profile_f(x, y, taus, rss0, n))})
    return {
        "start": int(x[0]), "end": int(x[-1]), "n": n, "trim": trim, "candidates": len(taus),
        "break_year": int(tau_hat), "sup_f": float(fstat[0]), "p_bootstrap": p_boot, "n_boot": n_boot, "block_length": block, "seed": seed,
        "slope_before_per_decade": b * 10.0, "slope_after_per_decade": (b + c) * 10.0, "slope_change_per_decade": c * 10.0,
        "rss_line": rss0, "rss_break": float(rss1[0]), "bic_line": float(bic_line), "bic_break": float(bic_break),
        "bic_prefers_break": bool(bic_break < bic_line), "profile": profile, "fitted_break": _fitted_break(x, y, tau_hat),
        "note": ("Exploratory single-break search. The p-value allows for the search over break years and for short-range "
                 "dependence (block bootstrap) but not for all model misspecification. The break year is poorly determined; "
                 "see the F profile. " + SCIENTIFIC_CAUTION),
    }


def _profile_f(x, y, taus, rss0, n):
    for tau in taus:
        r1, _ = _hinge_rss(y[None, :], x, float(tau))
        yield (rss0 - float(r1[0])) / max(float(r1[0]) / (n - 3), 1e-300)


def _fitted_break(x, y, tau) -> np.ndarray:
    z = x - x.mean()
    X = np.column_stack([np.ones_like(z), z, np.maximum(0.0, x - tau)])
    return X @ np.linalg.lstsq(X, y, rcond=None)[0]


# ---------------------------------------------------------------- acceleration sensitivity
ACCEL_COLUMNS = ["Start year", "End year", "Years", "Acceleration (in/yr^2)", "95% CI low", "95% CI high", "p (conservative)",
                 "Statistically significant"]


def acceleration_sensitivity(df: pd.DataFrame, starts: list[int], ends: list[int], *, min_years: int = 30) -> pd.DataFrame:
    """Quadratic-term estimate over a grid of start and end years; reuses ``fit_acceleration`` (HAC and AR(1), conservative)."""
    if not starts or not ends:
        raise LabError("Provide at least one start year and one end year.")
    rows = []
    for s in sorted(set(int(v) for v in starts)):
        for e in sorted(set(int(v) for v in ends)):
            if e - s + 1 < min_years:
                continue
            try:
                x, y = _xy(df, s, e)
                if len(x) < min_years:
                    continue
                a = S.fit_acceleration(x, y)
            except (LabError, ValueError):
                continue
            lo, hi = a.ci_conservative
            rows.append((s, e, a.n, a.acceleration, lo, hi, a.p_conservative, a.significant))
    return pd.DataFrame(rows, columns=ACCEL_COLUMNS)


def acceleration_summary(grid: pd.DataFrame) -> dict:
    """How consistent the sign and significance are across the grid (descriptive, not a verdict)."""
    if grid.empty:
        return {"n_windows": 0, "share_positive": float("nan"), "share_significant": float("nan"), "text": "No window had enough years."}
    pos = float((grid["Acceleration (in/yr^2)"] > 0).mean())
    sig = float(grid["Statistically significant"].mean())
    text = (f"Across {len(grid)} windows the estimated quadratic term is positive in {pos:.0%} and statistically significant (conservative "
            f"inference, alpha {C.ALPHA:.2f}) in {sig:.0%}. This shows how sensitive the result is to the window; "
            "curvature of a fitted polynomial is not by itself evidence of physical acceleration.")
    return {"n_windows": int(len(grid)), "share_positive": pos, "share_significant": sig, "text": text}


# ---------------------------------------------------------------- end-year sensitivity of the trend
def end_year_sensitivity(df: pd.DataFrame, start: int, ends: list[int], min_years: int = 15) -> pd.DataFrame:
    rows = []
    for e in sorted(set(int(v) for v in ends)):
        x, y = _xy(df, start, e)
        if len(x) < min_years:
            continue
        t = S.fit_trend(x, y)
        lo, hi = t.ci_conservative_per_decade
        rows.append({"Start year": start, "End year": e, "Years": t.n, "Trend (in/decade)": t.slope_per_decade, "95% CI low": lo, "95% CI high": hi})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- outputs
def results_csv(table: pd.DataFrame) -> bytes:
    """UTF-8 CSV; missing values are empty cells."""
    return table.to_csv(index=False, na_rep="", lineterminator="\n").encode("utf-8")


def lab_report_markdown(*, start: int, end: int, params: dict, diag: dict, inference: pd.DataFrame, change: dict | None,
                        accel_summary: dict | None, provenance: dict) -> str:
    """Reproducible report: methodology, parameters, results, limitations, provenance. Contains only computed values."""
    d = diag["diagnostics"]
    lines = [
        "# TIDEVISION AI - Climate Analytics Laboratory report", "",
        f"Period analysed: {start}-{end} ({diag['n']} annual values). Units: inches, relative to the CSIRO 1880 baseline; slopes in inches per decade.", "",
        "## Data and provenance",
        f"- Series: {provenance.get('series', 'analytical series')} (observations: CSIRO source values; processed: NOAA shifted by a constant calibration offset; derived: everything computed below).",
        f"- Dataset SHA-256: {provenance.get('sha256', 'not available')}",
        f"- Provenance status: {provenance.get('origin', 'Origin URL: UNKNOWN')}; {provenance.get('licence', 'Licence: UNVERIFIED')}",
        "", "## Parameters (rerun with these to reproduce)"]
    lines += [f"- {k}: {v}" for k, v in params.items()]
    lines += ["", "## Methodology",
              "- Residual diagnostics of the OLS linear trend: ACF, PACF, Ljung-Box, Durbin-Watson, Jarque-Bera, Breusch-Pagan.",
              "- Uncertainty of the slope by classical OLS, Newey-West HAC, AR(1) effective sample size, Theil-Sen and a circular block bootstrap; the quoted interval is the wider of HAC and AR(1).",
              "- Change-point: sup-F search for one slope change, p-value by block bootstrap under a straight-line null.",
              "- Acceleration: quadratic-term estimate over a grid of windows.", "", "## Residual diagnostics"]
    lines += [f"- {f}" for f in diag["findings"]]
    lines += [f"- n = {d.n}, effective n = {d.n_effective:.1f}, lag-1 autocorrelation = {d.lag1:.2f}, Durbin-Watson = {d.durbin_watson:.2f}", "",
              "## Slope inference (in/decade)", "", "| Method | Slope | 95% CI | p |", "|---|---|---|---|"]
    for r in inference.itertuples(index=False):
        p = "n/a" if pd.isna(r[4]) else f"{r[4]:.3g}"
        lines.append(f"| {r[0]} | {r[1]:+.2f} | {r[2]:+.2f} to {r[3]:+.2f} | {p} |")
    if change:
        lines += ["", "## Change-point scan (exploratory)",
                  f"- Best single break year: {change['break_year']} (sup-F {change['sup_f']:.2f}; bootstrap p {change['p_bootstrap']:.3f}, {change['n_boot']} draws, block {change['block_length']}, seed {change['seed']}).",
                  f"- Slope before {change['slope_before_per_decade']:+.2f}, after {change['slope_after_per_decade']:+.2f} in/decade (change {change['slope_change_per_decade']:+.2f}); BIC prefers {'the broken line' if change['bic_prefers_break'] else 'the straight line'}."]
    if accel_summary:
        lines += ["", "## Acceleration sensitivity (exploratory)", accel_summary["text"]]
    lines += ["", "## Limitations", SCIENTIFIC_CAUTION,
              "Short samples give wide, unstable estimates; all tests are approximate under autocorrelation; the series is a global mean, not a local coastline."]
    return "\n".join(lines) + "\n"


__all__ = ["LabError", "pacf", "diagnostic_suite", "inference_comparison", "changepoint_scan", "acceleration_sensitivity",
           "acceleration_summary", "end_year_sensitivity", "results_csv", "lab_report_markdown", "SCIENTIFIC_CAUTION"]
