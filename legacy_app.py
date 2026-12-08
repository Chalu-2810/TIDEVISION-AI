"""Sea Level Predictor — interactive Streamlit dashboard.

Run with:
    streamlit run app.py

Layout: a persistent KPI row, followed by six tabs (Overview, Trend
Analysis, Predictions, Model Comparison, Data Quality, Methodology).
Each tab has a single `render_*_tab` function below — this keeps the
file readable as a top-to-bottom list of "what each tab shows" rather
than one long procedural script.
"""

from __future__ import annotations

import logging

import pandas as pd
import streamlit as st

import src
from src.analysis import (
    ModelType,
    RegressionResult,
    fit_linear,
    fit_polynomial,
    generate_insights,
)
from src.data_loader import (
    SEA_LEVEL_COLUMN,
    YEAR_COLUMN,
    DataLoadError,
    DataQualityReport,
    build_continuous_series,
    build_quality_report,
    load_sea_level_data,
)
from src.visualization import (
    CHART_CONFIG,
    build_main_trend_chart,
    build_model_comparison_chart,
    build_rolling_average_chart,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

PREDICTION_HORIZONS = [2030, 2040, 2050, 2075, 2100]

st.set_page_config(
    page_title="Sea Level Predictor",
    page_icon="\U0001F30A",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Small, targeted CSS only — no framework, no build step. Gives metric
# cards a bordered "KPI card" look and tightens default Streamlit spacing.
st.markdown(
    """
    <style>
    div[data-testid="stMetric"] {
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 1rem 1rem 0.6rem 1rem;
    }
    div[data-testid="stMetricValue"] { font-size: 1.6rem; }
    div[data-testid="stVerticalBlock"] > div:has(div.stTabs) { gap: 0.5rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


# --------------------------------------------------------------------------
# Data loading
# --------------------------------------------------------------------------


@st.cache_data(show_spinner="Loading and building continuous sea level series...")
def get_data():
    """Load, validate, and merge the dataset once per session (cached).

    Returns the raw DataFrame (for the Data Quality tab's source
    breakdown) and the continuous, calibrated DataFrame (used by every
    other tab) plus its quality report.
    """
    raw = load_sea_level_data()
    continuous = build_continuous_series(raw)
    quality = build_quality_report(continuous)
    return raw, continuous, quality


# --------------------------------------------------------------------------
# KPI row (always visible, above the tabs)
# --------------------------------------------------------------------------


def render_kpi_cards(
    clean_df: pd.DataFrame,
    linear_all: RegressionResult,
    prediction_year: int,
    chosen_result: RegressionResult,
) -> None:
    """Render the four headline metric cards at the top of the dashboard."""
    predicted_level = float(chosen_result.predict([prediction_year])[0])
    current_level = float(clean_df[SEA_LEVEL_COLUMN].iloc[-1])
    current_year = int(clean_df[YEAR_COLUMN].iloc[-1])

    cols = st.columns(4)
    cols[0].metric(
        "Latest observed level",
        f"{current_level:.2f} in",
        help=f"Most recent reading in the continuous series, as of {current_year}.",
    )
    cols[1].metric(
        f"Predicted level in {prediction_year}",
        f"{predicted_level:.2f} in",
        delta=f"+{predicted_level - current_level:.2f} in",
        help="Uses the model selected in the sidebar ('Model for KPI prediction').",
    )
    cols[2].metric(
        "Long-term rate",
        f"{linear_all.slope_per_year * 12:.2f} in/decade",
        help="Linear regression slope across the full continuous history.",
    )
    cols[3].metric(
        "Model fit (R\u00b2)",
        f"{chosen_result.r_squared:.3f}",
        help="Share of variance explained by the selected model (0-1, higher is better).",
    )


# --------------------------------------------------------------------------
# Tab renderers
# --------------------------------------------------------------------------


def render_overview_tab(clean_df: pd.DataFrame, all_results: list[RegressionResult]) -> None:
    """Render the Overview tab: plain-language summary and key insights."""
    st.subheader("What this dashboard shows")
    st.markdown(
        "This project analyzes **global average sea level rise** from 1880 to 2023 "
        "using a continuous series built from two sources: EPA/CSIRO tide-gauge "
        "reconstructions (1880\u20132013) and NOAA satellite altimetry (2014\u20132023, "
        "calibrated onto the CSIRO baseline — see the *Methodology* tab). Two "
        "regression models are compared and projected forward. Use the tabs above "
        "to explore the trend, generate predictions with confidence intervals, "
        "compare model performance, review data quality, or read the full methodology."
    )

    best = all_results[0]
    st.info(
        f"**Best-fitting model:** {best.model_type.value} (R\u00b2 = {best.r_squared:.3f}). "
        "See the *Model Comparison* tab for the full picture.",
        icon="\U0001F4A1",
    )

    st.subheader("\U0001F4CA Key Insights")
    for insight in generate_insights(clean_df):
        st.markdown(f"- {insight}")


def render_trend_tab(
    clean_df: pd.DataFrame,
    linear_all: RegressionResult,
    linear_recent: RegressionResult,
    poly: RegressionResult,
    rolling_window: int,
) -> None:
    """Render the Trend Analysis tab: fitted lines plus a smoothed rolling average."""
    st.subheader("Observed data & fitted trend lines")
    st.caption(
        "Markers are colored by data source (CSIRO vs. NOAA-calibrated — see "
        "Methodology). Hover for exact values; drag to zoom, double-click to reset."
    )
    st.plotly_chart(
        build_main_trend_chart(clean_df, linear_all, linear_recent, poly, predict_to_year=2023),
        width="stretch",
        config=CHART_CONFIG,
    )

    st.subheader("Smoothed trend (rolling average)")
    st.caption(
        "A rolling average reduces year-to-year noise, making the underlying "
        "trend easier to see than in the raw scatter above. The dotted line marks "
        "the CSIRO\u2192NOAA source transition."
    )
    st.plotly_chart(
        build_rolling_average_chart(clean_df, rolling_window),
        width="stretch",
        config=CHART_CONFIG,
    )


def render_predictions_tab(
    clean_df: pd.DataFrame,
    linear_all: RegressionResult,
    linear_recent: RegressionResult,
    poly: RegressionResult,
    prediction_year: int,
    chosen_result: RegressionResult,
    model_choice: str,
) -> None:
    """Render the Predictions tab: headline forecast, chart, and horizon table."""
    last_observed_year = int(clean_df[YEAR_COLUMN].max())
    years_beyond_data = prediction_year - last_observed_year

    point = float(chosen_result.predict([prediction_year])[0])
    lower, upper = chosen_result.predict_interval([prediction_year])
    lower, upper = float(lower[0]), float(upper[0])

    st.subheader(f"Forecast for {prediction_year}")
    pred_col, meta_col = st.columns([2, 1])
    with pred_col:
        st.metric(
            f"Predicted sea level, {prediction_year}",
            f"{point:.2f} in",
            help="Point estimate from the model selected in the sidebar.",
        )
        st.caption(f"95% prediction interval: **{lower:.2f} in \u2013 {upper:.2f} in**")
    with meta_col:
        st.markdown(
            f"**Model used:** {model_choice}  \n"
            f"**Data coverage:** 1880\u2013{last_observed_year} ({len(clean_df)} obs.)  \n"
            f"**Years beyond data:** {years_beyond_data}"
        )

    if years_beyond_data > 50:
        st.warning(
            f"{prediction_year} is {years_beyond_data} years past the last observed "
            "data point. Both the point estimate and the interval assume the "
            "historical Year\u2192Sea-Level relationship holds that far out — treat this "
            "figure as illustrative, not a forecast to plan around.",
            icon="\u26a0\ufe0f",
        )

    with st.expander("Prediction assumptions & limitations", expanded=False):
        st.markdown(
            "**Assumptions:** the selected model's historical relationship between "
            "year and sea level continues unchanged through the prediction year; no "
            "structural break (e.g. accelerated ice-sheet collapse) occurs.\n\n"
            "**Interval method:** analytic 95% prediction interval — linear via "
            "standard OLS theory, polynomial via the fitted coefficient covariance "
            "matrix plus residual variance (not simulated/bootstrapped, which would "
            "add complexity without changing the answer at this data size).\n\n"
            "**Limitations:** global average only, not regional; point-in-time "
            "extrapolation, not a physical climate model; interval width reflects "
            "*statistical* uncertainty in the fit, not full scientific uncertainty "
            "about future ice-sheet or ocean-circulation dynamics."
        )

    st.divider()
    st.subheader(f"Trend chart through {prediction_year}")
    st.plotly_chart(
        build_main_trend_chart(clean_df, linear_all, linear_recent, poly, prediction_year),
        width="stretch",
        config=CHART_CONFIG,
    )

    st.subheader("Predicted sea level by horizon year")
    st.caption(
        "Comparing all three fitted lines at common planning horizons. "
        f"Extrapolation risk grows with distance from the observed data (post-{last_observed_year})."
    )
    def predictions_at(result: RegressionResult) -> list[str]:
        """Format a model's predictions at each PREDICTION_HORIZONS year."""
        return [f"{float(result.predict([y])[0]):.2f}" for y in PREDICTION_HORIZONS]

    horizon_rows = {
        "Year": PREDICTION_HORIZONS,
        "Linear (all data)": predictions_at(linear_all),
        "Linear (2000+)": predictions_at(linear_recent),
        "Polynomial (deg 2)": predictions_at(poly),
    }
    st.table(horizon_rows)
    st.caption(
        "All values in inches, relative to the 1880 baseline. Polynomial projections "
        "beyond ~2050 should be treated with caution — see the *Methodology* tab for limitations."
    )


def render_model_comparison_tab(all_results: list[RegressionResult]) -> None:
    """Render the Model Comparison tab: R\u00b2/MAE/RMSE table and bar chart."""
    st.subheader("Model performance")
    st.plotly_chart(build_model_comparison_chart(all_results), width="stretch", config=CHART_CONFIG)

    st.table(
        {
            "Model": [r.model_type.value for r in all_results],
            "R\u00b2": [f"{r.r_squared:.4f}" for r in all_results],
            "MAE (in)": [f"{r.mae:.4f}" for r in all_results],
            "RMSE (in)": [f"{r.rmse:.4f}" for r in all_results],
        }
    )
    st.caption(
        "**R\u00b2**: share of variance explained (0-1, higher is better). "
        "**MAE**: mean absolute error, in inches. "
        "**RMSE**: root-mean-squared error, in inches — penalizes large errors "
        "more heavily than MAE, so a model with lower RMSE but similar MAE is "
        "more consistent year-to-year."
    )


def render_data_quality_tab(
    raw_df: pd.DataFrame, clean_df: pd.DataFrame, quality: DataQualityReport
) -> None:
    """Render the Data Quality tab: a professional dataset-summary metrics grid."""
    st.subheader("Dataset Summary")

    row1 = st.columns(4)
    row1[0].metric("Total observations", quality.total_observations)
    row1[1].metric("CSIRO observations", quality.csiro_observations)
    row1[2].metric("NOAA observations (calibrated)", quality.noaa_observations)
    row1[3].metric("Missing values", quality.missing_values)

    row2 = st.columns(4)
    row2[0].metric("Duplicate rows", quality.duplicate_rows)
    row2[1].metric(
        "Continuous timeline",
        "\u2713 Yes" if quality.is_continuous else "\u2717 No",
    )
    row2[2].metric("Calibration offset", f"{quality.calibration_offset:+.3f} in")
    row2[3].metric(
        "Ready for modeling",
        "\u2713 Yes" if quality.ready_for_modeling else "\u2717 No",
    )

    if quality.ready_for_modeling:
        st.success(
            f"Continuous series spans {quality.year_range[0]}\u2013{quality.year_range[1]} "
            "with no gaps, no duplicates, and no missing values — ready for modeling "
            "as-is.",
            icon="\u2705",
        )
    else:
        st.warning(
            "One or more quality checks failed — see the metrics above before "
            "trusting downstream model output.",
            icon="\u26a0\ufe0f",
        )

    st.caption(
        "**How the continuous series is built:** CSIRO tide-gauge data is used through "
        f"{quality.year_range[0] + quality.csiro_observations - 1}; NOAA satellite data, "
        "calibrated onto the CSIRO baseline using the mean offset over their overlap "
        "period, fills the remainder. See the *Methodology* tab for the full explanation "
        "of why calibration (not a raw concatenation) is necessary."
    )

    st.subheader("Raw source data (last 10 rows)")
    st.caption("Shows the original CSIRO/NOAA columns before merging, for traceability.")
    st.dataframe(raw_df.tail(10), width="stretch")

    st.subheader("Continuous series used for modeling (last 10 rows)")
    st.caption(f"Includes the merged `{SEA_LEVEL_COLUMN}` and `Data Source` columns.")
    st.dataframe(clean_df.tail(10), width="stretch")


def render_methodology_tab() -> None:
    """Render the Methodology tab: full written explanation of the analysis approach."""
    st.subheader("Methodology")
    st.markdown(
        """
**Dataset source.** US EPA "Climate Change Indicators: Sea Level" compilation,
combining two reconstructions: CSIRO (2015, tide-gauge based, 1880-2013) and
NOAA (2015, satellite altimetry, 1993-2023). Values are inches. This is the
dataset used in freeCodeCamp's Data Analysis with Python certification,
extended here into a continuous 1880-2023 series.

**Preprocessing — building a continuous series.** CSIRO and NOAA use
different baselines, so they cannot simply be concatenated: doing so
creates a visible ~0.2 inch discontinuity at the 2013/2014 boundary (an
artifact of the baseline difference, not a real one-year drop in sea
level). Instead, the two series overlap for 1993-2013, which is used to
calculate a calibration offset (the mean CSIRO\u2212NOAA difference across
those 21 overlapping years). NOAA's 2014-2023 values are shifted by that
offset before being appended to CSIRO's 1880-2013 values, producing one
continuous `Sea Level` column with no gap and no artificial jump at the
boundary. This logic lives in exactly one place
(`src/data_loader.py::build_continuous_series`) — no other module
re-implements it.

**Why linear regression.** It is the right first model for this question:
sea level rise is close to linear over multi-decade windows, the
coefficients (slope = rate of rise) are directly interpretable, and it
gives an honest baseline before reaching for anything more complex.

**Why polynomial regression was added.** A single straight line cannot
represent *acceleration* — and the post-2000 rate visibly exceeds the
all-time rate, which is a documented phenomenon in the sea-level-rise
literature (thermal expansion + accelerating ice melt). A degree-2
polynomial is the simplest extension that can capture curvature without
overfitting a ~140-point series.

**Why not exponential or piecewise regression.** Both were considered and
rejected. An exponential curve would need its own justification for *why*
sea level should compound multiplicatively rather than just accelerate —
the polynomial already captures the acceleration the data shows, without
assuming a specific functional form the literature doesn't clearly
support here. Piecewise regression would require choosing one or more
breakpoint years; with ~140 points and no principled way to pick a
breakpoint other than eyeballing the chart, that's an extra hyperparameter
this dataset can't reliably justify. The existing two-window linear
comparison (all-time vs. 2000+) already tells the "the rate changed"
story without it. Higher-degree polynomials or models like XGBoost were
also not used: they need more data and features than a single-variable
yearly series provides, and would risk fitting noise rather than signal.

**Why confidence intervals, and why this method.** A point prediction
without any sense of its uncertainty is easy to over-trust, especially
when extrapolating decades past the last observation. Both models report
an analytic 95% *prediction* interval (not a narrower confidence interval
for the mean curve) — linear via the standard OLS prediction-interval
formula, polynomial via the fitted coefficient covariance matrix
(`numpy.polyfit(..., cov=True)`) plus residual variance. A simulated or
bootstrapped interval was considered and rejected: at this data size and
model simplicity, the analytic formulas are exact (not approximated) and
add no extra complexity or runtime cost.

**Model assumptions.**
- Linear regression assumes a constant rate of change and homoscedastic,
  roughly normal residuals.
- Polynomial regression assumes the *rate itself* changes smoothly; it does
  not model discrete regime shifts (e.g., a sudden ice-sheet collapse).
- Both assume the historical relationship between year and sea level
  continues to hold out-of-sample, which is inherently uncertain the
  further the prediction horizon extends past the last observed year.
- The confidence intervals assume the model's error structure (constant
  variance for linear; the fitted covariance structure for polynomial) is
  correctly specified — they quantify statistical uncertainty in the fit,
  not full scientific uncertainty about future climate dynamics.

**Limitations.**
- No train/test split: with ~140 yearly points, a further split would
  starve the model and make the split itself the dominant source of
  noise. Metrics reported here are in-sample fit quality, not
  out-of-sample generalization — appropriate for *characterizing a
  historical trend*, not for claims about predictive accuracy on unseen
  data.
- The NOAA-calibrated portion (2014-2023) uses a single mean offset; it
  does not model any possible *trend* in the CSIRO-NOAA divergence itself
  (the overlap-period difference has a standard deviation of ~0.29 in,
  i.e. real year-to-year noise around that mean).
- Global average, not regional — local sea level rise varies significantly
  by location due to land subsidence, ocean currents, and gravitational
  effects.
- Extrapolation far beyond the observed data compounds model-form
  uncertainty faster than the statistical interval alone captures.

**Key findings.** The post-2000 linear rate is meaningfully higher than the
full-history linear rate, and the polynomial fit's higher R\u00b2 corroborates
that the rise is better described as accelerating than constant — see the
*Overview* tab for the exact current figures, and *Model Comparison* for
the metrics behind that conclusion.

**Future improvements.** Regional (not just global) series; a proper
change-point model if a future version of this dataset shows a clear,
data-justified breakpoint; sensitivity analysis on the calibration offset.

**Appropriate use cases.** Educational/portfolio demonstration of trend
analysis, data pipeline design, and model comparison methodology; a
starting point for exploring public climate datasets. **Not** appropriate
as the sole basis for engineering, infrastructure, or policy decisions —
those require peer-reviewed regional models with full uncertainty
quantification.
        """
    )


# --------------------------------------------------------------------------
# Sidebar
# --------------------------------------------------------------------------


def render_sidebar(clean_df: pd.DataFrame) -> tuple[int, str, int]:
    """Render sidebar controls and return (prediction_year, model_choice, rolling_window)."""
    st.sidebar.header("Controls")
    prediction_year = st.sidebar.slider(
        "Prediction year",
        min_value=2025,
        max_value=2100,
        value=2050,
        step=5,
        help="Drives the 'Predictions' tab and the KPI card above.",
    )
    model_choice = st.sidebar.selectbox(
        "Model for KPI prediction",
        options=[ModelType.LINEAR.value, ModelType.POLYNOMIAL.value],
        index=0,
        help="Which model's prediction is shown in the KPI row.",
    )
    rolling_window = st.sidebar.slider(
        "Rolling average window (years)",
        3,
        15,
        5,
        help="Window size for the smoothed trend shown in the 'Trend Analysis' tab.",
    )

    st.sidebar.divider()
    st.sidebar.download_button(
        "\U0001F4E5 Download continuous dataset (CSV)",
        data=clean_df.to_csv(index=False).encode("utf-8"),
        file_name="sea_level_continuous.csv",
        mime="text/csv",
        help="Downloads the merged, continuous Sea Level series (includes the Data Source column).",
    )
    st.sidebar.caption(f"v{src.__version__} \u00b7 continuous series through {int(clean_df['Year'].max())}")

    return prediction_year, model_choice, rolling_window


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------


def main() -> None:
    """Assemble and run the Streamlit dashboard: sidebar, KPIs, and six tabs."""
    st.title("\U0001F30A Sea Level Predictor")
    st.caption(
        "Global average sea level, 1880\u20132023 (continuous CSIRO+NOAA series) with "
        "linear and polynomial trend models, 95% prediction intervals, extrapolated forward."
    )

    try:
        raw_df, clean_df, quality = get_data()
    except DataLoadError as exc:
        logger.error("Dataset failed to load: %s", exc)
        st.error(f"Could not load the dataset: {exc}")
        st.stop()

    prediction_year, model_choice, rolling_window = render_sidebar(clean_df)

    # ---- Fit models once, share across all tabs ----
    linear_all = fit_linear(clean_df)
    linear_recent = fit_linear(clean_df, since_year=2000)
    poly = fit_polynomial(clean_df)
    # Built from the results just computed above, rather than calling
    # compare_models(clean_df) (which would redundantly re-fit both
    # models a second time).
    all_results = sorted([linear_all, poly], key=lambda r: r.r_squared, reverse=True)
    chosen_result = linear_all if model_choice == ModelType.LINEAR.value else poly

    render_kpi_cards(clean_df, linear_all, prediction_year, chosen_result)
    st.divider()

    tab_overview, tab_trend, tab_predictions, tab_models, tab_quality, tab_methodology = st.tabs(
        [
            "\U0001F4C8 Overview",
            "\U0001F4C9 Trend Analysis",
            "\U0001F52E Predictions",
            "\U0001F9EA Model Comparison",
            "\U0001F9F9 Data Quality",
            "\U0001F4D8 Methodology",
        ]
    )
    with tab_overview:
        render_overview_tab(clean_df, all_results)
    with tab_trend:
        render_trend_tab(clean_df, linear_all, linear_recent, poly, rolling_window)
    with tab_predictions:
        render_predictions_tab(
            clean_df, linear_all, linear_recent, poly, prediction_year, chosen_result, model_choice
        )
    with tab_models:
        render_model_comparison_tab(all_results)
    with tab_quality:
        render_data_quality_tab(raw_df, clean_df, quality)
    with tab_methodology:
        render_methodology_tab()

    st.divider()
    st.caption(
        "Data: US EPA, using CSIRO (2015) tide-gauge reconstruction and NOAA (2015) "
        "satellite altimetry, merged into a continuous calibrated series. Original "
        "certification project: freeCodeCamp 'Data Analysis with Python' \u2014 "
        "Sea Level Predictor."
    )


if __name__ == "__main__":
    main()
