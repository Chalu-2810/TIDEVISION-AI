"""Brand theme: Plotly layout defaults (as dicts) and the dashboard CSS. No external font loading."""

from __future__ import annotations

from src import config as C

P = C.COLORS
PAPER = P["deep_ocean"]
PLOT_BG = "#0B2236"
GRID = "rgba(123,158,175,0.22)"
TEXT = P["cloud"]
MUTED = "#9FB8C6"

# ---------------------------------------------------------------------------------------------------------------------
# Design tokens (Phase 9 / design system). Every value used by the CSS below comes from these dictionaries.
# ---------------------------------------------------------------------------------------------------------------------
TOKENS = {
    # surfaces
    "bg": P["deep_ocean"], "bg2": "#0A2133", "surface": "#0E2B3F", "surface2": "#123750", "chart_bg": PLOT_BG,
    # text
    "text": P["cloud"], "text2": "#B9CFDB", "muted": "#9FB8C6",
    # accents and status
    "teal": P["teal"], "cyan": P["cyan"], "ok": P["cyan"], "warn": P["warning"], "bad": "#EE7A6E", "info": P["steel"],  # "bad" is the lightened danger colour for text on surfaces (4.5:1)
    # lines
    "border": "rgba(123,158,175,.30)", "border_strong": "rgba(53,214,206,.45)", "divider": "rgba(123,158,175,.18)",
}
# rem sizes and weights for the type hierarchy
TYPE = {
    "page_title": (2.0, 700), "page_subtitle": (1.0, 400), "section": (1.25, 650), "card_title": (1.0, 650),
    "kpi_value": (1.55, 600), "kpi_label": (0.78, 600), "body": (0.95, 400), "science": (0.9, 400),
    "meta": (0.78, 500), "source": (0.72, 500),
}
LAYOUT = {"radius": 12, "radius_sm": 8, "border": 1, "card_pad": 1.0, "gap": 1.0, "section_gap": 1.5, "page_max_width": 1400}
SHADOW = "0 1px 0 rgba(255,255,255,.03) inset, 0 6px 18px rgba(0,0,0,.28)"
STATUS_ICON = {"ok": "\u2713", "warn": "!", "bad": "\u2715", "info": "i"}  # status is never colour alone

# Plotly colour roles: observation / forecast / interval / comparison / threshold / reference
CHART_ROLES = {
    "observation": P["steel"], "processed": P["cyan"], "forecast": "#7FE8E1", "interval": "rgba(53,214,206,0.22)",
    "threshold": P["warning"], "reference": "#B7C9D3", "negative": P["danger"],
}
COLORWAY = [P["cyan"], P["warning"], "#8FB8FF", "#C6A6FF", "#7FE8A8", P["danger"], P["steel"], "#F59FC4"]
HOVERLABEL = {"bgcolor": "#0E2B3F", "bordercolor": P["cyan"], "font": {"family": C.FONT_BODY, "color": TEXT, "size": 12}}

# Series colours (all >= 4.5:1 contrast on the dark background)
# Per-series colours used by the chart factories. Where a series has the same meaning as a semantic role it is taken from CHART_ROLES
# (single source of truth); "primary"/"trend"/"noaa" keep their own meaning. Values are unchanged except the forecast line, which now
# uses the lighter role colour so a forecast is distinguishable from processed observations on the same chart.
SERIES = {
    "csiro": CHART_ROLES["observation"], "noaa": CHART_ROLES["processed"], "primary": P["teal"], "trend": CHART_ROLES["threshold"],
    "forecast": CHART_ROLES["forecast"], "band": CHART_ROLES["interval"], "analytic": CHART_ROLES["negative"],
    "baseline": CHART_ROLES["reference"], "danger": CHART_ROLES["negative"],
}

PLOTLY_CONFIG = {"displaylogo": False, "responsive": True,
                 "modeBarButtonsToRemove": ["sendDataToCloud", "editInChartStudio"],
                 "toImageButtonOptions": {"format": "png", "filename": "tidevision_chart", "scale": 2}}


# Spacing scale (rem) used by the CSS below; keep UI spacing on this scale.
SPACING = {"xs": 0.25, "sm": 0.5, "md": 1.0, "lg": 1.5}

# Text/background pairs that carry information; tests/test_ui_accessibility.py checks each is >= 4.5:1 (WCAG 2.x AA).
TEXT_PAIRS = {
    "body text": (TEXT, PAPER), "muted axis text": (MUTED, PLOT_BG), "kpi label/note": ("#B9CFDB", "#0C2D40"),
    "kpi value": (TEXT, "#0C2D40"), "tagline": (P["steel"], PAPER), "status ok": (P["cyan"], PAPER),
    "status warn": (P["warning"], PAPER), "status bad": (P["danger"], PAPER), "csiro series": (SERIES["csiro"], PLOT_BG),
    "secondary text on surface": (TOKENS["text2"], TOKENS["surface"]), "muted on page": (TOKENS["muted"], TOKENS["bg"]),
    "primary text on elevated": (TOKENS["text"], TOKENS["surface2"]), "warn on surface": (TOKENS["warn"], TOKENS["surface"]),
    "bad on surface": (TOKENS["bad"], TOKENS["surface"]), "ok on surface": (TOKENS["ok"], TOKENS["surface"]),
    "info on surface": (TOKENS["info"], TOKENS["surface"]), "hover label": (TEXT, HOVERLABEL["bgcolor"]),
}


def base_layout(title: str, xtitle: str = "Year", ytitle: str = "Sea level (inches)", height: int = 380) -> dict:
    axis = {"gridcolor": GRID, "zerolinecolor": GRID, "linecolor": GRID, "tickfont": {"color": MUTED},
            "automargin": True}
    return {
        "title": {"text": title, "font": {"family": C.FONT_HEADING, "size": 16, "color": TEXT}, "x": 0.01},
        "paper_bgcolor": PAPER, "plot_bgcolor": PLOT_BG, "height": height,
        "font": {"family": C.FONT_BODY, "color": TEXT, "size": 12},
        "xaxis": {**axis, "title": {"text": xtitle, "font": {"color": MUTED}}},
        "yaxis": {**axis, "title": {"text": ytitle, "font": {"color": MUTED}}},
        "legend": {"orientation": "h", "y": -0.22, "x": 0, "font": {"color": TEXT}},
        "margin": {"l": 56, "r": 20, "t": 56, "b": 70},
        "hovermode": "x unified", "colorway": COLORWAY, "hoverlabel": HOVERLABEL,
    }


def _rem(role: str) -> str:
    size, weight = TYPE[role]
    return f"font-size:{size}rem; font-weight:{weight};"


def dashboard_css() -> str:
    """CSS injected once by app.py. All classes are prefixed ``tv-`` (scoped); Streamlit widgets are not restyled globally.
    The only Streamlit-owned selectors used are the sidebar container and its navigation links (documented, unverified in a browser)."""
    k = TOKENS
    sp = SPACING
    return f"""
<style>
:root {{
  --bg:{k['bg']}; --bg2:{k['bg2']}; --surface:{k['surface']}; --surface2:{k['surface2']}; --text:{k['text']}; --text2:{k['text2']};
  --muted:{k['muted']}; --teal:{k['teal']}; --cyan:{k['cyan']}; --ok:{k['ok']}; --warn:{k['warn']}; --bad:{k['bad']}; --info:{k['info']};
  --border:{k['border']}; --border-strong:{k['border_strong']}; --divider:{k['divider']};
  --radius:{LAYOUT['radius']}px; --radius-sm:{LAYOUT['radius_sm']}px; --pad:{LAYOUT['card_pad']}rem; --gap:{LAYOUT['gap']}rem;
  --shadow:{SHADOW};
  --deep:{P['deep_ocean']}; --ocean:{P['ocean_blue']}; --steel:{P['steel']}; --cloud:{P['cloud']}; --danger:{P['danger']};
}}
html, body {{ font-family:{C.FONT_BODY}; }}
h1, h2, h3, h4 {{ font-family:{C.FONT_HEADING}; letter-spacing:-0.01em; color:var(--text); }}
.block-container {{ max-width:{LAYOUT['page_max_width']}px; }}

/* page header */
.tv-page {{ border-bottom:1px solid var(--divider); padding-bottom:{sp['md']}rem; margin-bottom:{sp['md']}rem;
  background:linear-gradient(90deg,rgba(22,184,176,.10),rgba(22,184,176,0) 60%); border-radius:var(--radius-sm); padding-left:{sp['md']}rem; }}
.tv-page .eyebrow {{ color:var(--cyan); {_rem('meta')} text-transform:uppercase; letter-spacing:.12em; }}
.tv-page h1 {{ {_rem('page_title')} margin:.1rem 0 .2rem 0; padding:0; }}
.tv-page .sub {{ color:var(--text2); {_rem('page_subtitle')} margin:0; max-width:70ch; }}

/* brand and sidebar */
.tv-brand {{ font-family:{C.FONT_HEADING}; font-weight:700; font-size:1.3rem; color:var(--cyan); letter-spacing:.02em; }}
.tv-brand .mark {{ display:inline-block; width:.7rem; height:.7rem; border-radius:50%; margin-right:.5rem;
  background:linear-gradient(135deg,var(--teal),var(--cyan)); box-shadow:0 0 0 3px rgba(53,214,206,.18); }}
.tv-tag {{ color:var(--text2); font-size:.82rem; margin-top:.15rem; }}
.tv-sidebar-group {{ color:var(--cyan); {_rem('meta')} text-transform:uppercase; letter-spacing:.1em; margin:{sp['md']}rem 0 {sp['xs']}rem 0;
  border-top:1px solid var(--divider); padding-top:{sp['sm']}rem; }}
section[data-testid="stSidebar"] {{ background:linear-gradient(180deg,var(--bg2),var(--bg)); border-right:1px solid var(--divider); }}
section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"] {{ border-radius:var(--radius-sm); margin:2px 0; border-left:3px solid transparent; }}
section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"]:hover {{ background:rgba(53,214,206,.08); }}
section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"][aria-current="page"] {{
  background:linear-gradient(90deg,rgba(22,184,176,.30),rgba(22,184,176,.06)); border-left:3px solid var(--cyan); font-weight:650;
  box-shadow:0 0 0 1px rgba(53,214,206,.22) inset, 0 0 16px rgba(53,214,206,.12); }}

/* cards */
.tv-kpi {{ background:linear-gradient(180deg,var(--surface2),var(--surface)); border:{LAYOUT['border']}px solid var(--border);
  border-radius:var(--radius); padding:{sp['md']}rem {sp['md']}rem; height:100%; box-shadow:var(--shadow); }}
.tv-kpi .lbl {{ color:var(--text2); {_rem('kpi_label')} text-transform:uppercase; letter-spacing:.06em; }}
.tv-kpi .val {{ font-family:{C.FONT_MONO}; {_rem('kpi_value')} color:var(--text); margin:.15rem 0; }}
.tv-kpi .note {{ color:var(--text2); font-size:.78rem; }}
.tv-kpi .def {{ color:var(--text2); font-size:.74rem; line-height:1.35; margin-top:{sp['sm']}rem; }}
.tv-kpi .meta {{ color:var(--muted); font-size:.72rem; margin-top:{sp['sm']}rem; border-top:1px solid var(--divider); padding-top:{sp['xs']}rem; }}
.tv-card {{ background:linear-gradient(180deg,var(--surface2),var(--surface)); border:1px solid var(--border); border-radius:var(--radius);
  padding:var(--pad); box-shadow:var(--shadow); margin:.25rem 0 var(--gap) 0; }}
.tv-card h4 {{ {_rem('card_title')} margin:0 0 .25rem 0; }}
.tv-card p {{ color:var(--text2); {_rem('body')} margin:.2rem 0; }}
.tv-card .fmt {{ display:inline-block; font-family:{C.FONT_MONO}; font-size:.72rem; color:var(--cyan); border:1px solid var(--border-strong);
  border-radius:999px; padding:0 .5rem; margin-left:.4rem; }}
.tv-meta {{ width:100%; border-collapse:collapse; font-size:.78rem; margin-top:.4rem; }}
.tv-meta th {{ text-align:left; color:var(--muted); font-weight:500; padding:.15rem .6rem .15rem 0; white-space:nowrap; vertical-align:top; }}
.tv-meta td {{ color:var(--text); padding:.15rem 0; word-break:break-word; }}
.tv-chart-head {{ margin:{sp['md']}rem 0 {sp['xs']}rem 0; }}
.tv-chart-head .t {{ {_rem('card_title')} color:var(--text); }}
.tv-chart-head .c {{ color:var(--text2); font-size:.82rem; }}
.tv-chart-head .s {{ color:var(--muted); {_rem('source')} }}

/* status, panels */
.tv-badge {{ display:inline-block; padding:2px 10px; border-radius:999px; font-size:.75rem; font-weight:600; border:1px solid currentColor; }}
.tv-badge .ic {{ display:inline-block; min-width:1em; text-align:center; margin-right:.3rem; font-weight:700; }}
.tv-ok {{ color:var(--ok); }} .tv-warn {{ color:var(--warn); }} .tv-bad {{ color:var(--bad); }} .tv-info {{ color:var(--info); }}
.tv-callout {{ border-left:4px solid var(--teal); background:rgba(22,184,176,.08); padding:10px 14px; border-radius:6px; margin:.5rem 0 1rem 0; }}
.tv-callout.warn {{ border-left-color:var(--warn); background:rgba(242,184,75,.08); }}
.tv-callout.bad {{ border-left-color:var(--bad); background:rgba(229,103,90,.08); }}
.tv-panel {{ border:1px solid var(--border); border-left:4px solid var(--teal); background:rgba(22,184,176,.07);
  border-radius:var(--radius-sm); padding:.7rem 1rem; margin:.5rem 0 1rem 0; {_rem('science')} }}
.tv-panel .ttl {{ font-weight:650; color:var(--text); margin-bottom:.2rem; }}
.tv-panel .ic {{ display:inline-block; min-width:1.2em; font-weight:700; }}
.tv-panel.warn {{ border-left-color:var(--warn); background:rgba(242,184,75,.08); }}
.tv-panel.warn .ic {{ color:var(--warn); }}
.tv-panel.bad {{ border-left-color:var(--bad); background:rgba(229,103,90,.08); }}
.tv-panel.bad .ic {{ color:var(--bad); }}
.tv-panel.caveat {{ border-left-style:double; border-left-width:6px; border-left-color:var(--warn); background:rgba(242,184,75,.06); }}
.tv-panel.info .ic {{ color:var(--info); }}
.tv-mono {{ font-family:{C.FONT_MONO}; }}
div[data-testid="stMetricValue"] {{ font-family:{C.FONT_MONO}; }}
.tv-section h3 {{ margin-bottom:{sp['xs']}rem; {_rem('section')} }}
.tv-sub {{ color:var(--text2); font-size:.9rem; margin:0 0 {sp['sm']}rem 0; }}
.tv-strip {{ display:flex; flex-wrap:wrap; gap:{sp['sm']}rem; margin:{sp['sm']}rem 0 {sp['md']}rem 0; }}
.tv-empty {{ border:1px dashed var(--border-strong); border-radius:var(--radius-sm); padding:12px 14px; color:var(--text2); margin:.5rem 0; }}
.tv-loading {{ border:1px solid var(--border); border-radius:var(--radius-sm); padding:12px 14px; color:var(--text2); margin:.5rem 0; }}
.tv-loading .bar {{ height:3px; margin-top:.5rem; border-radius:2px; background:linear-gradient(90deg,var(--teal),var(--cyan)); opacity:.7; }}
/* executive dashboard (Step B): top status bar, icon KPI cards with sparklines, panels, insight cards */
.tv-topbar {{ display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:.5rem 1rem; padding:.5rem .9rem;
  margin:0 0 {sp['md']}rem 0; border:1px solid var(--border); border-radius:var(--radius);
  background:linear-gradient(90deg,rgba(18,55,80,.9),rgba(14,43,63,.85)); box-shadow:var(--shadow); }}
.tv-topbar .crumb {{ color:var(--text2); font-size:.85rem; display:flex; align-items:center; gap:.4rem; }}
.tv-topbar .crumb b {{ color:var(--cyan); font-family:{C.FONT_HEADING}; letter-spacing:.03em; }}
.tv-topbar .crumb .sep {{ color:var(--muted); }}
.tv-topbar .crumb .mark {{ display:inline-block; height:.6rem; aspect-ratio:1; border-radius:50%; background:linear-gradient(135deg,var(--teal),var(--cyan));
  box-shadow:0 0 0 3px rgba(53,214,206,.18); }}
.tv-topbar .chips {{ display:flex; flex-wrap:wrap; gap:.35rem; }}
.tv-topbar .tv-badge {{ font-size:.7rem; padding:1px 8px; }}
.tv-kpi-pro {{ position:relative; overflow:hidden; min-height:15.5rem; display:flex; flex-direction:column; gap:.1rem;
  background:radial-gradient(130% 120% at 100% 0%,rgba(53,214,206,.16),rgba(53,214,206,0) 55%),linear-gradient(180deg,var(--surface2),var(--surface));
  border-color:var(--border-strong); }}
.tv-kpi-pro .ico {{ position:absolute; top:.8rem; right:.8rem; display:flex; align-items:center; justify-content:center; height:2.3rem; aspect-ratio:1;
  border-radius:50%; color:var(--cyan); background:rgba(53,214,206,.12); border:1px solid var(--border-strong); }}
.tv-kpi-pro .ico svg {{ height:1.25rem; aspect-ratio:1; }}
.tv-kpi-pro .lbl {{ padding-right:3rem; }}
.tv-kpi-pro .val {{ font-size:1.7rem; line-height:1.15; overflow-wrap:anywhere; }}
.tv-kpi-pro .sparkbox {{ margin-top:.45rem; color:var(--cyan); }}
.tv-kpi-pro .spark {{ display:block; width:100%; height:2.3rem; }}
.tv-kpi-pro .spl {{ color:var(--muted); font-size:.68rem; margin-top:.15rem; }}
.tv-kpi-pro .def {{ display:-webkit-box; -webkit-line-clamp:3; -webkit-box-orient:vertical; overflow:hidden; }}
div[class*="st-key-tvp_"] {{ background:linear-gradient(180deg,var(--surface2),var(--surface)); border:1px solid var(--border);
  border-radius:var(--radius); box-shadow:var(--shadow); padding:.6rem .9rem .8rem .9rem; }}
.tv-insight {{ display:flex; gap:.6rem; align-items:flex-start; padding:.55rem .7rem; margin:.4rem 0; border-radius:var(--radius-sm);
  border:1px solid var(--border); border-left:4px solid var(--info); background:rgba(123,158,175,.07); font-size:.88rem; color:var(--text); }}
.tv-insight .ic {{ flex:0 0 1.1rem; font-weight:700; text-align:center; color:var(--info); }}
.tv-insight.warn {{ border-left-color:var(--warn); background:rgba(242,184,75,.07); }}
.tv-insight.warn .ic {{ color:var(--warn); }}
.tv-insight.bad {{ border-left-color:var(--bad); background:rgba(229,103,90,.08); }}
.tv-insight.bad .ic {{ color:var(--bad); }}
/* Keyboard focus must stay visible; motion is never required to read the page. */
a:focus-visible, button:focus-visible, [tabindex]:focus-visible, summary:focus-visible {{
  outline:2px solid var(--cyan); outline-offset:2px; }}
@media (prefers-reduced-motion: reduce) {{ * {{ animation:none !important; transition:none !important; scroll-behavior:auto !important; }} }}
@media (max-width: 640px) {{
  .tv-kpi {{ padding:10px 12px; }} .tv-kpi .val {{ font-size:1.25rem; }} .tv-kpi .def {{ font-size:.72rem; }}
  .tv-strip {{ gap:{sp['xs']}rem; }} .tv-page h1 {{ font-size:1.5rem; }}
  .tv-topbar {{ padding:.45rem .6rem; }} .tv-kpi-pro .val {{ font-size:1.4rem; }} .tv-kpi-pro {{ min-height:0; }}
  div[class*="st-key-tvp_"] {{ padding:.5rem .6rem .7rem .6rem; }}
}}
</style>
"""
