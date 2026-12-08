"""Release-consistency checks added in Phase 5.

They keep the hand-written README numbers tied to what the code computes, keep version strings in step, and make sure the
documentation does not point at files that do not exist. They use the real dataset; nothing here is mocked.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from src import config as C
from src.analysis_service import build_bundle

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def bundle():
    return build_bundle()


def test_version_strings_agree():
    # Regex, not tomllib: tomllib is Python 3.11+ and the CI matrix includes 3.10.
    m = re.search(r'^version\s*=\s*"([^"]+)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"), re.M)
    assert m and m.group(1) == C.VERSION


def test_readme_headline_numbers_match_computed_values(bundle):
    """Every number quoted in the README 'What the data actually say' section must appear in the computed insights."""
    text = " ".join(i.text for i in bundle.insights)
    for token in ("+0.67 in/decade", "+0.57 to +0.77", "+1.38 in/decade", "z = 10.7", "+0.037 in/yr"):
        assert token in text, f"computed insights no longer contain {token!r}; update the README"
        assert token in README, f"README no longer quotes {token!r}"
    cal = bundle.pipeline.calibration
    assert cal is not None and cal.constant_offset_adequate is False
    assert "0.43 in" in README and "0.43 in" in text  # calibration-window spread of the latest level


def _links(path: Path):
    for m in re.finditer(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", path.read_text(encoding="utf-8")):
        target = m.group(1)
        if not target.startswith(("http://", "https://", "mailto:")):
            yield target


@pytest.mark.parametrize("doc", ["README.md", "docs/PORTFOLIO.md", "docs/GITHUB_PUBLICATION.md", "docs/PHASE5_ACCEPTANCE.md", "docs/PHASE6_ACCEPTANCE.md",
                                 "docs/PHASE7_PLAN.md", "docs/PHASE7_ACCEPTANCE.md"])
def test_relative_links_resolve(doc):
    path = ROOT / doc
    assert path.exists(), f"{doc} is missing"
    missing = [t for t in _links(path) if not (path.parent / t).resolve().exists()]
    assert not missing, f"{doc} links to missing files: {missing}"


def test_readme_has_required_sections():
    for heading in ("Key capabilities", "Architecture", "Data dictionary", "Methodology", "Reproducibility", "Docker",
                    "Deployment", "Testing", "Limitations", "Project structure", "Licence"):
        assert re.search(rf"^#+ .*{heading}", README, re.M | re.I), f"README lacks a '{heading}' section"


def test_readme_makes_no_unverified_claims():
    low = README.lower()
    # Screenshots are only allowed if image files exist.
    for img in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", README):
        assert (ROOT / img).exists(), f"README embeds a missing image: {img}"
    for m in re.finditer(r"production-ready", low):
        assert re.search(r"\bnot a $", low[max(0, m.start() - 6):m.start()]) or low[max(0, m.start() - 4):m.start()] == "not ", \
            "README claims production readiness"
    assert "live demo" not in low or "no live" in low


def test_registry_origin_stays_unknown():
    reg = (ROOT / "data/metadata/source_registry.json").read_text(encoding="utf-8")
    assert "EPA ORIGIN NOT ESTABLISHED" in reg
    assert "UNKNOWN" in README and "UNVERIFIED" in README
