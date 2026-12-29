"""The video pages are generated from src/git_into_gsoc/data/videos.json, so a typo in an
entry must fail here, every link into a video must reach a page the site builds, and no
page may ask YouTube for anything before the visitor presses play (docs/privacy.md)."""

from __future__ import annotations

import datetime
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import build_videos  # noqa: E402

from git_into_gsoc import videos as registry_module  # noqa: E402

DAY = datetime.date(2026, 12, 13)
# The scripts run as their own process, so they are told the day too. On the real one, tests
# that count what a page lists would have failed on 18 February 2027.
ON_THE_DAY = f"""
import datetime, runpy, sys
from git_into_gsoc import videos
videos.today = lambda: datetime.date.fromisoformat("{DAY}")
sys.argv = sys.argv[1:]
sys.path[0] = sys.argv[0].rpartition("/")[0]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


@pytest.fixture(autouse=True)
def a_fixed_day(monkeypatch: pytest.MonkeyPatch) -> None:
    """Code run inside these tests sees one day. The registry has entries that stop being
    recommended on 2027-02-18 and 2027-11-10, and the expected answers were written before then."""
    monkeypatch.setattr(registry_module, "today", lambda: DAY)


PAGE = "videos/gsoc-rejection-to-mentor/index.html"
YOUTUBE = re.compile(r"youtube|ytimg|ggpht")


def _site(out: Path) -> Path:
    for script in ("build_site.py", "build_docs.py", "build_videos.py"):
        subprocess.run(
            [
                *(sys.executable, "-c", ON_THE_DAY),
                *((ROOT / "scripts" / script).as_posix(), "--out", str(out)),
            ],
            check=True,
        )
    return out


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("site")
    # The Pages workflow builds inside site/, where the hand-written home page already is.
    (out / "index.html").write_text((ROOT / "site/index.html").read_text("utf-8"), "utf-8")
    return _site(out)


def _registry(tmp_path: Path, which: str, **change: object) -> Path:
    registry: dict[str, Any] = json.loads(build_videos.REGISTRY.read_text(encoding="utf-8"))
    next(v for v in registry["videos"] if v["slug"] == which).update(change)
    path = tmp_path / "videos.json"
    path.write_text(json.dumps(registry), encoding="utf-8")
    return path


def _fetched(page: str) -> list[str]:
    # What a browser fetches on its own: og:image and the structured data may name YouTube's
    # thumbnail for crawlers, but no src, srcset, stylesheet or preconnect link may.
    found = re.findall(r'(?:src|srcset)="([^"]+)"|<link[^>]+href="([^"]+)"', page)
    return [u for pair in found for u in pair if u]


def test_every_link_into_a_video_reaches_a_page_the_site_builds(site: Path) -> None:
    sitemap = (site / "sitemap.xml").read_text(encoding="utf-8")
    # The home page is written by hand in site/; its links resolve against the built site.
    pages = [(p, p.parent) for p in site.glob("**/index.html")]
    linked = 0
    for page, base in pages:
        html = page.read_text(encoding="utf-8")
        for href in re.findall(r'class="lesson"[^>]*? href="([^"]+)"', html):
            target = (base / href.split("?")[0]).resolve() / "index.html"
            assert target.is_file(), (page, href)
            linked += 1
    # the home page, the 2027 page, 183 organization pages, guide steps and video pages
    assert linked > 200
    for video in build_videos.load()["videos"]:
        assert f"<loc>https://gitintogsoc.me/videos/{video['slug']}/</loc>" in sitemap
        for chapter in video.get("chapters", []):
            if "try" in chapter:
                path, _, fragment = chapter["try"]["href"].partition("#")
                target = site / path / "index.html"
                assert target.is_file(), chapter
                if fragment:
                    assert f'id="{fragment}"' in target.read_text(encoding="utf-8"), chapter


def test_pages_with_a_watch_link_load_the_player_that_opens_it(site: Path) -> None:
    for page in [ROOT / "site/index.html", *site.glob("**/index.html")]:
        html = page.read_text(encoding="utf-8")
        if "data-clip=" in html or "data-short=" in html:
            assert re.search(r'<script src="(?:\.\./)*short\.js" defer>', html), page


def test_the_home_page_steps_carry_their_phase_moment(site: Path) -> None:
    # The home page is written by hand; the build refreshes its links from watch_link.
    import build_site

    home = (site / "index.html").read_text(encoding="utf-8")
    phases = ["learn", "discover", "find_issues", "contribute", "proposal"]
    for phase in phases:
        assert build_site.watch_link(phase, "", "home") in home, phase
    assert home.count('data-out="watch/home"') == len(phases)
    assert '<script src="short.js" defer></script>' in home


def test_a_short_page_answers_in_words_and_leads_deeper(site: Path) -> None:
    page = (site / "videos/gsoc-mistake-22-pull-requests/index.html").read_text("utf-8")
    assert "<iframe" not in page
    assert not [u for u in _fetched(page) if YOUTUBE.search(u)]
    assert 'class="player vertical"' in page and 'width="360" height="640"' in page
    assert 'href="https://www.youtube.com/shorts/jcgys6yl2Hc"' in page
    # The long video it was cut from, at the chapter it comes from (10:21).
    assert 'href="../gsoc-rejection-to-mentor/?t=621"' in page
    assert re.search(r"<h1>[^<]*\?</h1>", page), "a Short's heading is the question it answers"
    assert 'class="said"' in page


def test_a_podcast_clip_does_not_put_the_guests_words_in_my_mouth(site: Path) -> None:
    # Eight Shorts of a guest speaking had their transcript under "What I say in it".
    clip = (site / "videos/stop-pinging-maintainers/index.html").read_text(encoding="utf-8")
    own = (site / "videos/how-many-prs-for-gsoc/index.html").read_text(encoding="utf-8")
    assert "What is said in it" in clip and "What I say in it" not in clip
    assert "What I say in it" in own


def test_the_index_lists_every_short_once_and_can_search_every_chapter(site: Path) -> None:
    registry = build_videos.load()
    index = (site / "videos/index.html").read_text(encoding="utf-8")
    listed = [
        v
        for v in registry["videos"]
        if v["kind"] == "short"
        and not v.get("same_as")
        and v.get("expires", {}).get("on", "9999-12-31") > DAY.isoformat()
    ]
    questions = index.split('id="questions"')[1]
    assert questions.count("data-short=") == len(listed)
    moments = json.loads(index.split('id="moments">')[1].split("</script>")[0])["items"]
    chapters = sum(len(v.get("chapters", [])) for v in registry["videos"])
    assert len(moments) == chapters + len(listed)
    # the numbered path, then every other long video in one row
    others = [
        v["slug"]
        for v in registry["videos"]
        if v["kind"] != "short" and v["slug"] not in registry["start_here"]
    ]
    assert index.count('class="video-path"') == 2
    more = index.split("When you have more time")[1].split("</ul>")[0]
    assert all(f'<h3><a href="{slug}/">' in more for slug in others)
    assert questions.count('class="shelf"') == len(build_videos.STEPS)
    for slug in registry["start_here"]:
        assert f'<h3><a href="{slug}/">' in index


def test_a_video_page_sends_nothing_to_youtube_until_play(site: Path) -> None:
    page = (site / PAGE).read_text(encoding="utf-8")
    assert "<iframe" not in page
    assert not [u for u in _fetched(page) if YOUTUBE.search(u)]
    assert (site / "videos/gsoc-rejection-to-mentor.webp").is_file()
    # Without JavaScript the picture and every time still open the video on YouTube.
    assert 'href="https://www.youtube.com/watch?v=RjqTWjdtIB8"' in page
    assert 'href="https://www.youtube.com/watch?v=RjqTWjdtIB8&amp;t=477s" data-seek="477"' in page


def test_notes_times_seek_the_player_and_code_can_be_copied(site: Path) -> None:
    page = (site / "videos/first-open-source-contribution/index.html").read_text("utf-8")
    assert 'href="#t-' not in page
    assert page.count('data-out="video/note"') > 10
    assert "data-copy-code" in page and '<pre tabindex="0">' in page
    assert page.count('data-share="') == 16


def test_video_page_metadata_is_valid_video_structured_data(site: Path) -> None:
    page = (site / PAGE).read_text(encoding="utf-8")
    blocks = [
        json.loads(b)
        for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page)
    ]
    video = next(b for b in blocks if b["@type"] == "VideoObject")
    assert video["name"] == "From GSoC Rejection to Mentor: Lessons for GSoC 2027"
    assert video["uploadDate"].startswith("2026-11-23T05:00:09")
    assert video["duration"] == "PT24M32S"
    assert video["embedUrl"] == "https://www.youtube.com/embed/RjqTWjdtIB8"
    assert all(u.startswith("https://") for u in video["thumbnailUrl"])
    # Each chapter is a Clip that links back to this page at its second, with ?t= as Google asks.
    clips = video["hasPart"]
    assert len(clips) == 16 and clips[2]["startOffset"] == 160 and clips[2]["endOffset"] == 259
    assert clips[2]["url"] == "https://gitintogsoc.me/videos/gsoc-rejection-to-mentor/?t=160"
    assert any(b["@type"] == "BreadcrumbList" for b in blocks)
    description = page.split('name="description" content="')[1].split('"')[0]
    assert 50 <= len(description) <= 160
    assert 'rel="canonical" href="https://gitintogsoc.me/videos/gsoc-rejection-to-mentor/"' in page
    assert 'property="og:type" content="video.other"' in page
    assert page.count('data-out="video/transcript"') > 40


def test_generated_pages_and_notes_use_no_em_dash(site: Path) -> None:
    for page in (site / "videos").glob("**/index.html"):
        assert "—" not in page.read_text(encoding="utf-8"), page
    for notes in (ROOT / "site/videos/notes").glob("*.md"):
        assert "—" not in notes.read_text(encoding="utf-8"), notes


def test_a_title_cannot_end_the_structured_data_block(tmp_path: Path) -> None:
    title = "Evil</script><script>alert(1)</script>"
    build_videos.build(tmp_path, _registry(tmp_path, "gsoc-rejection-to-mentor", title=title))
    page = (tmp_path / PAGE).read_text(encoding="utf-8")
    assert "<script>alert(1)" not in page


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"id": "RjqTWjdtIB"}, "11 characters"),
        ({"id": "jcgys6yl2Hc"}, "11 characters"),
        ({"published": "2026-11-23T05:00:09"}, "time zone"),
        ({"chapters": [{"at": "0:05", "title": "Late", "phase": "learn"}]}, "start at 0:00"),
        ({"chapters": [{"at": "0:00", "title": "a", "phase": "learn"}, {"at": "0:04", "title": "b", "phase": "learn"}]}, "10 seconds"),
        ({"chapters": [{"at": "0:00", "title": "a", "phase": "learn"}, {"at": "30:00", "title": "b", "phase": "learn"}]}, "after"),
        ({"chapters": [{"at": "0:00", "title": "a", "phase": "lunch"}]}, "journey phase"),
        ({"thumbnail": "missing.webp"}, "missing"),
        ({"notes": "notes/missing.md"}, "missing"),
        ({"description": "x" * 161}, "160"),
        ({"slug": "Bad Slug"}, "slug"),
        ({"kind": "lecture"}, "kind"),
    ],
)  # fmt: skip
def test_a_bad_long_video_entry_fails_the_build(
    tmp_path: Path, change: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        build_videos.load(_registry(tmp_path, "gsoc-rejection-to-mentor", **change))


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"from": {"video": "gsoc-rejection-to-mentor", "at": "10:22"}}, "from must"),
        ({"from": {"video": "no-such-video", "at": "0:00"}}, "from must"),
        ({"label": ""}, "label"),
        ({"phase": "lunch"}, "phase"),
        ({"same_as": "gsoc-mistake-22-pull-requests"}, "same_as"),
    ],
)
def test_a_short_must_point_at_a_chapter_of_a_longer_video(
    tmp_path: Path, change: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        build_videos.load(_registry(tmp_path, "gsoc-mistake-22-pull-requests", **change))


def test_notes_that_still_say_todo_fail_the_build(tmp_path: Path) -> None:
    source = tmp_path / "source"
    shutil.copytree(build_videos.SOURCE, source)
    (source / "notes/gsoc-2027-changes.md").write_text("## What you'll learn\n\n- TODO\n")
    with pytest.raises(ValueError, match="TODO"):
        build_videos.load(source=source)


def test_timestamps_and_durations() -> None:
    assert build_videos.seconds("7:57") == 477
    assert build_videos.seconds("1:02:03") == 3723
    assert build_videos.iso_duration(1472) == "PT24M32S"
    assert build_videos.iso_duration(3600) == "PT1H0S"
    with pytest.raises(ValueError):
        build_videos.seconds("7.57")


def test_an_organization_page_links_the_video_that_shows_it(site: Path) -> None:
    shown = (site / "orgs/mdanalysis/index.html").read_text(encoding="utf-8")
    assert (
        'class="org-video"' in shown
        and 'href="../../videos/first-open-source-contribution/"' in shown
    )
    assert 'data-for="org_page"' not in shown
    other = (site / "orgs/sympy/index.html").read_text(encoding="utf-8")
    assert 'data-for="org_page"' in other and "?t=466" in other


def test_raw_html_in_notes_is_shown_as_text() -> None:
    html = build_videos.notes_html('Hi <img src=x onerror="alert(1)">', {"id": "RjqTWjdtIB8"})
    assert "<img" not in html and "&lt;img" in html


def test_a_dated_video_says_so_and_leaves_the_lists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from datetime import date

    from git_into_gsoc import videos

    monkeypatch.setattr(videos, "today", lambda: date(2027, 11, 10))
    (tmp_path / "index.html").write_text((ROOT / "site/index.html").read_text("utf-8"), "utf-8")
    build_videos.build(tmp_path)
    page = (tmp_path / "videos/gsoc-2027-changes/index.html").read_text("utf-8")
    assert 'class="dated"' in page and "summerofcode.withgoogle.com/rules" in page
    index = (tmp_path / "videos/index.html").read_text("utf-8")
    assert '<h3><a href="gsoc-2027-changes/">' not in index
    assert index.split('class="video-path"')[1].split("</ol>")[0].count('class="n"') == 3
    assert "is-ai-allowed-in-gsoc-2027/" not in index.split('id="questions"')[1]
    home = (tmp_path / "index.html").read_text("utf-8")
    assert 'href="videos/gsoc-2027-changes/"' not in home
    assert 'href="videos/gsoc-rejection-to-mentor/?t=160"' in home


QUESTIONS = json.loads((ROOT / "tests/fixtures/video_questions.json").read_text(encoding="utf-8"))


def _moment_id(page: str) -> str:
    match = re.search(r"videos/([^/]+)/(?:\?t=(\d+))?", page)
    assert match
    return f"{match[1]}@{match[2] or 0}"


def _gold(entry: str) -> str:
    slug, _, at = entry.partition("@")
    return f"{slug}@{build_videos.seconds(at) if at else 0}"


def test_search_finds_the_right_moment_for_differently_worded_questions() -> None:
    # 94 questions written from the transcripts by a reviewer who had not seen the
    # chapters' answer lists: keyword queries, typos, Indian English, synonyms, and 15
    # that no video answers. The floor is what the search scored on 2026-12-23.
    from git_into_gsoc import videos

    first = three = silent = answerable = 0
    for case in QUESTIONS:
        found = [_moment_id(f["page"]) for f in videos.find(case["q"], limit=3)]
        if case["best"] is None:
            silent += not found
            continue
        answerable += 1
        good = {_gold(case["best"]), *(_gold(a) for a in case["alts"])}
        first += bool(found) and found[0] in good
        three += any(f in good for f in found)
    assert (answerable, first, three, silent) >= (79, 74, 76, 12), (first, three, silent)


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node to run site/video.js")
def test_the_site_search_ranks_exactly_as_the_cli_does(tmp_path: Path) -> None:
    from git_into_gsoc import videos

    data = {**videos.search_tables(), "items": build_videos.search_index(build_videos.load())}
    (tmp_path / "data.json").write_text(json.dumps(data), encoding="utf-8")
    (tmp_path / "q.json").write_text(json.dumps([c["q"] for c in QUESTIONS]), encoding="utf-8")
    script = (
        f"const r = require({json.dumps(str(ROOT / 'site/video.js'))}).ranker("
        f"require({json.dumps(str(tmp_path / 'data.json'))}));"
        f"console.log(JSON.stringify(require({json.dumps(str(tmp_path / 'q.json'))})"
        ".map(q => (r.rank(q)[0] || {}).u || null)));"
    )
    site = json.loads(
        subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    )
    for case, url in zip(QUESTIONS, site, strict=True):
        found = videos.find(case["q"], limit=1)
        expected = (
            found[0]["page"].removeprefix("https://gitintogsoc.me/videos/") if found else None
        )
        assert url == expected, case["q"]


def test_every_web_address_in_the_notes_can_be_pressed(site: Path) -> None:
    # "Google's pages linked below" were plain text on two pages: Markdown links an address
    # only inside <> or [](), and nothing said so.
    for page in (site / "videos").glob("*/index.html"):
        html = page.read_text(encoding="utf-8")
        notes = re.search(r'<div class="notes">.*?<p class="note">', html, re.S)
        text = re.sub(r"<a .*?</a>|<code.*?</code>", "", notes[0] if notes else "", flags=re.S)
        assert "https://" not in re.sub(r"<[^>]+>", "", text), page.parent.name
