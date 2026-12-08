"""Pure-Python HTML snippets (KPI cards, badges, callouts) and KPI derivation. All text is HTML-escaped."""

from __future__ import annotations

import math
import re
from html import escape

from src import config as C
from src.analysis_service import AnalysisBundle
from src.visualization.themes import STATUS_ICON

_BADGE = {"ok": "tv-ok", "warn": "tv-warn", "bad": "tv-bad", "info": "tv-info"}


_BOLD = re.compile(r"\*\*(.+?)\*\*")
_TAG_BOLD = re.compile(r"&lt;b&gt;(.+?)&lt;/b&gt;")


def rich_text(text: str) -> str:
    """Escape ``text`` and then allow exactly one piece of markup: bold, written ``**x**`` or as a literal ``<b>x</b>``.

    Everything else (scripts, attributes, other tags, entities) stays escaped, so this never enables general HTML.
    """
    s = escape(str(text), quote=True)
    s = _TAG_BOLD.sub(lambda m: f"<b>{m.group(1)}</b>", s)  # only complete, attribute-free pairs
    return _BOLD.sub(lambda m: f"<b>{m.group(1)}</b>", s)


def badge_html(text: str, kind: str = "info") -> str:
    """Status chip. The icon makes the status readable without colour (it is hidden from screen readers; the text says it)."""
    icon = STATUS_ICON.get(kind, STATUS_ICON["info"])
    return f'<span class="tv-badge {_BADGE.get(kind, "tv-info")}"><span class="ic" aria-hidden="true">{icon}</span>{escape(text)}</span>'


def kpi_card_html(label: str, value: str, note: str = "", *, definition: str = "", period: str = "", source: str = "") -> str:
    """KPI card. ``definition``/``period``/``source`` are optional so older callers keep working; all text is escaped.
    The definition is also exposed as a tooltip (``title``) and read by assistive technology via ``aria-label``."""
    meta = " | ".join(x for x in (period, source) if x)
    tip = f' title="{escape(definition, quote=True)}"' if definition else ""
    parts = [f'<div class="tv-kpi" role="group" aria-label="{escape(label, quote=True)}"{tip}>',
             f'<div class="lbl">{escape(label)}</div><div class="val">{escape(value)}</div>']
    if note:
        parts.append(f'<div class="note">{escape(note)}</div>')
    if definition:
        parts.append(f'<div class="def">{escape(definition)}</div>')
    if meta:
        parts.append(f'<div class="meta">{escape(meta)}</div>')
    parts.append("</div>")
    return "".join(parts)


def section_header_html(title: str, subtitle: str = "") -> str:
    sub = f'<p class="tv-sub">{escape(subtitle)}</p>' if subtitle else ""
    return f'<div class="tv-section"><h3>{escape(title)}</h3>{sub}</div>'


def empty_state_html(title: str, hint: str = "") -> str:
    return f'<div class="tv-empty" role="status"><b>{escape(title)}</b><br>{escape(hint)}</div>'


def error_state_html(title: str, hint: str = "") -> str:
    return f'<div class="tv-callout bad" role="alert"><b>{escape(title)}</b><br>{escape(hint)}</div>'


def badge_strip_html(items: list[tuple[str, str]]) -> str:
    """A compact row of status badges (text, kind). Used for data-quality and provenance status."""
    return '<div class="tv-strip" role="list">' + "".join(f'<span role="listitem">{badge_html(t, k)}</span>' for t, k in items) + "</div>"


def provenance_badges(bundle: AnalysisBundle) -> list[tuple[str, str]]:
    """Status badges derived from the checksum result, the validation reports and the source registry (never hard-coded).

    Unknown or unverified facts are shown as such: origin URL, retrieval date and licence come from the registry entry.
    """
    from src.data.provenance import load_source_registry

    pipe = bundle.pipeline
    integrity = pipe.provenance["input_file"]["integrity"]["status"]
    primary: dict = next((d for d in load_source_registry().get("datasets", []) if d.get("dataset_id") == "epa_sea_level_csv"), {})

    def _known(field: str) -> bool:
        return bool(primary) and not str(primary.get(field, "UNKNOWN")).upper().startswith(("UNKNOWN", "UNVERIFIED"))

    badges: list[tuple[str, str]] = [
        (f"Checksum: {'verified' if integrity == 'match' else integrity}", "ok" if integrity == "match" else "bad"),
        (f"Data quality: {pipe.analytical_validation.status}", "ok" if pipe.analytical_validation.ok else "bad"),
        ("Origin URL: recorded" if _known("download_url") else "Origin URL: UNKNOWN", "ok" if _known("download_url") else "warn"),
        ("Retrieval date: recorded" if _known("retrieval_timestamp") else "Retrieval date: UNKNOWN",
         "ok" if _known("retrieval_timestamp") else "warn"),
        ("Licence: verified" if _known("licence") else "Licence: UNVERIFIED", "ok" if _known("licence") else "warn"),
    ]
    if pipe.series == "spliced":
        badges.append(("Series: assumption-based splice", "warn"))
    else:
        badges.append(("Series: CSIRO only, no calibration", "info"))
    return badges


def callout_html(text: str, kind: str = "info") -> str:
    cls = {"warn": " warn", "bad": " bad"}.get(kind, "")
    return f'<div class="tv-callout{cls}">{rich_text(text)}</div>'


def page_header_html(title: str, subtitle: str = "", eyebrow: str = "") -> str:
    eb = f'<div class="eyebrow">{escape(eyebrow)}</div>' if eyebrow else ""
    sub = f'<p class="sub">{escape(subtitle)}</p>' if subtitle else ""
    return f'<div class="tv-page">{eb}<h1>{escape(title)}</h1>{sub}</div>'


_PANEL = {"info": "info", "warn": "warn", "bad": "bad", "caveat": "caveat"}
_PANEL_ICON = {"info": "i", "warn": "!", "bad": "\u2715", "caveat": "\u26A0"}


def panel_html(kind: str, title: str, text: str = "") -> str:
    """Information / warning / error / scientific-caveat panel. ``kind`` is info, warn, bad or caveat (unknown -> info).
    The title is plain text; the body allows only bold (see ``rich_text``). Caveat panels carry the word 'Caveat'
    visibly in the icon label so the meaning does not depend on colour."""
    k = _PANEL.get(kind, "info")
    role = "alert" if k == "bad" else "note"
    body = f'<div>{rich_text(text)}</div>' if text else ""
    label = "Caveat: " if k == "caveat" else ""
    return (f'<div class="tv-panel {k}" role="{role}"><div class="ttl"><span class="ic" aria-hidden="true">{_PANEL_ICON[k]}</span>'
            f'{escape(label + title)}</div>{body}</div>')


def metadata_rows_html(rows: list[tuple[str, str]]) -> str:
    """Key/value metadata (dataset, checksum, version...). Rows with an empty value are skipped, never printed as 'None'."""
    body = "".join(f"<tr><th scope=\"row\">{escape(str(k))}</th><td>{escape(str(v))}</td></tr>" for k, v in rows if str(v).strip())
    return f'<table class="tv-meta">{body}</table>' if body else ""


def chart_header_html(title: str, caption: str = "", source: str = "") -> str:
    cap = f'<div class="c">{escape(caption)}</div>' if caption else ""
    src = f'<div class="s">{escape(source)}</div>' if source else ""
    return f'<div class="tv-chart-head"><div class="t">{escape(title)}</div>{cap}{src}</div>'


def report_card_html(title: str, description: str, meta: list[tuple[str, str]] | None = None, status: str = "") -> str:
    chip = f'<div style="float:right">{badge_html(status, "info")}</div>' if status else ""
    return (f'<div class="tv-card" role="group" aria-label="{escape(title, quote=True)}">{chip}<h4>{escape(title)}</h4>'
            f'<p>{escape(description)}</p>{metadata_rows_html(meta or [])}</div>')


def download_card_html(label: str, description: str = "", fmt: str = "", status: str = "") -> str:
    f = f'<span class="fmt">{escape(fmt)}</span>' if fmt else ""
    chip = f'<div style="float:right">{badge_html(status, "ok")}</div>' if status else ""
    d = f"<p>{escape(description)}</p>" if description else ""
    return f'<div class="tv-card" role="group" aria-label="{escape(label, quote=True)}">{chip}<h4>{escape(label)}{f}</h4>{d}</div>'


def loading_state_html(text: str = "Working...") -> str:
    return f'<div class="tv-loading" role="status" aria-busy="true">{escape(text)}<div class="bar"></div></div>'


def brand_html(name: str, tagline: str) -> str:
    return f'<div class="tv-brand"><span class="mark" aria-hidden="true"></span>{escape(name)}</div><div class="tv-tag">{escape(tagline)}</div>'


# ---------------------------------------------------------------------------------------------------------------------
# Executive dashboard components (Step B). Pure HTML strings; every number is passed in by the caller and comes from data.
# ---------------------------------------------------------------------------------------------------------------------
_ICONS = {  # 24x24 line icons, drawn here (no external assets); decorative, hidden from assistive technology
    "wave": '<path d="M2 9c2.5-3 5-3 7.5 0s5 3 7.5 0 3-2 5-2"/><path d="M2 16c2.5-3 5-3 7.5 0s5 3 7.5 0 3-2 5-2"/>',
    "trend": '<polyline points="3,17 9,11 13,15 21,6"/><polyline points="15,6 21,6 21,12"/>',
    "pulse": '<polyline points="2,12 7,12 10,4 14,20 17,12 22,12"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><polyline points="12,7 12,12 16,14"/>',
    "database": '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6"/><path d="M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>',
    "shield": '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><polyline points="9,12 11,14 15,10"/>',
    "layers": '<polygon points="12,3 21,8 12,13 3,8"/><polyline points="3,13 12,18 21,13"/>',
    "scale": '<line x1="12" y1="4" x2="12" y2="20"/><line x1="5" y1="20" x2="19" y2="20"/><polyline points="5,9 12,6 19,9"/><path d="M2 15l3-6 3 6a3 3 0 0 1-6 0zM16 15l3-6 3 6a3 3 0 0 1-6 0z"/>',
    "table": '<rect x="3" y="4" width="18" height="16" rx="2"/><line x1="3" y1="10" x2="21" y2="10"/><line x1="9" y1="10" x2="9" y2="20"/>',
}


def icon_svg(name: str) -> str:
    """Decorative line icon, or an empty string for an unknown name."""
    body = _ICONS.get(name, "")
    if not body:
        return ""
    return (f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true" focusable="false">{body}</svg>')


def sparkline_svg(values, label: str = "") -> str:
    """Inline SVG sparkline of ``values`` (non-finite values are dropped; fewer than two finite values gives an empty string).

    The line is drawn only from the supplied numbers: it is rescaled to fit the box, never smoothed, extrapolated or padded.
    ``label`` becomes the accessible name, so it should say what is plotted."""
    vals: list[float] = []
    for v in values:
        try:
            f = float(v)
        except (TypeError, ValueError):
            continue
        if math.isfinite(f):
            vals.append(f)
    if len(vals) < 2:
        return ""
    w, h, pad = 120.0, 36.0, 3.0
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1.0
    xs = [pad + (w - 2 * pad) * i / (len(vals) - 1) for i in range(len(vals))]
    ys = [h - pad - (h - 2 * pad) * (v - lo) / span for v in vals]
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys, strict=True))
    area = f"{xs[0]:.1f},{h - pad:.1f} {pts} {xs[-1]:.1f},{h - pad:.1f}"
    return (f'<svg class="spark" viewBox="0 0 {w:.0f} {h:.0f}" preserveAspectRatio="none" role="img" '
            f'aria-label="{escape(label or "Sparkline", quote=True)}">'
            f'<polygon points="{area}" fill="currentColor" fill-opacity="0.14"/>'
            f'<polyline points="{pts}" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" '
            f'stroke-linecap="round" vector-effect="non-scaling-stroke"/>'
            f'<polyline points="{xs[-1]:.1f},{ys[-1]:.1f} {xs[-1]:.1f},{ys[-1]:.1f}" fill="none" stroke="currentColor" stroke-width="6" '
            f'stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg>')  # end-point dot (a circle would be stretched by the box)


def kpi_card_pro_html(label: str, value: str, note: str = "", *, icon: str = "", spark=None, spark_label: str = "",
                      definition: str = "", period: str = "", source: str = "") -> str:
    """Executive KPI card: icon, large value, optional data-driven sparkline with a caption saying what it plots, definition
    (full text in the tooltip, clamped on screen), and period | source. All text is escaped."""
    meta = " | ".join(x for x in (period, source) if x)
    tip = f' title="{escape(definition, quote=True)}"' if definition else ""
    ico = f'<span class="ico" aria-hidden="true">{icon_svg(icon)}</span>' if icon_svg(icon) else ""
    parts = [f'<div class="tv-kpi tv-kpi-pro" role="group" aria-label="{escape(label, quote=True)}"{tip}>', ico,
             f'<div class="lbl">{escape(label)}</div><div class="val">{escape(value)}</div>']
    if note:
        parts.append(f'<div class="note">{escape(note)}</div>')
    svg = sparkline_svg(spark, spark_label) if spark is not None else ""
    if svg:
        parts.append(f'<div class="sparkbox">{svg}<div class="spl">{escape(spark_label)}</div></div>')
    if definition:
        parts.append(f'<div class="def">{escape(definition)}</div>')
    if meta:
        parts.append(f'<div class="meta">{escape(meta)}</div>')
    parts.append("</div>")
    return "".join(parts)


def status_bar_html(crumb: str, chips: list[tuple[str, str]]) -> str:
    """Compact top status bar: brand and page name on the left, status chips (icon + text) on the right."""
    items = "".join(f"<span>{badge_html(t, k)}</span>" for t, k in chips)
    return (f'<div class="tv-topbar" role="region" aria-label="Dataset status"><div class="crumb">'
            f'<span class="mark" aria-hidden="true"></span><b>{escape(C.APP_NAME)}</b><span class="sep">/</span>{escape(crumb)}</div>'
            f'<div class="chips">{items}</div></div>')


def insight_card_html(text: str, level: str = "info") -> str:
    """One analytical insight; ``level`` is the insight level (caution/warning/other). Text allows only bold (see rich_text)."""
    kind = {"caution": "warn", "warning": "bad"}.get(level, "info")
    return (f'<div class="tv-insight {kind}"><span class="ic" aria-hidden="true">{STATUS_ICON[kind]}</span>'
            f'<div class="tx">{rich_text(text)}</div></div>')


def provenance_rows(bundle: AnalysisBundle) -> list[tuple[str, str]]:
    """Key/value provenance facts for the overview panel, taken from the pipeline result and the source registry (unknown stays unknown)."""
    from src.data.provenance import load_source_registry

    pipe = bundle.pipeline
    inp = pipe.provenance["input_file"]
    primary: dict = next((d for d in load_source_registry().get("datasets", []) if d.get("dataset_id") == "epa_sea_level_csv"), {})

    def reg(field: str) -> str:
        return str(primary.get(field, "UNKNOWN")).split(" (")[0].strip() or "UNKNOWN"

    df = bundle.series
    rows = [("File", str(inp.get("path", ""))), ("SHA-256", f"{str(inp.get('sha256', ''))[:16]}..." if inp.get("sha256") else ""),
            ("Integrity", str(inp["integrity"]["status"])),
            ("Coverage", f"{int(df[C.YEAR_COLUMN].min())}-{int(df[C.YEAR_COLUMN].max())} ({len(df)} annual values)"),
            ("Series", "CSIRO + calibrated NOAA (assumption-based splice)" if pipe.series == "spliced" else "CSIRO only"),
            ("Origin URL", reg("download_url")), ("Retrieval date", reg("retrieval_timestamp")), ("Licence", reg("licence"))]
    if pipe.calibration:
        rows.insert(5, ("Calibration offset", f"{pipe.calibration.offset:+.3f} in (assumption)"))
    return rows


def executive_kpis(bundle: AnalysisBundle) -> list[dict]:
    """The four executive KPI cards. Values are computed from the bundle; each sparkline plots real values and its caption says which.

    No change-versus-previous-period figures are produced: the record has no meaningful 'previous period' to compare against."""
    from src.analytics import descriptive as D

    df = bundle.series
    y = df[C.YEAR_COLUMN].astype(int)
    v = df[C.SEA_LEVEL_COLUMN].astype(float)
    pipe = bundle.pipeline
    y0, y1 = int(y.min()), int(y.max())
    last = df.iloc[-1]
    src = "EPA compilation of CSIRO + NOAA" if pipe.series == "spliced" else "EPA compilation, CSIRO series only"
    full = bundle.period_table.iloc[0]
    sel = bundle.selection

    tail_n = min(30, len(df))
    cards: list[dict] = [{
        "label": "Latest processed level", "value": f"{last[C.SEA_LEVEL_COLUMN]:.2f} in", "icon": "wave",
        "note": f"{int(last[C.YEAR_COLUMN])} - {last[C.SOURCE_COLUMN]}", "definition": _DEF["latest"],
        "spark": v.tail(tail_n).tolist(), "spark_label": f"Annual values, {int(y.iloc[-tail_n])}-{y1}",
        "period": f"{int(last[C.YEAR_COLUMN])}", "source": src}]

    dec = D.decadal_summary(df)
    dec = dec[dec["Complete Decade"].astype(bool)]
    spark_dec = (dec["Mean Annual Change (in/yr)"] * 10).tolist()
    cards.append({
        "label": "Long-term trend", "value": f"{full['Trend (in/decade)']:+.2f} in/dec", "icon": "trend",
        "note": f"95% CI {full['95% CI low']:+.2f} to {full['95% CI high']:+.2f} (conservative)", "definition": _DEF["trend"],
        "spark": spark_dec,
        "spark_label": (f"Mean rate per complete decade, {int(dec['Decade'].min())}s-{int(dec['Decade'].max())}s" if len(dec) else ""),
        "period": f"{y0}-{y1}", "source": "OLS with HAC / AR(1) inference"})

    recent = bundle.period_table[bundle.period_table["Period"] == f"{C.RECENT_START_YEAR}-{y1}"]
    rec_vals = v[y >= C.RECENT_START_YEAR]
    if len(recent):
        r = recent.iloc[0]
        cards.append({
            "label": f"Recent trend ({C.RECENT_START_YEAR}-{y1})", "value": f"{r['Trend (in/decade)']:+.2f} in/dec", "icon": "pulse",
            "note": f"95% CI {r['95% CI low']:+.2f} to {r['95% CI high']:+.2f} (conservative)", "definition": _DEF["recent"],
            "spark": rec_vals.tolist(), "spark_label": f"Annual values, {C.RECENT_START_YEAR}-{y1}",
            "period": f"{C.RECENT_START_YEAR}-{y1}", "source": "OLS with HAC / AR(1) inference"})

    m = bundle.evaluation.metrics
    mv = m[(m["phase"] == "validation") & (m["model"] == sel["selected"])].sort_values("horizon")
    cards.append({
        "label": f"Selected model ({sel['horizon']}-yr)", "value": sel["selected"], "icon": "target",
        "note": _validation_rmse_note(bundle), "definition": _DEF["model"],
        "spark": mv["RMSE"].tolist(),
        "spark_label": (f"Validation RMSE by horizon, h={int(mv['horizon'].min())} to {int(mv['horizon'].max())} (lower is better)"
                        if len(mv) else ""),
        "period": "validation phase", "source": "rolling-origin evaluation"})
    return cards


def format_p(p: float) -> str:
    if p != p:  # NaN
        return "n/a"
    return "< 0.001" if p < 0.001 else f"{p:.3f}"


_DEF = {
    "latest": "Most recent annual value of the analytical series, in inches relative to the CSIRO 1880 baseline. "
              "Years taken from NOAA are processed (shifted by the calibration offset), not raw measurements.",
    "coverage": "First and last year of the analytical series and the number of annual values. Global mean, not a station or region.",
    "trend": "Least-squares slope of the full series with a 95% interval widened for serial correlation (HAC / AR(1), the more "
             "conservative of the two). It describes the fitted line, not a physical rate.",
    "recent": "Same method as the long-term trend, restricted to the recent window. Shorter windows give wider intervals "
              "and are more sensitive to the start year.",
    "model": "The model with the lowest RMSE on the validation phase at this horizon. The held-out test phase is reported "
             "separately on the Model Intelligence page. A baseline can win.",
    "offset": "Additive shift applied to NOAA values so they line up with CSIRO over the overlap years. It is an assumption, "
              "and the overlap data show the CSIRO-NOAA difference is not constant.",
}


def _validation_rmse_note(bundle: AnalysisBundle) -> str:
    """Compare the selected model with the best non-baseline candidate on the VALIDATION phase (not on training data)."""
    sel = bundle.selection
    m = bundle.evaluation.metrics
    v = m[(m["phase"] == "validation") & (m["horizon"] == sel["horizon"])]
    if v.empty:
        return "validation metrics unavailable"
    chosen = v[v["model"] == sel["selected"]]
    cand = v[~v["is_baseline"].astype(bool)].sort_values("RMSE")
    text = f"validation RMSE {chosen['RMSE'].iloc[0]:.2f} in" if len(chosen) else "validation RMSE n/a"
    if len(cand):
        text += f"; best candidate {cand['model'].iloc[0]} {cand['RMSE'].iloc[0]:.2f} in"
    return text


def overview_kpis(bundle: AnalysisBundle) -> list[dict]:
    """KPI cards for the overview page; every value is computed from the bundle. Each carries a definition, period and source."""
    df = bundle.series
    pipe = bundle.pipeline
    last = df.iloc[-1]
    y0, y1 = int(df[C.YEAR_COLUMN].min()), int(df[C.YEAR_COLUMN].max())
    full = bundle.period_table.iloc[0]
    sel = bundle.selection
    src = "EPA compilation of CSIRO + NOAA" if pipe.series == "spliced" else "EPA compilation, CSIRO series only"
    kpis = [
        {"label": "Latest processed observation", "value": f"{last[C.SEA_LEVEL_COLUMN]:.2f} in",
         "note": f"{int(last[C.YEAR_COLUMN])} - {last[C.SOURCE_COLUMN]}", "definition": _DEF["latest"],
         "period": f"{int(last[C.YEAR_COLUMN])}", "source": src},
        {"label": "Historical coverage", "value": f"{y0}-{y1}", "note": f"{len(df)} annual values, global mean",
         "definition": _DEF["coverage"], "period": f"{y0}-{y1}", "source": src},
        {"label": "Estimated long-term trend", "value": f"{full['Trend (in/decade)']:+.2f} in/dec",
         "note": f"95% CI {full['95% CI low']:+.2f} to {full['95% CI high']:+.2f} (conservative)",
         "definition": _DEF["trend"], "period": f"{y0}-{y1}", "source": "OLS with HAC / AR(1) inference"},
    ]
    recent = bundle.period_table[bundle.period_table["Period"] == "2000-2023"]
    if len(recent):
        r = recent.iloc[0]
        kpis.append({"label": "Recent trend (2000-2023)", "value": f"{r['Trend (in/decade)']:+.2f} in/dec",
                     "note": f"95% CI {r['95% CI low']:+.2f} to {r['95% CI high']:+.2f} (conservative)",
                     "definition": _DEF["recent"], "period": "2000-2023", "source": "OLS with HAC / AR(1) inference"})
    kpis.append({"label": f"Selected model ({sel['horizon']}-yr horizon)", "value": sel["selected"],
                 "note": _validation_rmse_note(bundle), "definition": _DEF["model"],
                 "period": "rolling-origin validation phase", "source": "chronological evaluation, this project"})
    if pipe.calibration:
        yrs = list(pipe.calibration.years_used)
        window = f"overlap years {min(yrs)}-{max(yrs)} (n={len(yrs)})" if yrs else "CSIRO-NOAA overlap years"
        kpis.append({"label": "Calibration offset", "value": f"{pipe.calibration.offset:+.3f} in",
                     "note": "NOAA onto CSIRO baseline (assumption)", "definition": _DEF["offset"],
                     "period": window, "source": "mean CSIRO-NOAA difference"})
    return kpis


def explorer_kpis(stats, *, view_label: str) -> list[dict]:
    """Eight Historical Explorer KPI cards for one selection (``explorer.PeriodStats``); each has unit, period, definition, source.
    Recomputed from the selection on every call, so values cannot go stale when the range changes."""
    period = f"{stats.start_year}-{stats.end_year} ({stats.n} years)"
    src = view_label
    first = f"Year {stats.start_year}"
    return [
        {"label": "Start value", "value": f"{stats.first_value:+.2f} in", "period": period, "source": src,
         "definition": f"Sea level in {stats.start_year}, relative to the CSIRO 1880 baseline (a single annual value).", "note": first},
        {"label": "End value", "value": f"{stats.last_value:+.2f} in", "period": period, "source": src,
         "definition": f"Sea level in {stats.end_year}, relative to the same baseline (a single annual value).", "note": f"Year {stats.end_year}"},
        {"label": "Net change", "value": f"{stats.net_change:+.2f} in", "period": period, "source": src,
         "definition": "End value minus start value. Depends on two single years; it is not a fitted rate."},
        {"label": "Mean level", "value": f"{stats.mean:+.2f} in", "period": period, "source": src,
         "definition": "Arithmetic mean of the annual values in the period."},
        {"label": "Minimum", "value": f"{stats.minimum:+.2f} in", "period": period, "source": src,
         "definition": "Lowest annual value in the period.", "note": f"Year {stats.minimum_year}"},
        {"label": "Maximum", "value": f"{stats.maximum:+.2f} in", "period": period, "source": src,
         "definition": "Highest annual value in the period.", "note": f"Year {stats.maximum_year}"},
        {"label": "Standard deviation", "value": f"{stats.std:.2f} in", "period": period, "source": src,
         "definition": "Sample standard deviation (n-1) of the annual values; includes the long-term rise inside the period."},
        {"label": "Mean annual change", "value": f"{stats.mean_annual_change:+.3f} in/yr", "period": period, "source": src,
         "definition": "Mean of year-over-year differences (equals net change divided by the number of intervals)."},
    ]
