"""scripts/add_video.py turns a YouTube upload into a registry entry, a transcript and a
thumbnail. These tests cover the parts that need no network: captions, chapters, the
guesses it offers for review, and the channel feed."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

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


FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns:media="http://search.yahoo.com/mrss/">
 <title>Karan Anand</title>
 <entry>
  <yt:videoId>fresh000001</yt:videoId>
  <title>Is It Too Late for GSoC 2027? #gsoc</title>
  <published>2027-01-01T14:30:05+00:00</published>
  <media:group><media:title>Is It Too Late for GSoC 2027? #gsoc</media:title></media:group>
 </entry>
 <entry>
  <yt:videoId>late0000001</yt:videoId>
  <title>GSoC 2027: 5 Mistakes I Made &amp; What I Learned</title>
  <published>2026-12-26T14:30:02+00:00</published>
 </entry>
 <entry>
  <yt:videoId>known000001</yt:videoId>
  <title>GSoC 2027: already on the site</title>
  <published>2026-12-20T02:30:00+00:00</published>
 </entry>
 <entry>
  <yt:videoId>other000001</yt:videoId>
  <title>Series | Math 101</title>
  <published>2026-12-01T02:30:00+00:00</published>
 </entry>
</feed>"""


def test_an_upload_that_waited_a_week_is_overdue() -> None:
    # From 2026-12-23 to 2027-01-02 nothing listed new uploads, and 19 went missing.
    today = add_video.date(2027, 1, 2)
    late = add_video.overdue(FEED, {"known000001"}, today, 7)
    # The week-old GSoC upload only: not the one from yesterday, not the one on the site,
    # and not the upload about something else. Its title is unescaped.
    assert late == [("2026-12-26", "late0000001", "GSoC 2027: 5 Mistakes I Made & What I Learned")]
    assert add_video.overdue(FEED, {"known000001", "late0000001"}, today, 7) == []
    assert len(add_video.overdue(FEED, set(), today, 0)) == 3


def test_the_overdue_check_fails_the_run_only_when_something_waits(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(add_video, "_feed", lambda channel: FEED)
    # The day is given, not read from the clock: read from the clock, this test would have
    # started failing on 2027-01-08, when the upload from 1 January turned a week old.
    today = add_video.date(2027, 1, 2)
    assert add_video.list_overdue(7, today) == 1
    out = capsys.readouterr().out
    # Neither id in this made-up feed is in the real registry.
    assert "2 uploads about GSoC are 7 or more days old" in out
    assert "https://www.youtube.com/watch?v=late0000001" in out
    assert "fresh000001" not in out
    assert add_video.list_overdue(10, today) == 1
    assert "1 upload about GSoC is 10 or more days old" in capsys.readouterr().out
    assert add_video.list_overdue(30, today) == 0
    capsys.readouterr()
    # The command line reaches the same check. Nothing in the feed has waited 99999 days.
    assert add_video.main(["--overdue", "99999"]) == 0
    # YouTube not answering is not a missing video.
    monkeypatch.setattr(add_video, "_feed", lambda channel: None)
    assert add_video.list_overdue(7, today) == 0
    assert "nothing was checked" in capsys.readouterr().out
    # A feed this script can no longer read must not pass as "nothing is waiting".
    monkeypatch.setattr(add_video, "_feed", lambda channel: "<feed><item/></feed>")
    assert add_video.list_overdue(7, today) == 1
    assert "no upload this script could read" in capsys.readouterr().out


def test_the_feed_is_asked_again_when_youtube_is_busy(monkeypatch: pytest.MonkeyPatch) -> None:
    # The feed answered 503 to 14 of 19 requests on 2027-01-02.
    answers: list[object] = [
        add_video.urllib.error.HTTPError("u", 503, "busy", None, None),  # type: ignore[arg-type]
        TimeoutError(),
        FEED,
    ]

    class Reply:
        def __init__(self, body: str) -> None:
            self.body = body

        def __enter__(self) -> Reply:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def read(self) -> bytes:
            return self.body.encode()

    def fake(url: str, timeout: float) -> Reply:
        answer = answers.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        return Reply(str(answer))

    monkeypatch.setattr(add_video.urllib.request, "urlopen", fake)
    assert add_video._feed("channel", wait=0) == FEED
    # Always busy: no answer, and no error either.
    answers.extend(TimeoutError() for _ in range(3))
    assert add_video._feed("channel", tries=3, wait=0) is None
    # "Not found" is not an outage: the channel id is wrong, and waiting will not fix it.
    answers.append(add_video.urllib.error.HTTPError("u", 404, "gone", None, None))  # type: ignore[arg-type]
    with pytest.raises(SystemExit, match="404"):
        add_video._feed("channel", wait=0)
