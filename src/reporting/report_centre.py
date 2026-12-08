"""Report Centre: six reproducible report types from one markdown-first pipeline (no Streamlit).

Every report is built once as Markdown plus a set of named tables; the Markdown file, the PDF, the CSV bundle and the JSON
manifest are all rendered from that single ``Report`` object, so a download cannot differ from what the page previews. It reuses
the existing analytics: ``analysis_service`` (trends, insights, selection), ``analytics.explorer`` (period statistics),
``analytics.predictive`` (Stage 4 comparison and report), ``analytics.model_intel`` (Stage 5) and ``analytics.uncertainty_lab``
(Stage 6). PDF uses reportlab, which the project already depends on; no new dependency is introduced.

Governance (kept in every report): the dataset origin URL and retrieval date are reported as recorded in the source registry
(currently UNKNOWN) and the licence as UNVERIFIED; reports contain derived statistics and forecasts, never the dataset's rows; the
series is one CSIRO-NOAA splice by a constant offset; forecasts are statistical extrapolations, not official climate projections;
prediction intervals are not confidence intervals; polynomial curvature is not evidence of physical acceleration.
"""

from __future__ import annotations

import hashlib
import io
import json
import platform
import re
import zipfile
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
from xml.sax.saxutils import escape

import numpy as np
import pandas as pd
import scipy

from src import config as C
from src.analysis_service import AnalysisBundle
from src.analytics import explorer as EX
from src.analytics import model_intel as MI
from src.analytics import predictive as P
from src.analytics import uncertainty_lab as UL
from src.data.calibration import calibration_disclosure
from src.data.provenance import verify_dataset_checksum
from src.models import forecasting as F
from src.reporting import exports as E
from src.visualization.dashboard_components import provenance_badges

BOOTSTRAP_SEED = 20240601
BOOTSTRAP_DRAWS = 200
MIN_HISTORY_YEARS = 10
MANIFEST_VERSION = 1

EXECUTIVE, HISTORICAL, PREDICTIVE, MODELS, UNCERTAINTY, PROVENANCE = (
    "executive", "historical", "predictive", "models", "uncertainty", "provenance")

#: report type -> (label, one-line description, parameters genuinely supported by the underlying modules)
REPORT_TYPES: dict[str, dict] = {
    EXECUTIVE: {"label": "Executive climate intelligence report",
                "description": "One-document summary: trends, model evidence, a statistical forecast and the limits of all of it.",
                "params": ("model", "horizon", "level")},
    HISTORICAL: {"label": "Historical sea-level analysis report",
                 "description": "Descriptive statistics, decadal table and conservative trend for a chosen period of the record.",
                 "params": ("period",)},
    PREDICTIVE: {"label": "Predictive forecast report",
                 "description": "Stage 4 forecast: a chosen training window and horizon, with validation-selected model and prediction intervals.",
                 "params": ("period", "horizon", "level", "model", "model_set")},
    MODELS: {"label": "Model comparison report",
             "description": "Stage 5 evidence: pairwise Diebold-Mariano tests with Holm adjustment, skill, selection trace, bias, eras.",
             "params": ("period", "horizon", "model_set")},
    UNCERTAINTY: {"label": "Uncertainty and sensitivity report",
                  "description": "Stage 6 evidence: realised interval coverage, error tails, four-way uncertainty decomposition, bootstrap.",
                  "params": ("period", "horizon", "level", "model", "model_set")},
    PROVENANCE: {"label": "Data provenance and methodology report",
                 "description": "Checksum, registry status, validation, calibration, methodology and governance rules.",
                 "params": ()},
}
MODEL_SETS = {"registry": "Accepted registry (Phase 6)", "extended": "Accepted registry + Stage 4 extensions"}

CLASS_OBSERVED = "Observed"
CLASS_PROCESSED = "Processed"
CLASS_ESTIMATE = "Statistical estimate"
CLASS_FORECAST = "Forecast"
CLASS_METADATA = "Metadata"

READING_GUIDE = [
    f"- **{CLASS_OBSERVED}**: CSIRO tide-gauge values as they appear in the source file (1880-2013).",
    f"- **{CLASS_PROCESSED}**: NOAA satellite values shifted by a constant offset to join the CSIRO scale (2014 onward in the spliced series); "
    "an assumption-based splice, not shown to be homogeneous.",
    f"- **{CLASS_ESTIMATE}**: quantities computed from the record (trends, errors, test results). They describe this one record; "
    "they are not physical laws.",
    f"- **{CLASS_FORECAST}**: model-generated statistical extrapolations. They are not official climate projections and carry no scenario assumptions.",
]
LIMITS_SHORT = (
    "Statistical analysis of one spliced global-mean record (CSIRO joined to processed NOAA by a constant offset). Forecasts are "
    "statistical extrapolations, not official climate projections; prediction intervals are not confidence intervals; polynomial "
    "curvature is not evidence of physical acceleration; the held-out test period is only about 20 years and consecutive forecasts overlap.")


class ReportError(ValueError):
    """Invalid report configuration or insufficient data for the requested report."""


# ------------------------------------------------------------------ configuration
@dataclass(frozen=True)
class ReportConfig:
    """User-selectable report parameters. Parameters a report type does not support must be left at their defaults."""

    report_type: str
    start_year: int | None = None
    end_year: int | None = None
    horizon: int = 10
    model: str | None = None
    level: float = C.CONFIDENCE_LEVEL
    model_set: str = "registry"


def _model_names(model_set: str) -> list[str]:
    return list(P.model_factories(model_set == "extended"))


def resolve_config(df: pd.DataFrame, cfg: ReportConfig, default_model: str) -> ReportConfig:
    """Validate ``cfg`` against the record and what the report type supports; fill defaults. Raises :class:`ReportError`."""
    if cfg.report_type not in REPORT_TYPES:
        raise ReportError(f"Unknown report type {cfg.report_type!r}. Choose one of {sorted(REPORT_TYPES)}.")
    spec = REPORT_TYPES[cfg.report_type]["params"]
    first, last = int(df[C.YEAR_COLUMN].min()), int(df[C.YEAR_COLUMN].max())
    defaults = ReportConfig(cfg.report_type)
    if "period" not in spec and (cfg.start_year, cfg.end_year) != (None, None):
        raise ReportError(f"The {cfg.report_type} report does not support a custom analysis period (it uses the full record).")
    for name in ("horizon", "level", "model", "model_set"):
        if name not in spec and getattr(cfg, name) != getattr(defaults, name):
            raise ReportError(f"The {cfg.report_type} report does not support the '{name}' option.")
    if "period" in spec:
        start = first if cfg.start_year is None else cfg.start_year
        end = last if cfg.end_year is None else cfg.end_year
        if isinstance(start, bool) or isinstance(end, bool) or not isinstance(start, (int, np.integer)) or not isinstance(end, (int, np.integer)):
            raise ReportError("Start and end years must be whole numbers.")
        start, end = int(start), int(end)
        if start > end:
            raise ReportError(f"The start year ({start}) is after the end year ({end}).")
        if start < first or end > last:
            raise ReportError(f"The period {start}-{end} lies outside the available record ({first}-{last}).")
        need = MIN_HISTORY_YEARS if cfg.report_type == HISTORICAL else C.MIN_TRAIN_YEARS + 20 + 1
        if end - start + 1 < need:
            raise ReportError(f"The period {start}-{end} has {end - start + 1} years; this report needs at least {need}.")
    else:
        start, end = first, last
    if cfg.model_set not in MODEL_SETS:
        raise ReportError(f"Unknown model set {cfg.model_set!r}.")
    horizon = cfg.horizon
    if "horizon" in spec:
        if isinstance(horizon, bool) or not isinstance(horizon, (int, np.integer)) or not 1 <= horizon <= C.MAX_FORECAST_HORIZON:
            raise ReportError(f"The horizon must be a whole number from 1 to {C.MAX_FORECAST_HORIZON}.")
        if cfg.report_type in (MODELS, UNCERTAINTY) and horizon not in C.EVAL_HORIZONS:
            raise ReportError(f"This report analyses evaluated horizons only: {list(C.EVAL_HORIZONS)}.")
    if "level" in spec and cfg.level not in P.LEVELS:
        raise ReportError(f"The prediction-interval level must be one of {P.LEVELS}.")
    model = cfg.model
    if "model" in spec:
        names = _model_names(cfg.model_set) if cfg.report_type in (PREDICTIVE, UNCERTAINTY) else list(F.available_models())
        if model is None and cfg.report_type == PREDICTIVE:
            pass  # resolved in build_report to the model the validation phase selects for this configuration
        else:
            if model is None:
                model = "Quadratic trend" if cfg.report_type == UNCERTAINTY and "Quadratic trend" in names else default_model
            if model not in names:
                raise ReportError(f"Model {model!r} is not available in this model set. Choose one of {names}.")
    return ReportConfig(cfg.report_type, start, end, int(horizon), model, float(cfg.level), cfg.model_set)


# ------------------------------------------------------------------ markdown helpers
def _is_p_column(name: str) -> bool:
    n = str(name).strip().lower()
    return n == "p" or n.startswith(("p ", "p-value", "p(", "dm p"))


def markdown_table(df: pd.DataFrame, decimals: int = 3) -> list[str]:
    """GitHub-style table; NaN shown as n/a; pipes in cells escaped; tiny p-values shown as <0.001 (CSV keeps full precision)."""
    def cell(v, col="") -> str:
        if isinstance(v, (float, np.floating)):
            if not np.isfinite(v):
                return "n/a"
            if _is_p_column(col) and 0 <= v < 0.001:
                return "<0.001"
            return f"{v:.{decimals}f}"
        if isinstance(v, (bool, np.bool_)):
            return "yes" if v else "no"
        return str(v).replace("|", "/")
    out = ["| " + " | ".join(str(c).replace("|", "/") for c in df.columns) + " |", "|" + "---|" * len(df.columns)]
    cols = list(df.columns)
    out += ["| " + " | ".join(cell(v, c) for v, c in zip(row, cols, strict=True)) + " |" for row in df.itertuples(index=False)]
    return out


@dataclass
class _Parts:
    summary: list[str]
    sections: list[str]  # markdown, each beginning with a "## " heading
    tables: dict[str, tuple[pd.DataFrame, str]] = field(default_factory=dict)  # name -> (frame, class)


def _provenance_info(bundle: AnalysisBundle) -> dict:
    badges = [t for t, _ in provenance_badges(bundle)]
    return {"series": f"analytical series ({bundle.pipeline.series})",
            "sha256": verify_dataset_checksum().get("actual") or "not available",
            "checksum_status": bundle.pipeline.provenance["input_file"]["integrity"]["status"],
            "origin": "; ".join(t for t in badges if t.startswith(("Origin", "Retrieval"))) or "Origin URL: UNKNOWN",
            "licence": next((t for t in badges if t.startswith("Licence")), "Licence: UNVERIFIED")}


def _provenance_section(bundle: AnalysisBundle, prov: dict) -> str:
    pipe = bundle.pipeline
    df = bundle.series
    first, last = int(df[C.YEAR_COLUMN].min()), int(df[C.YEAR_COLUMN].max())
    lines = ["## Dataset and provenance",
             f"- Series: {prov['series']}, {first}-{last}, {len(df)} annual values; unit {C.UNIT} (anomaly relative to the CSIRO 1880 baseline).",
             f"- Dataset SHA-256: {prov['sha256']} (registry check: {prov['checksum_status']}).",
             f"- Provenance status: {prov['origin']}; {prov['licence']}.",
             f"- Validation: raw data {pipe.raw_validation.status}; analytical series {pipe.analytical_validation.status}.",
             "- This report contains derived statistics and forecasts only. It does not redistribute the dataset's rows, because the licence is unverified.",
             "- " + calibration_disclosure(pipe.calibration, pipe.series, last_year=last)]
    return "\n".join(lines)


def _reading_section() -> str:
    return "\n".join(["## How to read this report", "Content is labelled by kind:"] + READING_GUIDE)


def _limitations_section(extra: list[str] | None = None) -> str:
    lines = ["## Limitations and uncertainty", LIMITS_SHORT, ""]
    lines += [f"- {w}" for w in (extra or [])]
    lines += ["- This report contains derived statistics and forecasts only; the dataset's own rows are not redistributed because its licence is unverified.",
              "- Prediction intervals describe where a future annual value is expected to fall given past forecast errors; they are not confidence intervals for any parameter.",
              "- Statistical uncertainty on this record is not physical or scenario uncertainty. Global mean only; nothing here describes a particular coastline."]
    return "\n".join(lines)


def _repro_section(cfg: ReportConfig, prov: dict) -> str:
    spec = REPORT_TYPES[cfg.report_type]["params"]
    rows = [f"- Report type: {cfg.report_type}"]
    if "period" in spec:
        rows.append(f"- Analysis period: {cfg.start_year}-{cfg.end_year}")
    if "horizon" in spec:
        rows.append(f"- Forecast / evaluation horizon: {cfg.horizon} years")
    if "level" in spec:
        rows.append(f"- Prediction-interval level: {int(cfg.level * 100)}%")
    if "model" in spec:
        rows.append(f"- Model: {cfg.model}")
    if "model_set" in spec:
        rows.append(f"- Model set: {MODEL_SETS[cfg.model_set]}")
    rows += [f"- Dataset SHA-256: {prov['sha256']}",
             f"- Software: {C.APP_NAME} {C.VERSION}; Python {platform.python_version()}; numpy {np.__version__}; pandas {pd.__version__}; scipy {scipy.__version__}",
             f"- Randomness: bootstrap seed {BOOTSTRAP_SEED} ({BOOTSTRAP_DRAWS} draws) wherever a bootstrap is used; nothing else is random.",
             "- Regenerating with the same dataset, configuration and software versions reproduces this report exactly, apart from the generation timestamp. "
             "The accompanying JSON manifest records the content SHA-256, the parameters and every table's checksum."]
    return "\n".join(["## Reproducibility"] + rows)


# ------------------------------------------------------------------ report builders
def _forecast_headline(bundle: AnalysisBundle, model: str, horizon: int, level: float) -> tuple[list[str], pd.DataFrame, F.ForecastResult]:
    fc = F.forecast(bundle.series, model, horizon, level=level, error_table=bundle.evaluation.errors)
    frame = fc.to_frame().drop(columns=["Observed (in)", "Label"], errors="ignore")
    last = frame.iloc[-1]
    lo = last[f"Empirical {int(level * 100)}% lower (in)"]
    hi = last[f"Empirical {int(level * 100)}% upper (in)"]
    band = ("prediction interval not available (too few backtest errors)" if pd.isna(lo) else f"{int(level * 100)}% prediction interval {lo:.2f} to {hi:.2f} in")
    text = (f"A statistical extrapolation with {model} gives {last['Forecast (in)']:.2f} in for {int(last['Year'])}, {band}. "
            "This is a model-generated extrapolation of the record, not an official climate projection.")
    return [text], frame, fc


def _build_executive(bundle: AnalysisBundle, cfg: ReportConfig, prov: dict) -> _Parts:
    df = bundle.series
    first, last = int(df[C.YEAR_COLUMN].min()), int(df[C.YEAR_COLUMN].max())
    full = bundle.period_table.iloc[0]
    headline, frame, fc = _forecast_headline(bundle, str(cfg.model), cfg.horizon, cfg.level)
    ev = bundle.evaluation
    m = ev.metrics[ev.metrics["horizon"] == bundle.selection_horizon][["model", "phase", "n", "MAE", "RMSE", "Bias", "RMSE vs best baseline"]]
    summary = [
        f"The {first}-{last} record ({len(df)} annual values, {prov['series']}) shows an estimated linear trend of {full['Trend (in/decade)']:.2f} in/decade "
        f"(conservative 95% interval {full['95% CI low']:.2f} to {full['95% CI high']:.2f}; effective sample size about {full['Effective n']:.0f}).",
        f"Model evidence: {bundle.selection['statement']}"] + headline + [
        "All results describe this single spliced record statistically; none is a physical-climate or scenario statement."]
    sections = [
        "## Executive summary\n" + "\n".join(f"- {s}" for s in summary),
        _reading_section(),
        _provenance_section(bundle, prov),
        "## Key findings (computed from the data)\n" + "\n".join(f"- {i.text}" for i in bundle.insights),
        f"## Trends by period [{CLASS_ESTIMATE}]\nOLS slope; interval from the larger of HAC and AR(1) effective-n standard errors.\n\n"
        + "\n".join(markdown_table(bundle.period_table)),
        f"## Out-of-sample model comparison at {bundle.selection_horizon} years [{CLASS_ESTIMATE}]\n"
        f"Validation phase selects; the test phase is reported only. {bundle.selection['statement']}\n\n" + "\n".join(markdown_table(m)),
        f"## Forecast: {cfg.model}, {cfg.horizon} years [{CLASS_FORECAST}]\n"
        f"Trained on {fc.train_start}-{fc.train_end}. {fc.label}.\n\n" + "\n".join(markdown_table(frame, 2)),
        f"## Calibration sensitivity [{CLASS_ESTIMATE}]\nHow the CSIRO-NOAA overlap choice moves the spliced level.\n\n"
        + "\n".join(markdown_table(bundle.calibration_sensitivity)),
        _limitations_section(), _repro_section(cfg, prov)]
    tables = {"trends_by_period": (bundle.period_table, CLASS_ESTIMATE), "model_metrics": (m, CLASS_ESTIMATE),
              "forecast": (frame, CLASS_FORECAST), "calibration_sensitivity": (bundle.calibration_sensitivity, CLASS_ESTIMATE)}
    return _Parts(summary, sections, tables)


def _build_historical(bundle: AnalysisBundle, cfg: ReportConfig, prov: dict) -> _Parts:
    sel = EX.select_period(bundle.series, int(cfg.start_year or 0), int(cfg.end_year or 0))
    if len(sel) < MIN_HISTORY_YEARS:
        raise ReportError(f"Only {len(sel)} years in {cfg.start_year}-{cfg.end_year}; at least {MIN_HISTORY_YEARS} are needed.")
    st = EX.period_stats(sel)
    tr = EX.trend_summary(sel)
    dec = EX.decadal_table(sel)
    out = EX.annual_change_outliers(sel)
    comp = sel[C.SOURCE_COLUMN].value_counts().rename_axis("Source").reset_index(name="Years") if C.SOURCE_COLUMN in sel else pd.DataFrame()
    stat_rows = [("First level (in)", st.first_value), ("Last level (in)", st.last_value), ("Net change (in)", st.net_change),
                 ("Mean (in)", st.mean), ("Minimum (in)", st.minimum), ("Year of minimum", int(st.minimum_year)),
                 ("Maximum (in)", st.maximum), ("Year of maximum", int(st.maximum_year)), ("Std dev (in)", st.std),
                 ("Mean annual change (in/yr)", st.mean_annual_change)]
    stats_frame = pd.DataFrame({"Statistic": [r[0] for r in stat_rows], "Value": pd.Series([r[1] for r in stat_rows], dtype=object)})
    summary = [f"Over {st.start_year}-{st.end_year} ({st.n} years) the processed series changed by {st.net_change:+.2f} in "
               f"(from {st.first_value:.2f} to {st.last_value:.2f} in); the mean annual change was {st.mean_annual_change:+.3f} in/yr."]
    if tr:
        summary.append(f"Estimated linear trend {tr['slope_per_decade']:+.2f} in/decade, conservative 95% interval {tr['ci_low']:.2f} to {tr['ci_high']:.2f} "
                       f"(effective sample size about {tr['n_effective']:.1f}). Classical OLS significance is "
                       f"{'overstated for this period' if tr['ols_overstates_significance'] else 'not contradicted by the conservative test'}.")
    summary.append("These are descriptive statistics and a linear-trend estimate for the chosen period of one spliced record, not statements about physical causes or acceleration.")
    sections = ["## Executive summary\n" + "\n".join(f"- {s}" for s in summary), _reading_section(), _provenance_section(bundle, prov),
                f"## Period statistics {cfg.start_year}-{cfg.end_year} [{CLASS_ESTIMATE}]\n" + "\n".join(markdown_table(stats_frame, 3))]
    if len(comp):
        sections.append(f"## Source composition of the period\nYears from each source in the selected period ({CLASS_OBSERVED} = CSIRO; {CLASS_PROCESSED} = NOAA, shifted).\n\n"
                        + "\n".join(markdown_table(comp)))
    sections.append(f"## Decadal summary [{CLASS_ESTIMATE}]\nPartial decades are labelled and excluded from decade-to-decade change.\n\n" + "\n".join(markdown_table(dec)))
    if tr:
        sections.append(f"## Linear trend [{CLASS_ESTIMATE}]\n{tr['method']}. Limits: {tr['limits']}\n\n" + "\n".join(markdown_table(pd.DataFrame(
            [{"Start": tr["start_year"], "End": tr["end_year"], "Years": tr["n"], "Trend (in/decade)": tr["slope_per_decade"],
              "95% low": tr["ci_low"], "95% high": tr["ci_high"], "p (conservative)": tr["p_conservative"], "p (OLS, optimistic)": tr["p_ols"],
              "Residual lag-1 r": tr["residual_lag1"], "Effective n": tr["n_effective"]}]))))
    sections.append("## Unusual annual changes\nFlagged by the existing robust z-score rule; nothing is removed or adjusted.\n\n"
                    + ("\n".join(markdown_table(out)) if len(out) else "None flagged in this period."))
    sections += [_limitations_section(["A trend in a short period mixes signal with year-to-year variability; the 2013-2014 source change falls inside periods that cross it."]),
                 _repro_section(cfg, prov)]
    tables: dict[str, tuple[pd.DataFrame, str]] = {"period_statistics": (stats_frame, CLASS_ESTIMATE), "decadal_summary": (dec, CLASS_ESTIMATE)}
    if tr:
        tables["linear_trend"] = (pd.DataFrame([{k: v for k, v in tr.items() if k not in ("estimate", "method", "limits")}]), CLASS_ESTIMATE)
    if len(out):
        tables["unusual_annual_changes"] = (out, CLASS_ESTIMATE)
    return _Parts(summary, sections, tables)


def _compare(bundle: AnalysisBundle, cfg: ReportConfig) -> P.Comparison:
    try:
        return P.compare_models(bundle.series, train_start=cfg.start_year, train_end=cfg.end_year, horizon=cfg.horizon, level=cfg.level,
                                include_extensions=cfg.model_set == "extended")
    except P.PredictiveError as exc:
        raise ReportError(str(exc)) from exc


def _embed(markdown: str) -> str:
    """Drop an embedded generator's H1 title (the centre supplies the title); keep everything else unchanged."""
    lines = markdown.strip("\n").split("\n")
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    return "\n".join(lines).strip("\n")


def _build_predictive(bundle: AnalysisBundle, cfg: ReportConfig, prov: dict) -> _Parts:
    cmp = _compare(bundle, cfg)
    model = str(cfg.model)
    if model not in cmp.models:
        raise ReportError(f"Model {model!r} was not evaluated in this configuration.")
    f = cmp.forecasts[cmp.forecasts["Model"] == model]
    last = f.iloc[-1]
    lo = last[next(c for c in f.columns if str(c).endswith("prediction lower (in)"))]
    hi = last[next(c for c in f.columns if str(c).endswith("prediction upper (in)"))]
    band = "prediction interval not available (too few backtest errors)" if pd.isna(lo) else f"{int(cfg.level * 100)}% prediction interval {lo:.2f} to {hi:.2f} in"
    summary = [f"Training window {cmp.train_start}-{cmp.train_end}; the validation phase selects {cmp.selection['selected']}.",
               f"A statistical extrapolation with {model} gives {last['Forecast (in)']:.2f} in for {int(last['Year'])}, {band}; this is not an official climate projection.",
               cmp.selection["statement"]]
    vt = P.validation_table(cmp)
    body = P.report_markdown(cmp, bundle.series, model, provenance=prov)
    sections = ["## Executive summary\n" + "\n".join(f"- {s}" for s in summary), _reading_section(), _embed(body), _limitations_section(), _repro_section(cfg, prov)]
    return _Parts(summary, sections, {"validation_metrics": (vt, CLASS_ESTIMATE), "forecast": (f, CLASS_FORECAST)})


def _eval_inputs(bundle: AnalysisBundle, cfg: ReportConfig) -> tuple[P.Comparison, pd.DataFrame, list[str], list[str]]:
    cmp = _compare(bundle, cfg)
    models = sorted(cmp.metrics["model"].unique())
    return cmp, bundle.series[(bundle.series[C.YEAR_COLUMN] >= cfg.start_year) & (bundle.series[C.YEAR_COLUMN] <= cfg.end_year)], models, list(F.baseline_names())


def _build_models(bundle: AnalysisBundle, cfg: ReportConfig, prov: dict) -> _Parts:
    cmp, _, models, baselines = _eval_inputs(bundle, cfg)
    h = cfg.horizon
    try:
        pairs = MI.pairwise_dm(cmp.errors, models, h, "validation")
        sk_v = MI.skill_scores(cmp.errors, cmp.metrics, baselines, h, "validation")
        sk_t = MI.skill_scores(cmp.errors, cmp.metrics, baselines, h, "test")
        trace = MI.selection_trace(cmp.errors, cmp.metrics, baselines, h, cmp.split)
        bias = MI.bias_table(cmp.errors, models, list(C.EVAL_HORIZONS))
        era = MI.era_ranking(cmp.errors, models, h)
    except MI.IntelError as exc:
        raise ReportError(str(exc)) from exc
    try:
        window = MI.window_sensitivity(cmp_series_x(bundle, cfg), cmp_series_y(bundle, cfg), P.model_factories(cfg.model_set == "extended"), baselines, h)
    except MI.IntelError:
        window = None
    body = MI.evaluation_report_markdown(model_set=MODEL_SETS[cfg.model_set], horizon=h, split=cmp.split, models=models, baselines=baselines,
                                         metrics=cmp.metrics, pairs_validation=pairs, skill_validation=sk_v, skill_test=sk_t, trace=trace,
                                         bias=bias, era=era, window=window, provenance=prov)
    n_sig = int(pairs["Significant after Holm"].sum())
    summary = [trace["statement"],
               f"{n_sig} of {pairs.attrs['family_size']} testable model pairs differ significantly after Holm correction at the {h}-year horizon (validation targets); "
               "with few independent errors, 'no detectable difference' is the usual outcome.",
               "Statistical significance of a loss difference is distinct from practical forecasting improvement."]
    sections = ["## Executive summary\n" + "\n".join(f"- {s}" for s in summary), _reading_section(), _embed(body), _limitations_section(), _repro_section(cfg, prov)]
    tables = {"model_metrics": (cmp.metrics.drop(columns=["is_baseline"], errors="ignore"), CLASS_ESTIMATE), "pairwise_dm": (pairs, CLASS_ESTIMATE),
              "skill_validation": (sk_v, CLASS_ESTIMATE), "skill_test": (sk_t, CLASS_ESTIMATE), "selection_trace": (trace["steps"], CLASS_ESTIMATE),
              "bias_tests": (bias, CLASS_ESTIMATE), "era_ranking": (era["table"], CLASS_ESTIMATE)}
    if window is not None:
        tables["window_sensitivity"] = (window, CLASS_ESTIMATE)
    return _Parts(summary, sections, tables)


def cmp_series_x(bundle: AnalysisBundle, cfg: ReportConfig) -> np.ndarray:
    d = bundle.series[(bundle.series[C.YEAR_COLUMN] >= cfg.start_year) & (bundle.series[C.YEAR_COLUMN] <= cfg.end_year)]
    return d[C.YEAR_COLUMN].to_numpy(float)


def cmp_series_y(bundle: AnalysisBundle, cfg: ReportConfig) -> np.ndarray:
    d = bundle.series[(bundle.series[C.YEAR_COLUMN] >= cfg.start_year) & (bundle.series[C.YEAR_COLUMN] <= cfg.end_year)]
    return d[C.SEA_LEVEL_COLUMN].to_numpy(float)


def _build_uncertainty(bundle: AnalysisBundle, cfg: ReportConfig, prov: dict) -> _Parts:
    cmp, sub, models, _ = _eval_inputs(bundle, cfg)
    model = str(cfg.model)
    if model not in models:
        raise ReportError(f"Model {model!r} was not evaluated in this configuration.")
    factories = P.model_factories(cfg.model_set == "extended")
    horizons = list(C.EVAL_HORIZONS)
    try:
        decomp = UL.decomposition(sub, model, cfg.horizon, cmp.errors, factories, level=cfg.level, n_boot=BOOTSTRAP_DRAWS, seed=BOOTSTRAP_SEED)
        coverage = UL.coverage_table(cmp.errors, [model], horizons)
        dist = UL.error_distribution(cmp.errors, [model], horizons, "validation")
        profile = UL.horizon_profile(sub, model, cmp.errors, factories, horizons, cfg.level)
    except UL.UncertaintyError as exc:
        raise ReportError(str(exc)) from exc
    try:
        boot = UL.block_bootstrap_forecast(sub[C.YEAR_COLUMN], sub[C.SEA_LEVEL_COLUMN], factories[model], cfg.horizon, n_boot=BOOTSTRAP_DRAWS,
                                           seed=BOOTSTRAP_SEED, level=cfg.level)
    except UL.UncertaintyError:
        boot = None
    body = UL.uncertainty_report_markdown(model=model, model_set=MODEL_SETS[cfg.model_set], horizon=cfg.horizon, level=cfg.level, split=cmp.split,
                                          coverage=coverage, distribution=dist, decomp=decomp, horizons=profile, bootstrap=boot, provenance=prov)
    row = coverage[(coverage["Horizon"] == cfg.horizon) & (coverage["Nominal level"] == 0.9)]
    cov_line = ("Realised coverage was not evaluable at this horizon." if row.empty or pd.isna(row["Realised coverage"].iloc[0]) else
                f"At {cfg.horizon} years a nominal 90% interval realised {row['Realised coverage'].iloc[0] * 100:.0f}% coverage over "
                f"{int(row['Back-tested forecasts'].iloc[0])} back-tested forecasts ({row['Reading'].iloc[0]}).")
    summary = [UL.interpret_decomposition(decomp), cov_line,
               "Nominal coverage is checked against realised coverage, never assumed; with few independent errors the coverage estimates are wide."]
    sections = ["## Executive summary\n" + "\n".join(f"- {s}" for s in summary), _reading_section(), _embed(body), _limitations_section(), _repro_section(cfg, prov)]
    tables = {"uncertainty_decomposition": (decomp, CLASS_ESTIMATE), "coverage": (coverage, CLASS_ESTIMATE), "error_distribution": (dist, CLASS_ESTIMATE),
              "horizon_profile": (profile, CLASS_ESTIMATE)}
    return _Parts(summary, sections, tables)


def _build_provenance(bundle: AnalysisBundle, cfg: ReportConfig, prov: dict) -> _Parts:
    from src.data.provenance import load_source_registry

    pipe = bundle.pipeline
    reg = load_source_registry()
    dataset = reg.get("dataset", {})
    sources = pd.DataFrame([{"Series": s.get("series", ""), "Publisher": s.get("publisher", ""), "Coverage in file": s.get("coverage", ""),
                             "Licence": s.get("licence", "UNVERIFIED"), "Retrieval": s.get("retrieval_timestamp", "UNKNOWN"),
                             "Verification": s.get("verification_status", "UNKNOWN")} for s in reg.get("sources", [])])
    val = pipe.analytical_validation.to_frame()
    summary = [f"The dataset file has SHA-256 {prov['sha256']} (registry check: {prov['checksum_status']}).",
               f"{prov['origin']}; {prov['licence']}.",
               "The analytical series is a constant-offset splice of CSIRO and NOAA values and is not shown to be homogeneous."]
    sections = ["## Executive summary\n" + "\n".join(f"- {s}" for s in summary), _reading_section(), _provenance_section(bundle, prov),
                "## Registry statement on provenance\n" + str(dataset.get("provenance_status", "UNKNOWN")),
                "## Checksum note\n" + str(dataset.get("expected_sha256_note", "")),
                f"## Sources recorded in the registry [{CLASS_METADATA}]\nAs recorded; unknown or unverified items are not filled in.\n\n" + "\n".join(markdown_table(sources)),
                f"## Analytical validation [{CLASS_METADATA}]\n" + "\n".join(markdown_table(val)),
                "## Methodology\n- Trends: OLS slope with Newey-West and AR(1) effective-n standard errors (the larger is used).\n"
                "- Evaluation: expanding-window rolling-origin forecasts, refitted at each origin using only earlier data; validation targets select, the final ~20 targets are held out.\n"
                "- Model comparison: Diebold-Mariano test with Harvey-Leybourne-Newbold correction; Holm adjustment across pairs.\n"
                "- Intervals: empirical quantiles of past out-of-sample errors (prediction intervals).\n"
                "- Calibration: the NOAA series is shifted by a constant offset estimated on the CSIRO-NOAA overlap; sensitivity to the window is reported.",
                "## Governance rules applied\n- Origin URL and retrieval date stay UNKNOWN and the licence UNVERIFIED until authoritative terms are confirmed.\n"
                "- Reports contain derived statistics only; they do not redistribute the dataset.\n- No source, citation or licence detail is invented.",
                _limitations_section(), _repro_section(cfg, prov)]
    tables = {"registry_sources": (sources, CLASS_METADATA), "analytical_validation": (val, CLASS_METADATA)}
    return _Parts(summary, sections, tables)


_BUILDERS = {EXECUTIVE: _build_executive, HISTORICAL: _build_historical, PREDICTIVE: _build_predictive, MODELS: _build_models,
             UNCERTAINTY: _build_uncertainty, PROVENANCE: _build_provenance}


# ------------------------------------------------------------------ report object and renderers
@dataclass
class Report:
    config: ReportConfig
    title: str
    generated_at: datetime
    summary: list[str]
    body: str  # markdown without title/timestamp: content hash is computed over this
    tables: dict[str, tuple[pd.DataFrame, str]]
    manifest: dict

    @property
    def generated_text(self) -> str:
        return self.generated_at.strftime("%Y-%m-%d %H:%M UTC")

    def markdown(self) -> str:
        return f"# {C.APP_NAME} - {self.title}\n\nGenerated {self.generated_text} - version {C.VERSION}\n\n{self.body}"

    def manifest_json(self) -> bytes:
        return json.dumps(self.manifest, indent=2, sort_keys=True).encode("utf-8")

    def csv_files(self) -> dict[str, bytes]:
        return {f"{name}.csv": E.to_csv_bytes(frame) for name, (frame, _) in self.tables.items()}

    def csv_zip(self) -> bytes:
        """Deterministic ZIP of every table as CSV plus the manifest (fixed timestamps; no dataset rows)."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for name, data in {**self.csv_files(), "manifest.json": self.manifest_json()}.items():
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, data)
        return buf.getvalue()

    def pdf(self, *, compress: bool = True) -> bytes:
        return markdown_to_pdf(self.markdown(), title=f"{C.APP_NAME} - {self.title}", compress=compress)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_report(bundle: AnalysisBundle, cfg: ReportConfig, *, generated_at: datetime | None = None) -> Report:
    """Build one report. Raises :class:`ReportError` for an invalid configuration or insufficient data."""
    cfg = resolve_config(bundle.series, cfg, bundle.selection["selected"])
    if cfg.report_type == PREDICTIVE and cfg.model is None:
        cfg = replace(cfg, model=str(_compare(bundle, cfg).selection["selected"]))
    stamp = (generated_at or datetime.now(timezone.utc)).astimezone(timezone.utc).replace(second=0, microsecond=0)
    prov = _provenance_info(bundle)
    parts = _BUILDERS[cfg.report_type](bundle, cfg, prov)
    body = "\n\n".join(parts.sections) + "\n"
    spec = REPORT_TYPES[cfg.report_type]
    df = bundle.series
    manifest = {
        "manifest_version": MANIFEST_VERSION, "report_type": cfg.report_type, "title": spec["label"],
        "application": {"name": C.APP_NAME, "version": C.VERSION},
        "generated_at_utc": stamp.strftime("%Y-%m-%dT%H:%MZ"),
        "parameters": {k: v for k, v in asdict(cfg).items() if k in ("report_type",) or _supports(cfg.report_type, k)},
        "dataset": {"file": C.RAW_DATA_PATH.name if hasattr(C.RAW_DATA_PATH, "name") else str(C.RAW_DATA_PATH), "sha256": prov["sha256"],
                    "checksum_status": prov["checksum_status"], "provenance": prov["origin"], "licence": prov["licence"],
                    "series": prov["series"], "first_year": int(df[C.YEAR_COLUMN].min()), "last_year": int(df[C.YEAR_COLUMN].max()), "rows": int(len(df)),
                    "rows_redistributed": False},
        "content_sha256": _sha(body.encode("utf-8")),
        "tables": [{"name": n, "class": cls, "rows": int(len(t)), "columns": [str(c) for c in t.columns], "csv_sha256": _sha(E.to_csv_bytes(t))}
                   for n, (t, cls) in parts.tables.items()],
        "environment": {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__, "scipy": scipy.__version__},
        "randomness": {"bootstrap_seed": BOOTSTRAP_SEED, "bootstrap_draws": BOOTSTRAP_DRAWS},
        "statement": "Statistical analysis of one spliced record; forecasts are not official climate projections.",
    }
    return Report(cfg, spec["label"], stamp, parts.summary, body, parts.tables, manifest)


def _supports(report_type: str, key: str) -> bool:
    spec = REPORT_TYPES[report_type]["params"]
    return {"start_year": "period", "end_year": "period", "horizon": "horizon", "model": "model", "level": "level", "model_set": "model_set"}.get(key) in spec


# ------------------------------------------------------------------ PDF rendering (reportlab, from the same markdown)
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_ITAL = re.compile(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)")


def _inline(text: str) -> str:
    safe = escape(text.encode("latin-1", "replace").decode("latin-1"))
    return _ITAL.sub(r"<i>\1</i>", _BOLD.sub(r"<b>\1</b>", safe))


def markdown_to_pdf(markdown: str, *, title: str, compress: bool = True) -> bytes:
    """Render the report Markdown (headings, bullets, paragraphs, tables) to a PDF. Text only; deterministic."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    styles = getSampleStyleSheet()
    deep, ocean, steel = colors.HexColor(C.COLORS["deep_ocean"]), colors.HexColor(C.COLORS["ocean_blue"]), colors.HexColor(C.COLORS["steel"])
    h1 = ParagraphStyle("h1", parent=styles["Title"], textColor=deep, fontSize=18, leading=22)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], textColor=ocean, fontSize=12, spaceBefore=10)
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=8.5, leading=11.5)
    small = ParagraphStyle("small", parent=body, fontSize=7.5, textColor=colors.HexColor("#4A6272"))
    cellst = ParagraphStyle("cell", parent=body, fontSize=6.5, leading=8)
    cellh = ParagraphStyle("cellh", parent=cellst, textColor=colors.white)
    width = A4[0] - 36 * mm

    story: list = []
    lines = markdown.split("\n")
    i = 0
    bullets: list[str] = []

    def flush_bullets() -> None:
        nonlocal bullets
        if bullets:
            story.append(ListFlowable([ListItem(Paragraph(_inline(b), body), leftIndent=10) for b in bullets], bulletType="bullet", start="-",
                                      leftIndent=10, bulletFontSize=8))
            bullets = []

    while i < len(lines):
        ln = lines[i].rstrip()
        if ln.startswith("|"):
            flush_bullets()
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i])
                i += 1
            rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in block if not re.fullmatch(r"\|(\s*:?-+:?\s*\|)+", r.strip())]
            ncol = max(len(r) for r in rows)
            rows = [r + [""] * (ncol - len(r)) for r in rows]
            data = [[Paragraph(_inline(c), cellh if k == 0 else cellst) for c in r] for k, r in enumerate(rows)]
            t = Table(data, colWidths=[width / ncol] * ncol, repeatRows=1)
            t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), ocean), ("GRID", (0, 0), (-1, -1), 0.25, steel), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                   ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F0F6FA")])]))
            story += [t, Spacer(1, 5)]
            continue
        i += 1
        if not ln.strip():
            flush_bullets()
        elif ln.startswith("# "):
            flush_bullets()
            story.append(Paragraph(_inline(ln[2:]), h1))
        elif ln.startswith("### "):
            flush_bullets()
            story.append(Paragraph(_inline(ln[4:]), ParagraphStyle("h3", parent=h2, fontSize=10)))
        elif ln.startswith("## "):
            flush_bullets()
            story.append(Paragraph(_inline(ln[3:]), h2))
        elif ln.startswith("- "):
            bullets.append(ln[2:])
        else:
            flush_bullets()
            story.append(Paragraph(_inline(ln), small if ln.startswith("Generated ") else body))
    flush_bullets()

    def footer(canvas, doc) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#4A6272"))
        canvas.drawString(18 * mm, 9 * mm, f"{C.APP_NAME} - statistical analysis of one spliced record; not an official climate projection")
        canvas.drawRightString(A4[0] - 18 * mm, 9 * mm, f"Page {doc.page}")
        canvas.restoreState()

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm, title=title,
                      author=C.APP_NAME, subject="Statistical report; not an official climate projection", pageCompression=1 if compress else 0,
                      invariant=1).build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
