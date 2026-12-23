"""Write a page for each published video, and the videos index, into the site folder.

    python3 scripts/build_videos.py              # writes site/videos/ pages and adds them to site/sitemap.xml
    python3 scripts/build_videos.py --out DIR    # writes somewhere else (tests)

src/git_into_gsoc/data/videos.json lists the published videos; the `videos` command and
the MCP server read the same file. CONTRIBUTING.md ("Adding a video") says how to add one,
and scripts/add_video.py does most of it. Each long video's page pairs the player with its
chapters, written notes (site/videos/notes/), the transcript (site/videos/transcripts/) and
the guide page or tool to try after a chapter. A Short's page gives its answer in words and
the longer video that goes deeper. The player loads from YouTube only when the visitor
presses play (site/video.js), which is what docs/privacy.md promises. The Pages workflow
runs this after build_docs.py, and the pages it writes are not committed.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from html import escape
from pathlib import Path
from typing import Any

from build_docs import add_to_sitemap
from build_site import FOOT, PLAN_YEAR, PLAY_ICON, SITE_URL, _head, breadcrumbs, watch_link
from markdown_it import MarkdownIt

from git_into_gsoc.videos import check, clock, expired, search_tables, seconds

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "src" / "git_into_gsoc" / "data" / "videos.json"
SOURCE = ROOT / "site" / "videos"
TRANSCRIPT_LINE = re.compile(r"\*\*\[([\d:]+)\]\*\* (.+)")
TIME_LINK = re.compile(r'<a href="#t-(\d+)">')

# The guide's steps, in order, and the journey phases each one covers. The videos index
# groups its questions the same way, so a visitor meets the same path everywhere.
STEPS = (
    ("understand", "Understand GSoC", "docs/guide/01-understand-gsoc/", ("learn",)),
    ("choose", "Choose an organization", "docs/guide/04-find-organizations/", ("discover", "evaluate")),
    ("issue", "Find an issue and join in", "docs/guide/05-choose-an-issue/", ("orient", "find_issues", "community")),
    ("contribute", "Make your first contribution", "docs/guide/06-first-contribution/", ("contribute", "iterate")),
    ("proposal", "Write a proposal and get selected", "docs/guide/07-prepare-a-proposal/", ("proposal", "track")),
)  # fmt: skip
# Shown under the videos index's question box, so a visitor sees what it can answer.
EXAMPLES = (
    "is this issue already taken?",
    "how do mentors rank proposals?",
    "is AI allowed in GSoC 2027?",
)
# What a Short's page offers to do next, by its journey phase: one command (OWNER/REPO and
# the like are placeholders) and the guide section that explains it.
TRY_NOW = {
    "learn": ("See where the GSoC year stands and what to do in it.", f"git-into-gsoc program --year {PLAN_YEAR}", f"gsoc-{PLAN_YEAR}/"),
    "discover": ("Find three organizations that fit what you know and like.", "git-into-gsoc start", "start/"),
    "evaluate": ("Check whether a repository is active and merges newcomers' work.", "git-into-gsoc repo OWNER/REPO", "docs/guide/05-choose-an-issue/#will-a-newcomers-pr-land-here"),
    "orient": ("Find the contributing guide, setup steps and tests of a repository.", "git-into-gsoc orient OWNER/REPO", "docs/guide/05-choose-an-issue/#get-your-bearings-in-the-repository"),
    "community": ("Draft an introduction in your own words, from the organization's own channels.", 'git-into-gsoc draft intro --org "ORGANIZATION"', "docs/guide/05-choose-an-issue/#introduce-yourself-to-the-community"),
    "find_issues": ("Check whether an issue is free before you comment on it.", "git-into-gsoc issue OWNER/REPO#NUMBER", "docs/guide/05-choose-an-issue/#find-an-issue-that-is-actually-free"),
    "contribute": ("Check your pull request against the project's own rules before you ask for review.", "git-into-gsoc pr-check OWNER/REPO#NUMBER", "docs/guide/06-first-contribution/"),
    "iterate": ("See what to do next, with your tracked issues re-checked.", "git-into-gsoc next", "docs/guide/06-first-contribution/#see-it-through-review"),
    "proposal": ("Check a proposal draft against the checklist mentors use.", "git-into-gsoc proposal draft.md", "docs/guide/07-prepare-a-proposal/"),
    "track": ("Keep a weekly note of what you tried and learned.", 'git-into-gsoc log --done "WHAT YOU DID"', "docs/guide/08-track-progress/"),
}  # fmt: skip
KIND_GROUPS = {
    "story": "The story behind these lessons",
    "walkthrough": "More walkthroughs",
    "explainer": "More explainers",
    "update": "Program news",
    "conversation": "recess with Karan Anand, the podcast",
}
# The site speaks as the person in the videos; the CLI and MCP say the same in NOTE.
PAGE_NOTE = (
    "My experience as a contributor and mentor, not program rules: Google's pages decide those."
)
# A guest speaks for themselves, not as "my experience".
CONVERSATION_NOTE = (
    "Our experience as contributors and mentors, not program rules: Google's pages decide those."
)
KIND_WORDS = {
    "story": "A story",
    "walkthrough": "A walkthrough",
    "explainer": "An explainer",
    "update": "Program news",
    "conversation": "A conversation",
}


def load(registry: Path = REGISTRY, source: Path = SOURCE) -> dict[str, Any]:
    """The registry, checked, so a typo fails the build instead of shipping a broken page."""
    data: dict[str, Any] = json.loads(registry.read_text(encoding="utf-8"))
    check(data)
    for video in data["videos"]:
        for key in ("thumbnail", "transcript", "notes"):
            name = video.get(key)
            if not name or (key == "transcript" and video["kind"] == "short"):
                continue
            if not (source / name).is_file():
                raise ValueError(f"{video['slug']}: {key} file {name} is missing from {source}")
            if (
                key == "thumbnail"
                and video["kind"] != "short"
                and not (source / small(video)).is_file()
            ):
                raise ValueError(f"{video['slug']}: {small(video)} is missing from {source}")
            if key == "notes" and "TODO" in (source / name).read_text(encoding="utf-8"):
                raise ValueError(f"{video['slug']}: the notes still say TODO; write them first")
    return data


def small(video: dict[str, Any]) -> str:
    """The 640 pixel copy of a long video's thumbnail that lists use (add_video.py writes it)."""
    return video["thumbnail"].replace(".webp", "-640.webp")


def watch_url(video_id: str, at: int = 0, *, short: bool = False) -> str:
    if short:
        return f"https://www.youtube.com/shorts/{video_id}"
    return f"https://www.youtube.com/watch?v={video_id}" + (f"&t={at}s" if at else "")


def iso_duration(total: int) -> str:
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return "PT" + (f"{hours}H" if hours else "") + (f"{minutes}M" if minutes else "") + f"{secs}S"


def json_ld(data: dict[str, Any]) -> str:
    # Titles are typed by hand: an escaped "<" keeps a "</script>" in one inert.
    text = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    return f'<script type="application/ld+json">{text}</script>\n'


def page_url(video: dict[str, Any]) -> str:
    return f"{SITE_URL}videos/{video['slug']}/"


def video_object(video: dict[str, Any]) -> dict[str, Any]:
    """schema.org VideoObject with the fields Google's video results read.

    Each chapter is a Clip whose url carries ?t=, the query Google asks for, so search can
    link straight to a moment; site/video.js starts the player there.
    """
    data: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "VideoObject",
        "name": video["title"],
        "description": " ".join(video["summary"]) or video["description"],
        "thumbnailUrl": [
            f"{SITE_URL}videos/{video['thumbnail']}",
            f"https://i.ytimg.com/vi/{video['id']}/maxresdefault.jpg",
        ],
        "uploadDate": video["published"],
        "duration": iso_duration(video["seconds"]),
        "embedUrl": f"https://www.youtube.com/embed/{video['id']}",
        "contentUrl": watch_url(video["id"], short=video["kind"] == "short"),
        "inLanguage": "en",
        "creator": {
            "@type": "Person",
            "name": "Karan Anand",
            "url": "https://www.youtube.com/@KaranAnand",
        },
    }
    chapters = video.get("chapters", [])
    ends = [seconds(c["at"]) for c in chapters[1:]] + [video["seconds"]]
    if chapters:
        data["hasPart"] = [
            {
                "@type": "Clip",
                "name": chapter["title"],
                "startOffset": seconds(chapter["at"]),
                "endOffset": end,
                "url": f"{page_url(video)}?t={seconds(chapter['at'])}",
            }
            for chapter, end in zip(chapters, ends, strict=True)
        ]
    return data


def _day(stamp: str) -> str:
    at = datetime.fromisoformat(stamp)
    return f"{at.day} {at:%b %Y}"


def _minutes(total: int) -> str:
    if total < 90:
        return f"{total} s"
    hours, minutes = divmod(round(total / 60), 60)
    return f"{hours} h {minutes} min" if hours else f"{minutes} min"


def _size(video: dict[str, Any]) -> str:
    return 'width="360" height="640"' if video["kind"] == "short" else 'width="1280" height="720"'


def transcript_html(text: str, video_id: str) -> str:
    """The transcript file as sections: '## 0:36 Title' headings and '**[0:36]** text' lines."""
    out = []
    for block in text.split("\n\n"):
        block = block.strip()
        if block.startswith("## "):
            _, _, title = block[3:].partition(" ")
            out.append(f"<h3>{escape(title)}</h3>")
        elif match := TRANSCRIPT_LINE.fullmatch(block):
            stamp, words = match.groups()
            at = seconds(stamp)
            out.append(
                f'<p data-at="{at}"><a class="at" href="{escape(watch_url(video_id, at))}" data-seek="{at}" '
                f'data-out="video/transcript">{escape(stamp)}</a> {escape(words)}</p>'
            )
    return "\n".join(out)


def notes_html(text: str, video: dict[str, Any]) -> str:
    """A video's written notes. A time written [2:40](#t-160) becomes a link that starts the
    player there, or opens YouTube at that second without JavaScript; code gets a copy button."""
    # Notes may come from outside contributors: raw HTML in them is shown as text, not run.
    html = MarkdownIt("commonmark", {"html": False}).enable("table").render(text)
    html = TIME_LINK.sub(
        lambda m: (
            f'<a class="at" href="{escape(watch_url(video["id"], int(m[1])))}" '
            f'data-seek="{m[1]}" data-out="video/note">'
        ),
        html,
    )
    html = html.replace("<h2>", '<h2 class="notes-h">')
    # A long command scrolls sideways, and a keyboard can only scroll what it can focus.
    return re.sub(
        r"<pre><code([^>]*)>",
        r'<div class="code"><button type="button" class="copy" data-copy-code>copy</button>'
        r'<pre tabindex="0"><code\1>',
        html,
    ).replace("</code></pre>", "</code></pre></div>")


def player(video: dict[str, Any], thumb: str) -> str:
    """A link to the video on YouTube that site/video.js turns into the player on click.

    Without JavaScript, or if the embed fails, the visitor still reaches the video.
    """
    short = video["kind"] == "short"
    return (
        f'<div class="player{" vertical" if short else ""}" data-video="{escape(video["id"])}" data-title="{escape(video["title"])}">\n'
        # Plays are counted per long video (five today); Shorts share one name, as 300 would.
        f'  <a class="facade" href="{escape(watch_url(video["id"], short=short))}" data-out="video/play{"" if short else "/" + video["slug"]}">\n'
        f'    <img src="{escape(thumb)}" {_size(video)} alt="" fetchpriority="high">\n'
        '    <span class="play" aria-hidden="true"><svg viewBox="0 0 12 12"><path d="M3 2H4V3H5V4H6V5H7V7H6V8H5V9H4V10H3Z" transform="translate(1.5 0)"/></svg>'
        f"Play <small>{clock(video['seconds'])}</small></span>\n"
        f'    <span class="visually-hidden">Play {clock(video["seconds"])}: {escape(video["title"])}</span>\n'
        "  </a>\n</div>\n"
    )


def _crumbs(video: dict[str, Any]) -> str:
    return breadcrumbs(
        [
            ("git into gsoc", SITE_URL),
            ("Videos", f"{SITE_URL}videos/"),
            (video["title"], page_url(video)),
        ]
    )


def _channel_line(video: dict[str, Any], channel: dict[str, str]) -> str:
    """Under the player: the two ways to follow the channel. (docs/privacy.md says when the
    page asks YouTube for anything.)"""
    short = video["kind"] == "short"
    return (
        f'<p class="fine watch-links">'
        f'<a href="{escape(watch_url(video["id"], short=short))}" data-out="video/youtube">Watch on YouTube</a> '
        f'<a href="{escape(channel["url"])}?sub_confirmation=1" data-out="video/subscribe">Subscribe</a></p>\n'
    )


def notice(video: dict[str, Any], root: str) -> str:
    """Once a video's "expires" date has passed, what changed and where to look now."""
    if not expired(video):
        return ""
    stale = video["expires"]
    href = stale.get("href", "")
    link = ""
    if href:
        target = href if href.startswith("https://") else root + href
        link = f' <a href="{escape(target)}">Look here instead</a>.'
    return f'<p class="dated" role="note">{escape(stale["note"])}{link}</p>\n'


def shelf(shorts: list[dict[str, Any]], root: str, where: str, label: str = "") -> str:
    """Shorts as a row of posters that scrolls sideways; each plays over the page (short.js).

    Faces and the words on screen say "a minute of someone explaining", which a list of
    links did not, and 60 Shorts on one row cost no more height than 6. Posters load as
    they come into view.
    """
    here = "" if root == "../" else "../"
    items = "".join(
        f'<li><a href="{here}{s["slug"]}/" aria-haspopup="dialog" data-short="{s["id"]}" data-title="{escape(s["title"])}" '
        f'data-full="{_deeper(s, root)}" data-out="short/{where}">'
        f'<span class="poster"><img src="{root}videos/{escape(s["thumbnail"])}" width="360" height="640" alt="" loading="lazy">'
        f"<small>{clock(s['seconds'])}</small></span>"
        f'<span class="q">{escape(s["question"])}</span></a></li>'
        for s in shorts
    )
    name = f' aria-label="{escape(label)}"' if label else ""
    return f'<ul class="shelf"{name}>{items}</ul>'


def lesson_link(short: dict[str, Any], root: str, where: str, deeper: str = "") -> str:
    """A link to a Short that site/short.js plays over the page; its own page without JS."""
    deeper = deeper or (f"{root}videos/{short['slug']}/")
    return (
        f'<a class="lesson" href="{root}videos/{short["slug"]}/" aria-haspopup="dialog" '
        f'data-short="{short["id"]}" data-title="{escape(short["title"])}" data-full="{deeper}" '
        f'data-out="short/{where}">{PLAY_ICON}<span class="visually-hidden">Watch: </span>'
        f"{escape(short['label'])} <small>{clock(short['seconds'])}</small></a>"
    )


def _deeper(short: dict[str, Any], root: str) -> str:
    origin = short.get("from")
    if not origin:
        return f"{root}videos/{short['slug']}/"
    return f"{root}videos/{origin['video']}/?t={seconds(origin['at'])}"


def video_page(video: dict[str, Any], registry: dict[str, Any], transcript: str, notes: str) -> str:
    slug = video["slug"]
    path = f"videos/{slug}/"
    root = "../../"
    html = _head(
        video["title"],
        video["description"],
        root,
        path,
        image=f"https://i.ytimg.com/vi/{video['id']}/maxresdefault.jpg",
        kind="video.other",
    )
    html += _crumbs(video) + json_ld(video_object(video))
    rows = []
    linked: set[str] = set()  # each page linked once, at the first chapter about it
    for chapter in video["chapters"]:
        at = seconds(chapter["at"])
        step = chapter.get("try")
        # The start page and the organization list close every page already; a chapter
        # links only to the step it is specifically about.
        if step and (step["href"] in ("start/", "orgs/") or step["href"] in linked):
            step = None
        if step:
            linked.add(step["href"])
        action = (
            f'<a class="try" href="{root}{escape(step["href"])}" data-out="video/try">{escape(step["text"])}</a>'
            if step
            else ""
        )
        rows.append(
            f'<li data-at="{at}"><a class="at" href="{escape(watch_url(video["id"], at))}" data-seek="{at}" '
            f'data-out="video/chapter">{escape(chapter["at"])}<span class="visually-hidden"> {escape(chapter["title"])}</span></a>'
            f'<span class="name">{escape(chapter["title"])}</span>'
            f'<button type="button" class="share" data-share="{at}" aria-label="Copy a link to {escape(chapter["title"])}">link</button>'
            f"{action}</li>"
        )
    lead = "".join(f"<p>{escape(p)}</p>" for p in video["summary"])
    shorts = [
        v
        for v in registry["videos"]
        if v.get("from", {}).get("video") == slug and not expired(v) and not v.get("same_as")
    ]
    shorts.sort(key=lambda v: seconds(v["from"]["at"]))
    quick = ""
    if shorts:
        quick = f"""    <section class="quick" aria-labelledby="quick">
      <h2 id="quick">The same lessons as Shorts</h2>
      {shelf(shorts, root, "video")}
    </section>
"""
    transcript_block = (
        f"""    <section class="transcript-box" aria-labelledby="transcript">
      <details class="transcript">
        <summary><h2 id="transcript">Transcript</h2></summary>
        <p class="find" hidden><label>Find in the transcript <input type="search" data-find autocomplete="off"></label> <span class="found" aria-live="polite"></span></p>
{transcript_html(transcript, video["id"])}
      </details>
    </section>
"""
        if transcript
        else ""
    )
    html += f"""  <div class="wrap">
  <article class="doc video long">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="{root}">git into gsoc</a> / <a href="../">Videos</a></nav>
    <h1>{escape(video["title"])}</h1>
    {notice(video, root)}
    <p class="meta"><span>{_minutes(video["seconds"])}</span> <span>{KIND_WORDS[video["kind"]]} by <a href="{escape(registry["channel"]["url"])}">{escape(registry["channel"]["name"])}</a></span> <span>{_day(video["published"])}</span></p>
    <div class="stage">
      <div class="screen">
{player(video, root + "videos/" + video["thumbnail"])}{_channel_line(video, registry["channel"])}      <details class="chapters-box" open>
        <summary><h2 id="chapters">Chapters <small>{len(rows)}</small></h2></summary>
        <ol class="chapters">{"".join(rows)}</ol>
      </details>
      </div>
      <div class="video-body">
      <div class="lead">
        {lead}
      </div>
      <div class="notes">
{notes}
        <p class="ask-yt">A question this video did not answer? <a href="{escape(watch_url(video["id"]))}" data-out="video/comment">Ask it under the video on YouTube</a>.</p>
        {following(video, registry, root)}
        <p class="note">{CONVERSATION_NOTE if video["kind"] == "conversation" else PAGE_NOTE} <a href="https://summerofcode.withgoogle.com/rules">Program rules</a></p>
      </div>
{quick}{transcript_block}      </div>
    </div>
{up_next(video, registry, root)}  </article>
  </div>
<script src="{root}video.js" defer></script>
<script src="{root}short.js" defer></script>
"""
    return html + FOOT


def following(video: dict[str, Any], registry: dict[str, Any], root: str) -> str:
    """The next video on the start-here path, as a line under the notes; empty at its end."""
    slugs = {v["slug"]: v for v in registry["videos"]}
    path = [s for s in registry.get("start_here", []) if not expired(slugs[s])]
    if video["slug"] not in path or path.index(video["slug"]) + 1 >= len(path):
        return ""
    nxt = slugs[path[path.index(video["slug"]) + 1]]
    return (
        f'<p class="up"><span>Up next</span> <a href="{root}videos/{nxt["slug"]}/" data-out="video/next">'
        f"{escape(nxt['title'])}</a> <small>{_minutes(nxt['seconds'])}</small></p>"
    )


def up_next(video: dict[str, Any], registry: dict[str, Any], root: str) -> str:
    """The one step the site asks of everyone once they have watched."""
    return f"""    <aside class="next" aria-labelledby="next-title">
      <h2 id="next-title">Try it on your own interests</h2>
      <p>Answer four questions and get three organizations to try a first pull request with.</p>
      <p><a class="btn" href="{root}start/" data-out="video/start">git in</a> <a href="{root}orgs/">or browse every organization</a></p>
    </aside>
"""


def short_page(video: dict[str, Any], registry: dict[str, Any]) -> str:
    """A Short's page: the answer in words beside the vertical player, the spoken words in
    full, and the longer video that goes deeper on the same question."""
    slug = video["slug"]
    path = f"videos/{slug}/"
    root = "../../"
    slugs = {v["slug"]: v for v in registry["videos"]}
    # The question is what people type into a search box; the YouTube title stays in the
    # structured data and the player.
    html = _head(
        f"{video['question']} | GSoC Short",
        video["description"],
        root,
        path,
        image=f"https://i.ytimg.com/vi/{video['id']}/maxresdefault.jpg",
        kind="video.other",
    )
    html += _crumbs(video) + json_ld(video_object(video))
    answer = "".join(f"<p>{escape(p)}</p>" for p in video["summary"])
    origin = video.get("from")
    # A clip from the podcast is mostly or only the guest speaking.
    guest = bool(origin) and slugs[origin["video"]]["kind"] == "conversation"
    deeper = ""
    if origin:
        long = slugs[origin["video"]]
        chapter = next(c for c in long["chapters"] if c["at"] == origin["at"])
        deeper = (
            f'<p class="deeper"><span class="lede">The longer version</span><a href="../{escape(long["slug"])}/?t={seconds(origin["at"])}" data-out="short/deeper">'
            f"{escape(chapter['title'])}</a><small>from {escape(origin['at'])} in {escape(long['title'])}</small></p>"
        )
    official = video.get("official")
    rule = (
        f'<p class="note">Google\'s own page: <a href="{escape(official["href"])}">{escape(official["text"])}</a>.</p>'
        if official
        else ""
    )
    text, command, guide = TRY_NOW[video["phase"]]
    try_now = (
        f'<section class="try-now" aria-labelledby="try-now"><h2 id="try-now">Try it now</h2><p>{escape(text)}</p>'
        f'<div class="code"><button type="button" class="copy" data-copy-code>copy</button>'
        f'<pre tabindex="0"><code>{escape(command)}</code></pre></div>'
        f'<p class="fine"><a href="{root}{guide}" data-out="short/guide">How this step works</a> '
        f'<a href="{root}#install">Install the tool</a></p></section>'
    )
    spoken = "".join(f"<p>{escape(p)}</p>" for p in video.get("transcript", []))
    words = (
        f'<details class="said"><summary>{"What is said in it" if guest else "What I say in it"}</summary>{spoken}</details>'
        if spoken
        else ""
    )
    group = next(s for s in STEPS if video["phase"] in s[3])
    siblings = [
        v
        for v in registry["videos"]
        if v["kind"] == "short"
        and v["slug"] != slug
        and v["phase"] in group[3]
        and not v.get("same_as")
        and not expired(v)
    ]
    more = ""
    if siblings:
        picks = sorted(siblings, key=lambda v: v["published"], reverse=True)[:6]
        rows = shelf(picks, root, "short")
        more = (
            f'<section class="more" aria-labelledby="more"><h2 id="more">More short answers for this step</h2>'
            f"{rows}"
            f'<p><a href="../#{group[0]}">Every question on this step</a></p></section>'
        )
    html += f"""  <div class="wrap">
  <article class="doc video short">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="{root}">git into gsoc</a> / <a href="../">Videos</a> / <a href="../#{group[0]}">{escape(group[1])}</a></nav>
    <div class="short-page">
      <div class="head">
        <h1>{escape(video["question"])}</h1>
        {notice(video, root)}
        <p class="meta"><span>{clock(video["seconds"])}</span> <span>A Short by <a href="{escape(registry["channel"]["url"])}">{escape(registry["channel"]["name"])}</a></span> <span>{_day(video["published"])}</span></p>
      </div>
{player(video, root + "videos/" + video["thumbnail"])}      <div class="body">
        {answer}
        {rule}
        {deeper}
        {try_now}
        {words}
        {_channel_line(video, registry["channel"])}
      </div>
    </div>
    {more}
  </article>
  </div>
<script src="{root}video.js" defer></script>
<script src="{root}short.js" defer></script>
"""
    return html + FOOT


def search_index(registry: dict[str, Any]) -> list[dict[str, Any]]:
    """What the index page's question box searches: every chapter and every Short.

    The box ranks by shared words, as `git-into-gsoc videos` does, in site/video.js.
    """
    out = []
    # Newest first, the order find() breaks exact ties in, so both rank alike.
    for video in sorted(registry["videos"], key=lambda v: v["published"], reverse=True):
        if video.get("same_as") or expired(video):
            continue
        if video["kind"] == "short":
            out.append(
                {
                    "t": [video["title"], video["question"], video["label"]],
                    "n": video["label"],
                    "v": "Short",
                    "l": clock(video["seconds"]),
                    "u": f"{video['slug']}/",
                    "s": video["id"],
                }
            )
            continue
        chapters = video["chapters"]
        ends = [seconds(c["at"]) for c in chapters[1:]] + [video["seconds"]]
        for chapter, end in zip(chapters, ends, strict=True):
            at = seconds(chapter["at"])
            if expired(chapter):
                continue
            out.append(
                {
                    "t": [chapter["title"], *chapter.get("answers", [])],
                    "n": chapter["title"],
                    "v": video["title"],
                    "l": clock(end - at),
                    "u": f"{video['slug']}/" + (f"?t={at}" if at else ""),
                    "a": chapter["at"],
                }
            )
    return out


def index_page(registry: dict[str, Any]) -> str:
    channel = registry["channel"]
    slugs = {v["slug"]: v for v in registry["videos"]}
    root = "../"

    def card(video: dict[str, Any], number: int = 0) -> str:
        """One long video as a row: picture, title, length and kind, what it leaves you able to do."""
        slug = video["slug"]
        mark = f'<span class="n" aria-hidden="true">{number}</span>' if number else ""
        return (
            f'<li><a class="thumb" href="{slug}/" tabindex="-1" aria-hidden="true">'
            f'<img src="{escape(small(video))}" srcset="{escape(small(video))} 640w, {escape(video["thumbnail"])} 1280w" '
            f'sizes="(max-width: 640px) 120px, 280px" width="1280" height="720" alt="" loading="lazy"></a>'
            f'<div>{mark}<h3><a href="{slug}/">{escape(video["title"])}</a></h3>'
            f'<p class="meta"><span>{_minutes(video["seconds"])}</span> <span>{KIND_WORDS[video["kind"]]}</span></p>'
            f"<p>{escape(video['outcome'])}</p></div></li>"
        )

    path_rows = []
    total = 0
    path = [s for s in registry.get("start_here", []) if not expired(slugs[s])]
    for number, slug in enumerate(path, 1):
        video = slugs[slug]
        total += video["seconds"]
        path_rows.append(card(video, number))
    others = [
        v
        for v in sorted(registry["videos"], key=lambda v: v["published"], reverse=True)
        if v["kind"] != "short" and v["slug"] not in path and not expired(v)
    ]
    # Long videos off the path, grouped by kind, so podcasts or new walkthroughs get their own
    # heading once they exist and no empty heading shows before then.
    also = ""
    for kind, heading in KIND_GROUPS.items():
        mine = [v for v in others if v["kind"] == kind]
        if mine:
            also += f'<h3 class="also">{heading}</h3><ul class="video-path">{"".join(card(v) for v in mine)}</ul>'
    newest = max(
        (v for v in registry["videos"] if not expired(v) and not v.get("same_as")),
        key=lambda v: v["published"],
    )
    latest = (
        f'<p class="latest">Newest: <a href="{newest["slug"]}/">'
        f"{escape(newest['question'] if newest['kind'] == 'short' else newest['title'])}</a> "
        f"<small>{_day(newest['published'])}</small></p>"
    )
    groups = []
    for key, name, _guide, phases in STEPS:
        shorts = sorted(
            (
                v
                for v in registry["videos"]
                if v["kind"] == "short"
                and v["phase"] in phases
                and not v.get("same_as")
                and not expired(v)
            ),
            key=lambda v: v["published"],
            reverse=True,
        )
        if not shorts:
            continue
        rows = shelf(shorts, root, "videos", f"{name}: {len(shorts)} Shorts")
        groups.append(
            f'<section class="step-group" id="{key}" aria-labelledby="{key}-h"><h3 id="{key}-h">{escape(name)}</h3>'
            f"{rows}</section>"
        )
    jump = " ".join(
        f'<a href="#{k}">{escape(n)}</a>' for k, n, _, p in STEPS if f'id="{k}"' in "".join(groups)
    )
    # The word tables travel with the index, so the page ranks exactly as the CLI does.
    index = json.dumps(
        {**search_tables(), "items": search_index(registry)}, ensure_ascii=False
    ).replace("<", "\\u003c")
    tries = " ".join(f'<button type="button" data-try>{escape(q)}</button>' for q in EXAMPLES)
    count = sum(
        1
        for v in registry["videos"]
        if v["kind"] == "short" and not v.get("same_as") and not expired(v)
    )
    description = (
        "Videos on getting into Google Summer of Code, from a GSoC contributor and mentor: "
        "a start-here path, and short answers to the questions newcomers ask."
    )
    html = _head(
        "GSoC videos: where to start, and short answers | git into gsoc",
        description,
        root,
        "videos/",
    )
    html += breadcrumbs([("git into gsoc", SITE_URL), ("Videos", f"{SITE_URL}videos/")])
    html += f"""  <div class="wrap">
  <article class="doc videos">
    <div class="videos-top">
    <div class="videos-ask">
    <h1 class="pixel">videos</h1>
    <p class="intro">Each step of getting into Google Summer of Code, shown by <a href="{escape(channel["url"])}">{escape(channel["name"])}</a>, a GSoC contributor and mentor at stdlib. Every video has chapters and notes.</p>
    {latest}
    <form class="find-moment" role="search" hidden>
      <label for="ask">Ask a question</label>
      <div class="find-row"><span class="prompt" aria-hidden="true">&gt;</span><input id="ask" type="search" autocomplete="off" placeholder="type a question about GSoC"></div>

      <p class="visually-hidden" aria-live="polite" data-count></p>
      <ol class="answers"></ol>
      <p class="tries">Try {tries}</p>
    </form>
    </div>
    <script type="application/json" id="moments">{index}</script>
    <section class="start-here" aria-labelledby="start">
      <h2 id="start">Start here</h2>
      <p class="sub">In order, {_minutes(total)} in all.</p>
      <ol class="video-path">{"".join(path_rows)}</ol>
      {also}
    </section>
    </div>
    <section aria-labelledby="questions">
      <h2 id="questions">Short answers <small>{count}</small></h2>
      <p class="jump">{jump}</p>
      {"".join(groups)}
    </section>
    <p class="note">{PAGE_NOTE}</p>
    <p class="follow"><a href="{escape(channel["url"])}?sub_confirmation=1" data-out="video/subscribe">Subscribe on YouTube</a> for new walkthroughs.</p>
  </article>
  </div>
<script src="../video.js" defer></script>
<script src="../short.js" defer></script>
"""
    return html + FOOT


def build(out: Path, registry_path: Path = REGISTRY, source: Path = SOURCE) -> list[str]:
    """Write the videos pages under ``out`` and return their site paths."""
    registry = load(registry_path, source)
    target = out / "videos"
    target.mkdir(parents=True, exist_ok=True)
    paths = ["videos/"]
    for video in registry["videos"]:
        (target / video["slug"]).mkdir(exist_ok=True)
        if video["kind"] == "short":
            page = short_page(video, registry)
        else:
            transcript = (source / video["transcript"]).read_text(encoding="utf-8")
            notes = notes_html((source / video["notes"]).read_text(encoding="utf-8"), video)
            page = video_page(video, registry, transcript, notes)
        (target / video["slug"] / "index.html").write_text(page, encoding="utf-8")
        paths.append(f"videos/{video['slug']}/")
    (target / "index.html").write_text(index_page(registry), encoding="utf-8")
    if source.resolve() != target.resolve():
        for video in registry["videos"]:
            for name in {video["thumbnail"], small(video)}:
                if (source / name).is_file():
                    (target / name).write_bytes((source / name).read_bytes())
    refresh_home(out / "index.html")
    add_to_sitemap(out / "sitemap.xml", paths)
    return paths


def refresh_home(home: Path) -> None:
    """Rewrite the home page's video links (data-for) from the registry's current picks.

    The home page is hand-written HTML. Without this, a placement that expired or changed
    would leave the old link there until someone copied the new one in by hand.
    """
    if not home.is_file():
        return
    text = home.read_text(encoding="utf-8")
    fresh = re.sub(
        r'<a class="lesson" data-for="([a-z_]+)".*?</a>',
        lambda m: watch_link(m[1], "", "home"),
        text,
        flags=re.S,
    )
    if fresh != text:
        home.write_text(fresh, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write the video pages into the site folder.")
    parser.add_argument("--out", type=Path, default=ROOT / "site", help="site folder to write into")
    args = parser.parse_args(argv)
    paths = build(args.out)
    print(f"wrote {len(paths)} pages under {args.out / 'videos'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
