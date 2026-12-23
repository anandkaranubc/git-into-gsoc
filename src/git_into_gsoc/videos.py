"""The maintainer's GSoC videos, as moments: one chapter of a long video, or a whole Short.

data/videos.json is the one registry that the website (scripts/build_videos.py), the
`videos` command and the MCP server read, so a video added once shows up everywhere.
Search is plain word overlap with the questions each moment answers: a contributor can
see why a moment ranked where it did, and it works offline. Videos never feed the
organization ranking or its evidence; they are a way to watch an idea, not a source of facts.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from functools import cache
from importlib import resources
from itertools import pairwise
from typing import Any

from git_into_gsoc.models import JourneyPhase

SITE = "https://gitintogsoc.me/"
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
SLUG = re.compile(r"[a-z0-9][a-z0-9-]*")
STAMP = re.compile(r"(?:(\d+):)?(\d{1,2}):(\d{2})")
KINDS = ("story", "walkthrough", "explainer", "update", "conversation", "short")
# YouTube shows chapters only when the first starts at 0:00 and each lasts 10 seconds or more.
MIN_CHAPTER = 10
# Places outside the ten journey phases where a page or tool shows one moment.
CONTEXTS = ("org_page", "start_results", "issue_available", "plan", "ai_policy")
NOTE = (
    "Karan Anand's own experience as a GSoC contributor and mentor, not program rules. "
    "For rules, dates and eligibility, Google's pages are authoritative."
)

# Every video here is about GSoC, so these words say nothing about which moment fits.
# Sixty short words read better as one string than as a list literal.
_STOP = frozenset(
    "a an and are as at be before but by can do does for from get gsoc how i if in into "  # noqa: SIM905
    "is it its me my of on or should so summer that the their them there this to up was what "
    "where which who why will with would you your 2025 2026 2027 code need give than have "
    "having not yet kindly please sir am don doesn isn only".split()
)
# Words people use for the same idea. Each maps to one token so they match each other.
_SAME = {
    "pr": "pr",
    "prs": "pr",
    "pull": "pr",
    "merge": "pr",
    "org": "org",
    "orgs": "org",
    "organization": "org",
    "organisation": "org",
    "organizations": "org",
    "organisations": "org",
    "ai": "ai",
    "chatgpt": "ai",
    "llm": "ai",
    "claude": "ai",
    "copilot": "ai",
    "assign": "claim",
    "assigned": "claim",
    "claimed": "claim",
    "claiming": "claim",
    "taken": "claim",
    "free": "claim",
    "available": "claim",
    "rejected": "reject",
    "rejection": "reject",
    "selected": "select",
    "selection": "select",
    "accepted": "select",
    "application": "proposal",
    "deadline": "date",
    "deadlines": "date",
    "dates": "date",
    "timeline": "date",
    "beginner": "beginner",
    "beginners": "beginner",
    "newcomer": "beginner",
    "fresher": "beginner",
    "field": "area",
    "fields": "area",
    "domain": "area",
    "domains": "area",
    "used": "use",
    "using": "use",
    "uses": "use",
    "changed": "change",
    "changing": "change",
    "repo": "repository",
    "repos": "repository",
    "raise": "open",
    "raised": "open",
    "active": "alive",
    "dead": "alive",
    "maintained": "alive",
}


def seconds(stamp: str) -> int:
    """'1:02:03' or '2:03' as seconds; anything else raises ValueError."""
    match = STAMP.fullmatch(stamp)
    if not match:
        raise ValueError(f"not a timestamp: {stamp!r}")
    hours, minutes, secs = (int(g or 0) for g in match.groups())
    return hours * 3600 + minutes * 60 + secs


def clock(total: int) -> str:
    """Seconds as YouTube writes them: '2:03' or '1:02:03'."""
    hours, rest = divmod(total, 3600)
    return (f"{hours}:{rest // 60:02}" if hours else f"{rest // 60}") + f":{rest % 60:02}"


def words(text: str) -> set[str]:
    """The words of ``text`` that can tell moments apart, folded to one spelling each."""
    out = set()
    for raw in re.findall(r"[a-z0-9]+", text.lower()):
        # One letter is what an apostrophe leaves behind ("don't" gives "t").
        if raw in _STOP or len(raw) < 2:
            continue
        if raw in _SAME:
            out.add(_SAME[raw])
            continue
        word = raw
        if word.endswith("ies") and len(word) > 4:
            word = word[:-3] + "y"
        elif word.endswith("ing") and len(word) > 5:
            word = word[:-3]
        elif word.endswith("s") and not word.endswith("ss") and len(word) > 3:
            word = word[:-1]
        out.add(_SAME.get(word, word))
    return out


@dataclass(frozen=True)
class Moment:
    """One place to start watching: a chapter of a long video, or a whole Short."""

    slug: str
    video_id: str
    video: str
    chapter: str | None
    at: int
    end: int
    kind: str
    phase: str
    answers: tuple[str, ...] = ()
    keys: frozenset[str] = field(default=frozenset(), repr=False)
    # The words of each title and question on its own; `keys` is all of them together.
    phrases: tuple[frozenset[str], ...] = field(default=(), repr=False)
    expires: str = ""

    def current(self) -> bool:
        """False once the date its claims stop being true has passed (registry "expires")."""
        return not self.expires or today() < date.fromisoformat(self.expires)

    @property
    def page(self) -> str:
        return f"{SITE}videos/{self.slug}/" + (f"?t={self.at}" if self.at else "")

    @property
    def youtube(self) -> str:
        if self.kind == "short":
            return f"https://www.youtube.com/shorts/{self.video_id}"
        return f"https://www.youtube.com/watch?v={self.video_id}" + (
            f"&t={self.at}s" if self.at else ""
        )

    def minutes(self) -> str:
        """A whole video's length in minutes; a chapter's or a Short's as m:ss, like a clock."""
        length = self.end - self.at
        if self.chapter is None and self.kind != "short":
            return f"{round(length / 60)} min"
        return clock(length)

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {"video": self.video, "kind": self.kind}
        if self.chapter:
            data["moment"] = self.chapter
            data["starts"] = clock(self.at)
        if self.answers:
            # What the moment answers, in a learner's words: the title alone can be a hook.
            data["answers"] = self.answers[0]
        data["length"] = self.minutes()
        data["page"] = self.page
        data["youtube"] = self.youtube
        return data


@cache
def registry() -> dict[str, Any]:
    """The packaged registry, checked (see check)."""
    text = resources.files("git_into_gsoc").joinpath("data/videos.json").read_text("utf-8")
    data: dict[str, Any] = json.loads(text)
    check(data)
    return data


def check(data: dict[str, Any]) -> None:
    """Raise ValueError naming the first entry that would ship a broken page or link."""
    phases = {p.value for p in JourneyPhase}
    slugs: dict[str, dict[str, Any]] = {}
    ids: set[str] = set()
    for video in data["videos"]:
        name = video.get("slug", "?")
        if not SLUG.fullmatch(name) or name in slugs:
            raise ValueError(f"{name}: slug must be unique, lowercase letters, digits and hyphens")
        slugs[name] = video
        if not VIDEO_ID.fullmatch(video.get("id", "")) or video["id"] in ids:
            raise ValueError(f"{name}: id must be the 11 characters after watch?v=, once")
        ids.add(video["id"])
        if video.get("kind") not in KINDS:
            raise ValueError(f"{name}: kind must be one of {', '.join(KINDS)}")
        if datetime.fromisoformat(video["published"]).utcoffset() is None:
            raise ValueError(f"{name}: published needs a time zone, as YouTube shows it")
        for entry in [video, *video.get("chapters", [])]:
            stale = entry.get("expires")
            if stale is not None and (
                not isinstance(stale, dict)
                or not _is_day(str(stale.get("on", "")))
                or not 0 < len(stale.get("note", "")) <= 200
            ):
                raise ValueError(f"{name}: expires needs an on date (YYYY-MM-DD) and a short note")
        if len(video["description"]) > 160:
            raise ValueError(f"{name}: description is over 160 characters")
        if video.get("label") and len(video["label"]) > 40:
            raise ValueError(f"{name}: a label is at most 40 characters")
        if video["kind"] == "short":
            if not video.get("label") or len(video["label"]) > 32:
                raise ValueError(f"{name}: a Short needs a label of 32 characters at most")
            if video.get("phase") not in phases or not video.get("question"):
                raise ValueError(f"{name}: a Short needs a question and one journey phase")
            continue
        chapters = video.get("chapters", [])
        starts = [seconds(c["at"]) for c in chapters]
        if not starts or starts[0] != 0 or any(b - a < MIN_CHAPTER for a, b in pairwise(starts)):
            raise ValueError(f"{name}: chapters must start at 0:00 and be 10 seconds apart")
        if starts[-1] >= video["seconds"]:
            raise ValueError(f"{name}: a chapter starts after the video ends")
        for chapter in chapters:
            if chapter.get("phase") not in phases:
                raise ValueError(f"{name} {chapter['at']}: phase must be a journey phase")
    for video in data["videos"]:
        origin = video.get("from")
        if origin and not _starts_chapter(slugs.get(origin.get("video", "")), origin.get("at")):
            raise ValueError(f"{video['slug']}: from must name a chapter start of a long video")
    for video in data["videos"]:
        twin = slugs.get(video.get("same_as", ""))
        if "same_as" in video and (not twin or twin["kind"] != "short" or twin is video):
            raise ValueError(f"{video['slug']}: same_as must name another Short")
    for context, picks in data.get("placements", {}).items():
        if context not in phases and context not in CONTEXTS:
            raise ValueError(f"placements: {context} is not a journey phase or a known context")
        for pick in picks:
            target = slugs.get(pick.get("video", ""))
            if not target or (
                target["kind"] != "short" and not _starts_chapter(target, pick["at"])
            ):
                raise ValueError(f"placements {context}: {pick} is not a video or chapter start")
    for org, pick in data.get("orgs", {}).items():
        target = slugs.get(pick.get("video", ""))
        if (
            not target
            or not _starts_chapter(target, pick.get("at"))
            or len(pick.get("label", "")) > 90
        ):
            raise ValueError(
                f"orgs {org}: needs a long video, one of its chapter starts and a label"
            )
    for slug in data.get("start_here", []):
        if slug not in slugs or slugs[slug]["kind"] == "short":
            raise ValueError(f"start_here: {slug} is not a long video")


def _starts_chapter(video: dict[str, Any] | None, at: str | None) -> bool:
    if not video or video["kind"] == "short" or at is None:
        return False
    return any(c["at"] == at for c in video["chapters"])


@cache
def moments() -> tuple[Moment, ...]:
    """Every chapter and every Short, newest video first."""
    out: list[Moment] = []
    videos = sorted(registry()["videos"], key=lambda v: v["published"], reverse=True)
    for video in videos:
        if video.get("same_as"):
            # The same clip posted twice: one answer, so search shows it once.
            continue
        if video["kind"] == "short":
            phrases = _phrases(video["title"], video["question"], video["label"])
            out.append(
                Moment(
                    video["slug"],
                    video["id"],
                    video["title"],
                    None,
                    0,
                    video["seconds"],
                    "short",
                    video["phase"],
                    (video["question"],),
                    frozenset().union(*phrases),
                    phrases,
                    video.get("expires", {}).get("on", ""),
                )
            )
            continue
        chapters = video["chapters"]
        ends = [seconds(c["at"]) for c in chapters[1:]] + [video["seconds"]]
        for chapter, end in zip(chapters, ends, strict=True):
            answers = tuple(chapter.get("answers", ()))
            phrases = _phrases(chapter["title"], *answers)
            out.append(
                Moment(
                    video["slug"],
                    video["id"],
                    video["title"],
                    chapter["title"],
                    seconds(chapter["at"]),
                    end,
                    video["kind"],
                    chapter["phase"],
                    answers,
                    frozenset().union(*phrases),
                    phrases,
                    # A chapter can date before its video does; the earlier date wins.
                    min(
                        d
                        for d in (
                            chapter.get("expires", {}).get("on"),
                            video.get("expires", {}).get("on"),
                            "9999-12-31",
                        )
                        if d
                    ),
                )
            )
    return tuple(out)


def _phrases(*texts: str) -> tuple[frozenset[str], ...]:
    return tuple(frozenset(words(text)) for text in texts)


def search_tables() -> dict[str, Any]:
    """The word tables search folds with, for the website's copy of the same ranking."""
    return {"stop": sorted(_STOP), "same": dict(_SAME)}


def find(question: str = "", phase: str = "", limit: int = 3) -> list[dict[str, Any]]:
    """The moments that best answer ``question``, optionally inside one journey ``phase``.

    A moment ranks by how many of the question's words its chapter title or the questions
    it answers contain, then by how close one of those titles or questions comes to the words
    asked. A long video's chapter beats a Short on a tie, because it goes deeper. With no question, the phase's chosen moment comes first, then the rest of it.
    """
    pool = [m for m in moments() if m.current() and (not phase or m.phase == phase)]
    asked = words(_spell(question))
    if not asked and not phase:
        # Nothing to rank by ("what is gsoc" is all common words): the start-here path.
        path = [_pick({"video": slug, "at": "0:00"}) for slug in registry().get("start_here", [])]
        return [m.to_dict() for m in path if m and m.current()][:limit]
    if not asked:
        first = for_context(phase) if phase else None
        # When the chosen moment is a whole video, its own chapters would repeat it.
        rest = [
            m
            for m in pool
            if m != first
            and m.kind != "short"
            and not (first and first.chapter is None and m.slug == first.slug)
        ]
        return [m.to_dict() for m in ([first] if first else []) + rest][:limit]
    rare = _rarity()
    scored = []
    for moment in pool:
        hits = sorted(asked & moment.keys)
        if hits:
            # Share of the question matched first. On a tie, the moment with a title or question
            # closest to those words: the newest video's chapters matched "good first issue"
            # across several answers and hid the Short that is about nothing else. Then the
            # rarer words ("claim" beats "org"), then a long video's chapter, which goes deeper.
            matched = set(hits)
            close = max(len(p & matched) / len(p | matched) for p in moment.phrases)
            weight = sum(rare.get(w, 0.0) for w in hits)
            rank = (len(hits) / len(asked), close, weight, moment.kind != "short")
            scored.append((rank, moment))
    scored.sort(key=lambda row: row[0], reverse=True)
    # Half the words, or the only word, must match: one shared word in a long question is noise.
    return [m.to_dict() for rank, m in scored if rank[0] >= 0.5][:limit]


def _rarity() -> dict[str, float]:
    """How rare each word is across current moments: log(moments / moments containing it)."""
    every = [m for m in moments() if m.current()]
    counts: dict[str, int] = {}
    for moment in every:
        for word in moment.keys:
            counts[word] = counts.get(word, 0) + 1
    return {word: math.log(len(every) / n) for word, n in counts.items()}


@cache
def _vocabulary() -> frozenset[str]:
    """Every raw word in the titles and questions, for correcting a mistyped question."""
    text = " ".join(" ".join((m.chapter or m.video, *m.answers)) for m in moments())
    return frozenset(re.findall(r"[a-z0-9]+", text.lower())) | frozenset(_SAME)


def _near(a: str, b: str) -> bool:
    """One edit apart: a letter added, dropped, changed, or two neighbours swapped."""
    if abs(len(a) - len(b)) > 1 or a == b:
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        return len(diff) == 1 or (
            len(diff) == 2
            and diff[1] == diff[0] + 1
            and a[diff[0]] == b[diff[1]]
            and a[diff[1]] == b[diff[0]]
        )
    short, long = sorted((a, b), key=len)
    return any(long[:i] + long[i + 1 :] == short for i in range(len(long)))


def _spell(text: str) -> str:
    """The question with mistyped long words corrected ("orgnization", "propsal").

    Only a word of six letters or more that matches nothing, and is one edit away from
    words that all mean the same thing, is changed: shorter words have too many neighbours.
    """
    known = _vocabulary()
    keys = {w for m in moments() for w in m.keys}
    out = []
    for raw in re.findall(r"[a-z0-9]+", text.lower()):
        if len(raw) >= 6 and raw not in known and not (words(raw) & keys):
            close = sorted(w for w in known if _near(raw, w))
            if close and len({frozenset(words(w)) for w in close}) == 1:
                raw = close[0]
        out.append(raw)
    return " ".join(out)


def for_context(context: str) -> Moment | None:
    """The moment chosen for a journey phase or a page (registry "placements"): the first
    pick that is still current, so an expired video hands over to the next one."""
    for pick in registry().get("placements", {}).get(context, []):
        moment = _pick(pick)
        if moment and moment.current():
            return moment
    return None


def _pick(pick: dict[str, str]) -> Moment | None:
    mine = [m for m in moments() if m.slug == pick["video"]]
    if mine and mine[0].kind != "short" and seconds(pick["at"]) == 0:
        # A pick at 0:00 means the whole video, not its first chapter: it keeps no chapter's
        # question either. With it, the 22-minute "choose an organization" video said it
        # answered "Should I pick an organization that is new to GSoC?".
        return replace(mine[0], chapter=None, end=mine[-1].end, answers=())
    return next((m for m in mine if m.kind == "short" or m.at == seconds(pick["at"])), None)


def for_org(slug: str) -> tuple[Moment, str] | None:
    """The moment where a video shows this organization, with the words a link to it says."""
    pick = registry().get("orgs", {}).get(slug)
    moment = _pick(pick) if pick else None
    if not pick or not moment or not moment.current():
        return None
    return moment, pick["label"]


def _is_day(text: str) -> bool:
    # A real calendar day: "2027-02-30" matched a digits-only pattern and then raised from
    # date.fromisoformat on every `videos` call.
    try:
        return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", text)) and bool(date.fromisoformat(text))
    except ValueError:
        return False


def today() -> date:
    """Today, in one place so tests can move it."""
    return date.today()


def expired(entry: dict[str, Any]) -> bool:
    """Whether a video or chapter's "expires" date has passed."""
    on = entry.get("expires", {}).get("on")
    return bool(on) and today() >= date.fromisoformat(on)
