"""The brand kit draws one icon per journey phase; keep it in step with the CLI."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from git_into_gsoc.models import JourneyPhase

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.brand.build import COLORS, contrast  # noqa: E402
from scripts.brand.glyphs import ICONS, PHASES  # noqa: E402


def test_every_journey_phase_has_an_icon_in_cli_order() -> None:
    assert [phase.value for phase in JourneyPhase] == PHASES
    assert list(ICONS)[: len(PHASES)] == PHASES


def test_icons_sit_on_the_12_unit_grid() -> None:
    for name, rows in ICONS.items():
        assert len(rows) == 12, name
        assert all(len(row) == 12 and set(row) <= {".", "X"} for row in rows), name


def test_generated_icon_files_exist() -> None:
    for name in ICONS:
        for scheme in ("ink", "paper", "merge"):
            assert (ROOT / "brand" / "icons" / f"{name}-{scheme}.svg").is_file(), name


def test_site_journey_lists_every_phase() -> None:
    html = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    journey = re.search(r'<ol class="journey">(.*?)</ol>', html, flags=re.S)
    assert journey is not None
    assert journey.group(1).count("<li>") == len(JourneyPhase)


def _stylesheet() -> str:
    return (ROOT / "site" / "styles.css").read_text(encoding="utf-8")


def test_the_focus_ring_is_lime_on_every_surface_that_stays_ink() -> None:
    # The ring takes --cursor, which is ink in the light theme. The hero, the terminals
    # and the footer are ink in both themes, so focus there showed nothing (1:1).
    css = _stylesheet()
    assert ":focus-visible { outline: 3px solid var(--cursor);" in css
    lime = re.search(r"^([^{}\n]+) \{ --cursor: var\(--gig-open\); \}$", css, flags=re.M)
    assert lime is not None
    ringed = {selector.strip() for selector in lime.group(1).split(",")}
    for surface in (".hero", ".term", ".footer"):
        rule = re.search(rf"^{re.escape(surface)} \{{(.*?)\}}", css, flags=re.M | re.S)
        assert rule is not None and "background: var(--gig-ink)" in rule.group(1), surface
        assert surface in ringed, surface
    assert contrast(COLORS["open"], COLORS["ink"]) >= 3
    # a terminal clips what leaves it, so a focused block draws its ring inside
    assert ".term pre:focus-visible { outline-offset: -3px; }" in css


def test_a_chosen_chip_keeps_its_small_text_readable_in_both_themes() -> None:
    # It was paper on merge, 4.04:1, a pair the brand kit keeps for large text.
    assert contrast(COLORS["paper"], COLORS["merge"]) < 4.5
    chosen = re.search(r'^\.chip\[aria-pressed="true"\] \{(.*?)\}', _stylesheet(), flags=re.M)
    assert chosen is not None
    assert "background: var(--accent-text);" in chosen.group(1)
    assert "color: var(--bg);" in chosen.group(1)
    tokens = (ROOT / "brand" / "tokens.css").read_text(encoding="utf-8")
    light, dark = tokens.split("@media (prefers-color-scheme: dark)")
    assert "--bg: var(--gig-paper);" in light and "--accent-text: var(--gig-merge-deep);" in light
    assert dark.count("--bg: var(--gig-ink);") == 2
    assert dark.count("--accent-text: var(--gig-merge-soft);") == 2
    assert contrast(COLORS["paper"], COLORS["merge-deep"]) >= 4.5
    assert contrast(COLORS["ink"], COLORS["merge-soft"]) >= 4.5


def test_the_focused_film_draws_its_ring_inside_the_player() -> None:
    # The player clips what leaves it, so the ring around the focused video did not show.
    css = _stylesheet()
    assert re.search(r"^\.player \{[^}]*overflow: hidden;", css, flags=re.M)
    assert ".film-player video:focus-visible { outline-offset: -3px; }" in css
