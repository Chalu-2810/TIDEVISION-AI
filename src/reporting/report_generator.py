"""PDF analytical report (reportlab + matplotlib). All content comes from an AnalysisBundle."""

from __future__ import annotations

import io
from datetime import datetime, timezone
from xml.sax.saxutils import escape

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src import config as C
from src.analysis_service import AnalysisBundle
from src.data.calibration import calibration_disclosure
from src.models.forecasting import ForecastResult

LIMITATIONS = [
    "Global mean sea level only; nothing here describes a particular coast or station.",
    "The series splices CSIRO (tide gauges, GIA-corrected) and NOAA (satellite altimetry, not GIA-corrected) "
    "with an additive offset; results depend on that assumption (see the calibration sensitivity table).",
    "Source transitions matter: a trend or drift estimated across 2013 can partly reflect the change of instrument and method, and "
    "test-period errors (2004 onward) mix forecast error with splice error. The CSIRO-only analysis is the splice-free comparison.",
    "Residuals are strongly autocorrelated; classical standard errors and OLS prediction intervals are optimistic. "
    "Conservative (HAC / AR(1)-adjusted) inference and empirical out-of-sample intervals are used instead.",
    "Forecasts are statistical extrapolations of this record. They are not physical climate projections and do not "
    "include ice-sheet dynamics, emissions scenarios or regional effects.",
    "Out-of-sample evidence is limited: with ~144 annual values, few independent forecast errors exist, "
    "especially at longer horizons.",
]


def _png(fig: Figure) -> io.BytesIO:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=170, bbox_inches="tight", facecolor="white")
    buf.seek(0)
    return buf


def _chart_history(bundle: AnalysisBundle) -> io.BytesIO:
    df = bundle.series
    fig = Figure(figsize=(7.2, 3.2))
    ax = fig.subplots()
    for src, color in ((C.SOURCE_CSIRO, C.COLORS["ocean_blue"]), (C.SOURCE_NOAA_CALIBRATED, C.COLORS["teal"])):
        part = df[df[C.SOURCE_COLUMN] == src]
        ax.scatter(part[C.YEAR_COLUMN], part[C.SEA_LEVEL_COLUMN], s=8, color=color, label=src)
    ax.plot(df[C.YEAR_COLUMN], df[C.SEA_LEVEL_COLUMN].rolling(11, center=True).mean(), color=C.COLORS["warning"], lw=1.6,
            label="11-yr rolling mean")
    ax.set_xlabel("Year")
    ax.set_ylabel("Sea level anomaly (inches)")
    ax.set_title("Observed / processed series by source", fontsize=10)
    ax.legend(fontsize=7, frameon=False)
    ax.grid(alpha=0.25)
    return _png(fig)


def _chart_forecast(bundle: AnalysisBundle, fc: ForecastResult) -> io.BytesIO:
    df = bundle.series
    hist = df[df[C.YEAR_COLUMN] >= fc.train_end - 59]
    fig = Figure(figsize=(7.2, 3.2))
    ax = fig.subplots()
    ax.plot(hist[C.YEAR_COLUMN], hist[C.SEA_LEVEL_COLUMN], color=C.COLORS["ocean_blue"], lw=1.4, label="Observed / processed")
    ax.plot(fc.years, fc.point, color=C.COLORS["teal"], lw=2, label=f"Forecast: {fc.model}")
    if not np.isnan(fc.lower).all():
        ax.fill_between(fc.years, fc.lower, fc.upper, color=C.COLORS["cyan"], alpha=0.3,
                        label=f"Empirical {int(fc.level * 100)}% interval (out-of-sample errors)")
    if fc.analytic_lower is not None and fc.analytic_upper is not None:
        ax.plot(fc.years, fc.analytic_lower, "--", color=C.COLORS["danger"], lw=0.9, label="Classical OLS interval (optimistic)")
        ax.plot(fc.years, fc.analytic_upper, "--", color=C.COLORS["danger"], lw=0.9)
    ax.set_xlabel("Year")
    ax.set_ylabel("Inches")
    ax.set_title("Model-generated statistical forecast (not a climate projection)", fontsize=10)
    ax.legend(fontsize=7, frameon=False)
    ax.grid(alpha=0.25)
    return _png(fig)


def _chart_models(bundle: AnalysisBundle) -> io.BytesIO:
    m = bundle.evaluation.metrics
    h = bundle.selection_horizon
    sub = m[m["horizon"] == h]
    fig = Figure(figsize=(7.2, 3.0))
    ax = fig.subplots()
    models = list(dict.fromkeys(sub.sort_values("RMSE")["model"]))
    pos = np.arange(len(models))
    for k, (phase, color) in enumerate((("validation", C.COLORS["ocean_blue"]), ("test", C.COLORS["teal"]))):
        vals = [float(sub[(sub["model"] == mm) & (sub["phase"] == phase)]["RMSE"].iloc[0]) if
                len(sub[(sub["model"] == mm) & (sub["phase"] == phase)]) else np.nan for mm in models]
        ax.barh(pos + (k - 0.5) * 0.38, vals, height=0.36, color=color, label=phase)
    ax.set_yticks(pos)
    ax.set_yticklabels(models, fontsize=7)
    ax.invert_yaxis()
    ax.set_xlabel(f"Out-of-sample RMSE at {h}-year horizon (inches)")
    ax.legend(fontsize=7, frameon=False)
    ax.grid(axis="x", alpha=0.25)
    return _png(fig)


def _table(df: pd.DataFrame, col_widths=None, font=7) -> Table:
    data = [list(df.columns)] + [[f"{v:.3f}" if isinstance(v, float) else str(v) for v in row] for row in df.itertuples(index=False)]
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(C.COLORS["ocean_blue"])),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTSIZE", (0, 0), (-1, -1), font),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor(C.COLORS["steel"])),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F0F6FA")]),
    ]))
    return t


def generate_pdf_report(bundle: AnalysisBundle, forecast: ForecastResult | None = None) -> bytes:
    """Render the report and return the PDF bytes."""
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Title"], textColor=colors.HexColor(C.COLORS["deep_ocean"]), fontSize=20)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], textColor=colors.HexColor(C.COLORS["ocean_blue"]), fontSize=12)
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=8.5, leading=11.5)
    small = ParagraphStyle("small", parent=body, fontSize=7, textColor=colors.HexColor("#4A6272"))

    pipe, df = bundle.pipeline, bundle.series
    prov = pipe.provenance
    first, last = int(df[C.YEAR_COLUMN].min()), int(df[C.YEAR_COLUMN].max())
    story: list = [Paragraph(f"{C.APP_NAME} - Analytical Report", h1),
                   Paragraph(C.TAGLINE, ParagraphStyle("tag", parent=body, alignment=1)),
                   Paragraph(f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} - version {C.VERSION}", small), Spacer(1, 6)]

    story += [Paragraph("1. Dataset and analytical period", h2),
              Paragraph(escape(
                  f"EPA compilation of global mean sea level (CSIRO tide-gauge reconstruction and NOAA satellite altimetry). "
                  f"Analytical series: {pipe.series}, {first}-{last}, {len(df)} annual values, unit {C.UNIT} (anomaly). "
                  f"Input file SHA-256 {prov['input_file']['sha256'][:16]}...; raw validation {pipe.raw_validation.status}; "
                  f"analytical validation {pipe.analytical_validation.status}. Checksum check against the registry: "
                  f"{prov['input_file']['integrity']['status']}. Download URL, retrieval date: "
                  f"{prov['input_file']['retrieval_date']}; licence unverified (see DATA_PROVENANCE)."), body)]
    story.append(Paragraph(escape("Calibration disclosure. " + calibration_disclosure(pipe.calibration, pipe.series, last_year=last)), body))
    if pipe.calibration:
        story.append(Paragraph(escape("Caveats: " + "; ".join(pipe.calibration.caveats)), body))
    story.append(Paragraph("Calibration sensitivity (alternative overlap windows and CSIRO-only)", h2))
    story.append(_table(bundle.calibration_sensitivity.round(3)))
    story.append(Image(_chart_history(bundle), width=170 * mm, height=75 * mm))

    story += [Paragraph("2. Key findings (computed from the data)", h2)]
    for ins in bundle.insights:
        story.append(Paragraph(escape("- " + ins.text), body))
    story.append(Paragraph("3. Trends by period (95% conservative interval)", h2))
    story.append(_table(bundle.period_table.round(3)))

    story.append(PageBreak())
    story.append(Paragraph("4. Methodology", h2))
    story.append(Paragraph(escape(
        "Models are evaluated with expanding-window rolling-origin forecasts: each model is refitted at every origin year using only "
        f"data up to that year. Targets from {bundle.evaluation.split['test_targets'].split('-')[0]} onward form a held-out test phase never used "
        "for selection. Baselines (persistence, drift) are included; a model is called better only if a Diebold-Mariano test supports it. "
        "Trend uncertainty uses Newey-West and AR(1)-adjusted standard errors."), body))
    story.append(Paragraph("5. Out-of-sample model comparison", h2))
    story.append(Image(_chart_models(bundle), width=170 * mm, height=70 * mm))
    m = bundle.evaluation.metrics
    sub = m[m["horizon"] == bundle.selection_horizon][["model", "phase", "n", "MAE", "RMSE", "Bias", "RMSE vs best baseline"]]
    story.append(_table(sub.round(3)))
    story.append(Paragraph(escape(bundle.selection["statement"]), body))

    if forecast is not None:
        story.append(PageBreak())
        story.append(Paragraph("6. Forecast", h2))
        story.append(Paragraph(escape(
            f"{forecast.model}, trained on {forecast.train_start}-{forecast.train_end}, horizon {len(forecast.years)} years. "
            f"{forecast.label}."), body))
        story.append(Image(_chart_forecast(bundle, forecast), width=170 * mm, height=75 * mm))
        story.append(_table(forecast.to_frame()[["Year", "Forecast (in)", "Empirical 95% lower (in)", "Empirical 95% upper (in)"]]
                            .iloc[[0, len(forecast.years) // 2, -1]].round(2)))
        for w in forecast.warnings:
            story.append(Paragraph(escape("Note: " + w), small))

    story.append(Paragraph("7. Limitations", h2))
    for item in LIMITATIONS:
        story.append(Paragraph(escape("- " + item), body))
    story.append(Paragraph(escape(prov["source_registry"]["attribution"]), small))

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                      title=f"{C.APP_NAME} report", author=C.APP_NAME).build(story)
    return buf.getvalue()
