"""Regenerate the number-bearing docs (MODEL_EVALUATION.md, DATA_QUALITY.md) from the live analysis.

Run:  python -m scripts.generate_docs
Nothing in those files is typed by hand, so they cannot drift from the code.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd

from src import config as C
from src.analysis_service import build_bundle
from src.analytics import statistical as S
from src.diagnostics.sensitivity import overlap_difference_inference
from src.evaluation import comparison as K
from src.evaluation import uncertainty as U

DOCS = C.PROJECT_ROOT / "docs"


def md(df: pd.DataFrame, floats: int = 3) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join(f"{v:.{floats}f}" if isinstance(v, float) else str(v) for v in row) + " |")
    return "\n".join(lines)


def _trend_row(label: str, years, values) -> dict:
    t = S.fit_trend(years, values)
    lo, hi = t.ci_conservative
    return {"Series / period": label, "n": t.n, "Trend (in/decade)": t.slope * 10, "Conservative 95% CI low": lo * 10,
            "Conservative 95% CI high": hi * 10}


def _transition_section(pipe) -> list[str]:
    """Generated numbers for how the CSIRO-to-NOAA transition affects trend estimates (computed, never typed)."""
    cl = pipe.cleaned
    ov = cl.dropna(subset=[C.CSIRO_COLUMN, C.NOAA_COLUMN])
    an = pipe.analytical
    rows = [
        _trend_row(f"CSIRO alone, overlap {int(ov[C.YEAR_COLUMN].min())}-{int(ov[C.YEAR_COLUMN].max())}", ov[C.YEAR_COLUMN], ov[C.CSIRO_COLUMN]),
        _trend_row("NOAA alone (uncalibrated), same overlap years", ov[C.YEAR_COLUMN], ov[C.NOAA_COLUMN]),
    ]
    last_csiro = int(cl.loc[cl[C.CSIRO_COLUMN].notna(), C.YEAR_COLUMN].max())
    post = an[an[C.YEAR_COLUMN] > last_csiro]
    if len(post) >= 8:
        rows.append(_trend_row(f"Calibrated NOAA only, {int(post[C.YEAR_COLUMN].min())}-{int(post[C.YEAR_COLUMN].max())}", post[C.YEAR_COLUMN], post[C.SEA_LEVEL_COLUMN]))
    full = an
    rows.append(_trend_row(f"Spliced series, {int(full[C.YEAR_COLUMN].min())}-{int(full[C.YEAR_COLUMN].max())}", full[C.YEAR_COLUMN], full[C.SEA_LEVEL_COLUMN]))
    csiro = cl.dropna(subset=[C.CSIRO_COLUMN])
    rows.append(_trend_row(f"CSIRO only, {int(csiro[C.YEAR_COLUMN].min())}-{int(csiro[C.YEAR_COLUMN].max())}", csiro[C.YEAR_COLUMN], csiro[C.CSIRO_COLUMN]))
    out = ["## Source transition and continuity (generated)\n",
           "Trend estimates by source and period. The two sources are measured differently (CSIRO tide-gauge reconstruction, GIA-corrected; NOAA satellite altimetry, "
           "not GIA-corrected) and the file's annual values are anomalies on their own baselines; trends are compared in in/decade with conservative intervals "
           "(the wider of HAC and AR(1)-adjusted). Short periods give wide intervals, so differences between rows are indicative, not conclusive.\n",
           md(pd.DataFrame(rows)), ""]
    bounds = cl.dropna(subset=[C.LOWER_BOUND_COLUMN, C.UPPER_BOUND_COLUMN])
    if len(bounds):
        half = ((bounds[C.UPPER_BOUND_COLUMN] - bounds[C.LOWER_BOUND_COLUMN]) / 2)
        out += [f"- Measurement uncertainty available in the file: CSIRO +/-1 standard-deviation bounds only (mean half-width {half.mean():.2f} in; "
                f"{half.iloc[0]:.2f} in in {int(bounds[C.YEAR_COLUMN].iloc[0])}, {half.iloc[-1]:.2f} in in {int(bounds[C.YEAR_COLUMN].iloc[-1])}). "
                "The file provides no uncertainty for the NOAA values, and the calibration offset adds its own uncertainty that the bounds do not include.",
                f"- Continuity: CSIRO has {len(csiro)} values ({int(csiro[C.YEAR_COLUMN].min())}-{int(csiro[C.YEAR_COLUMN].max())}), NOAA {int(cl[C.NOAA_COLUMN].notna().sum())} "
                f"({int(cl.dropna(subset=[C.NOAA_COLUMN])[C.YEAR_COLUMN].min())}-{int(cl.dropna(subset=[C.NOAA_COLUMN])[C.YEAR_COLUMN].max())}); "
                f"no year in the analytical series is missing.",
                "- Structural breaks: no change-point test is implemented. The CSIRO-NOAA difference trend and the calibration-window sensitivity above are the available evidence "
                "that the source transition is not a pure level shift.", ""]
    return out


def main() -> None:
    b = build_bundle()
    ev, stamp = b.evaluation, datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out = [f"# Model Evaluation (generated {stamp} by `python -m scripts.generate_docs`)\n",
           "All numbers below are out-of-sample rolling-origin results on the spliced 1880-2023 series (inches). "
           "Re-run the script after any change to data or code.\n", "## Validation design\n",
           md(pd.DataFrame({"Item": list(ev.split), "Value": [str(v) for v in ev.split.values()]})), ""]
    hs = K.horizon_summary(ev.errors, ev.metrics, ev.baselines)
    out += ["## Summary by horizon and phase\n",
            "Validation-phase rankings choose the model; the held-out test phase is reported but never used to choose. "
            "A lower RMSE is **not** evidence of superiority unless the Diebold-Mariano test (last two columns) supports it. "
            "'Forecast cases' are rolling-origin forecasts whose multi-year errors overlap, so they are not independent.\n",
            md(hs[["Horizon", "Phase", "Forecast cases", "Lowest RMSE", "Best baseline", "Best candidate", "Candidate/baseline RMSE",
                   "DM p-value", "Interpretation"]]), ""]
    for h in C.EVAL_HORIZONS:
        out += [f"## Horizon {h} years\n"]
        sub = ev.metrics[ev.metrics.horizon == h].drop(columns=["horizon"])
        out += [md(sub), ""]
        s = K.selection_summary(ev.errors, ev.metrics, ev.baselines, h)
        out += [f"**Selection (validation phase only):** {s['statement']}\n"]
        if len(s["baseline_tests"]):
            out += [md(s["baseline_tests"], 4), ""]
    out += ["## Interval back-test (nominal 95%, horizon 10)\n"]
    rows = []
    for m in ev.errors["model"].unique():
        c = U.backtest_empirical_coverage(ev.errors, m, 10)
        rows.append({"Model": m, "Empirical-interval coverage": c["coverage"], "Mean width (in)": c["mean_width"], "n": c["n"]})
    out += [md(pd.DataFrame(rows)), ""]
    for name, deg in (("Linear trend", 1), ("Quadratic trend", 2)):
        c = U.backtest_ols_coverage(b.series[C.YEAR_COLUMN], b.series[C.SEA_LEVEL_COLUMN], 10, degree=deg)
        out.append(f"- Classical OLS prediction interval, {name}: coverage {c['coverage']:.3f} over {c['n']} forecasts "
                   f"(mean width {c['mean_width']:.2f} in).")
    out += ["", "## Reading these results honestly\n",
            "- Rankings use few independent forecasts (annual data, overlapping multi-year horizons); 'no detectable difference' is common.",
            "- Negative Bias means the model under-predicts the later, faster rise.",
            "- Test-phase numbers were not used to choose models.", ""]
    (DOCS / "MODEL_EVALUATION.md").write_text("\n".join(out), encoding="utf-8")

    pipe = b.pipeline
    q = [f"# Data Quality (generated {stamp} by `python -m scripts.generate_docs`)\n",
         f"Raw dataset validation: **{pipe.raw_validation.status}**; analytical dataset: **{pipe.analytical_validation.status}**.\n",
         "## Raw dataset findings\n", md(pipe.raw_validation.to_frame()), "",
         "## Analytical dataset findings\n", md(pipe.analytical_validation.to_frame()), "",
         "## Checks implemented\n", ", ".join(pipe.raw_validation.checks_run) + "; " + ", ".join(pipe.analytical_validation.checks_run), "",
         "## Cleaning steps applied\n", md(pipe.cleaning_log.to_frame()), "", "## Calibration\n"]
    if pipe.calibration:
        c = pipe.calibration
        q += [f"- Offset {c.offset:+.4f} in from {c.n_used} overlap years ({c.years_used[0]}-{c.years_used[1]}); std {c.offset_std:.3f}.",
              f"- CSIRO-NOAA difference trend {c.diff_trend_slope:+.4f} in/yr (p = {c.diff_trend_p_value:.2g}, {c.diff_trend_p_method}; classical OLS p = {c.diff_trend_p_ols:.2g}, shown for comparison only); "
              f"constant offset adequate: {c.constant_offset_adequate}.",
              f"- Mismatch in {c.boundary_year}: {c.boundary_gap:+.3f} in.", ""] + [f"- {x}" for x in c.caveats] + [""]
    q += ["## CSIRO-NOAA difference trend: inference methods (generated)\n",
          "Same slope, different standard-error methods. The conservative row is the decision rule; OLS ignores serial correlation; bootstrap rows are a sensitivity check "
          "(see `MODEL_METHODOLOGY.md` for their measured error rates).\n",
          md(overlap_difference_inference(pipe.cleaned).round(5), 5), ""]
    q += ["## Sensitivity to the calibration choice\n", md(b.calibration_sensitivity), ""]
    q += _transition_section(pipe)
    (DOCS / "DATA_QUALITY.md").write_text("\n".join(q).rstrip() + "\n", encoding="utf-8")
    print("wrote docs/MODEL_EVALUATION.md and docs/DATA_QUALITY.md")


if __name__ == "__main__":
    main()
