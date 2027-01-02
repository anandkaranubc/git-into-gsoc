"""Add a published YouTube video to the site, the CLI and the MCP server in one step.

    python3 scripts/add_video.py https://www.youtube.com/watch?v=ID   # add one video
    python3 scripts/add_video.py --new                                # list uploads not added yet
    python3 scripts/add_video.py --stale                              # list videos dating soon
    python3 scripts/add_video.py --overdue 3                          # fail if uploads wait 3 days
    python3 scripts/add_video.py --kit SLUG                           # YouTube description text

Adding a video reads its public page with yt-dlp (`pip install yt-dlp`; no account, no API
key), then writes four things for you to review:

- an entry in src/git_into_gsoc/data/videos.json, with the phase, questions and, for a Short,
  the long video it comes from guessed from the words spoken,
- the thumbnail as a small WebP in site/videos/,
- the transcript from the captions in site/videos/transcripts/, split at the chapters,
- for a long video, notes to write in site/videos/notes/ (a test fails while they say TODO).

It prints what it guessed and where the video could appear on the site. Guesses are a
starting point: watch the video and fix them before you commit. CONTRIBUTING.md
("Adding a video") is the whole workflow. The site build never calls YouTube; only this
script does, on your machine.
"""

from __future__ import annotations

import argparse
import html
import http.client
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from git_into_gsoc.videos import CONTEXTS, VIDEO_ID, check, clock, seconds, words  # noqa: E402

REGISTRY = ROOT / "src" / "git_into_gsoc" / "data" / "videos.json"
# The channel's public feed: its 15 newest uploads, with no account, key or yt-dlp needed,
# so a scheduled check can read it.
FEED = "https://www.youtube.com/feeds/videos.xml?channel_id="
FEED_FIELDS = ("yt:videoId", "published", "title")
SITE_VIDEOS = ROOT / "site" / "videos"
# Paragraphs in a transcript are about this long, and never cross a chapter.
PARAGRAPH_SECONDS = 30
# Words that suggest a journey phase. Only a first guess: the person adding the video decides.
PHASE_WORDS = {
    "learn": "timeline date rule eligible eligibility program announced change limit start early",
    "discover": "org choose pick find interest language tech domain",
    "evaluate": "active alive maintainer respond review fast merged welcoming",
    "orient": "codebase setup install build contributing guide read docs",
    "community": "community chat discord slack office hours introduce talk",
    "find_issues": "issue good first claim assign label available",
    "contribute": "pr commit branch fork test change code",
    "iterate": "stand out feedback follow quality benchmark",
    "proposal": "proposal mentor rank slot select deadline submit draft",
    "track": "track progress reject result next year",
}


def parse_srt(text: str) -> list[tuple[int, str]]:
    """SRT captions as (second, text), with auto captions' rolling repeats dropped."""
    cues: list[tuple[int, str]] = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.strip().splitlines()
        stamp = next((line for line in lines if "-->" in line), None)
        if not stamp:
            continue
        h, m, s = (int(x) for x in re.findall(r"\d+", stamp)[:3])
        spoken = " ".join(lines[lines.index(stamp) + 1 :]).strip()
        spoken = re.sub(r"<[^>]+>", "", spoken)
        if spoken and (not cues or cues[-1][1] != spoken):
            cues.append((h * 3600 + m * 60 + s, spoken))
    return cues


def transcript_markdown(cues: list[tuple[int, str]], chapters: list[dict[str, Any]]) -> str:
    """The transcript format build_videos.py reads: '## 0:36 Title' and '**[0:36]** words'."""
    starts = [(seconds(c["at"]), c) for c in chapters] or [(0, None)]
    out: list[str] = []
    for index, (start, chapter) in enumerate(starts):
        end = starts[index + 1][0] if index + 1 < len(starts) else 10**9
        if chapter:
            out.append(f"## {chapter['at']} {chapter['title']}")
        paragraph: list[str] = []
        began = start
        for at, spoken in cues:
            if not start <= at < end:
                continue
            if paragraph and at - began >= PARAGRAPH_SECONDS and paragraph[-1][-1:] in ".?!":
                out.append(f"**[{clock(began)}]** {' '.join(paragraph)}")
                paragraph, began = [], at
            if not paragraph:
                began = at
            paragraph.append(spoken)
        if paragraph:
            out.append(f"**[{clock(began)}]** {' '.join(paragraph)}")
    return "\n\n".join(out) + "\n"


def guess_phase(text: str) -> str:
    said = words(text)
    scores = {phase: len(said & words(hint)) for phase, hint in PHASE_WORDS.items()}
    return max(scores, key=lambda phase: scores[phase])


def clean_title(title: str) -> str:
    """The title without hashtags or trailing separators, as the site shows it."""
    return re.sub(r"\s*[|#].*$", "", title).strip()


def slugify(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", clean_title(title).lower()).strip("-")
    return "-".join(slug.split("-")[:7])


def chapter_words(transcript: str) -> dict[str, set[str]]:
    """Each '## m:ss Title' section of a transcript file as its set of words."""
    sections: dict[str, set[str]] = {}
    current = None
    for line in transcript.splitlines():
        if line.startswith("## "):
            current = line[3:].split(" ", 1)[0]
            sections[current] = set()
        elif current:
            sections[current] |= words(line)
    return sections


def guess_origin(spoken: str, registry: dict[str, Any], transcripts: Path) -> dict[str, str] | None:
    """The long-video chapter whose words a Short shares most, if it shares enough to matter."""
    said = words(spoken)
    best: tuple[float, str, str] | None = None
    for video in registry["videos"]:
        file = transcripts / f"{video['slug']}.md"
        if video["kind"] == "short" or not file.is_file():
            continue
        for at, chapter in chapter_words(file.read_text(encoding="utf-8")).items():
            overlap = len(said & chapter) / max(len(said), 1)
            if best is None or overlap > best[0]:
                best = (overlap, video["slug"], at)
    # Below about half of a Short's words, the match is a shared topic, not the same lesson.
    if best and best[0] >= 0.5:
        return {"video": best[1], "at": best[2]}
    return None


def entry(meta: dict[str, Any], spoken: str, registry: dict[str, Any]) -> dict[str, Any]:
    """A registry entry from yt-dlp's JSON: real facts plus marked first guesses."""
    short = (meta.get("height") or 0) > (meta.get("width") or 1)
    title = clean_title(meta["title"])
    published = datetime.fromtimestamp(meta.get("release_timestamp") or meta["timestamp"], UTC)
    description = re.split(r"(?<=[.?!])\s", (meta.get("description") or title).strip())[0]
    data: dict[str, Any] = {
        "slug": slugify(meta["title"]),
        "id": meta["id"],
        "kind": "short" if short else "walkthrough",
        "title": title,
        "description": description[:155],
        "summary": [description],
        "published": published.isoformat(timespec="seconds"),
        "seconds": int(meta["duration"]),
        "thumbnail": f"{slugify(meta['title'])}.webp",
    }
    if short:
        data |= {
            "label": title[:32],
            "question": title,
            "phase": guess_phase(f"{title} {spoken}"),
            "transcript": [spoken],
        }
        origin = guess_origin(spoken, registry, SITE_VIDEOS / "transcripts")
        if origin:
            data["from"] = origin
        return data
    data["transcript"] = f"transcripts/{data['slug']}.md"
    data["notes"] = f"notes/{data['slug']}.md"
    data["chapters"] = [
        {
            "at": clock(int(c["start_time"])),
            "title": c["title"],
            "phase": guess_phase(c["title"]),
            "answers": [],
        }
        for c in meta.get("chapters") or [{"start_time": 0, "title": "Intro"}]
    ]
    return data


def not_added(listing: str, known: set[str]) -> list[tuple[str, str]]:
    """(id, title) of each upload missing from the registry in one tab's listing, newest
    first. It stops after the oldest one the registry has: what came before was left out."""
    rows = [(i, t) for i, _, t in (line.partition("\t") for line in listing.splitlines()) if i]
    last = max((n for n, (i, _) in enumerate(rows) if i in known), default=len(rows))
    return [row for row in rows[:last] if row[0] not in known]


def about_gsoc(title: str) -> bool:
    return bool(re.search(r"gsoc|summer of code|open.source|good first issue", title, re.I))


def feed_entries(feed: str) -> list[tuple[str, str, str]]:
    """(day, id, title) of each upload in the channel's feed."""
    entries = []
    for item in re.findall(r"(?s)<entry>(.*?)</entry>", feed):
        fields = [re.search(rf"<{tag}>(.*?)</{tag}>", item) for tag in FEED_FIELDS]
        if all(fields):
            video_id, published, title = (html.unescape(f[1]) for f in fields if f)
            entries.append((published[:10], video_id, title))
    return entries


def overdue(feed: str, known: set[str], today: date, days: int) -> list[tuple[str, str, str]]:
    """(day, id, title) of each upload about GSoC in the channel's feed that was published
    ``days`` or more ago and is missing from the registry, oldest first."""
    return sorted(
        (day, video_id, title)
        for day, video_id, title in feed_entries(feed)
        if video_id not in known
        and about_gsoc(title)
        and (today - date.fromisoformat(day)).days >= days
    )


def _feed(channel_id: str, tries: int = 12, wait: float = 15) -> str | None:
    """The channel's public feed, or None when YouTube does not answer.

    The feed answered 503 to 14 of 19 requests on 2027-01-02, so three quick tries gave up
    about one run in three. Twelve tries over three minutes give up about one in forty.
    An answer that says the feed is not there (a 4xx) is not an outage and is raised.
    """
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(FEED + channel_id, timeout=20) as reply:
                return str(reply.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as error:
            if error.code < 500:
                raise SystemExit(
                    f"YouTube answered {error.code} for the channel's feed. Check the "
                    'channel id in videos.json ("channel").'
                ) from error
        except (OSError, http.client.HTTPException):
            pass
        if attempt + 1 < tries:
            time.sleep(wait)
    return None


def list_overdue(days: int, today: date | None = None) -> int:
    """Exit 1 when uploads have waited ``days`` without a page on the site: the weekly
    Videos workflow runs this, and a failed scheduled run is what reaches the owner.

    Nothing listed new uploads between 2026-12-23 and 2027-01-02, and the site fell 19
    videos behind, two long ones among them, while their descriptions linked to it.
    """
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    feed = _feed(registry["channel"]["id"])
    if feed is None:
        print("YouTube's feed did not answer, so nothing was checked. Run this again later.")
        return 0
    if not feed_entries(feed):
        # A feed whose format changed would otherwise read as "nothing is waiting" for good.
        print("The channel's feed held no upload this script could read. Has its format changed?")
        return 1
    known = {v["id"] for v in registry["videos"]}
    late = overdue(feed, known, today or datetime.now(UTC).date(), days)
    if not late:
        print(f"No upload about GSoC has waited {days} days or more for its page.")
        return 0
    count = "1 upload about GSoC is" if len(late) == 1 else f"{len(late)} uploads about GSoC are"
    print(f"{count} {days} or more days old and not on the site:")
    for day, video_id, title in late:
        print(f"  {day}  https://www.youtube.com/watch?v={video_id}  {title}")
    print(
        "The feed holds only the 15 newest uploads, so more may be missing. On your own "
        "machine, `python3 scripts/add_video.py --new` lists every one, and "
        'CONTRIBUTING.md ("Adding a video") is the workflow.'
    )
    return 1


def _yt_dlp(*args: str) -> str:
    if not shutil.which("yt-dlp"):
        raise SystemExit("yt-dlp is not installed. Run: pip install yt-dlp")
    done = subprocess.run(["yt-dlp", *args], capture_output=True, text=True, check=False)
    if done.returncode:
        raise SystemExit(f"yt-dlp failed: {done.stderr.strip().splitlines()[-1:]}")
    return done.stdout


def captions(video_id: str) -> str:
    """The video's English captions: the uploaded ones if any, else YouTube's automatic ones."""
    with tempfile.TemporaryDirectory() as folder:
        for flag in ("--write-subs", "--write-auto-subs"):
            _yt_dlp(
                "--skip-download", flag, "--sub-langs", "en.*", "--sub-format", "srt",
                "--convert-subs", "srt", "-o", f"{folder}/%(id)s",
                f"https://www.youtube.com/watch?v={video_id}",
            )  # fmt: skip
            found = sorted(Path(folder).glob("*.srt"))
            if found:
                return found[0].read_text(encoding="utf-8")
    return ""


def thumbnail(video_id: str, short: bool, target: Path) -> None:
    """YouTube's largest picture as WebP: 1280x720, or 360x640 from the middle for a Short."""
    tool = shutil.which("magick") or shutil.which("ffmpeg")
    if not tool:
        raise SystemExit("Install ImageMagick or ffmpeg to convert the thumbnail to WebP.")
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "thumb.jpg"
        for name in (["oardefault"] if short else []) + ["maxresdefault", "hqdefault"]:
            try:
                urllib.request.urlretrieve(f"https://i.ytimg.com/vi/{video_id}/{name}.jpg", source)
                break
            except OSError:
                continue
        if not source.is_file():
            raise SystemExit(f"Could not download a thumbnail for {video_id}. Is the video public?")
        size = "360:640" if short else "1280:720"
        fit = f"scale={size}:force_original_aspect_ratio=increase,crop={size}"
        if tool.endswith("ffmpeg"):
            command = [
                tool,
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(source),
                "-vf",
                fit,
                "-quality",
                "72",
                str(target),
            ]
        else:
            w, h = size.split(":")
            command = [tool, str(source), "-resize", f"{w}x{h}^", "-gravity", "center", "-extent", f"{w}x{h}", "-quality", "72", str(target)]  # fmt: skip
        subprocess.run(command, check=True)
        if not short:
            # Lists show a long video's picture at 280 pixels: a 640 pixel copy is enough there.
            half = target.with_name(target.stem + "-640.webp")
            subprocess.run(
                [
                    part.replace("1280:720", "640:360")
                    .replace("1280x720", "640x360")
                    .replace(str(target), str(half))
                    for part in command
                ],
                check=True,
            )


NOTES_TEMPLATE = """## What you'll learn

- TODO: what someone can do after watching, one line each.

## Key takeaways

**TODO: the first idea.** Explain it in one to three sentences and link the moment, like [2:40](#t-160).
"""


def add(url: str) -> int:
    match = VIDEO_ID.search(url.split("v=")[-1].split("/")[-1])
    if not match:
        raise SystemExit(f"No video id in {url!r}. Paste the watch or Shorts link.")
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    known = {v["id"]: v["slug"] for v in registry["videos"]}
    if match.group() in known:
        print(f"Already added as {known[match.group()]}. Edit its entry in {REGISTRY.name}.")
        return 1
    meta = json.loads(
        _yt_dlp("-j", "--skip-download", f"https://www.youtube.com/watch?v={match.group()}")
    )
    short = (meta.get("height") or 0) > (meta.get("width") or 1)
    cues = parse_srt(captions(meta["id"]))
    spoken = " ".join(text for _, text in cues)
    new = entry(meta, spoken, registry)
    thumbnail(meta["id"], short, SITE_VIDEOS / new["thumbnail"])
    if not short:
        (SITE_VIDEOS / "transcripts" / f"{new['slug']}.md").write_text(
            transcript_markdown(cues, new["chapters"]), encoding="utf-8"
        )
        notes = SITE_VIDEOS / "notes" / f"{new['slug']}.md"
        if not notes.exists():
            notes.write_text(NOTES_TEMPLATE, encoding="utf-8")
    registry["videos"].append(new)
    check(registry)
    REGISTRY.write_text(json.dumps(registry, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    report(new, registry)
    return 0


def report(new: dict[str, Any], registry: dict[str, Any]) -> None:
    print(f"Added {new['slug']} ({new['kind']}, {clock(new['seconds'])}).")
    print("\nCheck these guesses against the video before you commit:")
    for key in ("slug", "kind", "description", "label", "question", "phase", "from"):
        if key in new:
            print(f"  {key}: {new[key]}")
    if new["kind"] != "short":
        print("  each chapter's phase, and the questions it answers ('answers')")
        print(f"  write the notes in site/videos/{new['notes']}")
    phases = {new.get("phase")} | {c["phase"] for c in new.get("chapters", [])}
    print("\nWhere it could appear (change 'placements' in videos.json to use it):")
    for context in [p for p in phases if p] + list(CONTEXTS):
        current = registry.get("placements", {}).get(context)
        if context in phases or not current:
            now = f"now {current[0]['video']}" if current else "nothing yet"
            print(f"  {context}: {now}")
    if new["kind"] != "short":
        print("\nFor YouTube (edit, then paste):\n" + youtube_text(new, registry))
    else:
        print("\nFor YouTube: in Studio, set this Short's related video to the long video it")
        print("comes from. Links in a Short's description and comments cannot be clicked.")
    print("\nThen run: python3 scripts/build_videos.py && pytest tests/unit/test_build_videos.py")


def list_new() -> int:
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    known = {v["id"] for v in registry["videos"]}
    channel = f"https://www.youtube.com/channel/{registry['channel']['id']}"
    # The channel's feed holds 15 uploads. With 20 missing on 2026-12-23 it hid five of them.
    fresh = [
        row
        for tab in ("videos", "shorts")
        for row in not_added(
            _yt_dlp("--flat-playlist", "--print", "%(id)s\t%(title)s", f"{channel}/{tab}"), known
        )
    ]
    if not fresh:
        print("Every recent upload about GSoC is already on the site.")
    for video_id, title in fresh:
        if about_gsoc(title):
            print(
                f"python3 scripts/add_video.py https://www.youtube.com/watch?v={video_id}  # {title}"
            )
        else:
            print(f"# skipped, not about GSoC: {title}")
    return 0


# The page on the site that does each phase's task: the first link in a description.
PHASE_PAGE = {
    "learn": ("What to do this month for GSoC", "gsoc-{year}/"),
    "discover": (
        "Find three organizations that fit you (four questions, in your browser)",
        "start/",
    ),
    "evaluate": ("Check a repository before you commit to it", "docs/guide/05-choose-an-issue/"),
    "orient": ("Get your bearings in a new repository", "docs/guide/05-choose-an-issue/"),
    "community": ("Introduce yourself to an organization", "docs/guide/05-choose-an-issue/"),
    "find_issues": ("Find a beginner issue nobody has claimed", "docs/guide/05-choose-an-issue/"),
    "contribute": (
        "The first-contribution guide that goes with this video",
        "docs/guide/06-first-contribution/",
    ),
    "iterate": ("See it through review", "docs/guide/06-first-contribution/"),
    "proposal": ("Prepare your proposal step by step", "docs/guide/07-prepare-a-proposal/"),
    "track": ("Track what you tried and learned", "docs/guide/08-track-progress/"),
}


def youtube_text(entry: dict[str, Any], registry: dict[str, Any], year: int = 2027) -> str:
    """A description block and a pinned comment for a long video, to edit and paste.

    The useful site link goes in the first two lines, which show above "...more". "Next"
    stays on YouTube (a youtu.be link), so a viewer is not sent off to press play again.
    Campaign tags tell the description from the pinned comment in the site's counts.
    """
    slug = entry["slug"]
    tag = "?utm_source=youtube&utm_medium=video&utm_campaign="
    phase = (entry.get("phases") or [entry.get("phase", "discover")])[0]
    text, page = PHASE_PAGE[phase]
    site = f"https://gitintogsoc.me/{page.format(year=year)}"
    path = registry.get("start_here", [])
    slugs = {v["slug"]: v for v in registry["videos"]}
    lines = [f"{text}: {site}{tag}{slug}"]
    if slug in path and path.index(slug) + 1 < len(path):
        nxt = slugs[path[path.index(slug) + 1]]
        lines.append(f"Next: {nxt['title']}: https://youtu.be/{nxt['id']}")
    lines += [
        "",
        "(chapters)",
        "",
        f"Notes, chapters and the transcript in writing: https://gitintogsoc.me/videos/{slug}/{tag}{slug}",
        "Rules and dates: https://summerofcode.withgoogle.com",
        "I was a GSoC 2025 contributor and a 2026 mentor at stdlib. This is my experience, not Google's rules.",
    ]
    pinned = (
        "What would you like me to explain next? The written notes for this video: "
        f"https://gitintogsoc.me/videos/{slug}/{tag}{slug}-pinned"
    )
    return "Description:\n" + "\n".join(lines) + "\n\nPinned comment:\n" + pinned


def list_stale(days: int = 60) -> int:
    """Entries whose "expires" date has passed or comes within ``days``: once passed, the site
    and tools already hide them; this is the reminder to record a newer video or update notes."""
    from datetime import timedelta

    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    soon = date.today() + timedelta(days=days)
    found = 0
    for video in registry["videos"]:
        for entry, where in [(video, video["slug"])] + [
            (c, f"{video['slug']} {c['at']}") for c in video.get("chapters", [])
        ]:
            on = entry.get("expires", {}).get("on")
            if on and date.fromisoformat(on) <= soon:
                state = "dated" if date.fromisoformat(on) <= date.today() else "dates"
                print(f"{where}: {state} on {on}. {entry['expires']['note']}")
                found += 1
    if not found:
        print(f"Nothing dates in the next {days} days.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Add a published YouTube video to git-into-gsoc.")
    parser.add_argument("url", nargs="?", help="the video's watch or Shorts link")
    parser.add_argument("--new", action="store_true", help="list recent uploads not added yet")
    parser.add_argument("--stale", action="store_true", help="list videos that dated or will soon")
    parser.add_argument("--kit", metavar="SLUG", help="print YouTube description text for a video")
    parser.add_argument(
        "--overdue",
        metavar="DAYS",
        type=int,
        help="exit 1 if an upload about GSoC is DAYS old or more and not added (reads the feed)",
    )
    args = parser.parse_args(argv)
    if args.kit:
        registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
        video = next((v for v in registry["videos"] if v["slug"] == args.kit), None)
        if not video or video["kind"] == "short":
            raise SystemExit(f"No long video with slug {args.kit!r} in {REGISTRY.name}.")
        print(youtube_text(video, registry))
        return 0
    if args.new:
        return list_new()
    if args.stale:
        return list_stale()
    if args.overdue is not None:
        return list_overdue(args.overdue)
    if not args.url:
        parser.error("give a video link, or --new to see what is missing")
    return add(args.url)


if __name__ == "__main__":
    raise SystemExit(main())
