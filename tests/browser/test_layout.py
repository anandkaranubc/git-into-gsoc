"""The built site in a real browser, at the window sizes people have.

These tests need the ``site`` extra and a browser (CONTRIBUTING.md, "Checking the site's
layout"); without them the whole module is skipped, so the usual ``pytest`` run is unchanged.
Each test names the page and the size that made the rule necessary.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from collections.abc import Iterator
from itertools import pairwise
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
        try:
            chromium = playwright.chromium.launch()
        except sync_api.Error as error:  # the package is installed, its browser is not
            pytest.skip(f"no browser: run `python -m playwright install chromium` ({error})")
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
        # the page's own column, not the header's: a page can frame its content under a wide header
        column = page.evaluate(
            "(document.querySelector('main.wrap, main .wrap') || document.querySelector('.wrap')).getBoundingClientRect().width"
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
        heights = page.evaluate(
            "[...document.querySelectorAll('.player')].map(p => p.getBoundingClientRect().height)"
        )
        assert heights, f"{page_path} has no player"
        tallest = max(heights)
        assert tallest <= height, f"{page_path} at {width}x{height}: player is {tallest:.0f} px"
        page.context.close()


def test_a_long_video_player_can_be_seen_at_every_size(browser: Any, site: Path) -> None:
    # From 768 px up, and narrower than 1024 or shorter than 600, the player was 0 x 0 on
    # every long video: a tablet held upright showed no picture and no play button. The
    # "never taller" test above passed, because nothing is shorter than nothing (2026-12-23).
    page_path = "videos/first-open-source-contribution/index.html"
    for width, height in (*SIZES, (820, 1180), (1023, 900), (1280, 577), (1366, 599), (1920, 560)):
        page = _open(browser, site, page_path, width, height)
        seen = page.evaluate("document.querySelector('.player').getBoundingClientRect().width")
        assert seen >= 200, f"{width}x{height}: player is {seen:.0f} px wide"
        page.context.close()


@pytest.mark.parametrize("width", [320, 360, 390, 430])
def test_a_phone_header_reaches_every_part_of_the_site(
    browser: Any, site: Path, width: int
) -> None:
    # One row had no room for every link, so below 540 px the guide and the videos were left out
    # of the header. Now they fit one row, in a shorter word for the longest.
    page = _open(browser, site, "orgs/index.html", width, 800, has_touch=True, is_mobile=True)
    links = page.evaluate(
        """() => [...document.querySelectorAll('.nav-links a, .nav-links button')]
          .filter(el => el.getBoundingClientRect().width > 0)
          .map(el => ({ text: el.innerText.trim(), height: el.getBoundingClientRect().height, top: Math.round(el.getBoundingClientRect().top / 10) }))"""
    )
    assert [link["text"] for link in links] == ["orgs", "dates", "guide", "videos", "find my fit"]
    assert width < 360 or len({link["top"] for link in links}) == 1, links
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


def test_a_phone_on_its_side_keeps_a_long_video_in_order(browser: Any, site: Path) -> None:
    # There the title stands beside the picture, and the parts under them are ordered by the
    # stylesheet. The last box once sorted first and sat above the summary.
    page = _open(browser, site, "videos/first-open-source-contribution/index.html", 844, 390)
    tops = page.evaluate(
        "['h1', '.player', '.lead', '.notes', '.transcript-box'].map(s => document.querySelector(s).getBoundingClientRect().top)"
    )
    assert tops[1] < 390, "the picture starts on the first screen"
    assert tops[2] < tops[3] < tops[4], tops
    page.context.close()


def test_the_answer_replaces_the_form_and_the_form_comes_back(browser: Any, site: Path) -> None:
    # The answered form filled the first screen, with the answer a screen and a half below it.
    # The page draws a kept result without its matcher, so no download is needed here.
    page = _open(browser, site, "start/index.html", 1366, 768)
    org = {"name": "SageMath", "slug": "sagemath", "description": "Maths.", "fit": "good"}
    org |= {"why": ["Uses Python"], "ideas": "2 ideas", "evidence": ["Skill Python"], "caveats": []}
    result = {"organizations": [org, org | {"name": "SymPy", "slug": "sympy"}], "read_as": []}
    result |= {"shared_fit": "good", "set_aside": [], "commands": ["git-into-gsoc start"]}
    result |= {"next_steps": [], "hours_advice": None}
    kept = {"technologies": "python", "interests": "", "hours": "", "experience": "new"}
    page.evaluate(
        "kept => { sessionStorage.setItem('gig-start', JSON.stringify(kept)); history.replaceState({ ran: true }, ''); }",
        kept | {"topics": ["science"], "result": result},
    )
    page.reload()
    assert page.locator("h1").inner_text() == "two that fit you"
    assert page.locator(".given [data-given]").inner_text() == (
        "python · science and medicine · no merged pull request yet"
    )
    cards = page.locator(".matches > li")
    assert cards.count() == 2 and cards.first.bounding_box()["y"] < 500
    assert cards.first.locator("a.btn").get_attribute("href") == "../orgs/sagemath/"
    assert not page.locator("#start-form").is_visible()
    assert page.locator("[data-hours]").count() == 0
    # the first thing the Tab key meets after the title is the way back to the answers
    page.locator("h1").focus()
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.textContent") == "Change answers"
    page.keyboard.press("Enter")
    assert page.locator("#start-form").is_visible()
    assert page.evaluate("document.activeElement.name") == "technologies"
    assert page.locator("h1").inner_text() == "where would you fit?"
    # it still said "organizations that fit you, listed below", with nothing below
    assert "listed below" not in page.locator("[data-status-text]").inner_text()
    page.context.close()


def test_a_finger_can_land_on_the_links_that_stand_alone(browser: Any, site: Path) -> None:
    # 24 px is the least the accessibility guideline allows; these stood at 17 to 21 px.
    def heights(page_path: str, selector: str) -> list[float]:
        page = _open(browser, site, page_path, 390, 844, has_touch=True, is_mobile=True)
        found = page.evaluate(
            f"[...document.querySelectorAll({selector!r})].map(el => el.getBoundingClientRect().height).filter(Boolean)"
        )
        page.context.close()
        return [float(h) for h in found]

    for page_path, selector in (
        ("orgs/llvm-compiler-infrastructure/index.html", ".org .links a, .crumb a, .org .fine a"),
        (
            "videos/first-open-source-contribution/index.html",
            ".crumbs a, .watch-links a, .chapters .at",
        ),
        ("docs/guide/05-choose-an-issue/index.html", ".crumbs a, .doc .fine a"),
        ("index.html", ".footer li a, .footer button, .journey a, .tabs [role=tab]"),
        ("orgs/index.html", ".chip, .lane .cat"),
    ):
        found = heights(page_path, selector)
        assert found and min(found) >= 24, f"{page_path} {selector}: {sorted(found)[:3]}"


@pytest.mark.parametrize(
    ("page_path", "width"),
    [
        ("orgs/llvm-compiler-infrastructure/index.html", 1366),
        ("orgs/llvm-compiler-infrastructure/index.html", 1920),
        ("orgs/typelevel/index.html", 1920),
        ("docs/guide/05-choose-an-issue/index.html", 1920),
        ("gsoc-2027/index.html", 1920),
    ],
)
def test_the_tab_key_goes_down_one_column_and_then_the_next(
    browser: Any, site: Path, page_path: str, width: int
) -> None:
    # With three columns the organization page once sent focus from the first column to the
    # second, back to the first, then to the third.
    page = _open(browser, site, page_path, width, 1080)
    # each focusable thing, as the left edge of the column (the grid's own child) it sits in
    lefts = page.evaluate(
        """() => { const grid = document.querySelector('.org-grid, .doc-grid, .plan');
          return [...grid.querySelectorAll('a[href], button, summary, input')]
            .filter(el => el.getBoundingClientRect().width > 0 && el.tabIndex >= 0)
            .map(el => { let part = el; while (part.parentElement !== grid) part = part.parentElement;
              return Math.round(part.getBoundingClientRect().left); }); }"""
    )
    assert len(lefts) > 5
    assert lefts == sorted(lefts), lefts
    page.context.close()


def test_the_skip_link_on_a_docs_page_lands_on_the_article(browser: Any, site: Path) -> None:
    # The list of pages is inside <main>, before the article: aimed at <main>, the skip link
    # left a keyboard reader 23 links away from the text.
    page = _open(browser, site, "docs/cli/index.html", 1920, 1080)
    assert page.evaluate("document.querySelector('a.skip').getAttribute('href')") == "#content"
    assert page.evaluate("document.querySelector('#content').tagName") == "ARTICLE"
    order = page.evaluate(
        "[...document.querySelector('.doc-grid').children].map(el => el.className.split(' ')[0])"
    )
    assert order == ["docs-nav", "doc", "toc"]
    page.context.close()


@pytest.mark.parametrize("page_path", ["index.html", "orgs/index.html", "brand.html"])
def test_the_tab_key_follows_the_rows_of_a_phone_header(
    browser: Any, site: Path, page_path: str
) -> None:
    # The theme switch and the button once stood above the page links but were written after
    # them, so focus went down a row and back up.
    page = _open(browser, site, page_path, 390, 844)
    stops = []
    for _ in range(8):  # the skip link, then the tile and the five links of the header
        page.keyboard.press("Tab")
        stop = page.evaluate(
            """() => { const el = document.activeElement; if (!el.closest('.nav')) return null;
              const box = el.getBoundingClientRect(); return [Math.round((box.top + box.height / 2) / 20), Math.round(box.left)]; }"""
        )
        if stop:
            stops.append(stop)
    assert len(stops) >= 6 and stops == sorted(stops), stops
    page.context.close()


def test_the_hero_animation_can_be_stopped(browser: Any, site: Path) -> None:
    # The grains never stop on their own; a visitor who finds movement hard to read beside
    # needs a way to stop them.
    page = _open(browser, site, "index.html", 1366, 768)
    button = page.locator(".scene-pause")
    assert button.get_attribute("aria-label") == "Pause the animation"
    button.click()
    assert button.get_attribute("aria-label") == "Play the animation"
    grab = "document.querySelector('.hero canvas').toDataURL()"
    first = page.evaluate(grab)
    page.wait_for_timeout(400)
    assert page.evaluate(grab) == first, "the picture changed while paused"
    button.click()
    page.wait_for_timeout(400)
    assert page.evaluate(grab) != first, "the picture did not move again"
    page.context.close()


@pytest.mark.parametrize(
    "page_path",
    ["start/index.html", "videos/index.html", "videos/first-open-source-contribution/index.html"],
)
def test_text_at_twice_the_usual_size_fits_a_phone(
    browser: Any, site: Path, page_path: str
) -> None:
    # A reader who doubles the text size: the start page's button and the video list's
    # pictures each took a column sized in rem, and the page scrolled sideways.
    page = _open(browser, site, page_path, 390, 844)
    page.add_style_tag(content="html { font-size: 32px !important; }")
    width = page.evaluate("document.documentElement.scrollWidth")
    assert width <= 391, f"{page_path} is {width} px wide"
    page.context.close()


def test_the_phone_explorer_is_short_and_keeps_every_organization(browser: Any, site: Path) -> None:
    page = _open(browser, site, "orgs/index.html", 390, 844, has_touch=True, is_mobile=True)
    facts = page.evaluate(
        """() => ({ cards: document.querySelectorAll('.org-card').length,
          links: document.querySelectorAll('.org-card h2 a[href]').length,
          first: document.querySelector('.org-card').getBoundingClientRect().top,
          screens: document.documentElement.scrollHeight / innerHeight,
          back: document.querySelector('.to-filters a').getAttribute('href') })"""
    )
    # every organization is still a link in the page: nothing is cut for a search engine
    assert facts["cards"] == facts["links"] > 150
    # it was 1044 px down and the page 44 screens long
    assert facts["first"] < 844 and facts["screens"] < 30, facts
    assert facts["back"] == "#org-search"
    page.context.close()


def test_the_start_form_never_puts_answers_in_the_address(browser: Any, site: Path) -> None:
    # With no script, or before it had arrived, Enter sent ?technologies=...&interests=... to
    # the host, and the counter reads the address. docs/privacy.md says answers stay here.
    for script in (False, True):
        page = _open(browser, site, "start/index.html", 1280, 800, java_script_enabled=script)
        answer = page.locator("#start-form input[type=text]").first
        answer.fill("python")
        answer.press("Enter")
        page.wait_for_timeout(200)
        assert "python" not in page.url
        assert page.locator("#start-form [type=submit]").is_disabled() is not script
        page.context.close()


def test_a_wide_table_fits_its_page(browser: Any, site: Path) -> None:
    # The research page's five-column table needed 1296 px on every screen, because an
    # address in a cell could not break; its last column was cut off.
    page = _open(browser, site, "docs/research/index.html", 1366, 768)
    wide = page.evaluate(
        "[...document.querySelectorAll('.doc table')].filter(t => t.scrollWidth > t.clientWidth + 1).length"
    )
    assert wide == 0
    page.context.close()


def test_the_film_shows_its_poster_until_play(browser: Any, site: Path) -> None:
    # The play button also carried the video pages' `facade` class, whose `inset: 0` stretched
    # it over the whole player. Its dark background hid the poster, so the film was a black box.
    page = _open(browser, site, "index.html", 1280, 800)
    covered = page.evaluate(
        """() => {
          const player = document.querySelector('[data-film]').getBoundingClientRect();
          const button = document.querySelector('button[data-film-play]').getBoundingClientRect();
          return (button.width * button.height) / (player.width * player.height);
        }"""
    )
    # more than nothing: film.js has shown the button; a small part: the poster is in view
    assert 0 < covered < 0.2, covered
    page.context.close()


LONG_VIDEO = "videos/gsoc-2027-changes/index.html"
# Stands in for YouTube: says it is ready when told to, and notes what it was asked to do.
STAND_IN = """<script>
  window.got = [];
  addEventListener("message", e => { const m = JSON.parse(e.data); if (m.func) got.push([m.func, m.args]); });
  window.answer = () => parent.postMessage(JSON.stringify({event: "onReady"}), "*");
</script>"""


def _playing(
    browser: Any, site: Path, width: int, height: int, motion: str = "reduce"
) -> tuple[Any, Any]:
    """A long video's page after Play, with the stand-in player's frame."""
    # Smooth scrolling would still be on its way when a position is read.
    page = _open(browser, site, LONG_VIDEO, width, height, reduced_motion=motion)
    page.context.route(
        "https://www.youtube-nocookie.com/**",
        lambda route: route.fulfill(content_type="text/html", body=STAND_IN),
    )
    with page.expect_event("framenavigated", lambda f: "youtube-nocookie" in f.url) as loaded:
        page.locator(".player a").first.click()
    frame = loaded.value
    frame.wait_for_function("'answer' in window")
    return page, frame


def _state(page: Any, frame: Any, state: int) -> None:
    """The stand-in player reports a YouTube state, and the page has heard it."""
    # In braces, so the promise is not the value returned: Playwright waits on a returned one.
    page.evaluate(
        "() => { window.heard = new Promise(done => addEventListener('message', () => done(true), { once: true })); }"
    )
    frame.evaluate(
        "state => parent.postMessage(JSON.stringify({ event: 'infoDelivery', info: { playerState: state } }), '*')",
        state,
    )
    page.evaluate("window.heard")


def _scrolled(page: Any, top: str) -> None:
    """Scroll, then wait out two frames and a task: the page has heard what is in view."""
    page.evaluate(f"window.scrollTo({{ top: {top}, behavior: 'instant' }})")
    page.evaluate(
        "() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(() => done(true), 0))))"
    )


@pytest.mark.parametrize(("width", "height"), [(390, 844), (820, 1180)])
def test_the_player_docks_only_while_it_plays(
    browser: Any, site: Path, width: int, height: int
) -> None:
    # Paused with YouTube's own button, the player still docked and followed the reader down
    # the page, over the bottom third of a phone's screen (2027-01-02). 2 is YouTube's state
    # for paused and 1 for playing.
    page, frame = _playing(browser, site, width, height)
    frame.evaluate("answer()")
    _state(page, frame, 2)
    _scrolled(page, "document.body.scrollHeight")
    assert not page.locator(".player.docked").count()
    # It plays again, from a time pressed in the notes or a key: now it docks.
    _state(page, frame, 1)
    page.wait_for_selector(".player.docked")
    # Paused in its corner it stays there, so it can be played again without scrolling back.
    _state(page, frame, 2)
    _scrolled(page, "document.body.scrollHeight")
    assert page.locator(".player.docked").count()
    # Back at its place and away again while paused: it stays in its place.
    _scrolled(page, "0")
    page.wait_for_selector(".player:not(.docked)")
    _scrolled(page, "document.body.scrollHeight")
    assert not page.locator(".player.docked").count()
    # A time pressed in the notes plays it, and it docks without waiting for YouTube to say so.
    page.locator(".notes a[data-seek]").last.evaluate("link => link.click()")
    page.wait_for_selector(".player.docked")
    page.context.close()


def test_the_docked_player_leaves_most_of_a_short_window_free(browser: Any, site: Path) -> None:
    # Sized by the window's width alone, it took 62% of the height of a phone held sideways
    # and 67% of a laptop window at 200% zoom.
    for width, height in ((844, 390), (683, 384)):
        page, frame = _playing(browser, site, width, height)
        frame.evaluate("answer()")
        _scrolled(page, "document.body.scrollHeight")
        page.wait_for_selector(".player.docked")
        box = page.locator(".player iframe").bounding_box()
        assert box["height"] <= height * 0.4 + 1, f"{width}x{height}: {box}"
        bar = page.locator(".undock").bounding_box()
        assert bar["y"] >= 0 and bar["y"] + bar["height"] <= box["y"], f"{width}x{height}"
        page.context.close()


def test_a_chapter_pressed_while_the_player_loads_is_not_lost(browser: Any, site: Path) -> None:
    # YouTube drops commands until it is ready: pressing Play and then 1:43 within a second and
    # a half played from 0:00 (2026-12-23).
    page, frame = _playing(browser, site, 1366, 768)
    page.locator(".chapters a[data-seek]").nth(1).click()
    page.locator(".chapters a[data-seek]").nth(2).click()
    assert frame.evaluate("got") == []
    wanted = int(page.locator(".chapters a[data-seek]").nth(2).get_attribute("data-seek"))
    frame.evaluate("answer()")
    frame.wait_for_function("got.length === 2")
    assert frame.evaluate("got") == [["seekTo", [wanted, True]], ["playVideo", []]]
    page.context.close()


def test_a_player_closed_while_it_loads_stays_closed(browser: Any, site: Path) -> None:
    # The pause was sent too early and dropped, and a waiting chapter opened it again.
    page, frame = _playing(browser, site, 1366, 768)
    chapter = page.locator(".chapters a[data-seek]").nth(2)
    chapter.click()
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_selector(".player.docked")
    page.get_by_role("button", name="pause and close").click()
    assert chapter.evaluate("link => link === document.activeElement")
    frame.evaluate("got.length = 0; answer()")
    frame.wait_for_function("got.length > 0")
    assert frame.evaluate("got") == [["pauseVideo", []]]
    assert not page.locator(".player.docked").count()
    page.context.close()


def test_the_player_docks_after_a_jump_up_and_back_down(browser: Any, site: Path) -> None:
    # A busy page hears of both changes in one call, oldest first. Read from the first, the
    # player was neither in its place nor in the corner (found by a CI run, 2026-12-29).
    page = _open(browser, site, LONG_VIDEO, 1366, 768)
    page.context.route(
        "https://www.youtube-nocookie.com/**",
        lambda route: route.fulfill(content_type="text/html", body=STAND_IN),
    )
    page.evaluate("""() => { window.IntersectionObserver = class {
      constructor(callback) { window.changed = callback; }
      observe() {}
    }; }""")
    page.locator(".player a").first.click()
    page.wait_for_function("Boolean(window.changed)")
    for seen, docked in (([True, False], True), ([False, True], False)):
        page.evaluate("seen => changed(seen.map(isIntersecting => ({ isIntersecting })))", seen)
        assert bool(page.locator(".player.docked").count()) is docked, seen
    page.context.close()


@pytest.mark.parametrize(("width", "height"), [(390, 844), (820, 1180), (1366, 768)])
def test_the_docked_player_covers_no_focused_link_and_can_be_closed(
    browser: Any, site: Path, width: int, height: int
) -> None:
    # On a phone the docked player covered 28 of 72 focused links and the last six links of the
    # footer, and nothing closed it (WCAG 2.4.11).
    page, frame = _playing(browser, site, width, height)
    frame.evaluate("answer()")
    page.locator(".notes a").first.focus()
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_selector(".player.docked")
    page.locator(".notes a").first.focus()
    hidden = """() => {
      const link = document.activeElement, box = link.getBoundingClientRect();
      if (!box.width || link.closest(".player")) return "";
      const top = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
      return top && top.closest(".player") ? link.textContent.trim() : "";
    }"""
    covered = []
    for _ in range(60):
        page.keyboard.press("Tab")
        if name := page.evaluate(hidden):
            covered.append(name)
    assert covered == [], f"{width}x{height}: under the player: {covered}"
    # The room under the footer comes with docking, so the end is further down once it has.
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_selector(".player.docked")
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    last = page.locator("footer a").last.bounding_box()
    assert last["y"] + last["height"] <= page.locator(".undock").bounding_box()["y"]
    page.get_by_role("button", name="pause and close").click()
    assert not page.locator(".player.docked").count()
    assert ["pauseVideo", []] in frame.evaluate("got")
    # A time in the notes opens it again. Pressed without scrolling to it, which on a wide
    # page could bring the player's own place back into view.
    page.locator(".notes a[data-seek]").last.evaluate("link => link.click()")
    page.wait_for_selector(".player.docked")
    page.context.close()


@pytest.mark.parametrize("motion", ["reduce", "no-preference"])
@pytest.mark.parametrize(("width", "height"), [(390, 844), (820, 1180), (1366, 768)])
def test_the_player_does_not_dock_on_top_of_the_focused_link(
    browser: Any, site: Path, width: int, height: int, motion: str
) -> None:
    # Shift+Tab from the top of the page goes to the footer's last links, and the player then
    # docked over them at every size (found by a CI run, 2026-12-24).
    page, frame = _playing(browser, site, width, height, motion)
    frame.evaluate("answer()")
    links = page.locator("footer a")
    for index in range(links.count()):
        page.evaluate("""document.activeElement.blur();
            window.scrollTo({ top: 0, behavior: "instant" })""")
        page.wait_for_selector(".player:not(.docked)")
        links.nth(index).focus()
        page.wait_for_selector(".player.docked")
        # In view, clear of the player, and at rest for ten frames.
        page.evaluate("window.rest = 0; window.at = -1")
        page.wait_for_function(
            """() => {
              const box = document.activeElement.getBoundingClientRect();
              const top = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
              const clear = top && !top.closest(".player") && box.top >= 0;
              window.rest = clear && window.at === scrollY ? window.rest + 1 : 0;
              window.at = scrollY;
              return window.rest > 10;
            }""",
            timeout=8000,
        )
    page.context.close()


def test_a_transcript_search_shows_only_the_headings_of_its_matches(
    browser: Any, site: Path
) -> None:
    # One paragraph matched and all 14 headings stayed, so the match was off the screen.
    page = _open(browser, site, LONG_VIDEO, 1366, 768)
    page.locator("details.transcript summary").click()
    headings = page.locator("details.transcript h3:visible")
    every = headings.count()
    page.locator("[data-find]").fill("mentor")
    page.wait_for_function("document.querySelector('.found').textContent")
    found = page.locator("details.transcript p[data-at]:visible").count()
    assert 0 < headings.count() <= found < every
    page.locator("[data-find]").fill("")
    page.wait_for_function("!document.querySelector('.found').textContent")
    assert headings.count() == every
    page.context.close()


def test_a_chosen_button_differs_from_the_rest_in_forced_colours(browser: Any, site: Path) -> None:
    # High contrast mode drops backgrounds, which was the whole difference.
    page = _open(browser, site, "orgs/index.html", 1280, 900, forced_colors="active")
    chips = page.locator("[data-tech-chip]")
    chips.first.click()
    look = "e => getComputedStyle(e).backgroundColor + getComputedStyle(e).color"
    assert chips.first.evaluate(look) != chips.nth(1).evaluate(look)
    page.context.close()


def test_searching_for_a_one_letter_language_finds_it(browser: Any, site: Path) -> None:
    # "c" and "r" matched the letter in every organization's text, so all of them stayed.
    page = _open(browser, site, "orgs/index.html", 1280, 900)
    page.locator("#org-search").fill("R")
    cards = page.locator(".org-card:visible")
    tags = cards.evaluate_all("els => els.map(e => e.dataset.search)")
    assert 0 < len(tags) < 60 and all(re.search(r"(?<![a-z])r(?![a-z])", t) for t in tags)
    page.context.close()


def test_copying_twice_quickly_keeps_the_buttons_name(browser: Any, site: Path) -> None:
    page = _open(browser, site, "videos/first-open-source-contribution/index.html", 1366, 768)
    page.evaluate("navigator.clipboard.writeText = () => Promise.resolve()")
    page.locator("details:has([data-copy-code]) > summary").first.click()  # commands are folded
    button = page.locator("[data-copy-code]").first
    button.click()
    page.wait_for_function("document.querySelector('[data-copy-code]').textContent === 'copied'")
    button.click()
    page.wait_for_timeout(1800)
    assert button.text_content() == "copy"
    page.context.close()


# --- spacing across window shapes (measured on 13 page types at 19 sizes, 2027-01-02) ---

HEADING_LINES = """() => {
  const h = document.querySelector(".hero h1"), style = getComputedStyle(h);
  const line = parseFloat(style.lineHeight) || parseFloat(style.fontSize);
  return { lines: Math.round(h.getBoundingClientRect().height / line), size: parseFloat(style.fontSize) };
}"""


@pytest.mark.parametrize(
    ("width", "height"),
    [(896, 414), (932, 430), (956, 440), (861, 1000), (912, 1368), (960, 1000)],
)
def test_the_home_heading_is_two_lines_at_the_widths_where_it_broke(
    browser: Any, site: Path, width: int, height: int
) -> None:
    # The heading stepped from 48 to 80 px on width alone. A large phone on its side is 896
    # to 956 px wide: four lines filled 396 of its 430 px and the first question was off the
    # screen. Just past the two-column switch (861 to 990 px, a half-screen window on a
    # 1920 px monitor) the same 80 px sat in half the width, in three or four lines.
    page = _open(browser, site, "index.html", width, height)
    found = page.evaluate(HEADING_LINES)
    assert found["lines"] <= 2, f"{width}x{height}: {found}"
    page.context.close()


@pytest.mark.parametrize("width", [701, 712, 720, 733, 736])
def test_the_header_is_one_row_between_a_phone_and_a_laptop(
    browser: Any, site: Path, width: int
) -> None:
    # The long header needs 676 px of column and was switched on at 701 px of window, so
    # from 701 to 733 px it took two rows, 96 px instead of 57: a 1440 px laptop at 200%.
    # Up to 736 px only: past it the long header shows, and whether that fits in one row
    # depends on the font. These tests block the web font, and Linux's fallback is wider
    # than the site's own (at 760 px it wraps there, and fits with Instrument Sans).
    page = _open(browser, site, "orgs/index.html", width, 900)
    height = page.locator("header").bounding_box()["height"]
    assert height <= 70, f"{width} px: the header is {height} px tall"
    page.context.close()


def test_the_header_links_keep_together_as_a_phone_window_grows(browser: Any, site: Path) -> None:
    # Spread across the row, the links stood 17 px apart at 390 px and 88 px at 700. On the
    # start page, which hides its own button, they stood 53 px apart at 390 and jumped.
    gaps = """() => {
      const links = [...document.querySelectorAll(".nav-links li")]
        .map(li => li.getBoundingClientRect()).filter(box => box.width > 0);
      return links.slice(1).map((box, i) => Math.round(box.left - links[i].right));
    }"""
    for page_path, width in (("index.html", 600), ("index.html", 700), ("start/index.html", 390)):
        page = _open(browser, site, page_path, width, 900)
        found = page.evaluate(gaps)
        assert found and max(found) <= 28, f"{page_path} at {width} px: {found}"
        page.context.close()


FACTS = """() => {
  const cells = [...document.querySelectorAll(".org .facts > li")];
  const boxes = cells.map(cell => cell.getBoundingClientRect());
  const rows = [...new Set(boxes.map(box => Math.round(box.top)))];
  return {
    count: cells.length,
    rows: rows.length,
    last: boxes.filter(box => Math.round(box.top) === rows[rows.length - 1]).length,
    narrowest: Math.min(...boxes.map(box => box.width)),
  };
}"""


@pytest.mark.parametrize(
    "slug", ["sympy", "stdlib", "aboutcode", "52north-spatial-information-research-gmbh"]
)
def test_an_organizations_facts_are_never_left_one_to_a_row(
    browser: Any, site: Path, slug: str
) -> None:
    # A page has two, three or four facts, and the row counted its own columns: three facts
    # fell as two and one on a tablet, four as three and one on a 1280 px laptop, and on a
    # phone a page with three left a third of the row empty and the ideas line 109 px wide.
    page = _open(browser, site, f"orgs/{slug}/index.html", 1280, 720)
    for width, height in (
        (768, 1024),
        (820, 1180),
        (844, 390),
        (1024, 768),
        (1180, 820),
        (1280, 720),
    ):
        page.set_viewport_size({"width": width, "height": height})
        found = page.evaluate(FACTS)
        if found["count"] >= 3:
            assert found["rows"] == 1 or found["last"] > 1, f"{slug} at {width} px: {found}"
    for width in (320, 390):
        page.set_viewport_size({"width": width, "height": 844})
        found = page.evaluate(FACTS)
        # Three facts: the years take the first row, and the other two share the second whole.
        if found["count"] == 3:
            assert found["narrowest"] >= (width - 32 - 16) / 2 - 2, f"{slug} at {width} px: {found}"
    page.context.close()


def test_guide_text_sits_between_its_two_lists_on_a_wide_screen(browser: Any, site: Path) -> None:
    # Given all the spare width, the article kept its text at its left edge: on a 1920 px
    # screen 77 px from the menu and 490 px from the contents, and 956 px at 2560.
    voids = """() => {
      const menu = document.querySelector(".docs-nav").getBoundingClientRect();
      const contents = document.querySelector(".toc").getBoundingClientRect();
      const text = document.querySelector("article.doc p").getBoundingClientRect();
      return { left: Math.round(text.left - menu.right), right: Math.round(contents.left - text.right) };
    }"""
    page = _open(browser, site, "docs/guide/05-choose-an-issue/index.html", 1920, 1080)
    for width, height in ((1536, 864), (1920, 1080), (2560, 1440), (3440, 1440)):
        page.set_viewport_size({"width": width, "height": height})
        found = page.evaluate(voids)
        rem = page.evaluate("parseFloat(getComputedStyle(document.documentElement).fontSize)")
        # Not equal: the text is 58ch at the left of a 46rem column that code and tables fill.
        assert found["right"] - found["left"] <= 8 * rem, f"{width} px: {found}, 1rem {rem}"
    page.context.close()


def test_a_row_of_ideas_stops_growing_on_a_large_screen(browser: Any, site: Path) -> None:
    # On a 2560 px screen a row ran 1713 px, with 1380 px between an idea's name and its size.
    page = _open(browser, site, "orgs/sympy/index.html", 2560, 1440)
    rem = page.evaluate("parseFloat(getComputedStyle(document.documentElement).fontSize)")
    row = page.locator(".org .ideas li").first.bounding_box()["width"]
    assert row <= 56 * rem + 1, f"{row} px, and 1rem is {rem} px"
    page.context.close()


@pytest.mark.parametrize(
    ("width", "height"), [(683, 384), (640, 360), (667, 375), (844, 390), (932, 430)]
)
def test_a_shorts_player_fits_a_short_window(
    browser: Any, site: Path, width: int, height: int
) -> None:
    # In a narrow window that is also short (a 1366 px laptop at 200%) the player was 341 px
    # tall in 384: the first screen was a cut picture with no title and no play button.
    short = "videos/look-at-returning-organizations/index.html"
    page = _open(browser, site, short, width, height)
    box = page.locator(".short-page .player").bounding_box()
    assert box["y"] + box["height"] <= height, f"{width}x{height}: {box}"
    page.context.close()


def test_the_footer_lists_stay_near_each_other_on_a_large_screen(browser: Any, site: Path) -> None:
    # As shares of the page the three lists stood 365 px apart at 1920 and 483 at 2560,
    # for links about 180 px wide.
    page = _open(browser, site, "index.html", 2560, 1440)
    rem = page.evaluate("parseFloat(getComputedStyle(document.documentElement).fontSize)")
    lefts = page.evaluate(
        "[...document.querySelectorAll('.footer .cols > *')].map(c => c.getBoundingClientRect().left)"
    )
    assert len(lefts) == 4
    assert max(b - a for a, b in pairwise(lefts[1:])) <= 16.5 * rem
    page.context.close()
