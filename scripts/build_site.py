"""Write the organization explorer and the start page into the site folder.

    python3 scripts/build_site.py              # writes site/orgs/, site/start/, site/sitemap.xml
    python3 scripts/build_site.py --out DIR    # writes somewhere else (tests)

The pages come from the same bundled snapshot the CLI reads offline
(``src/git_into_gsoc/data``), so a visitor sees what ``git-into-gsoc org`` would
show without installing anything. The Pages workflow runs this script, and the
output is not committed: it changes with every snapshot refresh. The build imports
the package: for the site address, and because the start page (``site/start/``) ships
the package's own ranker to the browser.
"""

from __future__ import annotations

import argparse
import json
import re
import zipfile
from collections import Counter
from datetime import UTC, datetime, timedelta, timezone
from html import escape
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit

from git_into_gsoc import videos
from git_into_gsoc.coach import GSOC_FAQ_URL, GSOC_LENGTH_URL, GSOC_RULES_URL
from git_into_gsoc.gsoc.names import core_key
from git_into_gsoc.gsoc.timeline import build_timeline, estimate_program, load_history
from git_into_gsoc.install.distribution import REPO_URL, SITE_URL
from git_into_gsoc.service import _COMMON_BEGINNER_LABELS

try:  # imported as scripts.build_site by the tests, run as a plain script by the deploy
    from scripts.start_page import answer, ideas_line, load_index, shell_quote
except ImportError:
    from start_page import answer, ideas_line, load_index, shell_quote

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "src" / "git_into_gsoc" / "data"
# Pinned so the page never changes under a visitor; bump both together after a run.
PYODIDE_URL = "https://cdn.jsdelivr.net/pyodide/v0.28.3/full/"
# Pure-Python wheels the package imports that Pyodide does not bundle (it bundles
# pydantic and platformdirs). Pinned to versions that work with its pydantic 2.10.
WHEELS = (
    "https://files.pythonhosted.org/packages/b4/46/93416fdae86d40879714f72956ac14df9c7b76f7d41a4d68aa9f71a0028b/pydantic_settings-2.7.1-py3-none-any.whl",
    "https://files.pythonhosted.org/packages/6a/3e/b68c118422ec867fa7ab88444e1274aa40681c606d59ac27de5a5588f082/python_dotenv-1.0.1-py3-none-any.whl",
)
# What the first visit downloads (Pyodide, pydantic, the package, the data), rounded up.
DOWNLOAD_MB = 8
# Page views only, so the project can tell whether anyone finds the site. GoatCounter sets no
# cookies and stores no IP address, which is what docs/privacy.md promises; keep it the one
# script shared with site/index.html, brand.html and 404.html (a test checks the four agree).
# These pages show commands to paste into a terminal, so the browser refuses a changed script.
# GoatCounter keeps each numbered file as it is: https://www.goatcounter.com/help/countjs-versions
ANALYTICS = '<script data-goatcounter="https://gitintogsoc.goatcounter.com/count" async src="https://gc.zgo.at/count.v5.js" crossorigin="anonymous" integrity="sha384-atnOLvQb9t+jTSipvd75X2yginT4PjVbqDdlJAmxMm+wYElFmeR6EmLP5bYeoRVQ"></script>'
# A slug becomes a folder name, so anything else from the data is refused.
SLUG = re.compile(r"[a-z0-9][a-z0-9-]*")
TECH_CHIPS = 10
# Search snippets cut off near 160 characters, so a longer description is trimmed here, not there.
DESCRIPTION_CHARS = 155
RELATED = 5
# The program year people are preparing for. Its page is the one that should already be
# indexed when searches for it start (January), so bump this when that year's program ends.
# docs/guide/01-understand-gsoc.md and 07-prepare-a-proposal.md link the page by its address.
PLAN_YEAR = 2027
PLAN_PATH = f"gsoc-{PLAN_YEAR}/"
CHANNEL_LABELS = {
    "mailingList": "Mailing list",
    "chat": "Chat",
    "email": "Email",
    "irc": "IRC",
    "forum": "Forum",
}


def load(data: Path = DATA) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    official = json.loads((data / "official_orgs.json").read_text("utf-8"))
    signals = json.loads((data / "org_signals.json").read_text("utf-8"))
    history = json.loads((data / "org_history.json").read_text("utf-8"))
    return official, signals, history


def _squash(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def history_for(name: str, history: dict[str, Any]) -> dict[int, int]:
    """Projects per year from the archive, matched by name since the archive has no slugs."""
    orgs = history.get("organizations") or {}
    entry = orgs.get(name)
    if entry is None:
        wanted = _squash(name)
        entry = next((v for k, v in orgs.items() if _squash(k) == wanted), None)
    if entry is None:
        # "Ceph" is "Ceph Foundation" in the archive: match without filler words, as the
        # CLI does, and let the record with more years win.
        same = [v for k, v in orgs.items() if core_key(k) == core_key(name)]
        entry = max(same, key=lambda v: len(v.get("years") or {}), default={})
    years = (entry or {}).get("years") or {}
    return {int(y): int(v.get("num_projects") or 0) for y, v in years.items() if str(y).isdigit()}


# The five steps to a proposal, in the words every page uses for them: the home page, the guide,
# the dates page. Three pages once counted ten, eight and five steps to the same place.
PATH = (
    ("Understand GSoC", "docs/guide/01-understand-gsoc/", "What it is, who can take part, and how applying works."),
    ("Find organizations", "docs/guide/04-find-organizations/", "Two or three communities whose work you would enjoy."),
    ("Pick a repository and an issue", "docs/guide/05-choose-an-issue/", "Say hello, then find one small task nobody has taken."),
    ("Make your first contribution", "docs/guide/06-first-contribution/", "One change you can explain line by line."),
    ("Prepare your proposal", "docs/guide/07-prepare-a-proposal/", "A plan built on that work and the feedback you got."),
)  # fmt: skip
NAV = (
    # A phone has room for the short word only.
    ("orgs/", '<span class="wide">organizations</span><span class="narrow">orgs</span>'),
    (PLAN_PATH, "dates"),
    ("docs/", "guide"),
    ("videos/", "videos"),
)


def nav(root: str, path: str) -> str:
    """The shared navigation; the page the visitor is on is marked for assistive tech.

    site/index.html and site/brand.html carry a copy, which a test compares with this.
    """

    def item(href: str, label: str, cls: str = "") -> str:
        current = ' aria-current="page"' if path == href or path.startswith(href) else ""
        return f'<li{cls}><a href="{root}{href}"{current}>{label}</a></li>'

    items = [item(href, label) for href, label in NAV]
    return "".join([*items, item("start/", "find my fit", ' class="cta"')])


def _head(
    title: str,
    description: str,
    root: str,
    path: str,
    *,
    image: str = f"{SITE_URL}brand/social/social-preview.png",
    kind: str = "website",
    before_counter: str = "",
) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="{escape(description)}">
<link rel="canonical" href="{SITE_URL}{path}">
<meta property="og:type" content="{kind}">
<meta property="og:site_name" content="git into gsoc">
<meta property="og:url" content="{SITE_URL}{path}">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(description)}">
<meta property="og:image" content="{escape(image)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#7A5AF8">
<link rel="icon" href="{root}brand/favicon/favicon.svg" type="image/svg+xml">
<link rel="icon" href="{root}brand/favicon/favicon-32.png" sizes="32x32" type="image/png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600;700&display=swap" onload="this.onload=null;this.rel='stylesheet'">
<noscript><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600;700&display=swap"></noscript>
<link rel="preload" href="{root}brand/font/GigPixel.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{root}brand/tokens.css">
<link rel="stylesheet" href="{root}styles.css">
<script>
  (function () {{
    document.documentElement.classList.add("js");
    var q = new URLSearchParams(location.search).get("theme");
    var t = q || (function () {{ try {{ return localStorage.getItem("gig-theme"); }} catch (e) {{ return null; }} }})();
    if (t === "light" || t === "dark") document.documentElement.setAttribute("data-theme", t);
  }})();
</script>
{before_counter}{ANALYTICS}
<script src="{root}track.js" defer></script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>

<header class="wrap">
  <nav class="nav" aria-label="Main">
    <a class="brand" href="{root}" aria-label="git into gsoc, home">
      <svg class="tile" viewBox="0 0 24 24" aria-hidden="true"><rect width="24" height="24" rx="4.5" fill="#15121E"/><g transform="translate(1,2)"><path d="M0 2H1V1H2V0H18V1H19V2H20V6H16V4H5V5H4V15H5V16H10V12H20V18H19V19H18V20H2V19H1V18H0Z" fill="#7A5AF8"/><path d="M18 7H21V11H18Z" fill="#C6F432"/></g></svg>
      <span class="name pixel">git into gsoc</span>
    </a>
    <ul class="nav-links">{nav(root, path)}</ul>
  </nav>
</header>

<main id="main">
"""


PLAY_ICON = '<svg viewBox="0 0 8 8" aria-hidden="true"><path d="M1 0H3V1H4V2H5V3H6V5H5V6H4V7H3V8H1Z"/></svg>'


def short_link(slug: str, root: str, where: str) -> str:
    """A link to one Short from src/git_into_gsoc/data/videos.json.

    site/short.js plays it over the page, so the visitor keeps their place. Without the
    script the link opens the Short's own page. ``where`` names the page in the click count
    (CONTRIBUTING.md, "Measuring the site").
    """
    video = next((v for v in videos.registry()["videos"] if v["slug"] == slug), None)
    if video is None or video["kind"] != "short":
        raise ValueError(f"no Short with slug {slug!r} in videos.json")
    origin = video.get("from")
    deeper = (
        f"{root}videos/{origin['video']}/?t={videos.seconds(origin['at'])}"
        if origin
        else f"{root}videos/{slug}/"
    )
    return (
        f'<a class="lesson" href="{root}videos/{slug}/" aria-haspopup="dialog" '
        f'data-short="{video["id"]}" data-title="{escape(video["title"])}" '
        f'data-full="{deeper}" data-out="short/{where}">{PLAY_ICON}'
        f'<span class="visually-hidden">Watch: </span>{escape(video["label"])} '
        f"<small>{videos.clock(video['seconds'])}</small></a>"
    )


def _label(moment: videos.Moment) -> str:
    # "Step 3: Check if the project is alive" reads as an action once its number is gone.
    if moment.chapter is None:
        # A whole video goes by its short site label, not its YouTube title.
        video = next(v for v in videos.registry()["videos"] if v["slug"] == moment.slug)
        return str(video.get("label") or moment.video)
    return re.sub(r"^(?:Step|Lesson) \d+: ", "", moment.chapter)


def org_video_card(slug: str) -> str:
    """For an organization a video shows, that video as a card under the description: the
    strongest match the site has, so it gets a picture, not a line in the sidebar."""
    found = videos.for_org(slug)
    if not found:
        return ""
    moment, label = found
    video = next(v for v in videos.registry()["videos"] if v["slug"] == moment.slug)
    href = f"../../videos/{moment.slug}/" + (f"?t={moment.at}" if moment.at else "")
    small = escape(video["thumbnail"].replace(".webp", "-640.webp"))
    return (
        f'<a class="org-video" href="{href}" aria-haspopup="dialog" data-clip="{moment.video_id}" '
        f'data-start="{moment.at}" data-title="{escape(moment.video)}" data-full="{href}" data-out="watch/org-card">'
        f'<img src="../../videos/{small}" width="640" height="360" alt="" loading="lazy">'
        f"<span><strong>{escape(label)}</strong><small>{escape(moment.video)}, "
        f"{'from ' + videos.clock(moment.at) + ', ' if moment.at else ''}{moment.minutes()}</small></span></a>"
    )


def watch_link(context: str, root: str, where: str) -> str:
    """The one video moment chosen for ``context`` (a journey phase or a page; videos.json
    "placements"), as a link that starts the video there. Empty when nothing is chosen.

    The home page carries copies of these links; build_videos.py rewrites them from here at
    every build, so a pick that expires or changes never leaves a stale link there.
    """
    moment = videos.for_context(context)
    if moment is None:
        return ""
    if moment.kind == "short":
        return short_link(moment.slug, root, where).replace(
            '<a class="lesson"', f'<a class="lesson" data-for="{context}"', 1
        )
    href = f"{root}videos/{moment.slug}/" + (f"?t={moment.at}" if moment.at else "")
    # site/short.js plays it over the page from that second; the link is the page without JS.
    # data-for lets build_videos.py refresh a hand-written copy when the pick changes.
    return (
        f'<a class="lesson" data-for="{context}" href="{href}" aria-haspopup="dialog" data-clip="{moment.video_id}" '
        f'data-start="{moment.at}" data-title="{escape(moment.video)}" data-full="{href}" '
        f'data-out="watch/{where}">{PLAY_ICON}'
        f'<span class="visually-hidden">Watch: </span>{escape(_label(moment))} '
        f"<small>{moment.minutes()}</small></a>"
    )


# Copied into site/index.html and site/brand.html, which a test compares with this.
FOOTER = (
    """<footer class="footer">
  <div class="wrap cols">
    <div>
      <p class="tagline pixel">git in.<span class="cursor" aria-hidden="true"></span></p>
      <p>git into gsoc is an independent, MIT-licensed project, not affiliated with or endorsed by Google. Google Summer of Code and GSoC are trademarks of Google LLC. Verify dates, organizations, and rules on the <a href="https://summerofcode.withgoogle.com">official program site</a> and follow each organization's <a href="https://developers.google.com/open-source/gsoc/resources/ai_guidance">AI policy</a>.</p>
    </div>
    <ul aria-label="Prepare">
      <li><a href="SITE/start/">Four questions</a></li>
      <li><a href="SITE/orgs/">All organizations</a></li>
      <li><a href="SITE/PLAN/">GSoC YEAR dates and rules</a></li>
      <li><a href="SITE/docs/">Beginner guide</a></li>
      <li><a href="SITE/videos/">Videos</a></li>
    </ul>
    <ul aria-label="The free tool">
      <li><a href="SITE/docs/guide/02-install/">Install the tool</a></li>
      <li><a href="SITE/docs/cli/">Command reference</a></li>
      <li><a href="SITE/docs/sources/">Sources and limitations</a></li>
      <li><a href="SITE/docs/privacy/">Privacy</a></li>
    </ul>
    <ul aria-label="This project">
      <li><a href="REPO/">GitHub</a></li>
      <li><a href="REPO/blob/main/CONTRIBUTING.md">Improve this project</a></li>
      <li><a href="REPO/issues/new?template=feedback.yml">Send feedback on GitHub</a></li>
      <li><a href="SITE/brand.html">Brand</a></li>
      <li><button class="theme-toggle" type="button" data-theme-toggle>Dark theme</button></li>
    </ul>
  </div>
</footer>
<script>
  (function () {
    var root = document.documentElement;
    var btn = document.querySelector("[data-theme-toggle]");
    function current() {
      var set = root.getAttribute("data-theme");
      if (set) return set;
      return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    }
    // Names what a press does, so it needs no pressed state beside it.
    function paint() { btn.textContent = current() === "dark" ? "Light theme" : "Dark theme"; }
    btn.addEventListener("click", function () {
      var next = current() === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      try { localStorage.setItem("gig-theme", next); } catch (e) {}
      paint();
    });
    paint();
  })();
</script>
""".replace("REPO", REPO_URL)
    .replace("SITE/PLAN/", f"SITE/{PLAN_PATH}")
    .replace("GSoC YEAR", f"GSoC {PLAN_YEAR}")
    .replace("SITE/", SITE_URL)
)
FOOT = f"</main>\n\n{FOOTER}"

FILTER_SCRIPT = """<script>
  (function () {
    var cards = Array.prototype.slice.call(document.querySelectorAll(".org-card"));
    var doors = {};
    Array.prototype.forEach.call(document.querySelectorAll(".door"), function (d) { doors[d.getAttribute("data-slug")] = d; });
    var note = document.querySelector("[data-wall-note]");
    var search = document.getElementById("org-search");
    var cats = Array.prototype.slice.call(document.querySelectorAll(".lane .cat"));
    var clear = document.getElementById("org-clear");
    var chips = Array.prototype.slice.call(document.querySelectorAll("[data-tech-chip]"));
    var count = document.getElementById("org-count");
    var total = cards.length;
    function apply() {
      var words = search.value.toLowerCase().split(/\\s+/).filter(Boolean);
      var on = cats.filter(function (c) { return c.getAttribute("aria-pressed") === "true"; })[0];
      var cat = on ? on.getAttribute("data-cat") : "";
      var tech = chips.filter(function (c) { return c.getAttribute("aria-pressed") === "true"; })
        .map(function (c) { return c.getAttribute("data-tech-chip"); });
      var shown = 0;
      cards.forEach(function (card) {
        var text = card.getAttribute("data-search");
        // "c" and "r" are languages, and every card has those letters somewhere.
        var ok = words.every(function (w) {
          return w.length > 1 ? text.indexOf(w) !== -1 : text.split(/[^a-z0-9+#]+/).indexOf(w) !== -1;
        })
          && (!cat || (card.getAttribute("data-categories").split("|")[0] || "Other") === cat)
          && tech.every(function (t) { return card.getAttribute("data-tech").split("|").indexOf(t) !== -1; });
        card.hidden = !ok;
        var door = doors[card.getAttribute("data-slug")];
        if (door) door.classList.toggle("off", !ok);
        if (ok) shown += 1;
      });
      // Nothing is said until something is filtered: the paragraph above gives the total.
      var used = words.length || cat || tech.length, typed = search.value.trim();
      count.textContent = !used ? "" : shown ? shown + " of " + total + " organizations" : words.length && !cat && !tech.length ? "Nothing matches \u201c" + typed + "\u201d. Try a language or a topic." : "No organization has all of these. Remove one.";
      count.parentNode.classList.toggle("none", !shown);
      clear.hidden = !used;
    }
    // A door names its organization while the pointer or focus is on it, and lights its card.
    Object.keys(doors).forEach(function (slug) {
      var d = doors[slug];
      var card = document.querySelector('.org-card[data-slug="' + slug + '"]');
      function on() {
        if (note) {
          // Built as text, never parsed as markup: the fact comes from the snapshot.
          var name = document.createElement("b");
          name.textContent = d.getAttribute("data-name");
          note.textContent = " " + d.getAttribute("data-fact");
          note.insertBefore(name, note.firstChild);
        }
        if (card) card.classList.add("lit");
      }
      function off() { if (note) note.textContent = note.getAttribute("data-idle"); if (card) card.classList.remove("lit"); }
      d.addEventListener("mouseenter", on); d.addEventListener("focus", on);
      d.addEventListener("mouseleave", off); d.addEventListener("blur", off);
    });
    search.addEventListener("input", apply);
    cats.forEach(function (c) {
      c.addEventListener("click", function () {
        var was = c.getAttribute("aria-pressed") === "true";
        cats.forEach(function (o) { o.setAttribute("aria-pressed", "false"); });
        c.setAttribute("aria-pressed", was ? "false" : "true");
        apply();
      });
    });
    clear.addEventListener("click", function () {
      search.value = "";
      cats.concat(chips).forEach(function (c) { c.setAttribute("aria-pressed", "false"); });
      apply();
    });
    chips.forEach(function (c) {
      c.addEventListener("click", function () {
        c.setAttribute("aria-pressed", c.getAttribute("aria-pressed") === "true" ? "false" : "true");
        apply();
      });
    });
    apply();
  })();
</script>
"""


def _link(url: str, text: str | None = None, out: str | None = None) -> str:
    """An anchor for a web address from the data; anything else (javascript:, mailto:) is shown as text.

    `out` names the click for site/track.js ("org-link/ideas"), so the dashboard can say
    which kind of link visitors follow off an organization page.
    """
    if url.startswith(("https://", "http://")):
        attr = f' data-out="{escape(out)}"' if out else ""
        return f'<a href="{escape(url)}"{attr}>{escape(text or url)}</a>'
    return escape(text or url)


def _labelled(value: str, label: str, out: str) -> str:
    """A web address as a link named by its label; anything else (an email address, an IRC
    channel) as "Label: value", so nothing a visitor needs to copy is hidden."""
    if value.startswith(("https://", "http://")):
        return _link(value, label, out)
    return f"{escape(label)}: {escape(value)}"


# The services an organization's "chat" address is most often on. Its own domain says nothing
# a visitor would recognize, so that stays "the chat".
_SERVICES = (
    ("discord", "on Discord"),
    ("matrix", "on Matrix"),
    ("gitter", "on Gitter"),
    ("slack", "on Slack"),
    ("zulip", "on Zulip"),
    ("mattermost", "on Mattermost"),
    ("t.me/", "on Telegram"),
    ("libera.chat", "on IRC"),
    ("groups.google.", "on the mailing list"),
    ("/discussions", "on GitHub Discussions"),
)
_FORUM = re.compile(r"//(?:www\.)?(?:forums?|discuss|discourse|community|talk|board|devtalk)\.")
# Listed as a chat or a mailing list, but nobody can be greeted there. The last is a
# placeholder in Google's 2026 list (Qubes OS): no such address exists.
_NOT_A_ROOM = re.compile(
    r"//(?:www\.)?(?:twitter\.com|x\.com|bsky\.app|forms\.gle|internal-team\.matrix\.instance)(?:/|$)"
)


def contact_place(kind: str, url: str) -> str:
    """Where an address leads, as the end of "Say hello ...": "on Discord", "in the forum"."""
    url = url.lower()
    for part, name in _SERVICES:
        if part in url:
            return name
    if urlsplit(url).hostname == "github.com":
        return "on GitHub"
    if _FORUM.search(url) or ".discourse.group" in url:
        return "in the forum"
    return "in the chat" if kind == "chat" or "//chat." in url else "on the mailing list"


def first_contact(channels: list[dict[str, str]]) -> dict[str, str] | None:
    """The public place to say hello: a chat before a mailing list, a real room before either."""
    rooms = [
        c
        for kind in ("chat", "mailingList")
        for c in channels
        if c["kind"] == kind
        and c["value"].startswith(("https://", "http://"))
        and not _NOT_A_ROOM.search(c["value"])
    ]
    # An issue tracker or a wiki page listed as "chat" is a last resort.
    rooms.sort(
        key=lambda c: (
            urlsplit(c["value"]).hostname == "github.com" and "/discussions" not in c["value"]
        )
    )
    if not rooms:
        return None
    return {"place": contact_place(rooms[0]["kind"], rooms[0]["value"]), "url": rooms[0]["value"]}


def _tech(org: dict[str, Any]) -> list[str]:
    """Its technology tags, with "c/c++" read as both: three filters asked one question."""
    tags: list[str] = []
    for tag in org.get("tech_tags") or []:
        tags += ["c", "c++"] if tag == "c/c++" else [str(tag)]
    return list(dict.fromkeys(tags))


def _for_beginners(signal: dict[str, Any]) -> list[str]:
    """The two things a beginner looks for in an organization, as filters beside its languages."""
    ideas, github = signal.get("ideas") or {}, signal.get("github") or {}
    easy = (ideas.get("difficulty") or {}).get("easy")
    return [
        name
        for name, has in (
            ("beginner issues", github.get("beginner_issues_year")),
            ("easy ideas", easy),
        )
        if has
    ]


# The archive's first year; an older organization's earlier years are not in it.
ARCHIVE_START = 2016


def years_strip(years: dict[int, int], year: int) -> str:
    """One door for each year since the archive starts: filled if the organization took part,
    hollow if it did not. Bars side by side hid the years an organization missed."""
    said = ", ".join(f"{y}: {n} project{'s' if n != 1 else ''}" for y, n in sorted(years.items()))
    doors = "".join(
        f'<i{"" if y in years else " class=off"} title="{y}'
        f'{f": {years[y]} projects" if y in years else ": not in GSoC"}"></i>'
        for y in range(ARCHIVE_START, year + 1)
    )
    return f'<span class="years" role="img" aria-label="Years in GSoC: {said}">{doors}</span>'


def beginner_issues_url(owners: list[str]) -> str:
    """GitHub's own search over an organization's accounts, which answers without signing in:
    open, unassigned, no linked pull request, one of the labels the tool looks for."""
    labels = ",".join(f'"{label}"' for label in _COMMON_BEGINNER_LABELS)
    who = " ".join(f"user:{owner}" for owner in owners)
    query = f"{who} is:issue is:open no:assignee -linked:pr label:{labels} sort:updated-desc"
    return f"https://github.com/search?type=issues&q={quote(query)}"


def _day_month(at: datetime) -> str:
    return f"{at.day}\N{NO-BREAK SPACE}{at:%B}"


def season_line(year: int, *, now: datetime | None = None) -> str:
    """Where the ``year`` program stands, for the home page: the next date that matters to
    someone who wants to apply. True on the day the page is built (it rebuilds daily)."""
    now = now or datetime.now(UTC)
    at = {m["name"]: _parse_at(m) for m in (load_history().get(year) or {}).get("milestones") or []}
    if not {"org_announce_public", "contributor_proposals_open", "proposal_deadline"} <= set(at):
        return f'<a href="{PLAN_PATH}">GSoC {year}: dates and rules</a>'
    named, opens, closes = (
        at["org_announce_public"],
        at["contributor_proposals_open"],
        at["proposal_deadline"],
    )
    if now < named:
        words = f"organizations are named on {_day_month(named)}, proposals close on {_day_month(closes)}."
    elif now < opens:
        words = f"the organizations are out. Proposals open on {_day_month(opens)}."
    elif now < closes:
        words = f"proposals are open until {_day_month(closes)}, {closes:%H:%M} UTC."
    else:
        words = "proposals are closed. You can still start contributing for next year."
    return f'GSoC {year}: {words} <a href="{PLAN_PATH}">Dates and rules</a>'


def next_list(year: int, *, now: datetime | None = None) -> str:
    """One sentence on the ``year`` list of organizations, true on the day the page is built."""
    program = load_history().get(year) or {}
    reveal = next(
        (m for m in program.get("milestones") or [] if m["name"] == "org_announce_public"), None
    )
    if reveal is None:
        return f"Google has not said when the {year} list comes out."
    at = _parse_at(reveal)
    if (now or datetime.now(UTC)) < at:
        return f'The {year} list comes out on <a href="ROOT{PLAN_PATH}">{_day_month(at)}</a>.'
    return f'Google has named <a href="{_official_list(year)}">the {year} organizations</a>.'


def breadcrumbs(crumbs: list[tuple[str, str]]) -> str:
    """BreadcrumbList markup, so search results can show the page's place in the site."""
    data = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "name": name, "item": url}
            for i, (name, url) in enumerate(crumbs, 1)
        ],
    }
    # Org names come from Google's list: an escaped "<" keeps a "</script>" in one inert.
    text = json.dumps(data).replace("<", "\\u003c")
    return f'<script type="application/ld+json">{text}</script>\n'


def org_description(
    name: str, tagline: str, ideas: dict[str, Any], years: dict[int, int], year: int
) -> str:
    """A search snippet that differs per organization: its numbers first, its tagline after."""
    facts = []
    count = int(ideas.get("count") or 0)
    if count:
        easy = int((ideas.get("difficulty") or {}).get("easy") or 0)
        facts.append(
            f"{count} project idea{'s' if count != 1 else ''}" + (f", {easy} easy" if easy else "")
        )
    if years:
        facts.append(f"{len(years)} year{'s' if len(years) != 1 else ''} of GSoC history")
    text = f"{name} in Google Summer of Code {year}: " + (", ".join(facts) + ". " if facts else "")
    text += tagline
    if len(text) <= DESCRIPTION_CHARS:
        return text.strip()
    return text[:DESCRIPTION_CHARS].rsplit(" ", 1)[0].rstrip(",;:.") + "..."


def related_orgs(
    orgs: list[dict[str, Any]], limit: int = RELATED
) -> dict[str, list[dict[str, Any]]]:
    """For each organization, the ones sharing its rarest technologies and topics.

    Rare tags count more: nearly every organization lists python, which says nothing."""
    tags = {o["slug"]: set(o.get("tech_tags") or []) | set(o.get("topic_tags") or []) for o in orgs}
    seen = Counter(t for ts in tags.values() for t in ts)
    out: dict[str, list[dict[str, Any]]] = {}
    for org in orgs:
        scored = sorted(
            (
                (
                    -sum(1 / seen[t] for t in tags[org["slug"]] & tags[o["slug"]]),
                    str(o["name"]).lower(),
                    o,
                )
                for o in orgs
                if o["slug"] != org["slug"] and tags[org["slug"]] & tags[o["slug"]]
            ),
            key=lambda row: row[:2],
        )
        out[org["slug"]] = [o for *_, o in scored[:limit]]
    return out


def description_html(description: str, keep: int = 320) -> str:
    """An organization's description; past about two sentences the rest folds away, so a
    1,000-character description no longer pushes its ideas below the first screen."""
    if len(description) <= keep:
        return f"<p>{escape(description)}</p>"
    ends = [m.end() for m in re.finditer(r"[.!?](?=\s)", description)]
    cut = next((e for e in ends[1:] if e >= 120), None) if len(ends) > 1 else None
    if cut is None or cut >= len(description) - 40:
        return f"<p>{escape(description)}</p>"
    rest = description[cut:].strip()
    return (
        f"<p>{escape(description[:cut])}</p>"
        f"<details><summary>Read more</summary><p>{escape(rest)}</p></details>"
    )


def _channels(org: dict[str, Any]) -> list[dict[str, str]]:
    return [
        {"kind": str(m.get("name") or ""), "value": str(m.get("value") or "")}
        for m in org.get("direct_comm_methods") or []
    ]


def start_here(
    org: dict[str, Any], github: dict[str, Any], year: int, *, has_ai_rules: bool
) -> str:
    """An organization page's three first moves, in the order Google's own advice gives them:
    its guide, a hello, then a small issue. The links are this organization's own."""
    guide = "../../docs/guide/05-choose-an-issue/"
    steps = []
    url = str(org.get("contributor_guidance_url") or "")
    # Google's list calls this field guidance: for some it is a guide, for some an application
    # page, and for a dozen it is an earlier year's.
    years = re.findall(r"20[12]\d", url)
    dated = f" (from {years[-1]})" if years and int(years[-1]) < year else ""
    rules = ' and <a href="#ai">its rules on AI</a>' if has_ai_rules else ""
    if url.startswith(("https://", "http://")):
        steps.append(
            f"Read {_link(url, 'its page for GSoC contributors', 'org-link/guide')}{dated}{rules}."
        )
    elif rules:
        steps.append('Read <a href="#ai">its rules on AI</a>.')
    channels = _channels(org)
    room = first_contact(channels)
    # An IRC channel or a list's address has no page to link, but it is still where to write.
    named = next((c for c in channels if c["kind"] in ("chat", "mailingList")), None)
    email = next((c["value"] for c in channels if c["kind"] == "email"), "")
    hello = f'<a href="{guide}#introduce-yourself-to-the-community">What to write</a>'
    if room:
        steps.append(
            f"{_link(room['url'], 'Say hello ' + room['place'], 'org-link/contact')}, before you "
            f"open a pull request. {hello}"
        )
    elif named and not named["value"].startswith("http"):
        steps.append(
            f"Say hello {contact_place(named['kind'], '')} ({escape(named['value'])}), before you "
            f"open a pull request. {hello}"
        )
    elif email:
        steps.append(
            f"It lists only an email address, {escape(email)}. Ask there where newcomers say hello "
            f"in public. {hello}"
        )
    else:
        steps.append(f"Say hello in public, before you open a pull request. {hello}")
    how = f"{guide}#find-an-issue-that-is-actually-free"
    owners = list(github.get("owners") or [])
    find = f'<a href="{how}">How to find one</a>'
    if owners:
        # Never "free": the search cannot see a claim made in the comments. Nor "none": the
        # snapshot counts one year and the common labels, and SymPy labels its own "Easy to Fix".
        steps.append(
            f"{_link(beginner_issues_url(owners), 'Look for open beginner issues', 'org-link/issues')}. "
            + (
                "Read the comments first, because someone may have taken it. "
                if github.get("beginner_issues_year")
                else "If it shows none, ask what a newcomer could work on: some projects use "
                "their own labels. "
            )
            + find
        )
    else:
        code = str(org.get("source_code") or "")
        where = (
            f" in {_link(code, 'its code', 'org-link/source')}" if code.startswith("http") else ""
        )
        steps.append(
            f"Find one small issue{where} that nobody has taken. Ask what a newcomer could work "
            f"on. {find}"
        )
    return f'<h2>Start here</h2>\n        <ol class="steps">{"".join(f"<li>{s}</li>" for s in steps)}</ol>'


def _count(value: object) -> int:
    """A count from the snapshot as a whole number, and 0 for anything that is not one."""
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


def org_facts(
    ideas: dict[str, Any], github: dict[str, Any], years: dict[int, int], year: int
) -> str:
    """What decides it, as a row of numbers. A fact the snapshot does not have is left out."""

    def fact(number: object, words: str, extra: str = "") -> str:
        # Escaped like every other value from the snapshot. This one was not, and a string
        # planted in "beginner_issues_year" reached the page as live markup (2027-01-02).
        return f"<li><b>{escape(str(number))}</b>{extra} <span>{escape(words)}</span></li>"

    # Every page is for an organization on the ``year`` list. Without that year in the archive,
    # the archive is behind the list, and a hollow door would say it is not taking part.
    until = year if year in years else year - 1
    span = until - ARCHIVE_START + 1
    facts = []
    if years:
        last = max(years)
        facts.append(
            fact(len(years), f"of the last {span} years in GSoC", years_strip(years, until))
        )
        facts.append(fact(years[last], f"project{'s' if years[last] != 1 else ''} in {last}"))
    else:
        facts.append(fact("New", "or listed under another name in Google's archive"))
    line = ideas_line(ideas, None)
    if line:
        number, _, words = line.partition(" ")
        facts.append(fact(number, words))
    issues = _count(github.get("beginner_issues_year"))
    if issues:
        facts.append(fact(issues, f"beginner issue{'s' if issues != 1 else ''} last year"))
    return f'<ul class="facts">{"".join(facts)}</ul>'


def _unit(value: str, unit: str) -> str:
    return f'{escape(value)}<span class="unit"> {unit}</span>' if value else ""


def ideas_section(ideas: dict[str, Any], fallback: str) -> str:
    """The project ideas as rows: title, size, difficulty."""
    listed = list(ideas.get("ideas") or [])
    sized, rated = any(i.get("s") for i in listed), any(i.get("d") for i in listed)

    def row(idea: dict[str, Any]) -> str:
        title = re.sub(r"^(?:Project|Idea)\s*\d+\s*[:.\-]\s*", "", str(idea.get("t") or ""))
        size, level = str(idea.get("s") or ""), str(idea.get("d") or "")
        # The unit shows where the columns have no heading over them, on a phone.
        cells = f'<span class="s">{_unit(size, "project")}</span>' if sized else ""
        # Easy is what a beginner looks down the column for.
        cells += (
            f'<span class="d{" easy" if level == "easy" else ""}">{_unit(level, "difficulty")}</span>'
            if rated
            else ""
        )
        return f"<li><span>{escape(title or 'Untitled idea')}</span>{cells}</li>"

    html = ""
    # the first ten, the rest folded: a 38-idea list was a wall of text beside an empty column
    shown, more = listed[:10], listed[10:]
    count, url = int(ideas.get("count") or 0), str(ideas.get("url") or fallback)
    if not listed:
        link = f" {_link(url, 'Open its ideas page', 'org-link/ideas')}" if url else ""
        return f"<p>We could not read them one by one.{link}</p>"
    full = f" {_link(url, 'Read them in full on its ideas page', 'org-link/ideas')}" if url else ""
    # Named once, above the columns: "large" and "hard" say nothing alone.
    names = '<span class="s">size</span>' if sized else ""
    names += '<span class="d">difficulty</span>' if rated else ""
    html += (
        '<p class="fine">Projects for the summer, which you apply for in your own words. '
        f"Your first contribution is much smaller.{full}</p>"
        f'<p class="ideas-head" aria-hidden="true"><span></span>{names}</p>'
        f'<ol class="ideas">{"".join(map(row, shown))}</ol>'
    )
    if more:
        html += (
            f"<details><summary>Show {len(more)} more</summary>"
            f'<ol class="ideas">{"".join(map(row, more))}</ol></details>'
        )
    if count > len(listed):
        html += f'<p class="fine">Its ideas page has {count - len(listed)} more.</p>'
    return html


def org_page(
    org: dict[str, Any],
    signal: dict[str, Any],
    years: dict[int, int],
    year: int,
    related: list[dict[str, Any]] = (),  # type: ignore[assignment]
    ideas_year: int | None = None,
) -> str:
    """One organization's page. ``ideas_year`` is the year its ideas were read, which stays
    behind ``year`` for a while after Google publishes a new list."""
    name = str(org["name"])
    tagline = str(org.get("tagline") or "")
    description = str(org.get("description") or "")
    ideas = signal.get("ideas") or {}
    github = signal.get("github") or {}
    quoted = escape(shell_quote(name), quote=False)

    links = [
        f"<li>{_labelled(str(url), label, f'org-link/{kind}')}</li>"
        for label, kind, url in (
            ("Website", "website", org.get("website_url")),
            ("Source code", "source", org.get("source_code")),
        )
        if url
    ]
    channels = _channels(org)
    steps = start_here(org, github, year, has_ai_rules=bool(ideas.get("ai")))
    for channel in channels:
        kind, value = channel["kind"], channel["value"]
        if value and escape(value) not in steps:  # named there already
            # "Chat" twice said nothing: SageMath lists Zulip and Twitter under that name.
            label = CHANNEL_LABELS.get(kind, kind.capitalize() or "Contact")
            if value.startswith(("https://", "http://")) and not _NOT_A_ROOM.search(value):
                place = contact_place(kind, value).removeprefix("on ").removeprefix("in ")
                label = place.removeprefix("the ")
                label = label[0].upper() + label[1:]
            links.append(f"<li>{_labelled(value, label, 'org-link/contact')}</li>")

    rules = [str(s) for s in ideas.get("ai") or []]
    ai_block = ""
    if rules:
        # Quoted so a maintainer can check what applicants are told about their rules.
        source = str(ideas.get("ai_url") or ideas.get("url") or "")
        ai_block = (
            '<h2 id="ai">Its rules on AI</h2>\n        <ul>'
            + "".join(f"<li>&ldquo;{escape(s)}&rdquo;</li>" for s in rules)
            + '</ul><p class="fine">'
            + (f"Quoted from {_link(source, 'its page', 'org-link/ai-policy')}. " if source else "")
            + "Rules change each year: read the current page before you use any AI tool.</p>"
        )

    made = []
    if tech := _tech(org):
        made.append(f"Built with {', '.join(tech)}.")
    if topics := org.get("topic_tags"):
        made.append(f"Topics: {', '.join(map(str, topics))}.")
    if github:
        repos = int(github.get("active_repos") or 0)
        ranked = sorted((github.get("languages") or {}).items(), key=lambda kv: -int(kv[1]))
        # the snapshot reads at most 100 repositories, so 100 means "100 or more"
        made.append(
            f"{'100 or more' if repos >= 100 else repos} active "
            f"repositor{'ies' if repos != 1 else 'y'} on GitHub"
            + (f", mostly {ranked[0][0]}" if ranked and int(ranked[0][1]) > 1 else "")
            + "."
        )

    meta = org_description(name, tagline, ideas, years, year)
    title = f"{name} GSoC {year}: " + (
        "project ideas and history" if ideas.get("count") else "profile and history"
    )
    path = f"orgs/{org['slug']}/"
    html = _head(title, meta, "../../", path)
    html += breadcrumbs(
        [
            ("git into gsoc", SITE_URL),
            ("Organizations", f"{SITE_URL}orgs/"),
            (name, f"{SITE_URL}{path}"),
        ]
    )
    similar = ""
    if related:
        items = "".join(
            f'<li><a href="../{escape(o["slug"])}/">{escape(str(o["name"]))}</a></li>'
            for o in related
        )
        similar = f'<h2>Similar organizations</h2>\n        <ul class="links">{items}</ul>'
    # SymPy's tagline is the first sentence of its description, word for word.
    repeats = description.lower().startswith(tagline.lower().rstrip(".")) if tagline else True
    lede_html = "" if repeats else f'<p class="lede">{escape(tagline)}</p>'
    # Said here because most people reach this page from a search, not from orgs/, which says it.
    status = f"On the GSoC {year} list"
    if year < PLAN_YEAR:
        status += f", which does not mean it is in GSoC {PLAN_YEAR}. "
        status += next_list(PLAN_YEAR).replace("ROOT", "../../")
    else:
        status += "."
    # An organization a video shows has that video under its description instead.
    watch = "" if videos.for_org(str(org["slug"])) else watch_link("org_page", "../../", "org")
    when = f" from {ideas_year}" if ideas_year and ideas.get("count") else ""
    html += f"""  <section class="section org" aria-labelledby="org-title">
    <div class="wrap">
      <header class="org-head">
        <p class="crumb"><a href="../">All organizations</a> / {escape(", ".join(org.get("categories") or []))}</p>
        <h1 id="org-title" class="org-name">{escape(name)}</h1>
        {lede_html}
        {org_facts(ideas, github, years, year)}
        <p class="fine">{status}</p>
      </header>
      <div class="org-grid">
      <div class="org-start">
        {steps}
        {watch}
        <ul class="links" aria-label="Its own pages">{"".join(links)}</ul>
      </div>
      <div class="org-main">
        {description_html(description)}
        <p class="made">{escape(" ".join(made))}</p>
        {org_video_card(str(org["slug"]))}
        <h2>Project ideas{when}</h2>
        {ideas_section(ideas, str(org.get("ideas_link") or ""))}
        {ai_block}
        {similar}
        <details class="in-terminal"><summary>Go deeper in a terminal</summary>
          <div class="term"><pre><code>git-into-gsoc org {quoted} <span class="nb">--shortlist</span>
git-into-gsoc repos {quoted}
git-into-gsoc issues <span class="nb">--org</span> {quoted}</code></pre></div>
          <p class="fine"><a href="../../docs/guide/02-install/">Install the free tool first</a></p>
        </details>
      </div>
      </div>
    </div>
  </section>
"""
    return html + '<script src="../../short.js" defer></script>\n' + FOOT


def _official_list(year: int) -> str:
    return f"https://summerofcode.withgoogle.com/programs/{year}/organizations"


def index_page(
    orgs: list[dict[str, Any]],
    signals: dict[str, Any],
    history: dict[str, Any],
    year: int,
    generated: str,
) -> str:
    starts = {str(org["slug"]): _for_beginners(signals.get(org["slug"]) or {}) for org in orgs}
    tech_counts = Counter(t for org in orgs for t in _tech(org))
    first_counts = Counter(t for tags in starts.values() for t in tags)
    chips = "".join(
        f'<button type="button" class="chip" data-tech-chip="{escape(t)}" aria-pressed="false">'
        f"{escape(t)} <small>{n}</small></button>"
        for t, n in [*first_counts.most_common(), *tech_counts.most_common(TECH_CHIPS)]
    )

    cards = []
    lanes: dict[str, list[tuple[int, str]]] = {}
    longest = max((len(history_for(str(o["name"]), history)) for o in orgs), default=1) or 1
    for org in orgs:
        slug = str(org["slug"])
        ideas = (signals.get(slug) or {}).get("ideas") or {}
        years = history_for(str(org["name"]), history)
        tech = _tech(org)
        facts = [", ".join(tech[:3])] if tech else []
        count = int(ideas.get("count") or 0)
        if count:
            easy = int((ideas.get("difficulty") or {}).get("easy") or 0)
            facts.append(
                f"{count} idea{'s' if count != 1 else ''}" + (f", {easy} easy" if easy else "")
            )
        else:
            facts.append("ideas on its own page")
        if years:
            facts.append(f"{len(years)} year{'s' if len(years) != 1 else ''}")
        search = " ".join(
            [
                str(org["name"]),
                str(org.get("tagline") or ""),
                *(org.get("tech_tags") or []),
                *(org.get("topic_tags") or []),
                *(org.get("categories") or []),
                *starts[slug],
            ]
        ).lower()
        cards.append(
            f'<li class="org-card" data-slug="{escape(slug)}" data-search="{escape(search)}" '
            f'data-categories="{escape("|".join(org.get("categories") or []))}" '
            f'data-tech="{escape("|".join([*tech, *starts[slug]]))}">'
            f'<h2><a href="{escape(slug)}/">{escape(str(org["name"]))}</a></h2>'
            f"<p>{escape(str(org.get('tagline') or ''))}</p>"
            f'<p class="facts">{escape(" · ".join(facts))}</p>'
            "</li>"
        )
        # One door per organization on the wall, in the lane of its first category. Each
        # door repeats a card's link, so the Tab key skips them: with 183 in the tab order
        # a keyboard visitor pressed Tab 222 times to reach the first card.
        lane = (org.get("categories") or ["Other"])[0]
        tenure = len(years) / longest
        fact = (
            f"{len(years)} year{'s' if len(years) != 1 else ''} in GSoC" if years else "first year"
        )
        if count:
            fact += f", {count} idea{'s' if count != 1 else ''}"
        lanes.setdefault(lane, []).append(
            (
                -len(years),
                f'<a class="door" href="{escape(slug)}/" tabindex="-1" style="--tenure: {tenure:.2f}" '
                f'data-slug="{escape(slug)}" data-name="{escape(str(org["name"]))}" '
                f'data-fact="{escape(fact)}" aria-label="{escape(str(org["name"]))}, {escape(fact)}"></a>',
            )
        )
    wall = "".join(
        f'<li class="lane"><button type="button" class="cat" data-cat="{escape(cat)}" aria-pressed="false">{escape(cat)} <small>{len(doors)}</small></button>'
        f'<span class="doors">{"".join(d for _, d in sorted(doors))}</span></li>'
        for cat, doors in sorted(lanes.items(), key=lambda kv: -len(kv[1]))
    )

    title = f"GSoC {year} organizations: find yours"
    description = (
        f"Every Google Summer of Code {year} mentoring organization, with its project ideas, "
        "difficulty, sizes, history, and channels. Filter by what you know. No install needed."
    )
    idle = "One door per organization. The stronger its color, the more years in GSoC."
    html = _head(title, description, "../", "orgs/")
    html += breadcrumbs([("git into gsoc", SITE_URL), ("Organizations", f"{SITE_URL}orgs/")])
    coming = "" if year >= PLAN_YEAR else " " + next_list(PLAN_YEAR).replace("ROOT", "../")
    html += f"""  <section class="section org-index" aria-labelledby="orgs-title">
    <div class="wrap explorer">
      <div class="section-head page-head">
        <h1 id="orgs-title" class="pixel">which door is yours?</h1>
        <p>All {len(cards)} organizations from the <a href="{_official_list(year)}">official GSoC {year} list</a>.{coming}{" Most return, but none is certain to." if "comes out" in coming else ""}</p>
      </div>
      <form class="filters" role="search" aria-label="Filter organizations" onsubmit="return false">
        <input id="org-search" type="search" aria-label="Search by name, language or topic" placeholder="name, language or topic" autocomplete="off">
        <div class="chips" role="group" aria-label="For beginners, and by language or tool">{chips}</div>
      </form>
      <div class="explorer-wall">
      <ul class="wall" aria-label="Organizations by category; choose a category to filter">{wall}</ul>
      <p class="wall-note" data-wall-note data-idle="{escape(idle)}">{escape(idle)}</p>
      </div>
      <p class="matched" aria-live="polite"><span id="org-count"></span> <button type="button" class="textual" id="org-clear" hidden>Clear</button></p>
      <ul class="orgs">{"".join(cards)}</ul>
      <p class="to-filters"><a href="#org-search">Search and filter</a></p>
    </div>
  </section>
"""
    return html + FOOT + FILTER_SCRIPT


WORKER_JS = """// Runs the real git_into_gsoc ranker in the browser, off the page's own thread.
// Pyodide (CPython built for the browser) loads once; every answer after that is
// a function call. Nothing typed on the page is sent anywhere.
importScripts("PYODIDE_URLpyodide.js");
var ready = (async function () {
  var py = await loadPyodide({ indexURL: "PYODIDE_URL" });
  await py.loadPackage(WHEEL_LIST);
  function get(name, read) {
    return fetch(name).then(function (r) {
      if (!r.ok) throw new Error(name + " failed to load (" + r.status + ")");
      return r[read]();
    });
  }
  var parts = await Promise.all([get("pkg.zip", "arrayBuffer"), get("orgs.json", "text"), get("page.py", "text")]);
  py.unpackArchive(parts[0], "zip");
  py.FS.writeFile("orgs.json", parts[1]);
  py.runPython(parts[2]);
  py.runPython("import json\\nINDEX = load_index(json.load(open('orgs.json')))");
  return py;
})();
ready.then(function () { self.postMessage({ ready: true }); },
           function (e) { self.postMessage({ failed: String(e) }); });
self.onmessage = async function (event) {
  try {
    var py = await ready;
    py.globals.set("ANSWERS_JSON", JSON.stringify(event.data));
    self.postMessage({ result: JSON.parse(py.runPython("answer_json(INDEX, ANSWERS_JSON)")) });
  } catch (e) {
    self.postMessage({ failed: String(e) });
  }
};
"""

# The home page's form sends its answer as ?know= when it is submitted before home.js has
# loaded. GoatCounter's script reads the address, query string included, and the next
# page's referrer would carry it too, while docs/privacy.md says nothing typed is sent.
# So the answer moves to the fragment, which browsers never send, before the counter runs.
KEEP_ANSWER_LOCAL = """<script>
  (function () {
    var query = new URLSearchParams(location.search), know = query.get("know");
    if (know === null) return;
    query.delete("know");
    var rest = query.toString();
    history.replaceState(null, "", location.pathname + (rest ? "?" + rest : "") + "#know=" + encodeURIComponent(know));
  })();
</script>
"""

START_SCRIPT = """<script>
  (function () {
    var form = document.getElementById("start-form");
    var status = document.getElementById("start-status");
    var out = document.getElementById("start-results");
    var page = out.closest(".start");
    var title = document.getElementById("start-title"), lede = document.getElementById("start-lede");
    var asking = [title.textContent, lede.textContent];
    var given = document.getElementById("start-given");
    var worker = null, ready = false, pending = false;
    // Runs the visitor started with the button and that have not answered yet. A run the
    // page starts itself, from saved answers, is not one of them and is never counted.
    var asked = 0;
    // A CDN that accepts the connection and then never answers gives no error, so the
    // page said "Loading the matcher" for ever. After half a minute the words change.
    // The load is left running: 8 MB on a slow phone can take longer and still arrive.
    var slow = 0, late = false;
    var SLOW = "This is taking longer than usual. You can keep waiting, reload the page, or run git-into-gsoc start in a terminal.";
    var COUNT = ["", "one", "two", "three"];
    var SLUG = /^[a-z0-9][a-z0-9-]*$/;
    var statusText = status.querySelector("[data-status-text]");
    var loading = status.querySelector("[data-loading]");
    function say(text, busy) { statusText.textContent = text; loading.hidden = !busy; loading.classList.toggle("on", !!busy); }
    function orgsLink(text) {
      var link = el("a", "", text);
      link.href = "../orgs/";
      return link;
    }
    // A question's number lights once it has an answer, so the visitor sees what is left.
    Array.prototype.forEach.call(form.querySelectorAll("[data-q]"), function (q) {
      function mark() {
        var filled = Array.prototype.some.call(q.querySelectorAll("input"), function (i) {
          return i.type === "radio" ? i.checked : i.value.trim() !== "";
        }) || q.querySelector("[data-topic][aria-pressed='true']");
        q.classList.toggle("answered", !!filled);
      }
      q.addEventListener("input", mark); q.addEventListener("change", mark); q.addEventListener("click", function () { setTimeout(mark, 0); });
    });
    function el(tag, cls, text) {
      var node = document.createElement(tag);
      if (cls) node.className = cls;
      if (text !== undefined) node.textContent = text;
      return node;
    }
    function boot() {
      if (worker) return;
      say("Getting ready (about DOWNLOAD_MB MB, the first time only).", true);
      worker = new Worker("worker.js");
      slow = setTimeout(function () { late = true; say(SLOW, true); }, 30000);
      worker.onmessage = function (event) {
        var data = event.data;
        if (data.ready) {
          ready = true; late = false;
          clearTimeout(slow);
          if (pending) say("Matching...", true);
          else if (!loading.hidden) say("");
          return;
        }
        if (data.failed) { fail(data.failed); return; }
        pending = false;
        render(data.result);
        announce(data.result.organizations.length);
        if (kept) { kept.result = data.result; store(); }
      };
      worker.onerror = function (event) { fail(event.message); };
    }
    // A matcher that failed is thrown away, so pressing the button again starts a new one.
    // It used to be kept: offline, or with the CDN blocked, every later press said "Still
    // loading the matcher" and nothing more happened.
    function fail(reason) {
      if (worker) worker.terminate();
      clearTimeout(slow);
      worker = null; ready = false; pending = false; asked = 0; late = false;
      // The reason is for whoever debugs it: visitors once got a Python traceback here, and
      // later a browser's "Failed to execute 'importScripts'".
      if (window.console) console.warn("matcher:", reason);
      say("That did not load. Check your connection and press the button to try again, or ");
      // The list of organizations works without the matcher.
      statusText.appendChild(orgsLink("browse all organizations"));
      statusText.appendChild(document.createTextNode("."));
    }
    // The status line is read aloud when it changes, and nothing else tells a screen
    // reader that results appeared further down the page.
    function announce(found) {
      say(found ? found + " organization" + (found === 1 ? " that fits" : "s that fit") + " you, listed below." : "No organizations matched those answers.");
      if (asked) {
        asked -= 1;
        // site/track.js counts this; a run with no results is a run that did not finish.
        if (found) form.dispatchEvent(new Event("gig-results"));
      }
    }
    // The last answers and their results stay in this tab (sessionStorage) and go nowhere
    // else. Before, a reload cleared all four answers, and coming back from an
    // organization page lost the results. The results are kept too, so they come back
    // at once: loading the matcher again took many seconds.
    var KEPT = "gig-start", kept = null;
    function store() { try { sessionStorage.setItem(KEPT, JSON.stringify(kept)); } catch (e) {} }
    function keep() {
      var level = form.querySelector("[name=experience]:checked");
      kept = {
        technologies: form.elements.technologies.value,
        interests: form.elements.interests.value,
        hours: form.elements.hours.value,
        experience: level ? level.value : "",
        topics: Array.prototype.map.call(form.querySelectorAll("[data-topic][aria-pressed='true']"), function (c) { return c.getAttribute("data-topic"); })
      };
      store();
    }
    function restore() {
      try { kept = JSON.parse(sessionStorage.getItem(KEPT)); } catch (e) {}
      if (!kept) return;
      ["technologies", "interests", "hours"].forEach(function (name) { form.elements[name].value = String(kept[name] || "").slice(0, 200); });
      Array.prototype.forEach.call(form.querySelectorAll("[name=experience]"), function (r) { r.checked = r.value === kept.experience; });
      Array.prototype.forEach.call(form.querySelectorAll("[data-topic]"), function (c) {
        c.setAttribute("aria-pressed", String((kept.topics || []).indexOf(c.getAttribute("data-topic")) !== -1));
      });
      try {
        render(kept.result);
        announce(kept.result.organizations.length);
      } catch (e) {
        // No results were kept (the page was left while the matcher loaded), or a newer
        // page cannot draw the kept ones: run the answers again.
        out.hidden = true;
        run(answers());
      }
    }
    function run(given) {
      boot();
      pending = true;
      say(ready ? "Matching..." : late ? SLOW : "Still getting ready. Your answers run as soon as it is done.", true);
      worker.postMessage(given);
    }
    function answers() {
      var chips = Array.prototype.slice.call(form.querySelectorAll("[data-topic][aria-pressed='true']"))
        .map(function (c) { return c.getAttribute("data-topic"); });
      var typed = form.elements.interests.value.trim();
      var level = form.querySelector("[name=experience]:checked");
      var hours = parseInt(form.elements.hours.value, 10);
      return {
        technologies: form.elements.technologies.value.trim(),
        interests: chips.concat(typed ? [typed] : []).join(", "),
        hours: hours >= 1 && hours <= 80 ? hours : null,
        experience: level ? level.value : null
      };
    }
    // A browser may break a line after any hyphen, and at phone width "--interests"
    // split into "--" and "interests"; each option and its value stay whole instead.
    function command_parts(code, command) {
      command.split(/ (?=--)/).forEach(function (part, j) {
        if (j) code.appendChild(document.createTextNode(" "));
        code.appendChild(el("span", "nb", part));
      });
    }
    // Once there are results the page is about them: the title says so, and the form folds to
    // one line with a way back. The whole form above the answer was a screen of a laptop.
    function show(found, fit, gaps) {
      var one = found === 1;
      page.classList.add("answered");
      title.textContent = fit === "partial" ? COUNT[found] + (one ? " place" : " places") + " to start" : COUNT[found] + " that fit" + (one ? "s" : "") + " you";
      lede.textContent = fit === "partial"
        ? (one ? "It is not a close match, only the nearest." : "None is a close match; these are the nearest.") + " Add a language or a topic to get closer."
        : one ? "Read what it makes first." : (gaps ? (one ? "It matches" : "They match") + " most of what you asked. What you would need to learn is on the card. " : fit ? (found === 2 ? "Both" : "All " + COUNT[found]) + " match what you asked. " : "") + "Start with the one whose work you would enjoy.";
      given.hidden = false;
      var topics = Array.prototype.map.call(form.querySelectorAll("[data-topic][aria-pressed='true']"), function (c) { return c.textContent; });
      var said = [form.elements.technologies.value, topics.join(", "), form.elements.interests.value, form.elements.hours.value && form.elements.hours.value + " hours a week"];
      var level = form.querySelector("[name=experience]:checked");
      if (level) said.push({ "new": "no merged pull request yet", some: "a few merged pull requests", experienced: "many merged pull requests" }[level.value]);
      given.querySelector("[data-given]").textContent = said.map(function (s) { return s.trim(); }).filter(Boolean).join(" · ");
    }
    function ask() {
      page.classList.remove("answered");
      title.textContent = asking[0]; lede.textContent = asking[1];
      given.hidden = out.hidden = true;
    }
    given.querySelector("button").addEventListener("click", function () { ask(); say(""); form.elements.technologies.focus(); });
    function render(result) {
      out.textContent = "";
      if (!result.organizations.length) {
        ask();
        out.hidden = false;
        var none = el("p", "", "Try a broader word, pick a topic above, or ");
        none.appendChild(orgsLink("browse all organizations"));
        none.appendChild(document.createTextNode("."));
        out.appendChild(none);
        return;
      }
      out.hidden = false;
      // A card that says "most of its ideas need C++" cannot stand under "all three match".
      show(result.organizations.length, result.shared_fit, result.organizations.some(function (org) {
        return org.caveats.some(function (text) { return text.indexOf("did not list") !== -1; });
      }));
      result.read_as.forEach(function (note) { out.appendChild(el("p", "fine", note)); });
      var list = el("ol", "matches");
      result.organizations.forEach(function (org) {
        var item = el("li");
        var head = el("h2", "", org.name);
        var linked = org.slug && SLUG.test(org.slug);
        if (org.fit && !result.shared_fit) {
          head.appendChild(document.createTextNode(" "));
          head.appendChild(el("span", "fit fit-" + org.fit, org.fit + " fit"));
        }
        item.appendChild(head);
        item.appendChild(el("p", "", org.description));
        var why = el("div", "why");
        why.appendChild(el("p", "", org.why.join(" · ")));
        if (org.ideas) why.appendChild(el("p", "", org.ideas));
        org.caveats.forEach(function (text) { why.appendChild(el("p", "", text)); });
        item.appendChild(why);
        if (linked) {
          var link = el("a", "btn ghost", "See " + org.name);
          link.href = "../orgs/" + org.slug + "/";
          link.setAttribute("data-out", "start/org");
          item.appendChild(link);
        }
        if (org.evidence.length) {
          var details = el("details");
          details.appendChild(el("summary", "", "Where this comes from"));
          var ul = el("ul");
          org.evidence.forEach(function (line) { ul.appendChild(el("li", "", line)); });
          details.appendChild(ul);
          item.appendChild(details);
        }
        list.appendChild(item);
      });
      out.appendChild(list);
      result.set_aside.forEach(function (org) {
        out.appendChild(el("p", "fine", "Left out: " + org.name + " says it will not take part this year (" + org.url + ")."));
      });
      out.appendChild(document.getElementById("start-next").content.cloneNode(true));
      if (result.organizations.length === 1) {
        out.querySelector(".watch").remove();
      }
      var advice = out.querySelector("[data-hours]");
      if (result.hours_advice) {
        advice.querySelector("b").textContent = result.hours_advice.lead;
        advice.querySelector("span").textContent = " " + result.hours_advice.rest + " ";
        // The one result field that becomes a link: only a web address may.
        var more = advice.querySelector("a");
        if (/^https:\\/\\//.test(result.hours_advice.url)) more.href = result.hours_advice.url;
        else more.remove();
      } else advice.remove();
      // The same answers for the terminal, then each next step as a comment and its command.
      var script = result.commands.slice();
      // A step's title holds an organization's name as Google lists it, and it is there to
      // be read, not run. zsh, the default shell on a Mac, does not treat "#" as a comment
      // at its prompt: a pasted title ran as a command named "#", its words were expanded
      // first, and an apostrophe ("St. Jude Children's Research Hospital") left the shell
      // waiting at "quote>". So a title is one line, and the stylesheet keeps ".term .c" out
      // of a selection, which keeps it out of what is copied.
      result.next_steps.forEach(function (step) {
        script.push("", "# " + String(step.title).replace(/\\s+/g, " "), step.command);
      });
      var code = out.querySelector("[data-commands]");
      script.forEach(function (line, i) {
        if (i) code.appendChild(document.createTextNode("\\n"));
        if (line && line.charAt(0) !== "#") command_parts(code, line);
        else if (line) code.appendChild(el("span", "c", line));
      });
      // No "smooth" here: the stylesheet scrolls smoothly unless the visitor asked for less motion.
      page.scrollIntoView({ block: "start" });
      // The button that had the focus is folded away; the title is where the answer starts.
      title.focus({ preventScroll: true });
    }
    form.addEventListener("focusin", boot, { once: true });
    form.addEventListener("pointerdown", boot, { once: true });
    // The home page asks question one and hands the answer over as #know= (the script in
    // this page's head turns a ?know= into that), so the matcher starts loading before
    // the visitor reads question two. A reload of a page that ran answers, or coming
    // back to it, brings them back with their results. A new visit in the same tab
    // starts empty: it used to open on the last visit's results.
    var known = new URLSearchParams(location.hash.slice(1)).get("know");
    if (known) {
      form.elements.technologies.value = known.slice(0, 200);
      boot();
      // Question one is answered, so the keyboard carries on at question two.
      form.querySelector("[data-topic]").focus({ preventScroll: true });
    } else if (history.state && history.state.ran) {
      restore();
    }
    Array.prototype.forEach.call(form.querySelectorAll("[data-q]"), function (q) { q.dispatchEvent(new Event("input")); });
    form.querySelectorAll("[data-topic]").forEach(function (chip) {
      chip.addEventListener("click", function () {
        chip.setAttribute("aria-pressed", chip.getAttribute("aria-pressed") === "true" ? "false" : "true");
      });
    });
    // Sent before this script runs, the form would put the answers in the address, where the
    // counter reads them. A disabled button also stops the Enter key.
    form.querySelector("[type=submit]").disabled = false;
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      var given = answers();
      if (!given.technologies && !given.interests) {
        say("Name at least one language or tool, or pick one topic.");
        return;
      }
      keep();
      // Marks this entry in the tab's history as one that ran answers, which is what a
      // reload or the back button checks. It also drops a used #know= from the address,
      // so coming back restores what was submitted, not the home page's first answer.
      history.replaceState({ ran: true }, "", location.pathname + location.search);
      asked += 1;
      form.dispatchEvent(new Event("gig-run"));
      run(given);
    });
  })();
</script>
"""


# A pull request is what the question asks about, so each answer is only how many. "new" and
# "experienced" are the tool's own words for them.
EXPERIENCE_ANSWERS = {
    "new": "Not yet",
    "some": "Yes, a few",
    "experienced": "Yes, many, or I maintain a project",
}


def start_page(year: int, generated: str, *, download_mb: int = DOWNLOAD_MB) -> str:
    """The page that asks what `start` asks and ranks with the same code, in the browser."""
    from git_into_gsoc.matching.profile import EXPERIENCE_LEVELS
    from git_into_gsoc.onboarding import TECH_EXAMPLES, TOPIC_CHOICES

    chips = "".join(
        f'<button type="button" class="chip" data-topic="{escape(key)}" aria-pressed="false">'
        f"{escape(label)}</button>"
        for key, label in TOPIC_CHOICES
    )
    levels = "".join(
        f'<label class="level"><input type="radio" name="experience" value="{level}"> '
        f"<span>{escape(EXPERIENCE_ANSWERS[level])}</span></label>"
        for level in EXPERIENCE_LEVELS
    )
    title = "Four questions, three GSoC organizations"
    description = (
        f"Answer what git-into-gsoc start asks and get three GSoC {year} organizations that "
        "fit you, with the evidence. Runs in your browser; nothing to install."
    )
    html = _head(title, description, "../", "start/", before_counter=KEEP_ANSWER_LOCAL)
    html += breadcrumbs([("git into gsoc", SITE_URL), ("Start", f"{SITE_URL}start/")])
    html += f"""  <section class="section start" aria-labelledby="start-title">
    <div class="wrap">
      <div class="section-head page-head">
        <h1 id="start-title" class="pixel" tabindex="-1">where would you fit?</h1>
        <p id="start-lede">Three organizations from the official GSoC {year} list, each with its reasons. Answer what you can. Your answers never leave this page.</p>
      </div>
      <p id="start-given" class="given" hidden><span data-given></span> <button type="button" class="textual">Change answers</button></p>
      <form id="start-form" class="filters questions" aria-label="Four questions">
        <div class="q" data-q>
          <span class="n" aria-hidden="true">01</span>
          <div>
            <label><span><span class="of">1 of 4. </span>Which languages and tools do you know?</span>
              <input name="technologies" type="text" placeholder="{escape(TECH_EXAMPLES)}" autocomplete="off" autocapitalize="none"></label>
          </div>
        </div>
        <div class="q" data-q>
          <span class="n" aria-hidden="true">02</span>
          <fieldset>
            <legend><span class="of">2 of 4. </span>What would you enjoy working on?</legend>
            <div class="chips">{chips}</div>
            <label class="visually-hidden" for="start-interests">Your own words</label>
            <input id="start-interests" name="interests" type="text" placeholder="anything else" autocomplete="off" autocapitalize="none">
          </fieldset>
        </div>
        <div class="q" data-q>
          <span class="n" aria-hidden="true">03</span>
          <div>
            <label><span><span class="of">3 of 4. </span>How many hours a week could you give your project, from May?</span>
              <input name="hours" class="few" type="number" min="1" max="80" inputmode="numeric" placeholder="10"></label>
          </div>
        </div>
        <div class="q" data-q>
          <span class="n" aria-hidden="true">04</span>
          <fieldset>
            <legend><span class="of">4 of 4. </span>Have you had a pull request merged in someone else's project?</legend>
            {levels}
          </fieldset>
        </div>
        <div class="q">
          <span class="n" aria-hidden="true"></span>
          <div class="actions">
            <button type="submit" class="go" disabled>Show organizations that fit me</button>
            <p id="start-status" class="fine" role="status" aria-live="polite"><span class="loading" aria-hidden="true" data-loading hidden><i></i><i></i><i></i><i></i></span><span data-status-text></span></p>
          </div>
        </div>
      </form>
      <noscript><p>This page needs JavaScript. Without it, run <code>git-into-gsoc start</code> in a terminal.</p></noscript>
      <div id="start-results" class="results" hidden></div>
      <template id="start-next">
        <p class="fine">Fit is about the work, never your chance of getting in. <a href="../docs/recommendations/#how-fit-is-decided">How the order is decided</a></p>
        <div class="after">
          <section>
            <h2>What to do next</h2>
            <ol class="steps">
              <li><b>Tonight, open one</b> and read two of its project ideas. Half an hour is enough.</li>
              <li><b>This week, say hello</b> to the one you like most. Read its page for contributors first, then write in its public channel. Simple English is fine. <a href="../docs/guide/05-choose-an-issue/#introduce-yourself-to-the-community" data-out="start/hello">What to write</a></li>
              <li><b>Then find one small task</b> nobody has taken, called an issue. You need a free GitHub account. <a href="../docs/guide/05-choose-an-issue/#find-an-issue-that-is-actually-free" data-out="start/issue">How to find one</a></li>
            </ol>
          </section>
          <div>
            <p data-hours><b></b><span></span><a href="">Google on project length</a></p>
            <p class="watch">Cannot choose between them? {watch_link("start_results", "../", "start")}</p>
            <details class="in-terminal"><summary>Continue in a terminal</summary>
              <div class="term"><pre><code data-commands></code></pre></div>
              <p class="fine"><a href="../docs/guide/02-install/">Install the free tool first</a></p>
            </details>
          </div>
        </div>
      </template>
    </div>
  </section>
"""
    return (
        html
        + '<script src="../short.js" defer></script>\n'
        + FOOT
        + START_SCRIPT.replace("DOWNLOAD_MB", str(download_mb))
    )


def start_data(official: dict[str, Any], signals: dict[str, Any]) -> dict[str, Any]:
    """Everything the page's ranker needs, built by the same code `orgs` uses.

    The organization records go through the client's own reader, as the benchmark
    script does, so the browser ranks the same `OrgSummary` objects the CLI ranks.
    """
    from git_into_gsoc.gsoc.client import GSoCClient

    client = GSoCClient()
    year = int(official.get("year") or 0)
    orgs = [client._from_official(raw, year) for raw in official.get("organizations") or []]
    return {
        "year": year,
        "orgs": [org.model_dump(mode="json") for org in orgs],
        "descriptions": dict(client._search_text),
        "signals": signals,
    }


def package_zip(path: Path, source: Path = ROOT / "src") -> list[str]:
    """Zip the package's Python files for the browser; return the names written."""
    names = sorted(
        str(p.relative_to(source))
        for p in (source / "git_into_gsoc").rglob("*")
        if p.is_file() and (p.suffix == ".py" or p.name == "py.typed")
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in names:
            archive.write(source / name, name)
    return names


def build_start(out: Path, official: dict[str, Any], signals: dict[str, Any]) -> None:
    start = out / "start"
    start.mkdir(parents=True, exist_ok=True)
    year = int(official.get("year") or 0)
    generated = str(official.get("generated") or "unknown date")
    (start / "index.html").write_text(start_page(year, generated), encoding="utf-8")
    wheels = json.dumps(["pydantic", "platformdirs", *WHEELS])
    worker = WORKER_JS.replace("PYODIDE_URL", PYODIDE_URL).replace("WHEEL_LIST", wheels)
    (start / "worker.js").write_text(worker, encoding="utf-8")
    (start / "page.py").write_text((ROOT / "scripts/start_page.py").read_text("utf-8"), "utf-8")
    (start / "orgs.json").write_text(
        json.dumps(start_data(official, signals), separators=(",", ":")), encoding="utf-8"
    )
    package_zip(start / "pkg.zip")


def _day(at: Any) -> str:
    return f"{at.day} {at:%b %Y}"


# Many contributors apply from India, which has one time zone and no summer time, so the page
# can say its hour without a script; everyone else's is filled in by the browser.
INDIA = timezone(timedelta(hours=5, minutes=30))


# Google's labels are the organizers' words ("Contributor Proposals Open"); these are a reader's.
PLAIN_DATES = {
    "org_announce_public": "Organizations announced",
    "contributor_proposals_open": "Proposals open",
    "proposal_deadline": "Proposals close",
    "project_announce_public": "Accepted projects announced",
    "project_work_start": "Coding starts",
    "program_end": "The program ends",
}


def _row_class(milestone: Any) -> str:
    if milestone.status == "past":
        return " class=past"
    return " class=last-call" if milestone.key == "proposal_deadline" else ""


def _deadline_note(at: datetime) -> str:
    """The proposal deadline to the minute. "30 Mar" in a UTC column reads as the whole day,
    but the form closes at 18:00 UTC."""
    india = at.astimezone(INDIA)
    return (
        f"<p><strong>Proposals close at {at:%H:%M} UTC on {_day(at)}.</strong> "
        f"That is {india:%H:%M} on {_day(india)} in India"
        f'<span data-local="{at:%Y-%m-%dT%H:%M:%SZ}" hidden>, and <b></b> where you are</span>. '
        "Submit days before, not hours.</p>"
    )


LOCAL_TIME_SCRIPT = """<script>
  (function () {
    var spot = document.querySelector("[data-local]");
    if (!spot) return;
    var at = new Date(spot.getAttribute("data-local"));
    // India's time is in the sentence already.
    if (at.getTimezoneOffset() === -330) return;
    spot.querySelector("b").textContent = at.toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
    spot.hidden = false;
  })();
</script>
"""


def plan_page(
    year: int,
    programs: dict[int, dict[str, Any]],
    orgs: list[dict[str, Any]],
    listed: int = 0,
) -> str:
    """The page for the program year people are preparing for, before and after Google
    publishes its dates. Dates come from the same code as the ``program`` command.
    ``listed`` is the year of the organization list this site shows."""
    official = year in programs
    program = programs.get(year) or estimate_program(year, programs) or {}
    # organization-side dates (their applications, ranking deadlines) are not a contributor's to act on
    org_side = (
        "Org Applications Open",
        "Org Application Deadline",
        "Org Notification Date",
        "Proposal Ranking Deadline",
        "Projects Announced to Orgs",
    )
    reveal = next(
        (m for m in build_timeline(program, official=official) if m.key == "org_announce_public"),
        None,
    )
    announced = ""
    if reveal and reveal.status == "past":
        # This site gets the new list a few days after Google publishes it.
        names = "../orgs/" if listed >= year else _official_list(year)
        announced = f'Google named the {year} organizations on {_day(reveal.at)}: <a href="{names}">see them</a>.'
    marks = [
        m
        for m in build_timeline(program, official=official)
        if m.project_size is None and m.label not in org_side
    ]
    # Google's milestones fall at a time of day; an estimate is only good to the day.
    shown = [m for m in marks if m.key != "prog_announce"]
    hours = {f"{m.at:%H:%M}" for m in shown}
    same_hour = shown[0].at if official and len(hours) == 1 else None
    rows = "".join(
        f"<tr{_row_class(m)}><td>{_day(m.at) if m.at.year != year else f'{m.at.day} {m.at:%b}'}"
        f"{f', {m.at:%H:%M} UTC' if official and not same_hour else ''}</td>"
        f"<td>{escape(PLAIN_DATES.get(m.key, m.label))}</td></tr>"
        for m in shown
    )
    hour_note = (
        f"Each at {same_hour:%H:%M} UTC, {same_hour.astimezone(INDIA):%H:%M} in India. "
        if same_hour
        else ""
    )
    closes = next(
        (m.at for m in marks if m.key == "proposal_deadline" and m.status != "past"), None
    )
    deadline = _deadline_note(closes) if official and closes else ""
    windows = sorted({m.window_days for m in marks if m.window_days})
    spread = (
        f"Each estimate is give or take {windows[0]} days"
        + (f" (up to {windows[-1]})" if len(windows) > 1 else "")
        + "."
        if windows and not official
        else ""
    )
    earlier = sorted(y for y in programs if y < year)
    last = (
        {m["name"]: _day(_parse_at(m)) for m in programs[earlier[-1]]["milestones"]}
        if earlier
        else {}
    )
    pattern = ""
    # Last year's dates only help while this year's are estimates.
    if (
        not official
        and earlier
        and {"org_announce_public", "contributor_proposals_open"} <= set(last)
    ):
        pattern = (
            f" In {earlier[-1]} the organizations were announced on {last['org_announce_public']} "
            f"and proposals opened on {last['contributor_proposals_open']}."
        )
    lede = (
        f"Proposals for {year} have closed."
        if official
        else "Google has not published the dates yet. The table projects the official "
        f"{earlier[-1] if earlier else 'previous'} dates forward one year, so treat every date as "
        f"an estimate.{pattern}"
    )
    timeline = "https://developers.google.com/open-source/gsoc/timeline"
    source = f'{"From" if official else "Check them against"} <a href="{timeline}">Google&#x27;s timeline</a>.'
    learn, find, pick, first, proposal = (f"../{href}" for _, href, _ in PATH)
    title = f"Google Summer of Code {year}: dates and how to prepare"
    description = (
        f"{'Official' if official else 'Estimated'} Google Summer of Code {year} dates, the rules "
        "that catch people out, and what to do before applications open."
    )
    path = PLAN_PATH
    html = _head(title, description, "../", path)
    html += breadcrumbs([("git into gsoc", SITE_URL), (f"GSoC {year}", f"{SITE_URL}{path}")])
    html += f"""  <div class="wrap">
  <article class="doc plan">
    <header class="plan-head">
    <h1 class="pixel">GSoC {year}: dates and how to prepare</h1>
    {deadline or f"<p>{escape(lede)}</p>"}
    </header>
    <section class="plan-dates">
    <h2>{"Dates" if official else "Estimated dates"}</h2>
    <table>
      <thead class="visually-hidden"><tr><th>Date</th><th>What happens</th></tr></thead>
      <tbody>{rows}</tbody>
    </table>
    <p class="fine">{hour_note}{escape(spread)} {source} {announced}</p>
    {_final_work_note(program, year) if official else ""}
    </section>
    <section class="plan-todo">
    <h2>{"What to do before then" if closes or not official else "How to prepare"}</h2>
    <ol class="steps">
      <li><a href="{learn}">Understand GSoC</a>: what it is and who can take part. {watch_link("learn", "../", "2027")}</li>
      <li><a href="{find}">Find organizations</a>: <a href="../start/">answer four questions</a>, or <a href="../orgs/">browse all {len(orgs)}</a>. {short_link("gsoc-choose-organizations", "../", "2027")}</li>
      <li><a href="{pick}">Pick a repository and an issue</a>. Read the organization's contributor guide and AI policy, then <a href="{pick}#introduce-yourself-to-the-community">say hello in its public channel</a>. Google says <a href="https://developers.google.com/open-source/gsoc/help/student-advice">never to send a pull request before you do</a>. If the guide says to wait until applications open, wait.</li>
      <li><a href="{first}">Make your first contribution</a>: one small pull request on an issue nobody has claimed.</li>
      <li><a href="{proposal}">Prepare your proposal</a> early, so mentors have time to answer.</li>
    </ol>
    </section>
    <section class="plan-rules">
    <h2>Rules that catch people out</h2>
    <ul>
      <li><strong>You can submit two proposals at most, and only one can be accepted.</strong> The two count across all organizations (<a href="{GSOC_RULES_URL}">program rules</a>). <a href="../docs/how-many-proposals/">What the rules say about proposals</a></li>
      <li><strong>There are <a href="https://developers.google.com/open-source/gsoc/help/student-advice">no extensions</a>, for any reason.</strong> You upload the proposal as a PDF, and you can edit it until the deadline (<a href="https://google.github.io/gsocguides/student/writing-a-proposal.html">Google's proposal guide</a>).</li>
      <li><strong>Check that you can take part.</strong> You must be:
        <ul>
          <li>18 or older when you register</li>
          <li>a student, or a beginner to open source</li>
          <li>eligible to work in the country you live in</li>
        </ul>
        You cannot:
        <ul>
          <li>have been accepted twice before, or have been a GSoC mentor or organization admin</li>
          <li>live in a country under a US embargo, or be from Russia, Belarus or the DNR or LNR regions</li>
          <li>work for Google, a GSoC organization or a company tied to either, as an employee, intern, contractor, officer or director</li>
          <li>be immediate family of a mentor or admin in the same organization, or live with one</li>
        </ul>
        (<a href="{GSOC_FAQ_URL}#eligibility">Google's FAQ</a>; the <a href="{GSOC_RULES_URL}">program rules</a> have the full list) <a href="../docs/who-can-apply/">Who can apply, rule by rule</a></li>
      <li><strong>The stipend depends on the project's size and the country you live in.</strong> <a href="https://developers.google.com/open-source/gsoc/help/student-stipends">Google's stipend page</a> has the amounts.</li>
      <li><strong>Pick a size you have the hours for.</strong> Projects take about 90, 175 or 350 hours. A 90-hour project runs 8 weeks, or 12 at most. The others run 12, or 22 at most. A longer one needs your mentor and the organization admin to agree (<a href="{GSOC_LENGTH_URL}">project length</a>).</li>
      <li><strong>Write the proposal yourself.</strong> Google says not to use AI for it, and many mentors reject one at once if you do. For code, each organization sets its own AI policy (<a href="{GSOC_FAQ_URL}#gsoc_contributor_applicants">Google's FAQ</a>).</li>
    </ul>
    </section>
  </article>
  </div>
<script src="../short.js" defer></script>
"""
    return html + FOOT + (LOCAL_TIME_SCRIPT if deadline else "")


# The last moment anyone can hand in final work, for a project with an approved longer
# schedule. Google's timeline page states it and the program API does not, so it is kept
# here by hand, one entry a year. 2027: "November 1 - 18:00 UTC Final date for all GSoC
# contributors to submit their final work product and final evaluation" (read 2027-01-02).
# Without an entry the page points to the timeline instead of naming a date.
LAST_SUBMISSION = {2027: datetime(2027, 11, 1, 18, tzinfo=UTC)}


def _final_work_note(program: dict[str, Any], year: int) -> str:
    """When a contributor's own work is due. The table's last row is the end of the whole
    program, and read alone it looks like the contributor's date: it is the day the program
    closes, nine days after the last moment a longer project can hand in work."""
    due = {
        m["project_size"]: _parse_at(m)
        for m in program["milestones"]
        if m["name"] == "final_submission_deadline" and m.get("project_size")
    }
    if not {"small", "large"} <= set(due):
        return ""
    last = LAST_SUBMISSION.get(year)
    timeline = "https://developers.google.com/open-source/gsoc/timeline"
    longer = (
        f'and <a href="{timeline}">no later than {_day(last)}</a>, {last:%H:%M} UTC.'
        if last
        else f'on the last date for final work in <a href="{timeline}">Google\'s timeline</a>.'
    )
    return (
        f'<p class="fine">Your final work is due earlier than the program ends: on '
        f"{_day(due['small'])} for a standard small project, and on {_day(due['large'])} for a "
        f"standard medium or large one. An approved longer project ends later, {longer}</p>"
    )


def _parse_at(milestone: dict[str, Any]) -> Any:
    return datetime.fromisoformat(str(milestone["datetime"]).replace("Z", "+00:00"))


def sitemap(slugs: list[str]) -> str:
    urls = [
        SITE_URL,
        f"{SITE_URL}brand.html",
        f"{SITE_URL}start/",
        f"{SITE_URL}{PLAN_PATH}",
        f"{SITE_URL}orgs/",
        *(f"{SITE_URL}orgs/{s}/" for s in slugs),
    ]
    body = "".join(f"<url><loc>{escape(u)}</loc></url>" for u in urls)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>\n'
    )


# The home page's example is one real answer of the matcher: these two answers, and the
# organization to show when it is among the three the matcher gives. The owner asked for
# stdlib, where he was a contributor and a mentor. What the card says about it (why it
# fits, how many ideas, where that was read) is the matcher's own output, redrawn at every
# build, so the card cannot fall behind the data or claim a fit the matcher does not find.
EXAMPLE = {"technologies": "javascript", "interests": "math"}
EXAMPLE_SAYS = "someone who knows JavaScript and likes math"
EXAMPLE_ORG = "stdlib"


def home_example(official: dict[str, Any], signals: dict[str, Any]) -> str:
    """The inside of the home page's example card, or "" when the matcher finds nothing.

    It shows ``EXAMPLE_ORG`` when that is one of the three answers, and the first answer
    otherwise: after a new year's list, the named organization may not be on it.
    """
    found = answer(load_index(start_data(official, signals)), **EXAMPLE)["organizations"]
    if not found:
        return ""
    org = next((o for o in found if o["slug"] == EXAMPLE_ORG), found[0])
    ideas = f"<p>{escape(org['ideas'])}</p>" if org.get("ideas") else ""
    evidence = "".join(f"\n            <li>{escape(line)}</li>" for line in org["evidence"])
    return f"""
        <figcaption>Example: {escape(EXAMPLE_SAYS)}</figcaption>
        <ul class="matches"><li>
          <h3>{escape(org["name"])}</h3>
          <p>{escape(org["description"])}</p>
          <div class="why"><p>{escape(" · ".join(org["why"]))}</p>{ideas}</div>
          <details open><summary>Where this comes from</summary><ul>{evidence}
          </ul></details>
        </li></ul>
      """


def refresh_home(home: Path, example: str = "") -> None:
    """Rewrite the parts of the home page that go out of date on their own: its line on
    the season, and its example of what the matcher answers.

    The home page is hand-written HTML, so the tracked file carries both as they were when
    someone last edited it, and every build puts in what is true that day.
    """
    if not home.is_file():
        return
    text = home.read_text(encoding="utf-8")
    fresh = re.sub(
        r'(<p class="season">).*?(</p>)', lambda m: m[1] + season_line(PLAN_YEAR) + m[2], text
    )
    if example:
        fresh = re.sub(
            r'(<figure class="example">).*?(</figure>)',
            lambda m: m[1] + example + m[2],
            fresh,
            flags=re.S,
        )
    if fresh != text:
        home.write_text(fresh, encoding="utf-8")


def build(out: Path, data: Path = DATA) -> list[str]:
    """Write the explorer under ``out`` and return the slugs written."""
    official, signals, history = load(data)
    year = int(official.get("year") or 0)
    generated = str(official.get("generated") or "unknown date")
    by_slug = signals.get("organizations") or {}
    ideas_year = int(signals.get("year") or year)
    orgs = sorted(
        (
            o
            for o in official.get("organizations") or []
            if SLUG.fullmatch(str(o.get("slug") or ""))
        ),
        key=lambda o: str(o["name"]).lower(),
    )
    orgs_dir = out / "orgs"
    orgs_dir.mkdir(parents=True, exist_ok=True)
    slugs = []
    similar = related_orgs(orgs)
    for org in orgs:
        slug = str(org["slug"])
        page = org_page(
            org,
            by_slug.get(slug) or {},
            history_for(str(org["name"]), history),
            year,
            similar[slug],
            ideas_year,
        )
        (orgs_dir / slug).mkdir(exist_ok=True)
        (orgs_dir / slug / "index.html").write_text(page, encoding="utf-8")
        slugs.append(slug)
    (orgs_dir / "index.html").write_text(
        index_page(orgs, by_slug, history, year, generated), encoding="utf-8"
    )
    (out / PLAN_PATH).mkdir(exist_ok=True)
    (out / PLAN_PATH / "index.html").write_text(
        plan_page(PLAN_YEAR, load_history(), orgs, listed=year), encoding="utf-8"
    )
    (out / "sitemap.xml").write_text(sitemap(slugs), encoding="utf-8")
    build_start(out, official, signals)
    refresh_home(out / "index.html", home_example(official, signals))
    return slugs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Write the organization explorer into the site folder."
    )
    parser.add_argument("--out", type=Path, default=ROOT / "site", help="site folder to write into")
    args = parser.parse_args(argv)
    slugs = build(args.out)
    print(f"wrote {len(slugs)} organization pages under {args.out / 'orgs'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
