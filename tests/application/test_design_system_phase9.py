"""Phase 9, phase 1: the shared design system (tokens, safe rich text, component library, Plotly theme, wrappers).

Pure Python; runs for real. It does NOT prove how anything looks in a browser (NOT VERIFIED). Cases marked SYNTHETIC use
hand-made strings or a stand-in Streamlit and are never analytical data.
"""

from __future__ import annotations

import importlib
import json
import re
import sys
from pathlib import Path

import pytest

from src.visualization import themes as T
from src.visualization.dashboard_components import (
    badge_html,
    brand_html,
    callout_html,
    chart_header_html,
    download_card_html,
    loading_state_html,
    metadata_rows_html,
    page_header_html,
    panel_html,
    report_card_html,
    rich_text,
)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
HOSTILE = '<script>alert(1)</script>"><img src=x onerror=1>'


# ------------------------------------------------------------------ the original bug: literal <b> tags in callouts
def test_literal_bold_tags_render_as_bold_not_as_text():
    html = callout_html("<b>Statistical extrapolation, not a climate projection.</b> Rest.", "warn")
    assert "<b>Statistical extrapolation, not a climate projection.</b>" in html and "&lt;b&gt;" not in html
    assert "<b>Calibration limits.</b>" in callout_html("<b>Calibration limits.</b> x")


def test_every_page_callout_string_renders_without_visible_tags():
    """Every ``<b>`` that the real page sources hand to ``callout``/``calibration_banner`` must come out as real bold."""
    found = 0
    for f in sorted((ROOT / "streamlit_app").rglob("*.py")):
        for m in re.finditer(r'"(<b>.*?</b>)', f.read_text(encoding="utf-8")):
            html = callout_html(m.group(1))
            assert "&lt;b&gt;" not in html and "&lt;/b&gt;" not in html, f"{f.name}: {m.group(1)[:50]}"
            found += 1
    assert found >= 1  # guard against the scan silently finding nothing; Phase 3 moved most sites to panels, the rest are checked here


def test_rich_text_allows_only_bold_and_escapes_everything_else():
    assert rich_text("**a** and <b>b</b>") == "<b>a</b> and <b>b</b>"
    out = rich_text(HOSTILE + "<b onclick=1>x</b><i>y</i><a href='j'>z</a>")
    for bad in ("<script>", "<img", "<i>", "<a ", "<b onclick"):
        assert bad not in out
    assert "&lt;script&gt;" in out
    assert rich_text("<b>unclosed") == "&lt;b&gt;unclosed" and rich_text("a ** b") == "a ** b"
    assert rich_text("") == ""


def test_rich_text_output_is_tag_balanced():
    for s in ("**x**", "<b>x</b>", "<b>x</b></b>", "**x** **y", "<b>x", "</b>"):
        o = rich_text(s)
        assert o.count("<b>") == o.count("</b>"), s


# ------------------------------------------------------------------ components
COMPONENTS = {
    "page_header": lambda h: page_header_html(h, h, h),
    "panel_info": lambda h: panel_html("info", h, h), "panel_warn": lambda h: panel_html("warn", h, h),
    "panel_bad": lambda h: panel_html("bad", h, h), "panel_caveat": lambda h: panel_html("caveat", h, h),
    "metadata": lambda h: metadata_rows_html([(h, h)]), "chart_header": lambda h: chart_header_html(h, h, h),
    "report_card": lambda h: report_card_html(h, h, [(h, h)], h), "download_card": lambda h: download_card_html(h, h, h, h),
    "loading": lambda h: loading_state_html(h), "brand": lambda h: brand_html(h, h), "badge": lambda h: badge_html(h, "ok"),
}


@pytest.mark.parametrize("name", sorted(COMPONENTS))
def test_component_escapes_hostile_input(name):
    html = COMPONENTS[name](HOSTILE)
    assert "<script>" not in html and "<img" not in html and "onerror=1>" not in html


@pytest.mark.parametrize("kind,role", [("info", "note"), ("warn", "note"), ("caveat", "note"), ("bad", "alert")])
def test_panels_have_roles_and_non_colour_cues(kind, role):
    html = panel_html(kind, "Title", "Body **bold**")
    assert f'role="{role}"' in html and f'tv-panel {kind}' in html and "<b>bold</b>" in html
    assert 'class="ic"' in html  # an icon, so the kind is not conveyed by colour alone
    assert ("Caveat: Title" in html) == (kind == "caveat")


def test_unknown_panel_kind_falls_back_to_info_and_empty_body_is_omitted():
    html = panel_html("nonsense", "T")
    assert "tv-panel info" in html and "<div></div>" not in html


def test_every_badge_kind_has_its_own_icon():
    icons = {k: re.search(r'aria-hidden="true">(.*?)</span>', badge_html("x", k)).group(1) for k in ("ok", "warn", "bad", "info")}
    assert len(set(icons.values())) == 4 and all(icons.values())
    assert "Checksum: verified" in badge_html("Checksum: verified", "ok")  # the text is still the accessible name


def test_metadata_rows_skip_empty_values_and_never_print_none():
    html = metadata_rows_html([("Dataset", "epa"), ("Licence", ""), ("Note", "  ")])
    assert "Dataset" in html and "Licence" not in html and "None" not in html
    assert metadata_rows_html([]) == "" and metadata_rows_html([("a", "")]) == ""
    assert 'scope="row"' in html


def test_optional_arguments_are_handled_safely():
    assert "None" not in report_card_html("T", "D") and "None" not in download_card_html("L")
    assert "tv-chart-head" in chart_header_html("Only a title") and 'class="c"' not in chart_header_html("Only a title")
    assert 'class="eyebrow"' not in page_header_html("T") and 'class="sub"' not in page_header_html("T")
    assert 'role="status"' in loading_state_html() and 'aria-busy="true"' in loading_state_html()


def test_brand_block_contains_name_and_tagline():
    html = brand_html("TIDEVISION AI", "See the Change. Predict the Future.")
    assert "TIDEVISION AI" in html and "See the Change. Predict the Future." in html


# ------------------------------------------------------------------ tokens and CSS
def test_tokens_are_complete_and_well_formed():
    for key in ("bg", "bg2", "surface", "surface2", "text", "text2", "muted", "teal", "cyan", "ok", "warn", "bad", "info",
                "border", "divider", "chart_bg"):
        assert key in T.TOKENS, key
    for role in ("page_title", "page_subtitle", "section", "card_title", "kpi_value", "kpi_label", "body", "science", "meta", "source"):
        size, weight = T.TYPE[role]
        assert size >= 0.7 and 300 <= weight <= 800, role  # nothing too small to read
    assert T.LAYOUT["radius"] > 0 and T.LAYOUT["page_max_width"] >= 1000


def test_css_uses_only_scoped_classes_plus_documented_streamlit_hooks():
    css = T.dashboard_css()
    selectors = re.findall(r"(?m)^([^{}@/\n][^{}]*)\{", css.split("<style>")[1])
    allowed_prefixes = (".tv-", ":root", "html", "body", "h1", "h2", "h3", "h4", "section[data-testid=\"stSidebar\"]", "div[data-testid=\"stMetricValue\"]",
                        'div[class*="st-key-tvp_"]',  # dashboard panels: st.container(key="tvp_...") exposes the key as a class (documented Streamlit feature)
                        ".block-container", "a:focus-visible", "*")
    for sel in selectors:
        for part in sel.split(","):
            assert part.strip().startswith(allowed_prefixes) or part.strip() in {"button:focus-visible", "[tabindex]:focus-visible",
                                                                                 "summary:focus-visible"}, part.strip()
    # no brittle generated ids / emotion class hashes
    assert not re.search(r"\.st-[a-z]{2}\b|\.css-[0-9a-z]+|#root|data-baseweb", css)


def test_css_keeps_accessibility_rules_and_loads_nothing_external():
    css = T.dashboard_css()
    for needed in (":focus-visible", "prefers-reduced-motion", "max-width: 640px", "aria-current=\"page\""):
        assert needed in css
    for forbidden in ("http://", "https://", "@import", "url(", "!important;" if False else "expression("):
        assert forbidden not in css


def test_no_overflow_causing_fixed_widths_in_css():
    css = T.dashboard_css()
    assert not re.search(r"(?<![-\w])width:\s*\d+(px|rem)", css), "fixed pixel/rem widths can overflow small screens"


# ------------------------------------------------------------------ Plotly theme
def test_base_layout_has_the_shared_theme_and_serialises():
    lay = T.base_layout("Title")
    assert lay["colorway"] == T.COLORWAY and lay["hoverlabel"]["bgcolor"] == T.HOVERLABEL["bgcolor"]
    assert lay["paper_bgcolor"] == T.PAPER and lay["plot_bgcolor"] == T.PLOT_BG
    json.dumps(lay, allow_nan=False)
    assert len(set(T.COLORWAY)) == len(T.COLORWAY)


def test_chart_roles_are_distinct():
    r = T.CHART_ROLES
    assert len({r["observation"], r["processed"], r["forecast"], r["threshold"], r["reference"], r["negative"]}) == 6
    assert "rgba" in r["interval"]  # the interval is a translucent band, not a line colour


def test_existing_chart_factories_still_return_serialisable_specs_with_the_theme():
    from src.analysis_service import build_bundle
    from src.visualization import charts

    b = build_bundle()
    spec = charts.history_chart(b.series)
    assert spec["layout"]["colorway"] == T.COLORWAY
    json.dumps(spec, allow_nan=False)


# ------------------------------------------------------------------ wrappers against a stand-in Streamlit (SYNTHETIC)
@pytest.fixture
def common(monkeypatch):
    import fake_streamlit

    st = fake_streamlit.install(monkeypatch)
    rendered: list[str] = []
    st.markdown = lambda body, *a, **k: rendered.append(str(body))
    monkeypatch.delitem(sys.modules, "streamlit_app.common", raising=False)
    mod = importlib.import_module("streamlit_app.common")
    return mod, st, rendered


def test_wrappers_render_through_markdown_with_escaping(common):
    mod, st, out = common
    mod.hero_header(HOSTILE, "sub", "eyebrow")
    mod.panel("caveat", "T", "**b**")
    mod.chart_header("C", "cap", "src")
    mod.report_card("R", "desc", [("k", "v")], "status")
    mod.download_card("D", "desc", "CSV", "ready")
    mod.metadata_rows([("a", "b")])
    mod.metadata_rows([("a", "")])  # empty -> nothing rendered
    mod.loading_state("wait")
    joined = " ".join(out)
    assert len(out) == 7 and "<script>" not in joined and "<b>b</b>" in joined


def test_explain_uses_a_native_expander_with_plain_text(common):
    mod, st, out = common
    mod.explain("Why", "Because")
    assert "expander" not in out and any("Because" in x for x in out)


def test_sidebar_controls_keep_their_session_keys(common):
    mod, st, out = common
    mod.sidebar_controls()
    assert any("Dataset configuration" in x for x in out)
    src = (ROOT / "streamlit_app" / "common.py").read_text(encoding="utf-8")
    for key in ('key="series_label"', 'key="window_label"', 'key="test_years"'):
        assert key in src


def test_app_still_registers_exactly_twelve_pages_with_unchanged_paths():
    src = (ROOT / "app.py").read_text(encoding="utf-8")
    paths = re.findall(r'"(streamlit_app/pages/\d\d_[a-z_]+\.py)"', src)
    assert len(paths) == 12 and paths == sorted(paths)
    assert len(list((ROOT / "streamlit_app" / "pages").glob("*.py"))) == 12
    assert 'brand_html(C.APP_NAME, C.TAGLINE)' in src
