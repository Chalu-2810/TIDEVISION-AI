"""Uncertainty & Sensitivity Laboratory: interval diagnostics, coverage and width, sensitivity, bootstrap, decomposition.

Computation is in ``src.analytics.uncertainty_lab`` (pure, tested) on top of the existing empirical-interval rule. Statistical
properties of forecast errors on one spliced record; not physical climate uncertainty and not official projections.
"""

import pandas as pd
import streamlit as st

from src import config as C
from src.analytics import predictive as P
from src.analytics import uncertainty_lab as UL
from src.data.provenance import verify_dataset_checksum
from src.diagnostics import sensitivity as X
from src.evaluation import uncertainty as U
from src.models import forecasting as F
from src.visualization import charts
from src.visualization.dashboard_components import empty_state_html, error_state_html, provenance_badges
from streamlit_app.common import (
    calibration_banner,
    callout,
    chart_header,
    dashboard_panel,
    get_bundle,
    hero_header,
    kpi_row_pro,
    panel,
    scope_note,
    section_header,
    show_chart,
    show_table,
    top_bar,
)

bundle = get_bundle()
ev = bundle.evaluation
df = bundle.series
top_bar(bundle, "Uncertainty & Sensitivity Laboratory")
hero_header("Uncertainty & Sensitivity Laboratory", "How much do the answers depend on intervals, models, windows and calibration?",
            eyebrow=f"{C.APP_NAME} | Uncertainty analysis")
scope_note()
panel("caveat", "Statistical uncertainty on one spliced record; not physical climate uncertainty, not official projections.", UL.LIMITATIONS)
calibration_banner(bundle)

section_header("Controls", "Every interval is built only from errors already observed at its forecast origin; nominal coverage is checked, never assumed.")
with dashboard_panel("controls"):
    c1, c2, c3 = st.columns(3)
    model_set = c1.radio("Model set", ["Accepted registry (Phase 6)", "Accepted registry + Stage 4 extensions"])
    horizons = list(C.EVAL_HORIZONS)
    h = c2.select_slider("Horizon (years)", horizons, value=10)
    level = c3.selectbox("Prediction interval level", [0.8, 0.9, 0.95], index=2, format_func=lambda v: f"{int(v * 100)}%")
    extended = model_set.endswith("extensions")
    if extended:
        try:
            cmp = P.compare_models(df, horizon=int(h))
        except P.PredictiveError as exc:
            st.markdown(error_state_html("The extended model set cannot be evaluated", str(exc)), unsafe_allow_html=True)
            st.stop()
        errs, split, factories = cmp.errors, cmp.split, P.model_factories(True)
    else:
        errs, split, factories = ev.errors, ev.split, F.model_factories()
    models = sorted(errs["model"].unique())
    default = "Quadratic trend" if "Quadratic trend" in models else models[0]
    model = st.selectbox("Model", models, index=models.index(default))
    c4, c5 = st.columns(2)
    n_boot = c4.select_slider("Bootstrap draws", [100, 200, 500], value=200)
    run_boot = c5.toggle("Run block-bootstrap parameter sensitivity", value=True)

# ---------------------------------------------------------------- 1. executive summary
section_header("Executive uncertainty summary", f"Four different uncertainties around the {df[C.YEAR_COLUMN].max() + h:.0f} forecast of {model}; they answer different questions and are not additive.")
try:
    decomp = UL.decomposition(df, model, int(h), errs, factories, level=float(level), n_boot=int(n_boot))
except UL.UncertaintyError as exc:
    st.markdown(error_state_html("Uncertainty decomposition unavailable", str(exc)), unsafe_allow_html=True)
    st.stop()
cov = UL.coverage_table(errs, [model], horizons)
profile = UL.horizon_profile(df, model, errs, factories, horizons, float(level))
_row = cov[(cov["Horizon"] == h) & (cov["Nominal level"] == level)]
_ok = bool(len(_row) and _row["Realised coverage"].notna().iloc[0])
_by_h = cov[cov["Nominal level"] == level].sort_values("Horizon")
_pr = profile[profile["Horizon"] == h]
kpi_row_pro([
    {"label": "Realised coverage", "value": f"{_row['Realised coverage'].iloc[0] * 100:.0f}%" if _ok else "not evaluable", "icon": "target",
     "note": f"nominal {int(level * 100)}% at {h} years", "definition": "Share of back-tested forecasts whose actual value fell inside the interval; below nominal means over-confident.",
     "spark": _by_h["Realised coverage"].dropna().tolist(), "spark_label": "Realised coverage by horizon", "period": f"{h}-year horizon", "source": "walk-forward back-test"},
    {"label": "Back-tested forecasts", "value": str(int(_row["Back-tested forecasts"].iloc[0])) if _ok else "n/a", "icon": "layers",
     "note": f"about {_row['Effective independent forecasts'].iloc[0]:.1f} independent" if _ok else "",
     "definition": "Overlapping multi-year forecasts are not independent, so the effective number is smaller.", "period": f"{h}-year horizon", "source": model},
    {"label": "Mean interval width", "value": f"{_row['Mean width (in)'].iloc[0]:.2f} in" if _ok else "n/a", "icon": "scale",
     "note": f"{int(level * 100)}% prediction interval", "definition": "Average width of the walk-forward prediction intervals.",
     "spark": profile["Prediction interval width (in)"].dropna().tolist(), "spark_label": "Interval width by horizon (in)", "period": f"{h}-year horizon", "source": model},
    {"label": "Model-choice spread", "value": f"{_pr['Model spread (in)'].iloc[0]:.2f} in" if len(_pr) else "n/a", "icon": "pulse",
     "note": "across accepted models", "definition": "Spread of point forecasts across models; a measure of how much the answer depends on the model chosen.",
     "spark": profile["Model spread (in)"].dropna().tolist(), "spark_label": "Model spread by horizon (in)", "period": f"{h}-year horizon", "source": "accepted-registry models"},
])
callout(UL.interpret_decomposition(decomp), "info")
e1, e2 = st.columns([1.5, 1], gap="medium")
with e1, dashboard_panel("decomposition"):
    show_chart(charts.compact_chart(charts.uncertainty_decomposition_chart(decomp), 380))
with e2, dashboard_panel("decomposition_table"):
    show_table(decomp.round(3))
st.caption("Parameter uncertainty: bootstrap range of the model's own point forecast, assuming the model is right. Forecast-error uncertainty: "
           "the prediction interval from real past errors (not a confidence interval). Model-choice and training-window sensitivity: spreads "
           "across alternatives. None is a probability of a physical outcome.")

# ---------------------------------------------------------------- 2. interval diagnostics
section_header("Prediction interval diagnostics", "Does the interval contain the truth as often as it claims? Walk-forward back-test, one forecast at a time.")
row = cov[(cov["Horizon"] == h) & (cov["Nominal level"] == level)]
if len(row) and row["Realised coverage"].notna().iloc[0]:
    r = row.iloc[0]
    callout(f"At {h} years and a nominal {int(level * 100)}%, realised coverage is {r['Realised coverage'] * 100:.0f}% over {int(r['Back-tested forecasts'])} forecasts "
            f"(about {r['Effective independent forecasts']:.1f} independent): {r['Reading']}. The approximate range is "
            f"{r['Coverage 95% range low'] * 100:.0f}%-{r['Coverage 95% range high'] * 100:.0f}%.", "warn" if "under" in r["Reading"] else "info")
else:
    st.markdown(empty_state_html("Not evaluable", "Fewer than 20 prior errors exist at this horizon, so no walk-forward interval can be built."), unsafe_allow_html=True)
rows = []
emp = U.backtest_empirical_coverage(errs, model, int(h), float(level))
rows.append({"label": "Empirical (out-of-sample errors)", "coverage": emp["coverage"]})
tbl = [{"Method": "Empirical (out-of-sample errors)", "Back-tested forecasts": emp["n"], "Coverage": emp["coverage"], "Mean width (in)": emp["mean_width"]}]
m_obj = F.model_factories().get(model, lambda: None)()
if m_obj.__class__.__name__ == "PolynomialRegression" and getattr(m_obj, "window", None) is None:
    ols = U.backtest_ols_coverage(df[C.YEAR_COLUMN], df[C.SEA_LEVEL_COLUMN], int(h), degree=m_obj.degree, level=float(level))
    rows.append({"label": "Classical OLS interval", "coverage": ols["coverage"]})
    tbl.append({"Method": "Classical OLS interval", "Back-tested forecasts": ols["n"], "Coverage": ols["coverage"], "Mean width (in)": ols["mean_width"]})
g1, g2 = st.columns(2, gap="medium")
with g1, dashboard_panel("calibration"):
    chart_header("Calibration of the prediction interval", "Realised against nominal coverage.")
    show_chart(charts.compact_chart(charts.calibration_chart(cov, model, int(h)), 340))
with g2, dashboard_panel("coverage"):
    chart_header("Empirical against classical interval", "Coverage at the chosen level.")
    show_chart(charts.compact_chart(charts.coverage_chart(rows, float(level)), 340))
    show_table(pd.DataFrame(tbl).round(3))
st.caption("The classical OLS interval assumes independent errors and is expected to be optimistic for this autocorrelated series.")

# ---------------------------------------------------------------- 3. coverage, width, distribution
section_header("Coverage and interval-width analysis", "Realised coverage and width by horizon and nominal level; the error distribution behind the intervals.")
w1, w2 = st.columns([1.3, 1], gap="medium")
with w1, dashboard_panel("width"):
    show_chart(charts.compact_chart(charts.interval_width_chart(profile), 340))
with w2, dashboard_panel("profile"):
    show_table(profile.round(3))
with dashboard_panel("coverage_table"):
    show_table(cov.round(3))
phase = st.radio("Phase for error distribution", ["validation", "test"], horizontal=True)
dist = UL.error_distribution(errs, [model], horizons, phase)
show_table(dist.round(3))
st.caption("Errors are forecast minus actual; negative means under-forecast. Overlapping multi-step errors are not independent draws, and the test phase holds only about 20 targets.")

# ---------------------------------------------------------------- 4. sensitivity
section_header("Model and training-window sensitivity", "How much do the answers depend on which model, which training start, which parameters and which calibration choice?")
spread = X.model_spread(df, int(h))
col = spread.columns[1]
m1, m2 = st.columns([1.3, 1], gap="medium")
with m1, dashboard_panel("model_spread"):
    show_chart(charts.compact_chart(charts.bar_chart(spread["Model"], spread[col], f"Structural model uncertainty: {col}", "Inches"), 340))
    st.caption(f"Range across accepted-registry models: {spread[col].max() - spread[col].min():.2f} in.")
with m2, dashboard_panel("parameter_sensitivity"):
    show_table(X.parameter_sensitivity(df, int(h)).round(2))
tw = P.training_start_sensitivity(df, model, int(df[C.YEAR_COLUMN].max()), int(h))
if tw.empty:
    st.markdown(empty_state_html("No window long enough", "Each training window needs at least 40 consecutive years."), unsafe_allow_html=True)
else:
    show_table(tw.round(3))
st.markdown("**Calibration-window sensitivity** (how the CSIRO-NOAA overlap choice moves the spliced level)")
cs = bundle.calibration_sensitivity
show_table(cs.round(3))
spl = cs[cs["Series"].str.startswith("Spliced")]
if len(spl):
    st.caption(f"Latest level varies by {spl['Latest level (in)'].max() - spl['Latest level (in)'].min():.2f} in across overlap-window choices.")
st.markdown("**Start-year sensitivity of the trend and of acceleration**")
sy = X.start_year_sensitivity(df)
show_chart(charts.interval_chart(sy["Start year"], sy["Trend (in/decade)"], sy["95% CI low"], sy["95% CI high"],
                                 "Trend by start year (conservative 95% interval for the trend parameter)", "in/decade", "Start year"))
show_table(bundle.acceleration["start_sensitivity"].round(5))
for note in bundle.acceleration["notes"][-2:]:
    callout(note, "warn")

# ---------------------------------------------------------------- 5. bootstrap
section_header("Bootstrap sensitivity", "Residual circular-block bootstrap of one model's point forecast: parameter uncertainty only, conditional on the model being right.")
boot = None
if not run_boot:
    st.markdown(empty_state_html("Bootstrap switched off", "Turn on the block-bootstrap toggle to run it."), unsafe_allow_html=True)
else:
    try:
        boot = UL.block_bootstrap_forecast(df[C.YEAR_COLUMN], df[C.SEA_LEVEL_COLUMN], factories[model], int(h), n_boot=int(n_boot), level=float(level))
        with dashboard_panel("bootstrap"):
            show_chart(charts.compact_chart(charts.bootstrap_distribution_chart(boot["draws"], boot["point"], boot["low"], boot["high"]), 340))
        st.markdown(f"Point forecast for {boot['target_year']}: **{boot['point']:.2f} in**; bootstrap {int(level * 100)}% range **{boot['low']:.2f} to {boot['high']:.2f} in** "
                    f"({boot['n_boot']} draws, circular blocks of {boot['block_length']}, seed {boot['seed']}).")
        callout("This range omits the noise of the future observation, so it is narrower than the prediction interval above; it is not a confidence interval for a physical quantity.", "info")
    except UL.UncertaintyError as exc:
        st.markdown(empty_state_html("Bootstrap not applicable", str(exc)), unsafe_allow_html=True)

# ---------------------------------------------------------------- 6. interpretation
section_header("Scientific interpretation and limitations")
for line in ("A prediction interval describes where a future annual value is expected to fall given past forecast errors; it is not a confidence interval for any parameter.",
             "Realised coverage below the nominal level means the interval is over-confident; the approximate coverage range is wide because few independent errors exist.",
             "Model-choice and training-window spreads show how much the answer depends on analyst choices; they are not included in any prediction interval.",
             UL.LIMITATIONS):
    callout(line, "info")

# ---------------------------------------------------------------- 7. downloads
section_header("Reproducible report", "Recomputed from the recorded parameters; provenance fields are shown as recorded (UNKNOWN stays UNKNOWN).")
sha = verify_dataset_checksum().get("actual") or "not available"
badges = [t for t, _ in provenance_badges(bundle)]
prov = {"series": f"analytical series ({bundle.pipeline.series})", "sha256": sha,
        "origin": "; ".join(t for t in badges if t.startswith(("Origin", "Retrieval"))) or "Origin URL: UNKNOWN",
        "licence": next((t for t in badges if t.startswith("Licence")), "Licence: UNVERIFIED")}
report = UL.uncertainty_report_markdown(model=model, model_set=model_set, horizon=int(h), level=float(level), split=split, coverage=cov,
                                        distribution=dist, decomp=decomp, horizons=profile, bootstrap=boot, provenance=prov)
d1, d2, d3, d4 = st.columns(4)
d1.download_button("Download coverage table (CSV)", data=UL.table_csv(cov), file_name=f"tidevision_coverage_{model.split()[0].lower()}_h{h}.csv", mime="text/csv")
d2.download_button("Download uncertainty decomposition (CSV)", data=UL.table_csv(decomp), file_name=f"tidevision_uncertainty_decomposition_h{h}.csv", mime="text/csv")
d3.download_button("Download error distribution (CSV)", data=UL.table_csv(dist), file_name=f"tidevision_error_distribution_h{h}.csv", mime="text/csv")
d4.download_button("Download report (Markdown)", data=report.encode("utf-8"), file_name=f"tidevision_uncertainty_report_h{h}.md", mime="text/markdown")
