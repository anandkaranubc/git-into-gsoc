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
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from typing import Any

from git_into_gsoc import videos
from git_into_gsoc.coach import GSOC_FAQ_URL, GSOC_LENGTH_URL, GSOC_RULES_URL
from git_into_gsoc.gsoc.names import core_key
from git_into_gsoc.gsoc.timeline import build_timeline, estimate_program, load_history
from git_into_gsoc.install.distribution import REPO_URL, SITE_URL

try:  # imported as scripts.build_site by the tests, run as a plain script by the deploy
    from scripts.start_page import shell_quote
except ImportError:
    from start_page import shell_quote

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
TECH_CHIPS = 18
# Search snippets cut off near 160 characters, so a longer description is trimmed here, not there.
DESCRIPTION_CHARS = 155
RELATED = 5
# The program year people are preparing for. Its page is the one that should already be
# indexed when searches for it start (January), so bump this when that year's program ends.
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


def ideas_line(ideas: dict[str, Any], year: int | None) -> str:
    """The same sentence the CLI's evidence uses, so both surfaces agree."""
    count = int(ideas.get("count") or 0)
    when = f"{year} " if year else ""
    if not count:
        return "Its ideas page could not be split into separate ideas; read it yourself."
    line = f"{count} idea{'s' if count != 1 else ''} on its {when}ideas page"
    difficulty = {k: int(v) for k, v in (ideas.get("difficulty") or {}).items()}
    stated = sum(difficulty.values())
    if stated:
        spread = ", ".join(
            f"{difficulty[d]} {d}" for d in ("easy", "medium", "hard") if difficulty.get(d)
        )
        line += f"; of the {stated} that state a difficulty: {spread}"
    sizes = {k: int(v) for k, v in (ideas.get("size") or {}).items()}
    if sizes:
        spread = ", ".join(f"{sizes[s]} {s}" for s in ("small", "medium", "large") if sizes.get(s))
        line += f". Sizes: {spread}"
    mentors = int(ideas.get("mentors") or 0)
    if mentors:
        line += f". {mentors} mentor{'s' if mentors != 1 else ''} named"
    return line + "."


NAV = (("start/", "git in"), ("orgs/", "organizations"), ("docs/", "guide"), ("videos/", "videos"))


def _nav(root: str, path: str) -> str:
    """The shared navigation; the page the visitor is on is marked for assistive tech."""
    items = []
    for href, label in NAV:
        current = ' aria-current="page"' if path == href or path.startswith(href) else ""
        cls = ' class="cta"' if href == "start/" else ""
        # The name must begin with the visible words, or voice control cannot say "click git in".
        name = (
            ' aria-label="git in: answer four questions in your browser"'
            if href == "start/"
            else ""
        )
        items.append(f'<li{cls}><a href="{root}{href}"{current}{name}>{label}</a></li>')
    # On a phone the videos stay in reach and github folds away: newcomers need the first more.
    items.append(f'<li class="optional"><a href="{REPO_URL}">github</a></li>')
    items.append(
        '<li class="tools"><button class="theme-toggle" type="button" data-theme-toggle aria-pressed="false">dark</button></li>'
    )
    # the call to action sits last, as on the home page
    items.append(items.pop(0))
    return "".join(items)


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
    <ul class="nav-links">{_nav(root, path)}</ul>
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


def org_watch_link(slug: str, root: str) -> str:
    """For an organization a video shows (videos.json "orgs"), the link to that moment."""
    found = videos.for_org(slug)
    if not found:
        return ""
    moment, label = found
    href = f"{root}videos/{moment.slug}/" + (f"?t={moment.at}" if moment.at else "")
    return (
        f'<a class="lesson" href="{href}" aria-haspopup="dialog" data-clip="{moment.video_id}" '
        f'data-start="{moment.at}" data-title="{escape(moment.video)}" data-full="{href}" '
        f'data-out="watch/org-shown">{PLAY_ICON}<span class="visually-hidden">Watch: </span>'
        f"{escape(label)} <small>{moment.minutes()}</small></a>"
    )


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


FOOT = (
    """</main>

<footer class="footer">
  <div class="wrap cols">
    <div>
      <p class="tagline pixel">git in.<span class="cursor" aria-hidden="true"></span></p>
      <p>git into gsoc is an independent, MIT-licensed project, not affiliated with or endorsed by Google. Google Summer of Code and GSoC are trademarks of Google LLC. Verify dates, organizations, and rules on the <a href="https://summerofcode.withgoogle.com">official program site</a> and follow each organization's <a href="https://developers.google.com/open-source/gsoc/resources/ai_guidance">AI policy</a>.</p>
    </div>
    <ul>
      <li><a href="SITE/start/">Four questions</a></li>
      <li><a href="SITE/orgs/">All organizations</a></li>
      <li><a href="SITE/PLAN/">GSoC YEAR: dates and how to prepare</a></li>
      <li><a href="SITE/docs/">Beginner guide</a></li>
      <li><a href="SITE/videos/">Videos</a></li>
      <li><a href="SITE/docs/cli/">Every command</a></li>
      <li><a href="SITE/docs/sources/">Sources and limitations</a></li>
      <li><a href="SITE/docs/privacy/">Privacy</a></li>
      <li><a href="REPO/">Source on GitHub</a></li>
      <li><a href="REPO/blob/main/CONTRIBUTING.md">Contribute</a></li>
      <li><a href="REPO/issues/new?template=feedback.yml">Tell us how it went</a> (a public GitHub issue)</li>
      <li><a href="SITE/brand.html">Brand and assets</a></li>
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
    function paint() {
      var dark = current() === "dark";
      btn.textContent = dark ? "light" : "dark";
      btn.setAttribute("aria-pressed", String(dark));
      btn.setAttribute("aria-label", dark ? "Switch to light theme" : "Switch to dark theme");
    }
    btn.addEventListener("click", function () {
      var next = current() === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      try { localStorage.setItem("gig-theme", next); } catch (e) {}
      paint();
    });
    paint();
    // On a phone the theme switch and "git in" stand in the row above the page links. They are
    // moved there in the page too, so the Tab key goes along each row in the order shown.
    var links = document.querySelector(".nav-links");
    var narrow = window.matchMedia("(max-width: 40em)");
    function order() {
      var ends = [links.querySelector(".tools"), links.querySelector(".cta")];
      if (narrow.matches) links.prepend(ends[0], ends[1]);
      else links.append(ends[0], ends[1]);
    }
    if (links && links.prepend) {
      order();
      if (narrow.addEventListener) narrow.addEventListener("change", order);
    }
  })();
</script>
""".replace("REPO", REPO_URL)
    .replace("SITE/PLAN/", f"SITE/{PLAN_PATH}")
    .replace("GSoC YEAR", f"GSoC {PLAN_YEAR}")
    .replace("SITE/", SITE_URL)
)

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
      count.textContent = shown === total ? "all " + total + " organizations" : shown === 0 ? "no organizations; try fewer filters" : shown + " of " + total + " organizations";
      clear.hidden = !(words.length || cat || tech.length);
    }
    // A door names its organization while the pointer or focus is on it, and lights its card.
    Object.keys(doors).forEach(function (slug) {
      var d = doors[slug];
      var card = document.querySelector('.org-card[data-slug="' + slug + '"]');
      function on() {
        if (note) note.innerHTML = "<b></b> " + d.getAttribute("data-fact");
        if (note) note.firstChild.textContent = d.getAttribute("data-name");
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


def _tags(values: list[str], label: str) -> str:
    if not values:
        return ""
    items = "".join(f"<li>{escape(v)}</li>" for v in values)
    return f'<ul class="clients" aria-label="{escape(label)}">{items}</ul>'


def _years_line(years: dict[int, int]) -> str:
    if not years:
        return "Not in the public archive yet (its first year, or listed under another name)."
    first, last = min(years), max(years)
    plural = "s" if len(years) != 1 else ""
    projects = "project" if years[last] == 1 else "projects"
    # The archive starts in 2016, so an older organization's first year here is not its first.
    return f"{len(years)} year{plural} in our archive, from {first}; {years[last]} {projects} in {last}."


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


# Google stopped indexing the guide pages in November 2026 while each had only 4 to 7
# links from the rest of the site; on every org page they get about 180 more.
def description_html(name: str, description: str, keep: int = 320) -> str:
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
        f'<details class="more-about"><summary>More about {escape(name)}</summary><p>{escape(rest)}</p></details>'
    )


def next_steps(slug: str) -> str:
    """An organization page's next steps. The first is a video: the moment that shows this
    organization when there is one, otherwise how to check any organization is active."""
    shown = org_watch_link(slug, "../../")
    # An organization with its own video has the card under its description instead.
    first = "" if shown else f"Before you pick it: {watch_link('org_page', '../../', 'org')}"
    return f"""<h2>Your next steps</h2>
          <ul class="links">
            {f"<li>{first}</li>" if first else ""}
            <li><a href="../../docs/guide/05-choose-an-issue/">Pick a free beginner issue</a></li>
            <li><a href="../../docs/guide/06-first-contribution/">Make your first contribution</a></li>
            <li><a href="../../docs/guide/07-prepare-a-proposal/">Write your proposal</a></li>
          </ul>"""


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

    links = []
    for label, kind, url in (
        ("Website", "website", org.get("website_url")),
        # The ideas block below already ends with a link to the same page.
        ("Ideas page", "ideas", None if ideas.get("url") else org.get("ideas_link")),
        ("Contributor guide", "guide", org.get("contributor_guidance_url")),
        ("Source code", "source", org.get("source_code")),
    ):
        if url:
            links.append(f"<li>{_labelled(str(url), label, f'org-link/{kind}')}</li>")
    for method in org.get("direct_comm_methods") or []:
        kind = str(method.get("name") or "")
        value = str(method.get("value") or "")
        if not value:
            continue
        label = CHANNEL_LABELS.get(kind, kind.capitalize() or "Contact")
        links.append(f"<li>{_labelled(value, label, 'org-link/contact')}</li>")

    def idea_item(idea: dict[str, Any]) -> str:
        tags = ""
        if idea.get("s"):
            tags += f' <span class="tag">{escape(str(idea["s"]))} project</span>'
        if idea.get("d"):
            tags += f' <span class="tag d">{escape(str(idea["d"]))}</span>'
        title = re.sub(r"^(?:Project|Idea)\s*\d+\s*[:.\-]\s*", "", str(idea.get("t") or ""))
        return "<li>" + escape(title or "Untitled idea") + tags + "</li>"

    all_ideas = list(ideas.get("ideas") or [])
    # the first ten, the rest folded: a 38-idea list was a wall of text beside an empty column
    shown, more = all_ideas[:10], all_ideas[10:]
    ideas_block = (
        f"<p>{escape(ideas_line(ideas, ideas_year or year))}</p>" if ideas.get("count") else ""
    )
    if shown:
        ideas_block += f'<ol class="ideas">{"".join(idea_item(i) for i in shown)}</ol>'
    if more:
        ideas_block += (
            f'<details class="more-ideas"><summary>{len(more)} more ideas</summary>'
            f'<ol class="ideas" start="11">{"".join(idea_item(i) for i in more)}</ol></details>'
        )
    if ideas.get("url"):
        ideas_block += (
            f"<p>{_link(str(ideas['url']), 'Read the ideas page', 'org-link/ideas')}. "
            "Use ideas to judge scope; never copy one into a proposal.</p>"
        )
    rules = [str(s) for s in ideas.get("ai") or []]
    if rules:
        # Quoted so a maintainer can check what applicants are told about their rules.
        source = str(ideas.get("ai_url") or ideas.get("url") or "")
        ideas_block += (
            "<h3>What its pages say about AI use</h3><ul>"
            + "".join(f"<li>&ldquo;{escape(s)}&rdquo;</li>" for s in rules)
            + "</ul><p>"
            + (f"Quoted from {_link(source, out='org-link/ai-policy')}. " if source else "")
            + "Rules change each year; read the organization's current page before you use any AI tool.</p>"
        )

    languages = github.get("languages") or {}
    if github:
        ranked = sorted(languages.items(), key=lambda kv: -int(kv[1]))[:6]
        lang = ", ".join(f"{escape(k)} ({v})" for k, v in ranked)
        repos = int(github.get("active_repos") or 0)
        # the snapshot reads at most 100 repositories, so 100 means "100 or more"
        count = (
            "100 or more repositories"
            if repos >= 100
            else f"{repos} repositor{'ies' if repos != 1 else 'y'}"
        )
        gh_block = (
            f"<h2>On GitHub</h2>\n          <p>{count} pushed to in the last year"
            + (f". Main languages, by repository count: {lang}" if lang else "")
            + ".</p>"
        )
    else:
        gh_block = ""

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
        similar = f'<h2>Similar organizations</h2>\n          <ul class="links">{items}</ul>'
    bars = ""
    if years:
        top = max(years.values()) or 1
        runs = ", ".join(f"{y}: {n}" for y, n in sorted(years.items()))
        bars = (
            f'<p class="years" role="img" aria-label="Projects per year: {runs}">'
            + "".join(
                f'<i data-n="{n}" style="height: {max(7, round(100 * n / top))}%" title="{y}: {n}"></i>'
                for y, n in sorted(years.items())
            )
            + "</p>"
        )
    # SymPy's tagline is the first sentence of its description, word for word.
    repeats = description.lower().startswith(tagline.lower().rstrip(".")) if tagline else True
    lede_html = "" if repeats else f'<p class="lede">{escape(tagline)}</p>'
    # Said here because most people reach this page from a search, not from orgs/, which says it.
    this_year = (
        f'<p class="fine">This is from the GSoC {year} list. It does not mean the organization is '
        f'in GSoC {PLAN_YEAR}: <a href="../../{PLAN_PATH}">see when that list comes out</a>.</p>'
        if year < PLAN_YEAR
        else ""
    )
    html += f"""  <section class="section org" aria-labelledby="org-title">
    <div class="wrap org-grid">
      <header class="org-head">
        <p class="crumb"><a href="../">All organizations</a> · GSoC {year} · {escape(", ".join(org.get("categories") or []))}</p>
        <h1 id="org-title" class="org-name">{escape(name)}</h1>
        {lede_html}
        {description_html(name, description)}
        {this_year}
        {org_video_card(str(org["slug"]))}
        {_tags(org.get("tech_tags") or [], "Technologies")}
        {_tags(org.get("topic_tags") or [], "Topics")}
      </header>
      <div class="org-ideas">
          <h2>Project ideas</h2>
          {ideas_block}
      </div>
      <aside class="org-side" aria-label="Links and next steps">
          <h2>Links and channels</h2>
          <ul class="links">{"".join(links) or "<li>None listed.</li>"}</ul>
          {next_steps(str(org["slug"]))}
          <div class="term">
            <div class="term-bar"><span>go deeper in your terminal</span></div>
<pre><code>git-into-gsoc org {quoted} <span class="nb">--shortlist</span>
git-into-gsoc repos {quoted}
git-into-gsoc issues <span class="nb">--org</span> {quoted}</code></pre>
<pre aria-label="Or ask your assistant"><span class="k">or ask your assistant:</span>
<span class="v">"Which {escape(name)} repositories merge
newcomers' pull requests, and which beginner
issues are still free?"</span></pre>
          </div>
          <p class="fine"><a href="../../#install">Install in two minutes</a>.</p>
      </aside>
      <div class="org-facts">
          <h2>History</h2>
          {bars}<p>{escape(_years_line(years))}</p>
          {gh_block}
          {similar}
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
    tech_counts = Counter(t for org in orgs for t in org.get("tech_tags") or [])
    chips = "".join(
        f'<button type="button" class="chip" data-tech-chip="{escape(t)}" aria-pressed="false">'
        f"{escape(t)} <small>{n}</small></button>"
        for t, n in tech_counts.most_common(TECH_CHIPS)
    )

    cards = []
    lanes: dict[str, list[tuple[int, str]]] = {}
    longest = max((len(history_for(str(o["name"]), history)) for o in orgs), default=1) or 1
    for org in orgs:
        slug = str(org["slug"])
        ideas = (signals.get(slug) or {}).get("ideas") or {}
        years = history_for(str(org["name"]), history)
        facts = []
        count = int(ideas.get("count") or 0)
        if count:
            facts.append(f"{count} idea{'s' if count != 1 else ''}")
            easy = int((ideas.get("difficulty") or {}).get("easy") or 0)
            if easy:
                facts.append(f"{easy} easy")
            small = int((ideas.get("size") or {}).get("small") or 0)
            if small:
                facts.append(f"{small} small")
        if years:
            facts.append(f"{len(years)} year{'s' if len(years) != 1 else ''} in GSoC")
        search = " ".join(
            [
                str(org["name"]),
                str(org.get("tagline") or ""),
                *(org.get("tech_tags") or []),
                *(org.get("topic_tags") or []),
                *(org.get("categories") or []),
            ]
        ).lower()
        cards.append(
            f'<li class="org-card" data-slug="{escape(slug)}" data-search="{escape(search)}" '
            f'data-categories="{escape("|".join(org.get("categories") or []))}" '
            f'data-tech="{escape("|".join(org.get("tech_tags") or []))}">'
            f'<h2><a href="{escape(slug)}/">{escape(str(org["name"]))}</a></h2>'
            f"<p>{escape(str(org.get('tagline') or ''))}</p>"
            f"{_tags((org.get('tech_tags') or [])[:5], 'Technologies')}"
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
    idle = "One door per organization. Brighter doors have taken part longer."
    html = _head(title, description, "../", "orgs/")
    html += breadcrumbs([("git into gsoc", SITE_URL), ("Organizations", f"{SITE_URL}orgs/")])
    html += f"""  <section class="section org-index" aria-labelledby="orgs-title">
    <div class="wrap explorer">
      <div class="explorer-find">
      <div class="section-head page-head">
        <h1 id="orgs-title" class="pixel">which door is yours?</h1>
        <p>Every GSoC {year} organization from the <a href="{_official_list(year)}">official list</a>. The {year + 1} list replaces it here once Google publishes it. Until then, this list is a good place to start: most organizations return, but none is certain to.</p>
      </div>
      <form class="filters" role="search" aria-label="Filter organizations" onsubmit="return false">
        <div class="row">
          <label>Search <input id="org-search" type="search" placeholder="name, language, topic" autocomplete="off"></label>
        </div>
        <div class="chips" aria-label="Technologies">{chips}</div>
        <p class="fine" aria-live="polite">Showing <span id="org-count">all {len(cards)} organizations</span>. <button type="button" class="clear" id="org-clear" hidden>Clear filters</button></p>
      </form>
      </div>
      <div class="explorer-wall">
      <ul class="wall" aria-label="Organizations by category; choose a category to filter">{wall}</ul>
      <p class="wall-note" data-wall-note data-idle="{escape(idle)}">{escape(idle)}</p>
      </div>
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
    var worker = null, ready = false, pending = false;
    // Runs the visitor started with the button and that have not answered yet. A run the
    // page starts itself, from saved answers, is not one of them and is never counted.
    var asked = 0;
    // A CDN that accepts the connection and then never answers gives no error, so the
    // page said "Loading the matcher" for ever. After half a minute the words change.
    // The load is left running: 8 MB on a slow phone can take longer and still arrive.
    var slow = 0, late = false;
    var SLOW = "This is taking longer than usual. You can keep waiting, reload the page, or run git-into-gsoc start in a terminal.";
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
      say("Loading the matcher (about DOWNLOAD_MB MB the first time; your browser keeps it).", true);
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
      // Only the last line of the reason, which names the error: a missing wheel once put
      // a 1,272-character Python traceback here, and a worker file that did not load
      // gave "(undefined)".
      var why = String(reason || "").trim().split("\\n").pop().slice(0, 160);
      say("The matcher could not load. Check your connection and press the button to try again, or run git-into-gsoc start in a terminal." + (why ? " (" + why + ")" : "") + " ");
      // A phone has no terminal: the list of organizations works without the matcher.
      statusText.appendChild(orgsLink("Browse all organizations"));
    }
    // The status line is read aloud when it changes, and nothing else tells a screen
    // reader that results appeared further down the page.
    function announce(found) {
      say(found ? found + " organization" + (found === 1 ? "" : "s") + " that fit you, listed below." : "No organizations matched those answers.");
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
      say(ready ? "Matching..." : late ? SLOW : "Still loading the matcher; your answers run as soon as it is ready.", true);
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
    function lines(parent, items, cls, mark) {
      items.forEach(function (text) { parent.appendChild(el("p", cls, mark + text)); });
    }
    function render(result) {
      out.textContent = "";
      out.hidden = false;
      if (!result.organizations.length) {
        var none = el("p", "", "No organizations matched those answers yet. Try broader words, or ");
        none.appendChild(orgsLink("browse them by topic"));
        none.appendChild(document.createTextNode("."));
        out.appendChild(none);
        return;
      }
      out.appendChild(el("h2", "pixel", "organizations that fit you"));
      result.read_as.forEach(function (note) { out.appendChild(el("p", "fine", note)); });
      if (result.shared_fit) {
        var same = el("p", "", result.shared_fit + " ");
        var how = el("a", "", "How the order is decided");
        how.href = "../docs/recommendations/#how-fit-is-decided";
        same.appendChild(how);
        out.appendChild(same);
      }
      var list = el("ol", "matches");
      result.organizations.forEach(function (org) {
        var item = el("li");
        var head = el("h3");
        if (org.slug && SLUG.test(org.slug)) {
          var link = el("a", "", org.name);
          link.href = "../orgs/" + org.slug + "/";
          head.appendChild(link);
        } else {
          head.appendChild(document.createTextNode(org.name));
        }
        if (org.fit && !result.shared_fit) {
          head.appendChild(document.createTextNode(" "));
          head.appendChild(el("span", "fit fit-" + org.fit, org.fit + " fit"));
        }
        item.appendChild(head);
        if (org.description) item.appendChild(el("p", "", org.description));
        if (org.why.length) item.appendChild(el("p", "why", org.why.join(" · ")));
        if (org.evidence.length) {
          var details = el("details");
          details.appendChild(el("summary", "", "Evidence"));
          var ul = el("ul");
          org.evidence.forEach(function (line) { ul.appendChild(el("li", "", line)); });
          details.appendChild(ul);
          item.appendChild(details);
        }
        lines(item, org.readiness, "tick", "\\u2713 ");
        lines(item, org.caveats, "warn", "! ");
        list.appendChild(item);
      });
      out.appendChild(list);
      result.set_aside.forEach(function (org) {
        out.appendChild(el("p", "fine", "Left out: " + org.name + " says it will not take part this year (" + org.url + ")."));
      });
      if (result.hours_note) {
        // The note ends with its source address; show it as a link, not raw text.
        var source = /\\s*Source: (https:\\/\\/\\S+)\\s*$/.exec(result.hours_note);
        var note = el("p", "warn", "! " + (source ? result.hours_note.slice(0, source.index) : result.hours_note) + " ");
        if (source) {
          var faq = el("a", "", "(GSoC FAQ)");
          faq.href = source[1];
          note.appendChild(faq);
        }
        out.appendChild(note);
      }
      var watch = document.getElementById("start-watch");
      if (watch) out.appendChild(watch.content.cloneNode(true));
      // One terminal block: the same answers, then each next step as a comment and its command.
      var term = el("div", "term");
      var bar = el("div", "term-bar");
      bar.appendChild(el("span", "", "keep going in your terminal"));
      term.appendChild(bar);
      // Not "lines": that name is already the helper that renders each card's reasons.
      var script = result.commands.slice();
      result.next_steps.forEach(function (step) { script.push("", "# " + step.title, step.command); });
      var pre = el("pre");
      // Comment and blank lines stay plain text so a long step title can still wrap.
      var code = el("code");
      script.forEach(function (line, i) {
        if (i) code.appendChild(document.createTextNode("\\n"));
        if (line && line.charAt(0) !== "#") command_parts(code, line);
        else code.appendChild(document.createTextNode(line));
      });
      pre.appendChild(code);
      term.appendChild(pre);
      var ask = el("pre");
      ask.setAttribute("aria-label", "Or ask your assistant");
      ask.appendChild(el("span", "k", "or ask your assistant:"));
      ask.appendChild(document.createTextNode("\\n"));
      ask.appendChild(el("span", "v", '"I know ' + (result.matched_on.skills.join(", ") || "a little programming") + ' and care about ' + (result.matched_on.interests.join(", ") || "open source") + '. Which GSoC organizations fit me, and which beginner issue should I try first?"'));
      term.appendChild(ask);
      out.appendChild(term);
      // No "smooth" here: the stylesheet scrolls smoothly unless the visitor asked for less motion.
      out.scrollIntoView({ block: "start" });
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


def start_page(year: int, generated: str, *, download_mb: int = DOWNLOAD_MB) -> str:
    """The page that asks what `start` asks and ranks with the same code, in the browser."""
    from git_into_gsoc.matching.profile import EXPERIENCE_HELP, EXPERIENCE_LEVELS
    from git_into_gsoc.onboarding import TECH_EXAMPLES, TOPIC_CHOICES

    chips = "".join(
        f'<button type="button" class="chip" data-topic="{escape(key)}" aria-pressed="false">'
        f"{escape(label)}</button>"
        for key, label in TOPIC_CHOICES
    )
    helps = dict(part.partition(": ")[::2] for part in EXPERIENCE_HELP.split("; "))
    levels = "".join(
        f'<label class="level"><input type="radio" name="experience" value="{level}"> '
        f"<span><b>{level}</b>: {escape(helps.get(level, ''))}</span></label>"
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
        <h1 id="start-title" class="pixel">where would you fit?</h1>
        <p>Four questions, then three organizations from the official GSoC {year} list, each with its reasons. Your answers never leave this page.</p>
      </div>
      <form id="start-form" class="filters questions" aria-label="Four questions">
        <div class="q" data-q>
          <span class="n" aria-hidden="true">01</span>
          <div>
            <label><span class="visually-hidden">1 of 4. </span>Languages and tools you know?
              <input name="technologies" type="text" placeholder="{escape(TECH_EXAMPLES)}" autocomplete="off" autocapitalize="none"></label>
          </div>
        </div>
        <div class="q" data-q>
          <span class="n" aria-hidden="true">02</span>
          <fieldset>
            <legend><span class="visually-hidden">2 of 4. </span>What would you enjoy working on? <span class="hint">Pick any.</span></legend>
            <div class="chips">{chips}</div>
            <label class="visually-hidden" for="start-interests">Your own words</label>
            <input id="start-interests" name="interests" type="text" placeholder="your own words, comma separated" autocomplete="off" autocapitalize="none">
          </fieldset>
        </div>
        <div class="q" data-q>
          <span class="n" aria-hidden="true">03</span>
          <div>
            <label><span class="visually-hidden">3 of 4. </span>About how many hours a week can you give?
              <input name="hours" type="number" min="1" max="80" inputmode="numeric" placeholder="for example 10"></label>
          </div>
        </div>
        <div class="q" data-q>
          <span class="n" aria-hidden="true">04</span>
          <fieldset>
            <legend><span class="visually-hidden">4 of 4. </span>Your open source experience? <span class="hint">Leave it blank if unsure.</span></legend>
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
      <template id="start-watch"><p class="watch">Not sure which one to keep? Say hello in all three and try a first issue in each, then choose. {watch_link("start_results", "../", "start")}</p></template>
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
    history: dict[str, Any],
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
    # Said in the tense that is true on the day the page is built (it rebuilds weekly).
    if reveal is None:
        announced = f"Google names the {year} organizations on the date above."
    elif reveal.status in {"upcoming", "today"}:  # "today" starts hours before the list is out
        announced = f"Google names the {year} organizations on {_day(reveal.at)}."
    else:
        # This site gets the new list a few days after Google publishes it.
        names = "../orgs/" if listed >= year else _official_list(year)
        announced = f'Google named the {year} organizations on {_day(reveal.at)}: <a href="{names}">see them</a>.'
    marks = [
        m
        for m in build_timeline(program, official=official)
        if m.project_size is None and m.label not in org_side
    ]
    # Google's milestones fall at a time of day; an estimate is only good to the day.
    rows = "".join(
        f"<tr><td>{escape(m.label)}</td><td>{_day(m.at)}{f', {m.at:%H:%M}' if official else ''}</td></tr>"
        for m in marks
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
        "Dates from Google's"
        if official
        else "Google has not published the dates yet. The table projects the official "
        f"{earlier[-1] if earlier else 'previous'} dates forward one year, so treat every date as "
        "an estimate and check Google's timeline page before you plan around one."
    )
    veterans = sorted(
        (
            (len(y), sum(y.values()), str(o["name"]), str(o["slug"]))
            for o in orgs
            if (y := history_for(str(o["name"]), history))
        ),
        key=lambda r: (-r[0], -r[1], r[2].lower()),
    )[:12]
    longest = "".join(
        f'<li><a href="../orgs/{escape(slug)}/">{escape(name)}</a></li>'
        for n, _, name, slug in veterans
    )
    title = f"Google Summer of Code {year}: dates and how to prepare"
    description = (
        f"{'Official' if official else 'Estimated'} Google Summer of Code {year} dates, what to do "
        f"before applications open, and {len(orgs)} organizations to start from."
    )
    path = PLAN_PATH
    html = _head(title, description, "../", path)
    html += breadcrumbs([("git into gsoc", SITE_URL), (f"GSoC {year}", f"{SITE_URL}{path}")])
    html += f"""  <div class="wrap">
  <article class="doc plan">
    <header class="plan-head">
    <h1>{escape(title)}</h1>
    <p>{escape(lede)}{escape(pattern)} {"" if official else "The source of truth is "}<a href="https://developers.google.com/open-source/gsoc/timeline">{"timeline page" if official else "Google's timeline page"}</a>{f' and <a href="https://summerofcode.withgoogle.com/programs/{year}">program site</a>' if official else ""}.</p>
    </header>
    <section class="plan-dates">
    <h2>{"Dates" if official else "Estimated dates"}</h2>
    <table>
      <thead><tr><th>Milestone</th><th>{"Date" if official else "Estimate"} (UTC)</th></tr></thead>
      <tbody>{rows}</tbody>
    </table>
    {f'<p class="fine">{escape(spread)}</p>' if spread else ""}
    {deadline}
    {_final_work_note(program) if official else ""}
    </section>
    <section class="plan-todo">
    <h2>How to prepare</h2>
    <ol>
      <li>Learn how the program works: <a href="../docs/guide/01-understand-gsoc/">what GSoC is and who can join</a>. {watch_link("learn", "../", "2027")}</li>
      <li>Pick two or three organizations. <a href="../start/">Answer four questions in your browser</a> or <a href="../orgs/">browse all {len(orgs)}</a>. {short_link("gsoc-choose-organizations", "../", "2027")}</li>
      <li>Read each organization's contributor guide and its AI policy, then <a href="../docs/guide/05-choose-an-issue/#introduce-yourself-to-the-community">say hello in its public channel</a>. Do this before you open a pull request: <a href="https://developers.google.com/open-source/gsoc/help/student-advice">Google's advice to applicants</a> says never to send one without contacting the organization first. Some organizations do not want messages months before applications open, so follow what the guide says about when.</li>
      <li>Land one small pull request on a beginner issue nobody has claimed (<a href="../docs/guide/05-choose-an-issue/">how</a>).</li>
      <li>Start your proposal early. <a href="../docs/guide/07-prepare-a-proposal/">The guide has a checklist</a>.</li>
    </ol>
    </section>
    <section class="plan-rules">
    <h2>Rules to know before you plan</h2>
    <ul>
      <li><strong>You can submit two proposals at most, and only one can be accepted.</strong> The two count across all organizations (<a href="{GSOC_RULES_URL}">program rules</a>).</li>
      <li><strong>There are <a href="https://developers.google.com/open-source/gsoc/help/student-advice">no extensions</a>, for any reason.</strong> You upload the proposal as a PDF, and you can edit it until the deadline (<a href="https://google.github.io/gsocguides/student/writing-a-proposal.html">Google's proposal guide</a>).</li>
      <li><strong>Check that you can take part.</strong> You must be 18 when you register, a student or a beginner to open source, and eligible to work in the country you live in. You cannot have been accepted twice before, or have been a GSoC mentor or organization admin (<a href="{GSOC_FAQ_URL}#eligibility">Google's FAQ</a>). You cannot live in a country under a US embargo, or in Russia or Belarus. You also cannot be close family of a mentor in the same organization. The <a href="{GSOC_RULES_URL}">program rules</a> have the full list.</li>
      <li><strong>Pick a size you have the hours for.</strong> Projects take about 90, 175 or 350 hours. A 90-hour project runs 8 weeks, or 12 at most. The others run 12, or 22 at most. A longer one needs your mentor and the organization admin to agree (<a href="{GSOC_LENGTH_URL}">project length</a>).</li>
      <li><strong>Write the proposal yourself.</strong> Google says not to use AI for it, and many mentors reject one at once if you do. For code, each organization sets its own AI policy (<a href="{GSOC_FAQ_URL}#gsoc_contributor_applicants">Google's FAQ</a>).</li>
    </ul>
    </section>
    <section class="plan-orgs">
    <h2>Organizations to look at first</h2>
    <p>These have taken part the longest, so their ideas, mentors and habits are the easiest to learn from. {announced}</p>
    <ul>{longest}</ul>
    </section>
  </article>
  </div>
<script src="../short.js" defer></script>
"""
    return html + FOOT + (LOCAL_TIME_SCRIPT if deadline else "")


def _final_work_note(program: dict[str, Any]) -> str:
    """When a contributor's own work is due. The table's last row is the end of the whole
    program, months later, and read alone it looks like the contributor's date."""
    due = {
        m["project_size"]: _parse_at(m)
        for m in program["milestones"]
        if m["name"] == "final_submission_deadline" and m.get("project_size")
    }
    if not {"small", "large"} <= set(due):
        return ""
    return (
        f'<p class="fine">Your final work is due earlier than the program ends: on '
        f"{_day(due['small'])} for a standard small project, and on {_day(due['large'])} for a "
        f"standard medium or large one. An approved longer project ends later.</p>"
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
        plan_page(PLAN_YEAR, load_history(), orgs, history, listed=year), encoding="utf-8"
    )
    (out / "sitemap.xml").write_text(sitemap(slugs), encoding="utf-8")
    build_start(out, official, signals)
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
