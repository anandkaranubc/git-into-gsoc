"""The docs are rendered onto the site at deploy time, so every page must exist,
every link written for GitHub must still resolve, and the sitemap must list them."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HREF = re.compile(r'href="([^"#]*)(?:#([^"]*))?"')


def _build(out: Path) -> None:
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "build_docs.py"), "--out", str(out)], check=True
    )


def _page_for(source: Path) -> Path:
    rel = source.relative_to(ROOT).with_suffix("")
    return rel.parent if rel.name == "README" else rel


def test_every_docs_page_is_rendered_with_its_links_and_anchors(tmp_path: Path) -> None:
    _build(tmp_path)
    for source in (ROOT / "docs").rglob("*.md"):
        assert (tmp_path / _page_for(source) / "index.html").is_file()
    pages = list((tmp_path / "docs").rglob("index.html"))
    for page in [*pages, ROOT / "site" / "index.html"]:
        text = page.read_text(encoding="utf-8")
        origin = page.parent if page.is_relative_to(tmp_path) else tmp_path
        for href, fragment in HREF.findall(text):
            if "docs/" not in href or href.startswith("http"):
                continue
            target = (origin / href).resolve() / "index.html"
            assert target.is_file(), f"{page}: {href}"
            if fragment:
                assert f'id="{fragment}"' in target.read_text(encoding="utf-8"), (
                    f"{page}: #{fragment}"
                )
        # Every relative Markdown link was rewritten to a page.
        assert not re.search(r'href="[^"h][^"]*\.md[#"]', text), page
        # A two-space nested list and a fenced block inside a list item once rendered
        # as literal "- " text and inline code; GitHub renders both as structure.
        assert "<p>- " not in text and "<code>json" not in text, page
        # A video box never splits a lead-in ending in a colon from its list or command.
        assert ':</p>\n<aside class="watch-box"' not in text, page
        # docs/assistants.md once got "...gives an assistant two things:" as its whole
        # search snippet, because its first paragraph only introduces a list.
        snippet = text.split('name="description" content="')[1].split('"')[0]
        assert len(snippet) >= 50 and not snippet.endswith(":"), f"{page}: {snippet}"
    guide = (tmp_path / "docs/guide/01-understand-gsoc/index.html").read_text(encoding="utf-8")
    assert "<title>Understand GSoC | git into gsoc</title>" in guide
    assert 'rel="canonical" href="https://gitintogsoc.me/docs/guide/01-understand-gsoc/"' in guide
    first_paragraph = (
        (ROOT / "docs/guide/01-understand-gsoc.md").read_text("utf-8").split("\n\n")[1]
    )
    assert f'name="description" content="{first_paragraph.replace("**", "")[:40]}' in guide
    assert '"@type": "BreadcrumbList"' in guide


def test_docs_pages_join_the_sitemap_once(tmp_path: Path) -> None:
    (tmp_path / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        "<url><loc>https://gitintogsoc.me/</loc></url></urlset>\n",
        encoding="utf-8",
    )
    _build(tmp_path)
    _build(tmp_path)
    sitemap = (tmp_path / "sitemap.xml").read_text(encoding="utf-8")
    assert sitemap.count("<loc>https://gitintogsoc.me/</loc>") == 1
    assert sitemap.count("<loc>https://gitintogsoc.me/docs/</loc>") == 1
    assert sitemap.count("<loc>") == 1 + len(list((ROOT / "docs").rglob("*.md")))
    assert sitemap.rstrip().endswith("</urlset>")


def test_every_code_block_can_be_focused_so_a_keyboard_can_scroll_it(tmp_path: Path) -> None:
    # A block with a long line scrolls sideways, and 72 of them in the docs could not be
    # reached with the Tab key, so a keyboard user could not read the end of the line.
    _build(tmp_path)
    blocks = 0
    for page in (tmp_path / "docs").rglob("index.html"):
        html = page.read_text(encoding="utf-8")
        assert "<pre>" not in html, page
        blocks += html.count('<pre tabindex="0">')
    assert blocks > 50


def test_the_stylesheet_keeps_phone_widths_from_scrolling_sideways() -> None:
    css = (ROOT / "site" / "styles.css").read_text(encoding="utf-8")
    # A long command or address inside a sentence made seven docs pages wider than 375 px.
    body = re.search(r"^body \{(.*?)^\}", css, flags=re.M | re.S)
    assert body and "overflow-wrap: break-word;" in body.group(1)
    # The header links needed 352 px: wider than a 360 px phone, and than 320 px.
    narrow = re.search(r"^@media \(max-width: 380px\) \{(.*?)^\}", css, flags=re.M | re.S)
    assert narrow and ".nav-links {" in narrow.group(1) and "flex-wrap: wrap" in narrow.group(1)
    # The start page's button is one long phrase, wider than its column at 360 px.
    assert ".questions .go { white-space: normal; }" in css


def test_the_header_hides_its_optional_links_until_the_whole_row_fits() -> None:
    # With every link the row needs 495 px inside the gutters. The links were hidden only
    # up to 460 px, so from 461 to 537 px the home and brand pages scrolled sideways.
    css = (ROOT / "site" / "styles.css").read_text(encoding="utf-8")
    hidden = re.search(
        r"^@media \(max-width: (\d+)px\) \{ \.nav-links \.optional \{ display: none; \} \}$",
        css,
        flags=re.M,
    )
    assert hidden and int(hidden.group(1)) >= 540


def test_the_start_button_stays_on_one_line_on_common_phones() -> None:
    # 286 px of button in a 266 px column at 360 px: wrapping it fixed the overflow, and
    # a little less padding and type keeps it on one line at 360 and 375 px too.
    css = (ROOT / "site" / "styles.css").read_text(encoding="utf-8")
    narrow = re.search(r"^@media \(max-width: 380px\) \{(.*?)^\}", css, flags=re.M | re.S)
    assert (
        narrow and ".questions .go { padding-inline: 14px; font-size: 0.95rem; }" in narrow.group(1)
    )
