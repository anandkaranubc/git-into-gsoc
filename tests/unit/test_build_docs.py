"""The docs are rendered onto the site at deploy time, so every page must exist,
every link written for GitHub must still resolve, and the sitemap must list them."""

from __future__ import annotations

import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.build_site import (  # noqa: E402
    DESCRIPTION_CHARS,
    FOOTER,
    SITE_URL,
    load_history,
    nav,
    plan_page,
)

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
    # The tab and the search result carry the question a person types. "Understand GSoC"
    # and "Prepare your proposal" named neither GSoC nor the question. The heading on the
    # page and the breadcrumb keep the short name, and a page without an entry keeps its own.
    assert "<title>What is GSoC, and how does applying work? | git into gsoc</title>" in guide
    assert 'og:title" content="What is GSoC, and how does applying work? | git into gsoc"' in guide
    assert '<h1 id="understand-gsoc">Understand GSoC</h1>' in guide
    assert '"name": "Understand GSoC"' in guide
    install = (tmp_path / "docs/guide/02-install/index.html").read_text(encoding="utf-8")
    assert "<title>Install the tool | git into gsoc</title>" in install
    proposal = (tmp_path / "docs/guide/07-prepare-a-proposal/index.html").read_text("utf-8")
    assert "<title>How to write a GSoC proposal | git into gsoc</title>" in proposal
    # No two pages share a title, whichever way each got its own.
    titles = [
        page.read_text(encoding="utf-8").split("<title>")[1].split("</title>")[0]
        for page in (tmp_path / "docs").rglob("index.html")
    ]
    assert len(set(titles)) == len(titles)
    assert 'rel="canonical" href="https://gitintogsoc.me/docs/guide/01-understand-gsoc/"' in guide
    first_paragraph = (
        (ROOT / "docs/guide/01-understand-gsoc.md").read_text("utf-8").split("\n\n")[1]
    )
    assert f'name="description" content="{first_paragraph.replace("**", "")[:40]}' in guide
    assert '"@type": "BreadcrumbList"' in guide


def _to_html(markdown: str) -> subprocess.CompletedProcess[str]:
    """Render one Markdown string with the docs builder, in its own process as the build runs it."""
    code = "import sys, build_docs; print(build_docs.to_html(sys.stdin.read())[0])"
    return subprocess.run(
        [sys.executable, "-c", code],
        input=markdown,
        cwd=ROOT / "scripts",
        capture_output=True,
        text=True,
        check=False,
    )


def test_a_docs_page_cannot_carry_raw_html_beyond_a_fold() -> None:
    # CommonMark passes raw HTML through. GitHub's preview of a docs page strips a <script>,
    # so a pull request could add one that looks like nothing there and runs on the site.
    fold = _to_html(
        "<details>\n<summary>More</summary>\n\nText.\n\n</details>\n"
        "<!-- generated:install-links -->\n\n<!--\nsecond line\n-->"
    )
    assert fold.returncode == 0 and "<summary>More</summary>" in fold.stdout
    for hostile in (
        "<script>alert(1)</script>",
        "Hello <img src=x onerror=alert(1)> there",
        '<a href="javascript:alert(1)">x</a>',
        "<details open ontoggle=alert(1)>\n\nx\n\n</details>",
        "| a |\n| - |\n| <b onclick=alert(1)>x</b> |",
        "<DETAILS ONTOGGLE=alert(1) open>\n\nx\n\n</details>",
        # A first version looked for whole tags and missed these three, each of which ran
        # in Chromium. A tag with no closing bracket: the browser closes it at the next one.
        "<details\nopen\nontoggle=alert(1)\n\nNext.",
        "Text.\n\n<script\nsrc=https://example.com/x.js",
        "<div\nonmouseover=alert(1)\n\nNext.",
        # And two comment forms that end a comment early, so what follows is live.
        "<!--> <script>alert(1)</script> -->",
        "<!---> <script>alert(1)</script> -->",
        "<!-- x --!>\n<script>alert(1)</script>\n-->",
        "<!-- a -- b --> <b>x</b>",
        "<![CDATA[ <script>alert(1)</script> ]]>",
        "<?php echo 1 ?>",
    ):
        refused = _to_html(hostile)
        assert refused.returncode != 0 and "Raw HTML" in refused.stderr, hostile
    # Angle brackets in code or in plain words are not HTML.
    plain = _to_html("Use `<org>` here, and 3 < 4.\n\n```\n<script>x</script>\n```")
    assert plain.returncode == 0 and "&lt;script&gt;" in plain.stdout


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


def _css() -> str:
    return (ROOT / "site" / "styles.css").read_text(encoding="utf-8")


def _block(css: str, query: str) -> str:
    """The body of the first top-level ``@media`` block with this query."""
    found = re.search(rf"^@media {re.escape(query)} \{{\n(.*?)^\}}", css, flags=re.M | re.S)
    assert found, query
    return found.group(1)


def test_the_stylesheet_keeps_phone_widths_from_scrolling_sideways() -> None:
    css = _css()
    # A long command or address inside a sentence made seven docs pages wider than 375 px.
    body = re.search(r"^body \{(.*?)^\}", css, flags=re.M | re.S)
    assert body and "overflow-wrap: break-word;" in body.group(1)
    # The header links needed 352 px on one row: wider than a 360 px phone, and than 320 px.
    # They wrap before they overflow, whatever the reader's text size.
    assert re.search(r"^\.nav-links \{ display: flex; flex-wrap: wrap;", css, flags=re.M)
    # The start page's button is one long phrase, wider than its column at 360 px.
    assert ".questions .go { white-space: normal; text-wrap: balance; }" in css


def test_a_phone_header_keeps_every_page_link() -> None:
    # The header used to hide the guide and the videos below 540 px, so a phone reached them
    # only from the footer. Now every page has the same links and no size hides any.
    css = _css()
    assert ".optional" not in css
    # The two hand-written pages carry copies of the header and the footer.
    for page in ("index.html", "brand.html"):
        html = (ROOT / "site" / page).read_text(encoding="utf-8")
        assert 'class="optional"' not in html
        assert f'<ul class="nav-links">{nav("", "")}</ul>' in html
        assert FOOTER.replace(SITE_URL, "") in html
    # Only the longer of two spellings hides, and the button on the page it leads to.
    hidden = re.findall(r"\.nav-links ([^{]*?) \{ display: none; \}", css)
    assert sorted(hidden) == ['.cta:has([aria-current="page"])', ".narrow", ".wide"]


def test_the_start_button_stays_on_one_line_on_common_phones() -> None:
    # 286 px of button in a 266 px column at 360 px: wrapping it fixed the overflow, and
    # a little less padding and type keeps it on one line at 360 and 375 px too.
    narrow = _block(_css(), "(max-width: 23.75em)")
    assert ".questions .go { padding-inline: 0.875rem; font-size: 0.95rem; }" in narrow


def test_the_stylesheet_is_sized_in_rem_and_its_breakpoints_in_em() -> None:
    # In px the page ignored the reader's own text size, and at a fixed 1120 px column a
    # 2560 px monitor used 38% of its width. A new rule in px would bring both back for the
    # part of the page it styles. Hairlines under 4 px stay px, and so does the pill radius.
    css = re.sub(r"/\*.*?\*/", "", _css(), flags=re.S)
    for query in re.findall(r"@media ([^{]*)\{", css):
        assert "px" not in query, f"a breakpoint in px: @media {query.strip()}"
    lengths = {float(n) for n in re.findall(r"(?<![\w.-])(\d+(?:\.\d+)?)px", css)}
    # 16: the pixel grid. 999: the pill radius. 1536 and 1920: a window width and the film's own.
    assert {n for n in lengths if n >= 4} <= {16, 999, 1536, 1920}, sorted(lengths)
    # The window's height goes through --svh, which falls back to vh: used bare, a browser
    # without the svh unit drops the whole rule (a Short's player became 0 px wide).
    assert re.findall(r"\d+svh", css) == ["1svh", "100svh"]
    assert "font-size: clamp(100%, 100% + (100vw - 1536px) / 512, 137.5%);" in css
    assert "--wrap: clamp(70rem, 88vw, 128rem);" in css


def test_the_videos_page_rules_do_not_reach_the_home_page() -> None:
    # The home page's journey section has the class "path", and so does the videos page's
    # start-here list. Rules written as ".path li" gave every journey step a 280 px column
    # for its number. Each rule for the list now names the videos page.
    css = re.sub(r"/\*.*?\*/", "", _css(), flags=re.S)
    loose = re.findall(r"(?:^|[},]\s*)(\.path (?:li|img|h3|p|\.n|\.meta)\b[^{]*)\{", css)
    assert not loose, loose


# The pages that restate Google's rules for one program year, each quoting its source.
RULE_PAGES = ("docs/who-can-apply.md", "docs/how-many-proposals.md")


def test_the_rule_pages_are_for_the_newest_year_google_has_published() -> None:
    # The rules change between years: three proposals became two in 2027. These pages say
    # which year they are for, and this test fails on purpose when the stored dates gain a
    # newer year. Then read that year's rules and FAQ, update both pages, their "last read"
    # line and their titles in scripts/build_docs.py. Do not only change the number: the
    # "last read" date is checked too, so a page cannot name a new year it was not read for.
    newest = max(load_history())
    titles = (ROOT / "scripts" / "build_docs.py").read_text(encoding="utf-8")
    for page in RULE_PAGES:
        text = (ROOT / page).read_text(encoding="utf-8")
        assert f"Google Summer of Code {newest}" in text.split("\n\n")[1], (
            f"{page} is written for another year than {newest}: re-read Google's rules for "
            f"{newest} and update the page"
        )
        slug = Path(page).stem
        title = titles.split(f'"docs/{slug}/": "')[1].split('"')[0]
        assert f"GSoC {newest}" in title, f"{slug}: the title in SEARCH_TITLE names another year"
        # Google publishes a year's rules in the December before it, so a page read earlier
        # than that December was read for another year.
        read = re.search(
            r"Both were last read for this page on \d{1,2} ([A-Z][a-z]+) (\d{4})\.", text
        )
        assert read, f"{page}: say when Google's pages were last read for it"
        month, year = read[1], int(read[2])
        assert year == newest or (year == newest - 1 and month == "December"), (
            f"{page} says its sources were last read in {month} {year}: "
            f"read them again for {newest}"
        )


def test_the_proposals_page_gives_the_dates_google_publishes() -> None:
    # The dates page reads its dates from the stored timeline. This page states two of them
    # in words, and a date Google moves must not stay behind here.
    newest = max(load_history())
    at = {
        m["name"]: datetime.fromisoformat(m["datetime"].replace("Z", "+00:00"))
        for m in load_history()[newest]["milestones"]
        if not m.get("project_size")
    }
    opens, closes = at["contributor_proposals_open"], at["proposal_deadline"]
    assert (opens.hour, opens.minute) == (closes.hour, closes.minute)
    sentence = (
        f"proposals open on {opens.day} {opens:%B %Y} and close on {closes.day} {closes:%B %Y}, "
        f"both at {closes:%H:%M} UTC"
    )
    text = (ROOT / "docs" / "how-many-proposals.md").read_text(encoding="utf-8")
    assert sentence in text, (
        "docs/how-many-proposals.md, under 'When and how you submit', should now read: " + sentence
    )


def test_the_dates_page_and_the_rule_pages_link_to_each_other() -> None:
    # The dates page's list of rules is a summary. The full answers are the two pages, so
    # each summary line links to its page, and each page links back to that year's dates.
    newest = max(load_history())
    page = plan_page(newest, load_history(), [])
    for source in RULE_PAGES:
        assert f'href="../docs/{Path(source).stem}/"' in page
        text = (ROOT / source).read_text(encoding="utf-8")
        assert f"https://gitintogsoc.me/gsoc-{newest}/" in text, (
            f"{source}: link the {newest} dates"
        )


def test_the_first_sentence_of_the_eligibility_page_does_not_promise_too_much() -> None:
    # It is also the search snippet, shown alone. "You can apply if you are 18 or older..."
    # told an intern at Google, or someone accepted twice, that they could apply.
    blocks = (ROOT / "docs" / "who-can-apply.md").read_text(encoding="utf-8").split("\n\n")
    opening = blocks[1]
    assert opening.startswith("To take part in Google Summer of Code")
    assert "you must be" in opening and "You can apply" not in opening
    # Whole, not cut off mid-sentence by the snippet's length limit.
    assert len(opening) <= DESCRIPTION_CHARS
    assert blocks[2].startswith("Some people are excluded even then")
