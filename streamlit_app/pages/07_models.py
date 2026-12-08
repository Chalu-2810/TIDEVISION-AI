"""Model Intelligence & Diagnostics: statistical comparison, selection trace, bias, ranking stability, window sensitivity.

Computation is in ``src.analytics.model_intel`` (pure, tested) on top of the accepted evaluation outputs. Statistical comparisons on
one spliced record; not official projections.
"""

import pandas as pd
import streamlit as st

from src import config as C
from src.analytics import model_intel as MI
from src.analytics import predictive as P
from src.data.provenance import verify_dataset_checksum
from src.diagnostics import residuals as R
from src.diagnostics import sensitivity as X
from src.evaluation import comparison as K
from src.models import forecasting as F
from src.models.regression import PolynomialRegression
from src.visualization import charts
from src.visualization.dashboard_components import empty_state_html, error_state_html, provenance_badges
from streamlit_app.common import (
    calibration_banner,
    callout,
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
top_bar(bundle, "Model Intelligence & Diagnostics")
hero_header("Model Intelligence & Diagnostics", "Out-of-sample comparison against baselines, and what the errors reveal.",
            eyebrow=f"{C.APP_NAME} | Model intelligence")
scope_note()
panel("caveat", "Statistical comparisons on one spliced record; not official projections.", MI.LIMITATIONS)
calibration_banner(bundle)

section_header("Controls", "Validation RMSE alone selects a model; the held-out test period never influences selection.")
with dashboard_panel("controls"):
    c1, c2 = st.columns(2)
    model_set = c1.radio("Model set", ["Accepted registry (Phase 6)", "Accepted registry + Stage 4 extensions"], horizontal=False)
    horizons = list(C.EVAL_HORIZONS)
    h = c2.select_slider("Horizon (years)", horizons, value=10)
    extended = model_set.endswith("extensions")
    if extended:
        try:
            cmp = P.compare_models(df, horizon=int(h))
        except P.PredictiveError as exc:
            st.markdown(error_state_html("The extended model set cannot be evaluated", str(exc)), unsafe_allow_html=True)
            st.stop()
        errs, mets, split, factories = cmp.errors, cmp.metrics, cmp.split, P.model_factories(True)
    else:
        errs, mets, split, factories = ev.errors, ev.metrics, ev.split, F.model_factories()
baselines = list(ev.baselines)
models = sorted(mets["model"].unique())

section_header("Executive comparison", f"{len(models)} models at the {h}-year horizon, skill measured against the best validation baseline.")
trace = MI.selection_trace(errs, mets, baselines, int(h), split)
callout(trace["statement"], "warn" if "baseline" in trace["statement"] else "info")
skill_val = MI.skill_scores(errs, mets, baselines, int(h), "validation")
skill_test = MI.skill_scores(errs, mets, baselines, int(h), "test")
_val = mets[(mets["phase"] == "validation") & (mets["horizon"] == int(h))]
_tst = mets[(mets["phase"] == "test") & (mets["horizon"] == int(h))]
_best_v = _val.loc[_val["RMSE"].idxmin()]
_best_b = _val[_val["is_baseline"]].loc[_val[_val["is_baseline"]]["RMSE"].idxmin()]
_best_t = _tst.loc[_tst["RMSE"].idxmin()]
_curve = mets[(mets["phase"] == "validation") & (mets["model"] == _best_v["model"])].sort_values("horizon")
_bcurve = mets[(mets["phase"] == "validation") & (mets["model"] == _best_b["model"])].sort_values("horizon")
kpi_row_pro([
    {"label": "Models compared", "value": str(len(models)), "icon": "layers", "note": f"{len(baselines)} baselines included",
     "definition": "Models in the chosen set, evaluated on the same chronological rolling-origin targets.", "period": f"{h}-year horizon", "source": model_set},
    {"label": "Lowest validation RMSE", "value": f"{_best_v['RMSE']:.2f} in", "icon": "target", "note": str(_best_v["model"]),
     "definition": "Out-of-sample RMSE in the validation phase; the only quantity that selects a model.",
     "spark": _curve["RMSE"].tolist(), "spark_label": "That model's validation RMSE by horizon (lower is better)", "period": f"{h}-year horizon", "source": "rolling-origin evaluation"},
    {"label": "Best baseline RMSE", "value": f"{_best_b['RMSE']:.2f} in", "icon": "scale", "note": str(_best_b["model"]),
     "definition": "Lowest validation RMSE among the naive baselines; a candidate must beat it to show skill.",
     "spark": _bcurve["RMSE"].tolist(), "spark_label": "That baseline's validation RMSE by horizon", "period": f"{h}-year horizon", "source": "rolling-origin evaluation"},
    {"label": "Lowest test RMSE", "value": f"{_best_t['RMSE']:.2f} in", "icon": "pulse", "note": str(_best_t["model"]) + " (reported only)",
     "definition": "Held-out test phase: reported for honesty, never used to choose a model.", "period": f"{h}-year horizon", "source": "held-out test phase"},
])
x1, x2 = st.columns([1.5, 1], gap="medium")
with x1, dashboard_panel("comparison_chart"):
    show_chart(charts.compact_chart(charts.model_comparison_chart(mets, int(h)), 400))
with x2, dashboard_panel("skill_tables"):
    st.markdown("**Validation phase (used for selection)**")
    show_table(skill_val.round(3))
    st.markdown("**Held-out test phase (reported only; never used to choose)**")
    show_table(skill_test.drop(columns=["Reference RMSE (in)"]).round(3))
st.caption("Skill = 1 - RMSE/reference RMSE. 'Statistically detectable' and 'practically useful' are different questions: a lower RMSE that the "
           "Diebold-Mariano test cannot separate from the reference may be chance, and a detectable difference can still be small.")

section_header("Pairwise comparison matrix", "Diebold-Mariano test (small-sample corrected) for every pair, with Holm adjustment across the whole family.")
phase_pair = st.radio("Phase for pairwise tests", ["validation", "test"], horizontal=True)
try:
    pairs = MI.pairwise_dm(errs, models, int(h), phase_pair)
except MI.IntelError as exc:
    st.markdown(error_state_html("Pairwise tests unavailable", str(exc)), unsafe_allow_html=True)
    pairs = None
if pairs is not None:
    n_sig = int(pairs["Significant after Holm"].sum())
    callout(f"{n_sig} of {pairs.attrs['family_size']} testable pairs remain significant at {C.ALPHA} after Holm correction. "
            "Overlapping multi-step forecasts leave few independent errors, so 'not significant' is the usual honest outcome.", "info")
    p1, p2 = st.columns([1.2, 1.3], gap="medium")
    with p1, dashboard_panel("pairwise_chart"):
        show_chart(charts.compact_chart(charts.pairwise_pvalue_chart(MI.pvalue_matrix(pairs, models)), 420))
    with p2, dashboard_panel("pairwise_table"):
        show_table(pairs.round(4))

section_header("Selection decision trace", "Each step of the rule, so the choice can be audited. The trace is checked against the Stage 4 selection.")
if not trace["consistent_with_stage4"]:
    callout("The trace disagrees with the Stage 4 selection; this is a defect and must be reported.", "warn")
show_table(trace["steps"])

section_header("Bias diagnostics", "Mean forecast minus actual by horizon, with Newey-West standard errors that allow for autocorrelated, overlapping errors.")
bias = MI.bias_table(errs, models, horizons)
bias_phase = st.radio("Phase for bias", ["validation", "test"], horizontal=True)
b1, b2 = st.columns([1.3, 1], gap="medium")
with b1, dashboard_panel("bias_chart"):
    show_chart(charts.compact_chart(charts.bias_by_horizon_chart(bias, bias_phase), 380))
with b2, dashboard_panel("bias_table"):
    show_table(bias[bias["Phase"] == bias_phase].round(4))
st.caption("Lags = max(horizon - 1, floor(4 (n/100)^(2/9))); t reference with n - 1 degrees of freedom. A mean error that is "
           "statistically nonzero is a systematic tendency of this model on this record, not a physical statement.")

section_header("Ranking stability across eras", "Do the same models win in early, middle and recent validation targets? (test targets are not used)")
n_eras = st.select_slider("Number of eras", [2, 3, 4], value=3)
era = MI.era_ranking(errs, models, int(h), int(n_eras))
rho = era["mean_spearman"]
callout("Era winners: " + "; ".join(f"{k}: {v}" for k, v in era["winners"].items()) + ". Mean pairwise Spearman correlation of era rankings: "
        + ("n/a" if rho != rho else f"{rho:.2f}") + ". " + era["note"], "info")
e1, e2 = st.columns([1.3, 1], gap="medium")
with e1, dashboard_panel("era_chart"):
    show_chart(charts.compact_chart(charts.ranking_stability_chart(era["table"]), 380))
with e2, dashboard_panel("era_table"):
    show_table(era["table"].round(3))

section_header("Sensitivity to the minimum training window", "The same evaluation with larger minimum training windows, compared on common validation targets.")
window = None
if st.toggle("Run training-window sensitivity", value=True):
    try:
        window = MI.window_sensitivity(df[C.YEAR_COLUMN], df[C.SEA_LEVEL_COLUMN], factories, baselines, int(h))
        winners = window[window["Selected by validation"]]
        callout("Model selected at each minimum window: " + "; ".join(f"{int(r[0])} yr: {r[1]}" for r in winners.itertuples(index=False)) + ".", "info")
        show_table(window.round(3))
        st.caption("With an expanding window every refit uses all earlier data, so on the common validation targets the settings agree; "
                   "the informative differences are the extra early targets a smaller minimum window allows (last two columns).")
    except MI.IntelError as exc:
        st.markdown(empty_state_html("Sensitivity unavailable", str(exc)), unsafe_allow_html=True)

section_header("Metric definitions and interpretation")
with dashboard_panel("glossary"):
    show_table(pd.DataFrame(MI.GLOSSARY))

section_header("Downloadable report", "Recomputed from the recorded parameters; provenance fields are shown as recorded (UNKNOWN stays UNKNOWN).")
sha = verify_dataset_checksum().get("actual") or "not available"
badges = [t for t, _ in provenance_badges(bundle)]
prov = {"series": f"analytical series ({bundle.pipeline.series})", "sha256": sha,
        "origin": "; ".join(t for t in badges if t.startswith(("Origin", "Retrieval"))) or "Origin URL: UNKNOWN",
        "licence": next((t for t in badges if t.startswith("Licence")), "Licence: UNVERIFIED")}
if pairs is not None:
    pairs_val = pairs if phase_pair == "validation" else MI.pairwise_dm(errs, models, int(h), "validation")
    report = MI.evaluation_report_markdown(model_set=model_set, horizon=int(h), split=split, models=models, baselines=baselines, metrics=mets,
                                           pairs_validation=pairs_val, skill_validation=skill_val, skill_test=skill_test, trace=trace,
                                           bias=bias, era=era, window=window, provenance=prov)
    d1, d2, d3, d4 = st.columns(4)
    d1.download_button("Download metrics (CSV)", data=MI.metrics_csv(mets), file_name=f"tidevision_model_metrics_h{h}.csv", mime="text/csv")
    d2.download_button("Download pairwise tests (CSV)", data=MI.table_csv(pairs_val), file_name=f"tidevision_pairwise_dm_h{h}.csv", mime="text/csv")
    d3.download_button("Download bias tests (CSV)", data=MI.table_csv(bias), file_name=f"tidevision_bias_tests_h{h}.csv", mime="text/csv")
    d4.download_button("Download report (Markdown)", data=report.encode("utf-8"), file_name=f"tidevision_model_report_h{h}.md", mime="text/markdown")

section_header("Detailed diagnostics (accepted registry models)", "Per-model comparison, residual diagnostics and forecast stability.")
st.markdown("**Is a model reliably better than the baselines?**")
model = st.selectbox("Candidate model", [m for m in F.available_models() if m not in ev.baselines])
phase = st.radio("Phase for baseline comparison", ["validation", "test"], horizontal=True)
show_table(K.compare_to_baselines(ev.errors, model, ev.baselines, h, phase=phase).round(4))
st.caption("Diebold-Mariano test of equal squared-error loss with small-sample correction. Few independent errors exist, so "
           "'no detectable difference' is common and is itself informative.")

st.markdown("**Residual and error diagnostics**")
diag_model = st.selectbox("Model to diagnose", F.available_models(), index=F.available_models().index(model))
err = R.error_over_time(ev.errors, diag_model, h)
c1, c2 = st.columns(2, gap="medium")
with c1, dashboard_panel("error_time"):
    show_chart(charts.compact_chart(charts.error_time_chart(err, h, diag_model), 320))
with c2, dashboard_panel("error_horizon"):
    show_table(R.error_by_horizon(ev.errors, diag_model).round(3))
x, y = df[C.YEAR_COLUMN].to_numpy(float), df[C.SEA_LEVEL_COLUMN].to_numpy(float)
m = F.make_model(diag_model).fit(x, y)
resid = y[-len(m.fitted_values()):] - m.fitted_values()
d = R.residual_diagnostics(x[-len(resid):], resid)
c1, c2 = st.columns(2, gap="medium")
with c1, dashboard_panel("resid_time"):
    show_chart(charts.compact_chart(charts.residual_time_chart(x[-len(resid):], resid), 320))
with c2, dashboard_panel("resid_acf"):
    show_chart(charts.compact_chart(charts.acf_chart(d.acf_values, d.n), 320))
for line in R.interpret(d):
    callout(line, "info")
if isinstance(m, PolynomialRegression):
    st.caption(f"Numerical stability: condition number of the centred design matrix = {m.condition_number():.1f}.")

st.markdown("**Forecast stability**")
target = int(df[C.YEAR_COLUMN].max()) + 10
rev = X.forecast_revisions(df, diag_model, target, 10)
if len(rev):
    show_chart(charts.bar_chart(rev["Origin year"], rev["Forecast (in)"], f"Forecast of {target} as the origin moves back",
                                "Forecast (in)", "Origin year"))
    st.caption(f"Range of the forecast for {target} across the last {len(rev)} origins: {rev['Forecast (in)'].max() - rev['Forecast (in)'].min():.2f} in.")
