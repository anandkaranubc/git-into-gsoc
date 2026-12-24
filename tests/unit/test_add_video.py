"""scripts/add_video.py turns a YouTube upload into a registry entry, a transcript and a
thumbnail. These tests cover the parts that need no network: captions, chapters, the
guesses it offers for review, and the channel feed."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import add_video  # noqa: E402

SRT = """1
00:00:00,000 --> 00:00:02,000
Hi, everyone.

2
00:00:02,000 --> 00:00:04,000
Hi, everyone.

3
00:00:12,500 --> 00:00:15,000
<c>Today</c> we pick an issue.

4
00:00:40,000 --> 00:00:42,000
Is it free?
"""


def test_captions_drop_rolling_repeats_and_tags() -> None:
    assert add_video.parse_srt(SRT) == [
        (0, "Hi, everyone."),
        (12, "Today we pick an issue."),
        (40, "Is it free?"),
    ]


def test_a_transcript_splits_at_chapters_in_the_format_the_site_reads() -> None:
    cues = add_video.parse_srt(SRT)
    text = add_video.transcript_markdown(
        cues, [{"at": "0:00", "title": "Intro"}, {"at": "0:40", "title": "Check it"}]
    )
    assert text == (
        "## 0:00 Intro\n\n**[0:00]** Hi, everyone. Today we pick an issue.\n\n"
        "## 0:40 Check it\n\n**[0:40]** Is it free?\n"
    )


def test_titles_lose_hashtags_and_become_slugs() -> None:
    title = "Is AI Banned in GSoC 2027?  #googlesummerofcode #gsoc2027"
    assert add_video.clean_title(title) == "Is AI Banned in GSoC 2027?"
    assert add_video.slugify(title) == "is-ai-banned-in-gsoc-2027"
    assert add_video.clean_title("First PR? Check These 3 Things | GSoC 2027 #x") == (
        "First PR? Check These 3 Things"
    )


def test_a_short_entry_is_real_facts_plus_guesses_that_pass_the_check() -> None:
    from git_into_gsoc.videos import check, registry

    data = registry()
    meta = {
        "id": "abcdefghijk",
        "title": "Stop Commenting Assign Me #gsoc",
        "description": "Comment what you plan to do. Then wait.",
        "timestamp": 1797000000,
        "duration": 35,
        "width": 1080,
        "height": 1920,
    }
    spoken = (
        "if an issue already has a pull request linked, ask the maintainers before you claim it"
    )
    entry = add_video.entry(meta, spoken, data)
    assert entry["kind"] == "short" and entry["seconds"] == 35
    assert entry["published"] == "2026-12-11T14:40:00+00:00"
    assert entry["description"] == "Comment what you plan to do."
    assert entry["phase"] == "find_issues"
    check({**data, "videos": [*data["videos"], entry]})


def test_a_short_cut_from_a_long_video_finds_its_chapter() -> None:
    from git_into_gsoc.videos import registry

    lines = (ROOT / "site/videos/transcripts/gsoc-rejection-to-mentor.md").read_text("utf-8")
    section = lines.split("## 10:21 ")[1].split("\n## ")[0]
    origin = add_video.guess_origin(section, registry(), ROOT / "site/videos/transcripts")
    assert origin == {"video": "gsoc-rejection-to-mentor", "at": "10:21"}
    assert (
        add_video.guess_origin("bake bread at home", registry(), ROOT / "site/videos/transcripts")
        is None
    )


def test_every_upload_newer_than_the_registry_is_listed() -> None:
    # The channel's feed stops at 15 uploads. With 20 missing, `--new` listed 15 and gave
    # no sign of the rest (2026-12-23).
    new = [(f"new{n:08d}", f"GSoC 2027: video {n}") for n in range(20)]
    rows = [*new, ("known000001", "On the site"), ("gap00000001", "Series | Math 101")]
    rows += [("known000002", "Also on the site"), ("old00000001", "GSoC from before the site")]
    listing = "".join(f"{i}\t{t}\n" for i, t in rows)
    found = add_video.not_added(listing, {"known000001", "known000002"})
    assert found == [*new, ("gap00000001", "Series | Math 101")]
    assert [add_video.about_gsoc(t) for _, t in found[-2:]] == [True, False]
    # A tab with nothing on the site yet is listed whole.
    assert len(add_video.not_added(listing, set())) == len(rows)
