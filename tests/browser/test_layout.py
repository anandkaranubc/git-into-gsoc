"""The built site in a real browser, at the window sizes people have.

These tests need the ``site`` extra and a browser (CONTRIBUTING.md, "Checking the site's
layout"); without them the whole module is skipped, so the usual ``pytest`` run is unchanged.
Each test names the page and the size that made the rule necessary.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[2]

# One page per template, picking the one with the most to break: the longest organization
# name, the longest video, the reference page with the widest tables.
PAGES = (
    "index.html",
    "start/index.html",
    "orgs/index.html",
    "orgs/united-nations-office-of-information-communication-technology/index.html",
    "gsoc-2027/index.html",
    "videos/index.html",
    "videos/first-open-source-contribution/index.html",
    "videos/look-at-returning-organizations/index.html",
    "docs/index.html",
    "docs/guide/05-choose-an-issue/index.html",
    "docs/cli/index.html",
    "brand.html",
    "404.html",
)
# Width and height in CSS pixels: small and current phones upright and on their side, tablets
# both ways, the common laptops, a desktop, a 27 inch monitor, an ultrawide and a 4K screen.
SIZES = (
    (320, 568),
    (375, 667),
    (430, 932),
    (667, 375),
    (932, 430),
    (768, 1024),
    (1024, 768),
    (1280, 720),
    (1366, 768),
    (1536, 864),
    (1920, 1080),
    (2560, 1440),
    (3440, 1440),
    (3840, 2160),
)

# What sticks out of the window sideways without being inside something that scrolls or clips.
STICKING_OUT = """() => {
  const width = document.documentElement.clientWidth;
  const clipped = el => {
    for (let e = el.parentElement; e && e !== document.body; e = e.parentElement) {
      if (/(auto|scroll|hidden|clip)/.test(getComputedStyle(e).overflowX)) return true;
    }
    return false;
  };
  const found = [];
  for (const el of document.body.querySelectorAll('*')) {
    const box = el.getBoundingClientRect();
    if (box.width < 1 || box.height < 1 || (box.right <= width + 1 && box.left >= -1)) continue;
    if (el.closest('.visually-hidden, .skip, dialog:not([open])') || clipped(el)) continue;
    if (getComputedStyle(el).visibility === 'hidden') continue;
    found.push(el.tagName.toLowerCase() + '.' + el.className + ' ' + Math.round(box.left) + '..' + Math.round(box.right));
    if (found.length > 4) break;
  }
  return { page: document.documentElement.scrollWidth, width, found };
}"""


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The site as the Pages workflow stages it: site/, the built pages, and brand/."""
    out = tmp_path_factory.mktemp("site")
    shutil.copytree(ROOT / "site", out, dirs_exist_ok=True)
    for script in ("build_site.py", "build_docs.py", "build_videos.py"):
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / script), "--out", str(out)], check=True
        )
    shutil.copytree(ROOT / "brand", out / "brand")
    return out


@pytest.fixture(scope="module")
def browser() -> Iterator[Any]:
    with sync_api.sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        yield chromium
        chromium.close()


def _open(browser: Any, site: Path, page_path: str, width: int, height: int, **options: Any) -> Any:
    context = browser.new_context(viewport={"width": width, "height": height}, **options)
    # Fonts, the page counter and YouTube are other sites: a layout test must not wait on them.
    context.route(lambda url: not url.startswith("file:"), lambda route: route.abort())
    page = context.new_page()
    page.goto((site / page_path).as_uri())
    page.evaluate("document.fonts.ready")
    return page


@pytest.mark.parametrize("page_path", PAGES)
def test_no_page_is_wider_than_its_window(browser: Any, site: Path, page_path: str) -> None:
    # One load, then every size in turn: a visitor who resizes or turns the phone gets the
    # same page. The home page once scrolled sideways only after a resize down to 320 px.
    page = _open(browser, site, page_path, 1280, 800)
    for width, height in SIZES:
        page.set_viewport_size({"width": width, "height": height})
        result = page.evaluate(STICKING_OUT)
        where = f"{page_path} at {width}x{height}"
        assert result["page"] <= result["width"] + 1, f"{where} scrolls sideways: {result}"
        assert not result["found"], f"{where}: {result['found']}"
    page.context.close()


@pytest.mark.parametrize("page_path", PAGES[:-1])
def test_a_wide_screen_is_used_and_not_framed(browser: Any, site: Path, page_path: str) -> None:
    # The page column was a fixed 1120 px: 58% of a 1920 px screen and 38% of a 2560 px one.
    for width, height, least in ((1920, 1080, 0.8), (2560, 1440, 0.75), (3840, 2160, 0.6)):
        page = _open(browser, site, page_path, width, height)
        column = page.evaluate(
            "document.querySelector('header.wrap, .wrap').getBoundingClientRect().width"
        )
        assert column / width >= least, f"{page_path} at {width}: column is {column:.0f} px"
        page.context.close()


def test_text_grows_with_a_large_screen_and_follows_the_readers_own_size(
    browser: Any, site: Path
) -> None:
    sizes = {}
    for width in (1366, 2560, 3840):
        page = _open(browser, site, "docs/index.html", width, 1000)
        sizes[width] = page.evaluate(
            "parseFloat(getComputedStyle(document.querySelector('.doc p')).fontSize)"
        )
        page.context.close()
    assert sizes[1366] == 17
    assert 18.5 < sizes[2560] < sizes[3840] <= 23.5
    # A reader who sets a larger default text size gets it: the page is sized in rem, not px.
    page = _open(browser, site, "docs/index.html", 1366, 1000)
    page.add_style_tag(content="html { font-size: 125% !important; }")
    assert page.evaluate(
        "parseFloat(getComputedStyle(document.querySelector('.doc p')).fontSize)"
    ) == pytest.approx(21.25)
    page.context.close()


@pytest.mark.parametrize(
    "page_path",
    [
        "videos/first-open-source-contribution/index.html",
        "videos/look-at-returning-organizations/index.html",
        "index.html",
    ],
)
def test_a_player_is_never_taller_than_the_window(browser: Any, site: Path, page_path: str) -> None:
    # On a phone held sideways (844 x 390) the picture was 466 px tall, and a Short was 604 px
    # tall on a 768 px laptop with its play button below the first screen.
    for width, height in SIZES:
        page = _open(browser, site, page_path, width, height)
        tallest = page.evaluate(
            "Math.max(...[...document.querySelectorAll('.player')].map(p => p.getBoundingClientRect().height))"
        )
        assert tallest <= height, f"{page_path} at {width}x{height}: player is {tallest:.0f} px"
        page.context.close()


@pytest.mark.parametrize("width", [320, 360, 390, 430])
def test_a_phone_header_reaches_every_part_of_the_site(
    browser: Any, site: Path, width: int
) -> None:
    # One row had no room, so below 540 px the guide and the videos were left out of the header.
    page = _open(browser, site, "orgs/index.html", width, 800, has_touch=True, is_mobile=True)
    links = page.evaluate(
        """() => [...document.querySelectorAll('.nav-links a, .nav-links button')]
          .filter(el => el.getBoundingClientRect().width > 0)
          .map(el => ({ text: el.textContent.trim(), height: el.getBoundingClientRect().height }))"""
    )
    assert {"organizations", "guide", "videos", "git in"} <= {link["text"] for link in links}
    # 40 px is the least a fingertip lands on reliably; the page links are 44.
    assert all(link["height"] >= 40 for link in links), links
    page.context.close()


def test_the_first_screen_of_a_laptop_shows_what_the_page_is_for(browser: Any, site: Path) -> None:
    # Measured on 1366 x 768, the most common laptop size among the site's visitors' countries.
    def top(page_path: str, selector: str, edge: str = "top") -> float:
        page = _open(browser, site, page_path, 1366, 768)
        value = page.evaluate(
            f"document.querySelector({selector!r}).getBoundingClientRect().{edge}"
        )
        page.context.close()
        return float(value)

    # the first organizations began 1083 px down, under the title, the filters and the wall
    assert top("orgs/index.html", ".orgs .org-card") < 768
    # the button that asks for the result was below the fourth question, 808 px down
    assert top("start/index.html", ".questions .go", "bottom") < 768
    # the long video's picture filled the screen and its play button was below it
    assert top("videos/first-open-source-contribution/index.html", ".player", "bottom") < 768
    assert top("videos/look-at-returning-organizations/index.html", ".player", "bottom") < 768
    # the page headings started 190 to 240 px down, under padding sized for a taller window
    assert top("orgs/typelevel/index.html", "h1") < 150
    assert top("start/index.html", "h1") < 150


def test_a_long_video_keeps_its_picture_and_chapters_beside_the_notes(
    browser: Any, site: Path
) -> None:
    page = _open(browser, site, "videos/first-open-source-contribution/index.html", 1440, 900)
    page.evaluate("window.scrollTo(0, 1600)")
    boxes = page.evaluate(
        """() => Object.fromEntries(['.player', '.chapters-box', '.notes'].map(s => {
          const b = document.querySelector(s).getBoundingClientRect();
          return [s, { top: b.top, bottom: b.bottom, left: b.left, right: b.right }];
        }))"""
    )
    # 1600 px into the notes, the picture and the chapters are still on screen, left of the notes
    rows = page.evaluate(
        """() => { const list = document.querySelector('.chapters-box'), edge = list.getBoundingClientRect();
          return list.open ? [...list.querySelectorAll('li')].filter(li => {
            const b = li.getBoundingClientRect(); return b.top >= edge.top && b.bottom <= edge.bottom; }).length : 0; }"""
    )
    # open, and showing a useful number of chapters: on a 1280 x 720 laptop it once showed three
    assert rows >= 5, rows
    assert boxes[".player"]["top"] >= 0 and boxes[".chapters-box"]["bottom"] <= 900
    assert boxes[".player"]["right"] < boxes[".notes"]["left"]
    page.context.close()
    # on a phone they come one after the other: picture, summary, chapters, notes
    page = _open(browser, site, "videos/first-open-source-contribution/index.html", 390, 844)
    order = page.evaluate(
        "['.player', '.lead', '.chapters-box', '.notes'].map(s => document.querySelector(s).getBoundingClientRect().top)"
    )
    assert order == sorted(order)
    page.context.close()


def test_the_home_page_journey_keeps_its_narrow_number_column(browser: Any, site: Path) -> None:
    # The videos page styled ".path li", and the home page's journey section is also called
    # .path: every step got a 280 px column for its number and a third of the width for words.
    page = _open(browser, site, "index.html", 1366, 768)
    first = page.evaluate(
        "getComputedStyle(document.querySelector('.journey li')).gridTemplateColumns.split(' ')[0]"
    )
    assert first == "56px"
    page.context.close()
