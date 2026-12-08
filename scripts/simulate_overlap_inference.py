"""Measure the false-positive rate of trend tests on a 21-year series with NO true trend.

Usage: python -m scripts.simulate_overlap_inference [--reps 2000]
Output: a Markdown table (embedded in docs/MODEL_METHODOLOGY.md). Fully seeded, so the numbers are reproducible.
Synthetic AR(1) noise is used here only to measure test behaviour; it is never analysed as climate data.
"""

from __future__ import annotations

import argparse

import numpy as np

from src.analytics import statistical as S

YEARS = np.arange(1993, 2014, dtype=float)
N = len(YEARS)
ALPHA = 0.05


def _ar1(rng: np.random.Generator, phi: float) -> np.ndarray:
    e = rng.normal(size=N + 50)
    out = np.zeros(N + 50)
    for t in range(1, N + 50):
        out[t] = phi * out[t - 1] + e[t]
    return out[50:]


def run(reps: int = 2000, seed: int = 2026) -> list[dict]:
    rng = np.random.default_rng(seed)
    rows = []
    for phi in (0.0, 0.4, 0.8):
        hits = {"OLS": 0, "Conservative (HAC / AR(1))": 0, "Circular block bootstrap L=3": 0, "Circular block bootstrap L=5": 0}
        for _ in range(reps):
            y = _ar1(rng, phi)
            t = S.fit_trend(YEARS, y)
            hits["OLS"] += t.p_ols < ALPHA
            hits["Conservative (HAC / AR(1))"] += t.p_conservative < ALPHA
            hits["Circular block bootstrap L=3"] += S.block_bootstrap_slope(YEARS, y, block_length=3, n_boot=499)["p_value"] < ALPHA
            hits["Circular block bootstrap L=5"] += S.block_bootstrap_slope(YEARS, y, block_length=5, n_boot=499)["p_value"] < ALPHA
        rows.append({"AR(1) phi": phi, **{k: v / reps for k, v in hits.items()}})
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=2000)
    args = ap.parse_args()
    rows = run(args.reps)
    cols = list(rows[0])
    print("| " + " | ".join(cols) + " |")
    print("|" + "|".join("---" for _ in cols) + "|")
    for r in rows:
        print("| " + " | ".join(f"{v:.3f}" for v in r.values()) + " |")


if __name__ == "__main__":
    main()
