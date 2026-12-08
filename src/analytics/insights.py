"""Data-driven insights. Every sentence is built from a computed statistic (nothing is hard-coded).

Each :class:`Insight` carries the numbers it was built from in ``evidence`` so the
UI/report can show provenance and tests can verify the wording follows the data.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd
from scipy import stats

from src import config as C
from src.analytics import descriptive as D
from src.analytics import statistical as S
from src.analytics import trends as T


@dataclass(frozen=True)
class Insight:
    key: str
    text: str
    level: str  # "info" | "caution" | "warning"
    evidence: dict = field(default_factory=dict)


def _trend_insight(df: pd.DataFrame) -> Insight:
    t = S.fit_trend(df[C.YEAR_COLUMN], df[C.SEA_LEVEL_COLUMN])
    lo, hi = t.ci_conservative_per_decade
    direction = "positive (rising)" if t.slope > 0 else "negative (falling)" if t.slope < 0 else "flat"
    sig = ("statistically distinguishable from zero" if t.p_conservative < C.ALPHA
           else "not statistically distinguishable from zero")
    return Insight("trend",
                   f"The estimated linear trend over {t.start_year}-{t.end_year} is {direction}: "
                   f"{t.slope_per_decade:+.2f} in/decade ({t.slope_mm_per_year:+.2f} mm/yr), conservative 95% CI "
                   f"{lo:+.2f} to {hi:+.2f}, {sig} (p = {t.p_conservative:.2g}). This is a fitted estimate; the "
                   f"observed change over the period was {df[C.SEA_LEVEL_COLUMN].iloc[-1] - df[C.SEA_LEVEL_COLUMN].iloc[0]:+.2f} in.",
                   "info", {"slope_per_decade": t.slope_per_decade, "ci": (lo, hi), "p": t.p_conservative})


def _period_insight(df: pd.DataFrame) -> Insight | None:
    try:
        cmp_ = T.recent_vs_earlier(df)
    except ValueError:
        return None
    e, r, c = cmp_["earlier"], cmp_["recent"], cmp_["comparison"]
    pct = D.pct_change_in_rate(e.slope, r.slope)
    pct_txt = f" ({pct:+.0f}% relative to the earlier rate)" if pct is not None else ""
    if c["p_value"] < C.ALPHA:
        verdict = "a statistically detectable difference"
        level = "info"
    else:
        verdict = "no statistically detectable difference"
        level = "caution"
    return Insight("recent_vs_earlier",
                   f"The estimated trend since {r.start_year} ({r.slope_per_decade:+.2f} in/decade) compared with "
                   f"{e.start_year}-{e.end_year} ({e.slope_per_decade:+.2f} in/decade){pct_txt}: {verdict} "
                   f"(z = {c['z']:.1f}).", level, {"earlier": e.slope, "recent": r.slope, **c})


def _variability_insight(df: pd.DataFrame) -> Insight | None:
    chg = D.annual_changes(df).dropna()
    split = C.RECENT_START_YEAR
    a = chg[chg[C.YEAR_COLUMN] < split]["Annual Change"]
    b = chg[chg[C.YEAR_COLUMN] >= split]["Annual Change"]
    if len(a) < 10 or len(b) < 10:
        return None
    p = float(stats.levene(a, b).pvalue)
    verdict = "differs" if p < C.ALPHA else "does not differ detectably"
    return Insight("variability",
                   f"Year-to-year variability (std of annual change) is {a.std():.2f} in before {split} and {b.std():.2f} in "
                   f"from {split}; it {verdict} between the periods (Levene p = {p:.2g}).",
                   "info", {"std_before": float(a.std()), "std_after": float(b.std()), "p": p})


def _anomaly_insight(df: pd.DataFrame) -> Insight:
    an = D.detect_anomalies(df)
    if an.empty:
        return Insight("anomalies", "No year-over-year change is an outlier by the robust z-score rule (|z| > 3.5).",
                       "info", {"count": 0})
    years = ", ".join(f"{int(y)} ({c:+.2f} in)" for y, c in zip(an[C.YEAR_COLUMN], an["Annual Change"], strict=True))
    return Insight("anomalies", f"{len(an)} unusual annual change(s) by the robust z-score rule: {years}.",
                   "caution", {"count": len(an), "years": an[C.YEAR_COLUMN].tolist()})


def _source_insight(sensitivity: pd.DataFrame, agreement: dict | None) -> Insight | None:
    spliced = sensitivity[sensitivity["Series"].str.startswith("Spliced")]
    if spliced.empty:
        return None
    lvl = spliced["Latest level (in)"]
    spread = float(lvl.max() - lvl.min())
    text = (f"The calibration window changes the latest spliced level by up to {spread:.2f} in "
            f"({float(lvl.min()):.2f} to {float(lvl.max()):.2f} in)")
    level = "caution" if spread > C.BOUNDARY_JUMP_WARN else "info"
    if agreement is not None:
        td = agreement["trend_difference"]
        text += (f"; the CSIRO-NOAA difference itself trends {td.slope:+.3f} in/yr over {agreement['years'][0]}-"
                 f"{agreement['years'][1]} (conservative p = {td.p_conservative:.2g}), so a single offset is "
                 f"{'not adequate' if td.p_conservative < C.ALPHA else 'not contradicted by the data'}.")
    else:
        text += "."
    return Insight("source_materiality", text, level, {"spread": spread})


def _model_insight(selection: dict | None, diag) -> Insight | None:
    if selection is None:
        return None
    text = selection["statement"]
    if diag is not None and diag.ljung_box_p < C.ALPHA:
        text += (f" In-sample residuals of the linear trend are autocorrelated (lag-1 r = {diag.lag1:.2f}), so "
                 "in-sample fit statistics overstate predictive skill.")
    level = "caution" if "baseline" in text.lower() else "info"
    return Insight("model_suitability", text, level, {"selected": selection["selected"]})


def generate_insights(df: pd.DataFrame, *, calibration_sensitivity: pd.DataFrame | None = None,
                      agreement: dict | None = None, selection: dict | None = None, diag=None) -> list[Insight]:
    """Compute the insight list from the analytical series (and optional extra analyses)."""
    items = [_trend_insight(df), _period_insight(df), _variability_insight(df), _anomaly_insight(df)]
    if calibration_sensitivity is not None:
        items.append(_source_insight(calibration_sensitivity, agreement))
    items.append(_model_insight(selection, diag))
    return [i for i in items if i is not None]
