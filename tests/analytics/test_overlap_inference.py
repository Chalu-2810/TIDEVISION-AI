"""Inference for the CSIRO-NOAA overlap difference: robustness to serial correlation, bootstrap sensitivity.

Fixtures marked SYNTHETIC are hand-written or seeded noise series used only to check statistical behaviour;
the REAL tests use the shipped dataset.
"""

import numpy as np
import pandas as pd
import pytest

from src import config as C
from src.analytics import statistical as S
from src.data.calibration import calibrate, calibration_disclosure
from src.data.pipeline import run_pipeline
from src.diagnostics.sensitivity import overlap_difference_inference

YEARS = np.arange(1993, 2014, dtype=float)

# SYNTHETIC: AR(1)-persistent noise (phi = 0.8) with NO true trend; OLS calls it a significant trend, robust inference does not.
PERSISTENT_NOISE = [-0.24, -0.26, -0.10, -0.15, -0.13, -0.17, -0.25, -0.23, -0.17, -0.28, -0.22, -0.42, -0.44, -0.27,
                    -0.24, -0.14, 0.00, 0.06, 0.08, 0.13, 0.11]


def _ar1(rng, n, phi):
    e = rng.normal(size=n + 50)
    out = np.zeros(n + 50)
    for t in range(1, n + 50):
        out[t] = phi * out[t - 1] + e[t]
    return out[50:]


# ------------------------------------------------------------------ bootstrap implementation (SYNTHETIC inputs)
def test_bootstrap_is_deterministic_and_seed_dependent():
    y = 0.03 * (YEARS - YEARS[0]) + np.random.default_rng(1).normal(0, 0.1, 21)
    a = S.block_bootstrap_slope(YEARS, y, block_length=3, n_boot=500, seed=5)
    b = S.block_bootstrap_slope(YEARS, y, block_length=3, n_boot=500, seed=5)
    c = S.block_bootstrap_slope(YEARS, y, block_length=3, n_boot=500, seed=6)
    assert a == b and a["ci"] != c["ci"]


def test_bootstrap_detects_clear_trend_and_covers_truth():
    y = 0.05 * (YEARS - YEARS[0]) + np.random.default_rng(2).normal(0, 0.05, 21)
    r = S.block_bootstrap_slope(YEARS, y, block_length=3)
    assert r["p_value"] < 0.01 and r["ci"][0] < 0.05 < r["ci"][1]
    assert r["slope"] == pytest.approx(S.fit_trend(YEARS, y).slope)
    assert r["p_value"] >= 1 / (r["n_boot"] + 1)  # never exactly zero


@pytest.mark.parametrize("kwargs,match", [
    ({"years": YEARS[:5], "values": np.arange(5.0)}, "At least 8"),
    ({"years": YEARS, "values": np.arange(20.0)}, "same length"),
    ({"years": YEARS, "values": np.append(np.arange(20.0), np.nan)}, "Non-finite"),
    ({"years": np.ones(21), "values": np.arange(21.0)}, "constant"),
    ({"years": YEARS, "values": np.arange(21.0), "block_length": 0}, "block_length"),
    ({"years": YEARS, "values": np.arange(21.0), "block_length": 22}, "block_length"),
])
def test_bootstrap_rejects_bad_input(kwargs, match):
    with pytest.raises(ValueError, match=match):
        S.block_bootstrap_slope(**kwargs)


def test_measured_error_rates_support_the_documented_choice():
    """Monte Carlo (seeded) behind docs/MODEL_METHODOLOGY.md: classical OLS is badly optimistic under persistence,
    the conservative rule is much closer to nominal, and the bootstrap is a sensitivity check that is itself liberal."""
    rng = np.random.default_rng(2026)
    reps = 400
    rate = {"ols": 0, "cons": 0, "boot": 0}
    for _ in range(reps):
        y = _ar1(rng, 21, 0.8)
        t = S.fit_trend(YEARS, y)
        rate["ols"] += t.p_ols < C.ALPHA
        rate["cons"] += t.p_conservative < C.ALPHA
        rate["boot"] += S.block_bootstrap_slope(YEARS, y, block_length=3, n_boot=199)["p_value"] < C.ALPHA
    ols, cons, boot = (rate[k] / reps for k in ("ols", "cons", "boot"))
    assert ols > 0.35 and cons < ols - 0.15  # measured ~0.49 vs ~0.19 at phi = 0.8
    assert boot > 0.25  # measured ~0.38: the bootstrap does NOT repair a short, persistent series
    iid = np.random.default_rng(7)
    fp = sum(S.fit_trend(YEARS, iid.normal(size=21)).p_conservative < C.ALPHA for _ in range(reps)) / reps
    assert fp < 0.10  # measured ~0.04 with iid noise


# ------------------------------------------------------------------ calibration regression (the corrected defect)
def _frame_from_difference(diff):
    csiro = np.linspace(2.0, 8.0, 21)
    return pd.DataFrame({C.YEAR_COLUMN: YEARS.astype(int), C.CSIRO_COLUMN: csiro, C.NOAA_COLUMN: csiro - np.asarray(diff)})


def test_calibration_uses_autocorrelation_robust_p_value():  # SYNTHETIC persistent noise
    cal = calibrate(_frame_from_difference(PERSISTENT_NOISE))
    t = S.fit_trend(YEARS, np.asarray(PERSISTENT_NOISE))
    assert t.p_ols < 0.05 < t.p_conservative  # the old OLS rule would have declared the offset inadequate
    assert cal.diff_trend_p_value == pytest.approx(t.p_conservative)
    assert cal.diff_trend_p_ols == pytest.approx(t.p_ols)
    assert cal.diff_trend_p_method.startswith("conservative")
    assert cal.constant_offset_adequate is True


def test_calibration_still_flags_real_overlap_trend():  # REAL data
    res = run_pipeline()
    cal = res.calibration
    t = S.fit_trend(res.cleaned.dropna(subset=[C.CSIRO_COLUMN, C.NOAA_COLUMN])[C.YEAR_COLUMN],
                    (res.cleaned[C.CSIRO_COLUMN] - res.cleaned[C.NOAA_COLUMN]).dropna())
    assert cal.diff_trend_p_value == pytest.approx(t.p_conservative)
    assert cal.diff_trend_p_ols < cal.diff_trend_p_value < C.ALPHA  # OLS is the most optimistic; the conclusion survives
    assert cal.constant_offset_adequate is False
    assert "conservative" in calibration_disclosure(cal, "spliced", last_year=2023)
    assert "p_ols" not in calibration_disclosure(cal, "spliced")  # internal name never leaks into text


def test_short_overlap_falls_back_to_ols_and_says_so():  # SYNTHETIC: 8 overlap years < 10 required, so use min_overlap_years=5
    csiro = np.linspace(2, 4, 7)
    df = pd.DataFrame({C.YEAR_COLUMN: np.arange(2005, 2012), C.CSIRO_COLUMN: csiro, C.NOAA_COLUMN: csiro - 0.1 - 0.01 * np.arange(7)})
    cal = calibrate(df, min_overlap_years=5)
    assert cal.diff_trend_p_method.startswith("ols")


def test_inference_table_on_real_data():
    res = run_pipeline()
    tab = overlap_difference_inference(res.cleaned, n_boot=999)
    methods = list(tab["Method"])
    assert methods[0].startswith("OLS") and any("bootstrap" in m for m in methods) and any("Theil" in m for m in methods)
    p = tab.set_index("Method")["p-value"]
    assert p["Conservative (decision rule)"] == pytest.approx(res.calibration.diff_trend_p_value)
    assert p["OLS (classical)"] < p["Newey-West HAC"] < p["Conservative (decision rule)"]
    assert (tab["CI low"] < tab["Slope (in/yr)"]).all() and (tab["Slope (in/yr)"] < tab["CI high"]).all()
