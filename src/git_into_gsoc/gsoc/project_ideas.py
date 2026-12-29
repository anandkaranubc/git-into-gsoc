"""Structured project ideas from an organization's GSoC ideas page.

Ideas pages come in a handful of shapes: one heading per idea with labelled
lines ("Difficulty: Medium"), bullet labels under a heading, HTML with bold
labels, published Google Docs, and umbrella index pages that only link to
sub-project pages. This module turns any of them into a list of
`ProjectIdea` records with a confidence flag, or reports honestly that the
page is an index or unstructured. No field is ever guessed: a missing label
stays empty.
"""

from __future__ import annotations

import html
import json
import re
from bisect import bisect_left
from collections import Counter
from html.parser import HTMLParser
from itertools import takewhile
from typing import ClassVar
from urllib.parse import parse_qs, quote, unquote, urljoin, urlparse

from git_into_gsoc.gsoc.ideas import confluence_api_url, get_page
from git_into_gsoc.http_client import CachedHttpClient, HttpError, NotFoundError
from git_into_gsoc.models import IdeasDocument, ProjectIdea
from git_into_gsoc.text import clean_untrusted, drop_html_comments, straight_quotes

MAX_CHARS = 600_000
MIN_IDEAS_FOR_LAYOUT = 2

_GDOC = re.compile(r"^/document/d/([A-Za-z0-9_-]+)")
_URL_RE = re.compile(r"https?://[^\s<>()\"'\]]+")
# The address has a length limit because a link that is never closed makes the pattern
# read to the end of the line from each one: a 320 KB line of them took a minute.
_MD_LINK_RE = re.compile(r"\[([^\]\n]{1,80})\]\((https?://[^\s)]{1,1000})\)")
# The unit, or nothing but GSoC numbers in the cell ("175", R's "175 or 350"): "1750
# hours" read as 175 and "90%" as 90 (reviewer probe, 2026-11-01).
# A GSoC hour count needs a unit, or a cell holding nothing but such counts ("175 or
# 350", "~175", "90-175 hours"): "1750 hours" read as 175 and "90%" as 90. The first
# count of a cell wins, as it did before the unit rule; without the trailing unit in
# the anchored branch, "175 or 350 hours" read as 350 (review of #428, 2026-11-01).
# A count that opens the cell is also unambiguous when prose follows it: stdlib writes
# "175/350 hours. Can be scoped accordingly." and "90/175/350. Scope can be tailored",
# which the unit branch read as 350 and as nothing, so the 2026-11-02 snapshot called
# all of its ideas large; "350 (full-time)" read as no size at all. "90%" is not a count.
_COUNT_LIST = r"(90|175|350)(?:\s*(?:or|/|,|-|\u2013|to)\s*(?:90|175|350))"
_HOURS_RE = re.compile(
    r"^\s*(?:~|\u2248|about |approx\.? )?" + _COUNT_LIST + r"*(?:\s*(?:h|hrs?|hours?))?\s*$"
    r"|^\s*" + _COUNT_LIST + r"*\b(?!\s*%)"
    r"|\b" + _COUNT_LIST + r"*\s*(?:h\b|hrs?\b|hours?\b|-hours?\b)",
    re.I,
)
_SIZE_WORD_RE = re.compile(r"\b(small|medium|large)\b", re.I)
# Hours other than 90, 175, or 350 ("300 hours", "80 to 160 hours", "360 hrs"); not a
# weekly load ("40 hours per week").
_ANY_HOURS_RE = re.compile(
    r"\b(\d{2,3})(?:\s*(?:-|\u2013|to)\s*(\d{2,3}))?\s*(?:h\b|hrs?\b|hours?\b)"
    r"(?!\s*(?:per|a|each|every|/)\s*week)",
    re.I,
)

LABELS: dict[str, tuple[str, ...]] = {
    "difficulty": (
        "difficulty",
        "difficulty level",
        "difficulty rating",
        "complexity",
        # omegaUp: "Skill level: High" is how hard the project is, not a skill.
        "skill level",
        "level",
        "experience level",
        "expertise level",
    ),
    "size": (
        "project size",
        "expected size of project",
        "expected project size",
        "size",
        "duration",
        "length",
        "project length",
        "estimate project length",
        "estimated project length",
        "time commitment",
        "hours",
        "expected time",
    ),
    "mentors": (
        "mentor",
        "mentor(s)",
        "mentors",
        "possible mentor",
        "possible mentors",
        "possible mentor(s)",
        "potential mentor",
        "potential mentor(s)",
        "potential mentors",
        "mentors name",
        "primary mentor",
    ),
    "skills": (
        "skills",
        "relevant skills",
        "recommended skills",
        "required skills",
        "required skills / knowledge",
        "required/desirable skills",
        "skills required",
        "skills needed",
        "prerequisites",
        "prerequisite",
        "knowledge prerequisite",
        "knowledge prerequisites",
        "required knowledge",
        "project requirements",
        "requirements",
        "technologies",
        "tech stack",
    ),
    "outcome": (
        "expected outcome",
        "expected outcomes",
        "expected results",
        "expected result",
        "outcome",
        "outcomes",
        "deliverables",
        "goal",
        "goals",
        "impact",
    ),
    "description": (
        "description",
        "summary",
        "brief explanation",
        "detailed description",
        "background",
        "abstract",
    ),
    "links": (
        "related issues/prs",
        "related issues/prs/etc.",
        "related issues",
        "related bug reports",
        "upstream issue (url)",
        "upstream issue",
        "github issue",
        "links",
        "resources",
        "references",
        "further reading",
        "see also",
    ),
}


def _norm_label(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower()).rstrip(" .:")


_LABEL_LOOKUP = {
    _norm_label(alias): field for field, aliases in LABELS.items() for alias in aliases
}
# Each run of spaces belongs to one `\s*`: with two of them around an optional bold
# marker, a label followed by 50,000 spaces was tried every way they could share the
# run and took 5 seconds (probe, 2026-11-01).
_LABEL_LINE_RE = re.compile(
    r"^\s*(?:[-*+•]\s*)?(?:(?:\*\*|__)\s*)?(?P<label>[A-Za-z][A-Za-z()/ .-]{1,40}?)\s*(?:(?:\*\*|__)\s*)?:\s*(?P<value>.*)$"
)
_NON_IDEA_HEADINGS = (
    "how to apply",
    "how to get started",
    "getting started",
    "introduction",
    "overview",
    "about",
    "contact",
    "timeline",
    "application",
    "applying",
    "proposal",
    "faq",
    "communication",
    "general information",
    "requirements for applicants",
    "mentors",
    "table of contents",
    "contents",
    "ideas list",
    "project ideas",
    "ideas",
    "welcome",
    "template",
    "ai policy",
    "ai usage policy",
    "draft ideas",
    "see also",
    "footnotes",
    "references",
    "notes",
    "project sizes",
    "sizes",
    "what you should know",
    "how do we judge",
    "navigation menu",
    "navigation",
    # OpenELIS's 2026 page, once projects were chosen: its sections, not ideas.
    "guidelines",
    "administrators",
    "selected projects",
    # Parts of one idea: UC OSPO's MedJEPA page has them beside its fields' heading.
    "project description",
    "project objective",
    "project deliverable",
    # Haskell.org's page between seasons says who each part is for and lists no idea yet.
    "for project maintainers",
    "for students/contributors",
    "getting in touch",
    "meet the community",
    "qualification tasks",
    "ideas pages",
)
_COMMENT_RE = re.compile(r"^\s*(?:\[//\]:\s*#|#(?!#*\s)|<!--)")
_BULLET_RE = re.compile(r"^\s*(?:[-*+•]|\d+[.)])\s+")
_AI_RE = re.compile(r"\b(ai|llm|llms|chatgpt|copilot|gemini|claude|language model)s?\b", re.I)
_POLICY_RE = re.compile(
    # UC OSPO's NeuroHealth idea: "we propose NeuroHealth: AI-Powered Health Assistant".
    # Rocket.Chat 2026: "continued focus on ML/AI projects, ...; allowing participation
    # from those who can only devote part of their summer". "allowing" describes, not rules.
    # A negated "not allowing" or "won't be allowing" the use of AI still rules, as does
    # "disallow".
    r"\b((?<!we )propos\w*|submission\w*|polic\w*|allow(?:ed|s)?\b|disallow\w*|"
    r"(?:not|\w+n't)(?: be)? allowing|"
    r"permit\w*|prohibit\w*|forbid\w*|"
    r"ban(?:ned|s)?|reject\w*|disclos\w*|generated|written by|plagiar\w*|cheat\w*|"
    r"offload\w*|rely on|must not|should not|do not|don't|not accept\w*|"
    # UC OSPO's AIDRIN page: GIGO "is a widely accepted quote ... including AI".
    r"(?<!widely )(?<!generally )(?<!commonly )accept\w*|"
    # MetaBrainz: "We discourage the use of AI tools in communications and contributions."
    r"discourag\w*|encourag\w*|avoid\w*|refrain\w*|not (?:use|rely))\b",
    re.I,
)


# ---------------------------------------------------------------- URL mapping


def ideas_document_url(url: str) -> str | None:
    """Best URL for a *structured* read of an ideas page (headings preserved).

    Returns None for pages that are really issue-tracker searches; callers
    should list the issues instead.
    """
    if not _parses(url.strip()):
        return None
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    host = parsed.netloc.lower().removeprefix("www.")
    parts = [p for p in parsed.path.split("/") if p]
    confluence = confluence_api_url(url)
    if confluence:
        return confluence
    if host == "docs.google.com":
        if parsed.path.startswith("/document/d/e/") and parts[-1:] == ["pub"]:
            return url.split("#", 1)[0]
        match = _GDOC.match(parsed.path)
        if match:
            return f"https://docs.google.com/document/d/{match.group(1)}/export?format=html"
        return None
    if host == "github.com":
        if len(parts) >= 3 and parts[2] in {"issues", "labels", "projects", "discussions"}:
            return None
        if len(parts) >= 4 and parts[2] == "wiki":
            page = "/".join(parts[3:]).removesuffix(".md")
            return f"https://raw.githubusercontent.com/wiki/{parts[0]}/{parts[1]}/{page}.md"
        if len(parts) >= 5 and parts[2] == "blob":
            return f"https://raw.githubusercontent.com/{parts[0]}/{parts[1]}/{'/'.join(parts[3:])}"
    return url.split("#", 1)[0]


def issues_page_target(url: str) -> tuple[str, str] | None:
    """(owner/repo, label) when an ideas link is really a GitHub issue search or label page."""
    if not _parses(url.strip()):
        return None
    parsed = urlparse(url.strip())
    host = parsed.netloc.lower().removeprefix("www.")
    parts = [p for p in parsed.path.split("/") if p]
    if host != "github.com" or len(parts) < 3:
        return None
    full_name = f"{parts[0]}/{parts[1]}"
    if parts[2] == "labels" and len(parts) >= 4:
        return full_name, unquote(parts[3])
    if parts[2] == "issues":
        query = unquote(parse_qs(parsed.query).get("q", [""])[0]).replace("+", " ")
        match = re.search(r'label:(?:"([^"]+)"|(\S+))', query)
        label = (match.group(1) or match.group(2)) if match else "gsoc"
        return full_name, label
    return None


# ------------------------------------------------------------- HTML -> lines


class _LineParser(HTMLParser):
    """Flatten HTML into markdown-like lines: headings, bullets, bold labels, links."""

    _BLOCK: ClassVar[frozenset[str]] = frozenset(
        {"p", "div", "li", "br", "tr", "section", "article", "blockquote", "pre", "table"}
        # Docusaurus writes <td>Difficulty</td><td>Hard</td> with nothing between the
        # cells, which ran together as "DifficultyHard".
        | {"td", "th"}
        # C2SI writes each field as <dt>Mentors</dt><dd>names</dd>: two lines, not one.
        | {"dl", "dt", "dd"}
    )
    _SKIP: ClassVar[frozenset[str]] = frozenset(
        {"script", "style", "noscript", "svg", "head", "nav", "footer"}
    )
    # Real content starts here even when a page omits </head> (allowed in HTML)
    # or never closes a nav; otherwise the whole page would be skipped.
    _CONTENT: ClassVar[frozenset[str]] = frozenset({"body", "main", "article"})
    # Hand-written sites mark titles with styled divs instead of heading tags.
    _DIV_HEADING: ClassVar[tuple[tuple[str, int], ...]] = (
        ("subsubsection", 3),
        ("subsection", 3),
        ("sectiontitle", 2),
        ("section-title", 2),
        ("section_title", 2),
        ("heading", 2),
        ("title", 2),
    )

    def __init__(self, base_url: str | None = None) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.lines: list[str] = []
        self._buf: list[str] = []
        self._skip = 0
        self._heading: int | None = None
        self._bold = 0
        self._href: str | None = None
        self._li = False
        # How many lists are open: an item of a list inside an item is indented, as in
        # markdown, so a reader can tell an idea from the points under it.
        self._lists = 0
        self._divs: list[int | None] = []
        # The level of the last real heading, and whether the current heading is a
        # collapsible block's title (<summary>, class "accordion"), which sits below it.
        self._last = 0
        self._soft = False

    def _flush(self) -> None:
        text = re.sub(r"[ \t]+", " ", "".join(self._buf)).strip()
        self._buf = []
        if not text:
            return
        if self._heading:
            self.lines.append("#" * self._heading + " " + text)
        elif self._li:
            self.lines.append("  " * min(max(self._lists - 1, 0), 6) + "- " + text)
        else:
            self.lines.append(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self._CONTENT:
            self._skip = 0
            self._flush()
            return
        if tag in self._SKIP:
            self._skip += 1
            return
        if self._skip:
            return
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._flush()
            self._heading = self._last = int(tag[1])
            self._soft = False
        elif tag == "li":
            self._flush()
            self._li = True
        elif tag in {"ul", "ol"}:
            self._flush()  # the item this list sits in keeps its own depth
            self._lists += 1
        elif tag == "div":
            self._flush()
            if self._soft and self._heading:
                # An accordion's title holds only the title; a block inside it is the
                # body (Bootstrap wraps every item in one <div class="accordion">).
                self._heading, self._soft = None, False
            level = self._div_level(attrs)
            if level:
                self._last = level
            elif self._collapsible(tag, attrs):
                level, self._soft = min(6, self._last + 1), True
            self._divs.append(level)
            if level:
                self._heading = level
        elif tag == "summary" or (tag == "button" and self._collapsible(tag, attrs)):
            # C2SI and the Neuroinformatics Unit put each idea in a collapsible block
            # whose title is not a heading tag; it is one level below the last heading.
            self._flush()
            self._heading, self._soft = min(6, self._last + 1), True
        elif tag in self._BLOCK:
            self._flush()
        elif tag in {"b", "strong"}:
            self._bold += 1
            self._buf.append("**")
        elif tag == "a":
            self._href = dict(attrs).get("href") or None

    @staticmethod
    def _collapsible(tag: str, attrs: list[tuple[str, str | None]]) -> bool:
        return tag == "summary" or "accordion" in str(dict(attrs).get("class") or "").split()

    def _div_level(self, attrs: list[tuple[str, str | None]]) -> int | None:
        classes = str(dict(attrs).get("class") or "").lower()
        if not classes or "page" in classes or "container" in classes:
            return None
        for marker, level in self._DIV_HEADING:
            if marker in classes:
                return level
        return None

    def handle_endtag(self, tag: str) -> None:
        if tag in self._SKIP:
            self._skip = max(0, self._skip - 1)
            return
        if self._skip:
            return
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._flush()
            self._heading = None
        elif tag == "li":
            self._flush()
            self._li = False
        elif tag in {"ul", "ol"}:
            self._flush()
            self._lists = max(0, self._lists - 1)
        elif tag == "div":
            self._flush()
            if self._divs and self._divs.pop():
                self._heading, self._soft = None, False
        elif tag in {"summary", "button"} and self._soft:
            self._flush()
            self._heading, self._soft = None, False
        elif tag in self._BLOCK:
            self._flush()
        elif tag in {"b", "strong"} and self._bold:
            self._bold -= 1
            self._buf.append("**")
        elif tag == "a" and self._href:
            href = self._href
            if self.base_url and not href.startswith(("#", "mailto:", "javascript:")):
                # ML4SCI links each project's ideas as "/gsoc/projects/2026/...": a
                # relative link was dropped, so the umbrella page lost all of them.
                href = urljoin(self.base_url, href) if _parses(href) else ""
            if href.startswith(("http://", "https://")):
                self._buf.append(f" ({href})")
            self._href = None

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self._buf.append(data)

    def close(self) -> None:
        super().close()
        self._flush()


def html_to_lines(raw: str, base_url: str | None = None) -> list[str]:
    """HTML as markdown-like lines: headings (a collapsible block's title counts as
    one), bullets, bold labels, definition-list terms and values, and links, with
    scripts, menus, and footers left out."""
    parser = _LineParser(base_url)
    try:
        parser.feed(raw[:MAX_CHARS])
        parser.close()
    except (ValueError, AssertionError):
        # What html.parser raises on a broken page: "<![foo bar]>" in a 61-byte page
        # ended `ideas` with a traceback. What was read before it is still good.
        parser._flush()
    return [html.unescape(line) for line in parser.lines]


_UNDERLINE_RE = re.compile(r"^\s*([=\-~^\"'`+*]{3,})\s*$")
# Markdown setext uses = and -; reStructuredText uses any of these, deeper levels
# usually ~ or ^ or " in that order of appearance.
_UNDERLINE_LEVEL = {"=": 1, "-": 2, "~": 3, "^": 3, '"': 3, "'": 3, "`": 3, "+": 3}
_FRONT_MATTER_RE = re.compile(r"\A\s*---\n.*?\n---\n", re.S)


def _promotable(line: str) -> bool:
    text = line.strip()
    return (
        3 <= len(text) <= 120
        and not _heading(line)
        and not text.startswith("|")
        and not _BULLET_RE.match(text)
        and not _LABEL_LINE_RE.match(text)
    )


_FENCE_RE = re.compile(r"\s*(`{3,}|~{3,})(.*)")


def _fenced_code(lines: list[str]) -> dict[int, bool]:
    """The line numbers of fenced code blocks: True for a fence, False for the code in it.

    A block that is never closed is left alone, or it would hide the rest of the page.
    """
    code: dict[int, bool] = {}
    opened: tuple[int, str] | None = None
    for number, line in enumerate(lines):
        match = _FENCE_RE.match(line)
        if not match:
            continue
        marks, info = match.groups()
        if opened is None:
            above = lines[number - 1].strip() if number else ""
            # reStructuredText underlines a heading with the same marks, about as long as
            # its text (Synfig's are up to two short). A fence is three marks, or four.
            # "```pip install x```" on one line is code in a sentence, not a fence.
            if "`" not in info and (
                info.strip() or len(above) < 3 or len(marks) < min(len(above), 5)
            ):
                opened = number, marks
        elif not info.strip() and marks.startswith(opened[1]):
            code.update(dict.fromkeys(range(opened[0] + 1, number), False))
            code[opened[0]] = code[number] = True
            opened = None
    return code


def markdown_to_lines(raw: str) -> list[str]:
    """Markdown or reStructuredText as lines: underlined headings become `#` headings;
    front matter, comments, and rules are dropped, and fenced code is indented."""
    lines: list[str] = []
    text = _FRONT_MATTER_RE.sub("", raw[:MAX_CHARS], count=1)
    text = drop_html_comments(text)
    prev_blank = True
    source = text.splitlines()
    fenced = _fenced_code(source)
    for number, line in enumerate(source):
        stripped = line.rstrip()
        if number in fenced:
            # Code holds no headings. P4's page has "# Constants" in a Python example, and
            # the closing "```" under "print(...)" read as that line's underline, so both
            # became headings and the idea around them was cut in two.
            if not fenced[number] and stripped.strip():
                lines.append("    " + stripped)
            prev_blank = True
            continue
        if not stripped.strip():
            prev_blank = True
            continue
        underline = _UNDERLINE_RE.match(stripped)
        if underline:
            # A line of = or - (or an rst adornment) right under a plain text line
            # underlines a heading; after a blank line it is a horizontal rule.
            level = _UNDERLINE_LEVEL.get(underline.group(1)[0])
            if level and not prev_blank and lines and _promotable(lines[-1]):
                lines[-1] = "#" * level + " " + lines[-1].strip()
            prev_blank = True
            continue
        prev_blank = False
        if _COMMENT_RE.match(stripped) or stripped.startswith(".. "):
            continue
        # Markdown allows a heading three spaces: MIT App Inventor's " ### Better behavior
        # for unimplemented components" was read as text of the heading above it.
        stripped = re.sub(r"^ {1,3}(?=#{1,6}\s)", "", stripped)
        lines.append(stripped)
    return lines


def _looks_like_html(raw: str) -> bool:
    head = raw[:2000].lower()
    return "<html" in head or "<body" in head or "<!doctype html" in head or "<div" in head


def to_lines(raw: str, base_url: str | None = None) -> list[str]:
    """An ideas page as lines, whether it arrived as HTML or as markdown; a line with
    breaks inside it is split where a label starts, or after a label's bare name, so
    each label is read."""
    lines = html_to_lines(raw, base_url) if _looks_like_html(raw) else markdown_to_lines(raw)
    # A paragraph with line breaks (<br>) arrives as one line: MariaDB writes "Skills
    # needed: C++, bison" and "Mentors: ..." in one, and neither label was read. Split
    # only such lines: a link and its text on two lines must stay one ("Topic (url)").
    out: list[str] = []
    for line in lines:
        parts = line.split("\n")
        # A label after a break ("...bison<br>Mentors: ..."), not a label whose value
        # wraps onto the next lines (Submitty's "Expected Outcomes: This project ...").
        # Or a label's bare name before its value ("**Duration**<br>Small (~90 hours)").
        if len(parts) > 1 and (
            any(_label(part.strip()) for part in parts[1:])
            or _norm_label(_clean(parts[0])) in _LABEL_LOOKUP
        ):
            out.extend(parts)
        else:
            out.append(line)
    return out


# ------------------------------------------------------------------ parsing


def _heading(line: str) -> tuple[int, str] | None:
    match = re.match(r"(#{1,6})\s+(.*)", line, re.S)
    if not match:
        return None
    # Closing marks are stripped, not matched: a pattern for them tried every split of a
    # run of spaces, and 3,000 headings with 190 spaces each took over a minute.
    title = match.group(2).rstrip().rstrip("#").rstrip()
    if "\n" in title:
        return None
    # Idea titles are cut at 200 characters too; a 200 KB heading kept the title
    # checks busy for seconds (probe, 2026-11-01).
    text = re.sub(r"[*_`]+", "", title).strip()[:200]
    return len(match.group(1)), text


# When a label is not in the vocabulary, one of these words inside it decides
# the field ("Skills required/preferred", "Confirmed Mentor", "Description of
# the project"). Order matters: the first match wins.
_LABEL_KEYWORDS = (
    ("difficult", "difficulty"),
    ("mentor", "mentors"),
    ("level", "difficulty"),  # before "skill": "Required skill level" is a difficulty
    ("skill", "skills"),
    ("outcome", "expected_outcome"),
    ("deliverable", "expected_outcome"),
    ("description", "description"),
    ("hours", "size"),
    ("size", "size"),
    ("length", "size"),
    ("duration", "size"),
)


def _field_for_label(label: str) -> str | None:
    field = _LABEL_LOOKUP.get(label)
    if field is not None:
        return field
    for word, candidate in _LABEL_KEYWORDS:
        if word in label and candidate in LABELS:
            return candidate
    return None


def _label(line: str) -> tuple[str, str, str] | None:
    """(field, label, value) when a line is `Label: value` for a known label."""
    match = _LABEL_LINE_RE.match(line)
    if not match:
        return None
    label = _norm_label(match.group("label"))
    field = _field_for_label(label)
    if field is None:
        return None
    # "**Estimated size of project:**" closes the bold after the colon; the value is on
    # the next line, not "**".
    return field, label, re.sub(r"^(?:\*\*|__)\s*", "", match.group("value")).strip()


def _clean(value: str) -> str:
    # A line is cut at 20,000 characters and each tag or link has a length limit: left
    # open, both patterns read on to the end of the line from every "<" or "[", and a
    # 320 KB line of unclosed links took 6 seconds. The result keeps 600 characters, so
    # only a tag or link longer than its limit, or one that crosses the cut, is left
    # as typed.
    value = _BULLET_RE.sub("", value[:20_000])
    value = re.sub(r"<[^>]{1,2000}>", " ", value)
    value = re.sub(r"\[([^\]]{1,300})\]\([^)]{1,2000}\)", r"\1", value)
    value = re.sub(r"\*\*|__|`", "", value)
    return clean_untrusted(re.sub(r"\s+", " ", value), limit=600)


def _split_list(value: str) -> list[str]:
    value = _clean(value)
    parts = re.split(r"\s*(?:,|;|/| and | or |\|)\s*(?![^()]*\))", value)
    return [p.strip(" .") for p in parts if p.strip(" .")]


def _split_people(value: str) -> list[str]:
    # One name per line counts as a list too (the Neuroinformatics Unit's
    # "@alessandrofelder\n@igortatarnikov"); _clean would join the lines.
    # The field is cut at 20,000 characters before it is split into lines, and the
    # joined names at 2,000: each separator below looks ahead to the end of the text
    # for a closing bracket, so a mentors field of 16,000 short lines took 9 seconds
    # (audit, 2026-12-09). No real field comes near either length.
    value = "; ".join(_clean(line) for line in value[:20_000].split("\n"))[:2000]
    # A linked name renders as "Name (https://...)"; the link is kept in idea.links.
    value = re.sub(r"\s*\(\s*(?:https?:)?//[^)]*\)", "", value)
    # Cloudflare replaces an email address with "[email protected]" (C2SI).
    value = re.sub(r"\s*\(?\[email\s+protected\]\)?", "", value, flags=re.I)
    parts = re.split(r"\s*(?:,|;| and |&)\s*(?![^()]*\))", value)
    return [p.strip(" .") for p in parts if p.strip(" .")]


# Words in a "Mentors" field that are job titles, links, or instructions, not names.
_ROLE_WORDS = frozenset(
    [
        *("advisor", "advisory", "ambassador", "analyst", "architect", "author", "board"),
        *("ceo", "chief", "consultant", "contact", "contributor", "creator", "cto"),
        *("developer", "director", "discord", "engineer", "enthusiast", "founder", "github"),
        *("head", "ideas", "infrastructure", "intern", "lead", "leader", "linkedin"),
        *("maintainer", "manager", "member", "mentors", "officer", "principal", "professor"),
        *("project", "projects", "researcher", "scientist", "security", "senior", "slack"),
        *("speaker", "staff", "student", "systems", "team", "twitter"),
    ]
)
_NAME_PARTICLES = frozenset(
    [
        *("van", "der", "de", "da", "del", "della", "di", "du", "dos", "das", "von", "ten"),
        *("ter", "la", "le", "bin", "al"),
    ]
)
_LINKING_WORDS = frozenset(
    [
        *("a", "an", "and", "at", "for", "if", "in", "of", "on", "or", "our", "the", "to"),
        *("us", "we", "with", "you"),
    ]
)
_HANDLE_RE = re.compile(r"^@?[a-z0-9][a-z0-9_-]{2,38}$")


def _person(part: str) -> str | None:
    """A person's name or handle from one piece of a mentors field, or None.

    Contact details in parentheses stay ("Alice (@alice)"); a title after " - ",
    "|", or a bullet is dropped.
    """
    if "http" in part or re.search(r"[:!?]\s*$", part):
        return None
    text = re.split(r"\s*[|\u2022]\s*", part, maxsplit=1)[0]
    text = re.split(r"\s+[-\u2013]\s+", text, maxsplit=1)[0].strip(" .,")
    bare = re.sub(r"\s*\([^)]*\)", "", text).strip(" .,")
    words = bare.split()
    # GitHub handles ignore case: "@IgorTatarnikov" is one, "AI" alone is not.
    if len(words) == 1 and _HANDLE_RE.match(bare.lower() if bare.startswith("@") else bare):
        return text
    if not 1 <= len(words) <= 5:
        return None
    # R's mentors are "TD Hocking": initials before one surname are a name.
    initials = len(words) == 2 and len(words[0]) <= 3 and not words[1].isupper()
    for position, word in enumerate(words):
        lower = word.lower().strip(".")
        if lower in _NAME_PARTICLES or (initials and position == 0 and word.isupper()):
            continue  # "A Chetia": an initial, not the article
        if lower in _ROLE_WORDS or lower in _LINKING_WORDS:
            return None
        if not word[0].isalpha() or word[0].islower():
            return None
        if len(word) >= 2 and word.isupper() and not (initials and position == 0):
            return None  # "AI", "CCSP": titles, not names
    return text


def mentor_names(parts: list[str]) -> list[str]:
    """Names and handles from a split mentors field, dropping titles and instructions."""
    names = [_person(part) for part in parts]
    return list(dict.fromkeys(n for n in names if n))


def normalize_size(value: str) -> tuple[str | None, int | None]:
    """(size, hours) from a size value: "175 hours" and "medium" both give ("medium",
    175); (None, None) when neither a GSoC hour count nor a size word is found."""
    hours = _HOURS_RE.search(value or "")
    if hours:
        number = int(next(g for g in hours.groups() if g))
        return {90: "small", 175: "medium", 350: "large"}[number], number
    # MetaBrainz's "300 hours" was dropped, so the idea had no size at all. Keep the
    # hours the page states (a range's upper end), with the nearest GSoC size.
    other = _ANY_HOURS_RE.search(value or "")
    if other:
        number = int(other.group(2) or other.group(1))
        if 30 <= number <= 600:
            return ("small" if number < 133 else "medium" if number < 263 else "large"), number
    word = _SIZE_WORD_RE.search(value or "")
    if word:
        size = word.group(1).lower()
        return size, {"small": 90, "medium": 175, "large": 350}[size]
    return None, None


def normalize_difficulty(value: str) -> str | None:
    """The page's difficulty word as "easy", "medium", or "hard" ("beginner" is easy,
    "challenging" is hard), or None when it uses no such word."""
    text = (value or "").lower()
    if not text.strip():
        return None
    if re.search(r"\b(easy|beginner|simple|low|novice|trivial)\b", text):
        return "easy"
    if re.search(r"\b(hard|advanced|difficult|high|expert|challenging)\b", text):
        return "hard"
    if re.search(r"\b(medium|intermediate|moderate|mid)\b", text):
        return "medium"
    return None


def _paragraphs(text: str) -> list[str]:
    """Join wrapped lines into paragraphs; a heading or a list item starts a new one."""
    chunks: list[list[str]] = []
    after_heading = False
    for line in text.splitlines():
        if not line.strip():
            continue
        heading = bool(_heading(line))
        # A heading is a paragraph of its own: "About AI" is not the start of the rule.
        if not chunks or heading or after_heading or _BULLET_RE.match(line):
            chunks.append([line])
        else:
            chunks[-1].append(line)
        after_heading = heading
    return [" ".join(chunk) for chunk in chunks]


def ai_policy_sentences(text: str, limit: int = 4) -> list[str]:
    """Sentences that look like a rule about AI/LLM use (not AI as a topic).

    Links are ignored when matching: a list of links to sub-pages is not a rule,
    even when a domain ends in ".ai" or a path says "proposed".
    """
    found: list[str] = []
    for paragraph in _paragraphs(text):
        flat = re.sub(r"\s+", " ", re.sub(r"[#*_`]+", "", paragraph))
        for sentence in re.split(r"(?<=[.!?])\s+", flat):
            sentence = sentence.strip()
            # Google Docs and most site generators type "won't" and "don't" with a curly
            # apostrophe, which the negations in the rule pattern did not match.
            prose = straight_quotes(_URL_RE.sub(" ", sentence))
            if not (_AI_RE.search(prose) and _POLICY_RE.search(prose)):
                continue
            if not 20 <= len(sentence) <= 400:
                continue
            clean = clean_untrusted(sentence, limit=400)
            if clean not in found:
                found.append(clean)
            if len(found) >= limit:
                return found
    return found


_AI_RULES_HEADING_RE = re.compile(
    r"\b(?:ai|llms?|artificial intelligence)\b.*\b(?:polic(?:y|ies)|guidelines?|disclosure)\b",
    re.I,
)


def _policy_text(body: list[str], *, ai_rules_only: bool = False) -> list[str]:
    """A dropped section's own text, and the text under any subheading about AI or policy.

    Not the rest: under a ListenBrainz-style "## Ideas" sit the ideas, and an idea's
    "AI output is not allowed to ..." is not the page's rule. MLLAM's rule sits under
    "Policy on the use of AI tooling".

    With `ai_rules_only`, for a block that is an idea: only the text under a heading such
    as "AI guidelines", which follows Gammapy's one idea on its page.
    """
    kept: list[str] = []
    keep = not ai_rules_only
    for line in body:
        head = _heading(line)
        if head and ai_rules_only:
            keep = bool(_AI_RULES_HEADING_RE.search(head[1]))
        elif head:
            keep = bool(_AI_RE.search(head[1]) or re.search(r"\bpolic", head[1], re.I))
        elif keep:
            kept.append(line)
    return kept


def _candidate_levels(lines: list[str]) -> list[int]:
    counts: dict[int, int] = {}
    for line in lines:
        head = _heading(line)
        if head and _norm_label(head[1]) not in _LABEL_LOOKUP:
            counts[head[0]] = counts.get(head[0], 0) + 1
    return [level for level, count in counts.items() if count >= MIN_IDEAS_FOR_LAYOUT]


# A heading that links its own ticket: Apache's page is made from its issue tracker, and
# every idea is "### Title (https://issues.apache.org/jira/browse/BEAM-1)".
_TICKET_HEADING_RE = re.compile(r"\(https?://[^)\s]+/browse/[A-Z][A-Z0-9]*-\d+\)\s*$")
MIN_TICKET_HEADINGS = 5
# Parts that stand at the level of the ideas once: under LabLua's last idea, and under
# Gammapy's only one, whose name is the heading above.
_PART_HEADINGS = frozenset({"things to consider", "the details", "project milestones"})


def _part_headings(lines: list[str], level: int) -> set[str]:
    """Headings at `level` that name a part of an idea, not an idea of their own.

    A title that comes back is one: Unikraft has "Reading & Related Material" under each
    of its 13 ideas, and LabLua has "Some explorations to get started" after seven. Three
    times is enough, or twice when most headings at the level come back. Where the ideas
    are tickets, so is every heading that is not a ticket: Apache's descriptions hold
    "Phase 1: Analysis and Design" at the level of its ideas.
    """
    titles = [head[1] for line in lines if (head := _heading(line)) and head[0] == level]
    counts = Counter(_norm_label(title) for title in titles)
    enough = 2 if sum(n for n in counts.values() if n > 1) * 2 > len(titles) else 3
    parts = {t for t, count in counts.items() if count >= enough or t in _PART_HEADINGS}
    tickets = {_norm_label(title) for title in titles if _TICKET_HEADING_RE.search(title)}
    if len(tickets) >= MIN_TICKET_HEADINGS:
        parts |= counts.keys() - tickets
    return parts


# A heading that calls itself an idea: "Project Idea 1: MedVision ...", "Idea 3: ...",
# "Project 2. ...", "Project #4: ..."; or that says the idea's name is on the next line.
_NUMBERED_RE = re.compile(
    r"\W*idea title\W*$|\W*(?:(?:project\s+)?idea\s*#?\s*\d*|project\s*(?:#\s*\d*|\d+(?:\.\d+)?))\s*[:.]",
    re.I,
)


def _split_blocks(
    lines: list[str], level: int, *, numbered: bool = False
) -> tuple[list[tuple[str, list[str], str | None]], list[str]]:
    """Blocks at `level` plus the lines that sit outside any block (page rules live there).

    With `numbered`, only a heading that calls itself an idea starts a block, and any
    other joins the idea above it, unless it is a section such as "How to apply": the
    page's AI rules may stand there.
    """
    parts = _part_headings(lines, level)
    # With nothing but parts at this level ("### Details" under every idea), the ideas are
    # the headings above.
    others = any(
        (h := _heading(x)) and h[0] == level and _norm_label(h[1]) not in parts for x in lines
    )
    blocks: list[tuple[str, list[str], str | None]] = []
    outside: list[str] = []
    section: str | None = None
    title: str | None = None
    body: list[str] = []
    for number, line in enumerate(lines):
        head = _heading(line)
        if head and head[0] < level:
            if title is not None:
                blocks.append((title, body, section))
                title, body = None, []
            section = head[1]
            outside.append(line)
            continue
        if head and head[0] == level and not _without_urls(_clean(head[1])).strip():
            continue  # Oppia's "### </p>": no title, so the idea above goes on
        name = head[1] if head and head[0] == level else None
        if name and numbered and not _NUMBERED_RE.match(name) and not _is_non_idea(name):
            name = None
        elif name and _norm_label(name) in parts:
            below = lines[number + 1] if number + 1 < len(lines) else ""
            if _norm_label(name) == "idea title" and below and not _heading(below):
                name = below  # HoloViz writes "### Idea Title" above each idea's name
            elif not (title or others) or not _is_repeated_idea(
                name, lines, number + 1, level, title, body
            ):
                name = None
        if name:
            if title is not None:
                blocks.append((title, body, section))
            title, body = name, []
            continue
        if title is not None:
            body.append(line)
        else:
            outside.append(line)
    if title is not None:
        blocks.append((title, body, section))
    return blocks, outside


def _is_repeated_idea(
    name: str, lines: list[str], start: int, level: int, above: str | None, above_body: list[str]
) -> bool:
    """Whether a heading that comes back is an idea each time: "Better docs" under three
    sub-projects, each with its own size and difficulty. Not when the idea above states
    fewer than two fields, as on LabLua's page: then these fields are that idea's."""
    if _norm_label(name) in _PART_HEADINGS:
        return False
    # Read by index: a copy of the page's rest for each heading took 24 s on 50,000.
    rest = (lines[number] for number in range(start, len(lines)))
    own = list(takewhile(lambda line: (_heading(line) or (level + 1, ""))[0] > level, rest))
    if _labelled(_parse_block(name, own, section=None, source_url="")) < 2:
        return False
    return not above or (
        _labelled(_parse_block(above, above_body, section=None, source_url="")) >= 2
    )


def _labelled(idea: ProjectIdea) -> int:
    return sum(
        1
        for value in (idea.difficulty, idea.size, idea.mentors, idea.skills, idea.expected_outcome)
        if value
    )


# A page title such as "GNOME Project ideas for Google Summer of Code 2026". Two
# searches, not one pattern with `.*` between the words: that was quadratic and spent
# 22 seconds on a 200 KB heading (probe, 2026-11-01).
_IDEAS_WORD_RE = re.compile(r"\bideas?\b")
_GSOC_WORD_RE = re.compile(r"\b(?:gsoc|summer of code)\b")


def _is_page_title(low: str) -> bool:
    return bool(_IDEAS_WORD_RE.search(low) and _GSOC_WORD_RE.search(low))


def _is_non_idea(title: str) -> bool:
    low = title.lower().strip(" :#")
    return (
        any(
            low in (word, word + "s") or low.startswith(word + " ") or low.endswith(" " + word)
            for word in _NON_IDEA_HEADINGS
        )
        or _is_page_title(low)
        or len(low) < 3
    )


# A question to the reader: "How can I improve my chances of being accepted?" (Django),
# "Who uses it?" (a sub-project of Python). Not "Can a compiler prove this?".
_QUESTION_RE = re.compile(r"\W*(?:what|why|how|who|which)\b", re.I)
# "What is Mailman?" stands above a list of people that reads as its mentors.
_ABOUT_RE = re.compile(r"\W*what (?:is|are)\b", re.I)
# "Completed projects" (libssh), "Past GSoC editions" (GRAME), "Projects Completed in past
# years" (ArduPilot). Not STE||AR's "Past Year Projects", which are still open.
_FINISHED_RE = re.compile(
    r"projects? completed\b|completed (?:gsoc )?(?:projects?|ideas?)\b|past gsoc\b", re.I
)
# OSGeo's "The ideas pages" lists its projects' own pages.
_NO_IDEAS_UNDER_RE = re.compile(_FINISHED_RE.pattern + r"|the ideas pages\b", re.I)
# GSoC as a tag on an idea: "[GSoC 2026] CEP-59 ...", "GSoC 2026 - Dubbo ...",
# "GSoC 2026 Project 2: UI", and DBpedia's "GSoC-2026" after a dash at the end.
_GSOC_TAG_RE = re.compile(
    r"^\W*gsoc(?:[ -]?20\d\d)?(?:\s+(?:project|idea)\s*#?\d*)?\s*[\]):\u2013\u2014-]+|[\[(:\u2013\u2014-]\s*gsoc(?:[ -]?20\d\d)?\W*$"
)
# A group of projects: "Userland projects" (NetBSD), "Large Projects (350 hours)" (RTEMS).
# At most seven words: "Automated and LLM-Assisted Fuzz Harness Generation for OpenPrinting
# Projects" is one idea of The Linux Foundation's.
_GROUP_RE = re.compile(r"\W*(?:[\w-]+\s+){1,6}projects\s*(?:\([^()]*\))?\W*", re.I)


def _is_section_title(idea: ProjectIdea) -> bool:
    """A group of projects, or a heading about the program: "GSoC 2026 related info"."""
    about = _GSOC_WORD_RE.search(_GSOC_TAG_RE.sub("", idea.title.lower()))
    if _labelled(idea) >= 2 and len(idea.title.split()) > 2:
        return False  # SW360's "Archival of Components and Projects"
    return bool(about or _GROUP_RE.fullmatch(idea.title))


def _is_page_part(title: str, body: list[str], source_url: str) -> bool:
    """A heading that is part of the page, not an idea: "Timeline", "Selected Project Ideas".

    A title that only starts or ends with such a word ("Interactive timeline", "Speaker
    notes") is an idea when its own text, before any subheading, holds two idea fields.
    A heading about ideas never is: GCC's "Selected Project Ideas" and Alaska's "Project
    Ideas" hold the ideas' fields in their own text, ListenBrainz's "Ideas" under it. Nor
    is KDE's template, "Project: Something that you're totally excited about".
    """
    if _norm_label(title) == "project proposals":
        return True
    if title.rstrip().endswith("?"):
        idea = _parse_block(title, body, section=None, source_url=source_url)
        if _ABOUT_RE.match(title) or _labelled(idea) < (2 if _QUESTION_RE.match(title) else 1):
            return True
    if not _is_non_idea(title):
        return False
    low = title.lower().strip(" :#")
    # Projects already chosen are never an idea, however many fields their table holds.
    if re.search(r"\bideas?\b|\babout$|^selected projects(?: for\b.*)?$", low) or any(
        low in (w, w + "s") for w in _NON_IDEA_HEADINGS
    ):
        return True
    own = list(takewhile(lambda line: not _heading(line), body))
    return _labelled(_parse_block(title, own, section=None, source_url=source_url)) < 2


def _without_urls(text: str) -> str:
    """A heading without the address of the link it is ("ListenBrainz (https://...)"),
    or a wiki's section edit link ("Add support for SPFS[edit]")."""
    bare = re.sub(r"\s*\(https?://[^)\s]+\)", "", text)
    return re.sub(r"\s*\[edit\]\s*$", "", bare).strip() or text


def _leaf_sections(lines: list[str], *, level: int) -> list[tuple[int, str, list[str], str]]:
    """Each heading with only its own text (the lines before the next heading), and the
    last heading at `level` above it."""
    sections: list[tuple[int, str, list[str], str]] = []
    parent = ""
    for line in lines:
        head = _heading(line)
        if head:
            if head[0] <= level:
                parent = head[1] if head[0] == level else ""
            sections.append((head[0], head[1], [], parent))
        elif sections:
            sections[-1][2].append(line)
    return sections


def _is_aside(section: str | None) -> bool:
    """A whole heading that is about something else: "Communications", "FAQ".

    Only the whole heading counts: a page titled "Summer of Code - Getting Started"
    still holds its "Suggested projects".
    """
    low = (section or "").lower().strip(" :#")
    return any(low in (word, word + "s") for word in _NON_IDEA_HEADINGS if "idea" not in word)


def _is_list_heading(section: str) -> bool:
    """A parent heading that only says "the ideas": "Ideas List", "Project Ideas"."""
    low = section.lower().strip(" :#")
    return bool(
        re.fullmatch(r"(?:list of )?(?:the )?(?:project )?ideas?(?: list)?", low)
    ) or _is_page_title(low)


# A line that only states a project's size: "Full-time project 350h", "175 hours".
# A line that is all bold and ends in a colon, such as "**Details:**", is a label.
_BOLD_LABEL_RE = re.compile(r"(\*\*|__)[^*_\n]{1,80}(?::\1|\1:)")
_SIZE_LINE_RE = re.compile(
    r"(?:(?:full|part)[- ]time\s+)?(?:project\s*)?[:(,-]?\s*(?:90|175|350)\s*(?:h|hrs?|hours?)\)?",
    re.I,
)


def _parse_block(
    title: str, body: list[str], *, section: str | None, source_url: str
) -> ProjectIdea:
    idea = ProjectIdea(
        title=_without_urls(_clean(title))[:200], section=section, source_url=source_url
    )
    free_text: list[str] = []
    current: str | None = None
    taken = 0  # lines the running field has taken
    cell: str | None = None
    cells = sum(1 for line in body if _norm_label(_clean(line)) in _LABEL_LOOKUP) >= 2
    for line in body:
        head = _heading(line)
        if head:
            # GNOME writes "### Project Length: Long (~350 hours)" as a heading.
            inline = _label(head[1])
            if inline and inline[2]:
                _assign(idea, inline[0], inline[2])
                current = None
                continue
            label = _norm_label(head[1])
            current, taken = _LABEL_LOOKUP.get(label), 0
            if current is None:
                current = None
                free_text.append(head[1])
            continue
        labelled = _label(line)
        if labelled:
            field, _, value = labelled
            if value.startswith("#"):  # inline template note, not a value
                value = ""
            current, taken = (field if not value else None), 0
            if value:
                _assign(idea, field, value)
            continue
        # SageMath lays an idea out as table cells: "Mentor", then "Travis Scrimshaw".
        # A line that is only a label's name labels the one line after it, in a block
        # with several such lines: one "Mentors" in a page's contents is a link. It also
        # ends a field that runs on (C2SI's "Skills Required:" lines, then "Mentor").
        bare = _LABEL_LOOKUP.get(_norm_label(_clean(line))) if cells else None
        if bare:
            current, cell = None, bare
            continue
        if current and taken and _BOLD_LABEL_RE.fullmatch(line.strip()):
            # Kubeflow's "**Mentors:**" names, then "**Contributor:**", a label this reader
            # does not know. Before any value it is a group ("**For modules A-D:**").
            current = None
        if current:
            _assign(idea, current, line)
            taken += 1
            if current in {"difficulty", "size"} and not _BULLET_RE.match(line):
                # One line holds the value: "**Difficulty:**", then "Medium", then prose
                # whose "high-level" was read as a second, hard level. A list goes on:
                # sktime gives one level for each of three projects.
                current = None
        elif cell:
            _assign(idea, cell, line)
            if _BULLET_RE.match(line):
                continue  # a list under the label's name: each item belongs to it
        elif not idea.size and _SIZE_LINE_RE.fullmatch(_clean(line).strip(" .")):
            _assign(idea, "size", line)  # MariaDB: "**Full-time project 350h**"
        else:
            free_text.append(line)
        cell = None
    if not idea.description:
        text = " ".join(_clean(x) for x in free_text if not _URL_RE.fullmatch(x.strip()))
        idea.description = text[:500].strip()
    for line in [*body, title]:
        for url in _URL_RE.findall(line):
            cleaned = url.rstrip(".,;:")
            if cleaned not in idea.links:
                idea.links.append(cleaned)
    idea.links = idea.links[:10]
    labelled_fields = _labelled(idea)
    if labelled_fields >= 2:
        idea.confidence = "high"
    elif labelled_fields == 1 or len(body) >= 3:
        idea.confidence = "medium"
    else:
        idea.confidence = "low"
    return idea


def _assign(idea: ProjectIdea, field: str, value: str) -> None:
    value = value.strip()
    if not value or value.startswith("#"):  # "#" starts an inline template instruction
        return
    idea.labelled_fields += 1
    # Size and difficulty stop taking text at 500 characters, like the other fields.
    # Both are read again in full on each new line, so 20,000 bullets under "Size:"
    # took over a minute.
    if field == "difficulty":
        if len(idea.difficulty_raw) >= 500:
            return
        idea.difficulty_raw = (idea.difficulty_raw + " " + _clean(value)).strip()[:500]
        idea.difficulty = normalize_difficulty(idea.difficulty_raw) or idea.difficulty
    elif field == "size":
        if len(idea.size_raw) >= 500:
            return
        idea.size_raw = (idea.size_raw + " " + _clean(value)).strip()[:500]
        size, hours = normalize_size(idea.size_raw)
        idea.size, idea.hours = size or idea.size, hours or idea.hours
    elif field == "mentors":
        idea.mentors.extend(p for p in mentor_names(_split_people(value)) if p not in idea.mentors)
    elif field == "skills":
        idea.skills.extend(p for p in _split_list(value) if p not in idea.skills)
    elif field == "outcome":
        idea.expected_outcome = (idea.expected_outcome + " " + _clean(value)).strip()[:500]
    elif field == "description":
        idea.description = (idea.description + " " + _clean(value)).strip()[:500]
    elif field == "links":
        for url in _URL_RE.findall(value):
            cleaned = url.rstrip(".,;:")
            if cleaned not in idea.links:
                idea.links.append(cleaned)


# Headings whose links lead away from ideas (navigation, people, process). A
# heading about ideas, such as "Ideas Pages" on an umbrella index, keeps its links.
_NAV_HEADINGS = tuple(h for h in _NON_IDEA_HEADINGS if "idea" not in h and h != "template")


def _is_nav_heading(title: str) -> bool:
    low = title.lower().strip(" :")
    return any(
        low == word or low.startswith(word + " ") or low.endswith(" " + word)
        for word in _NAV_HEADINGS
    )


# Link texts that say nothing about where they lead ("List of proposals" beside each
# of ML4SCI's 18 projects, "Project Ideas: link" under each of Open Science Labs'
# sub-projects): such a link is named after the line just before it, or its heading.
_GENERIC_LINK_TEXT = re.compile(
    r"^(?:project ideas: )?(?:list of (?:proposals|projects|ideas)|proposals|projects|(?:project )?ideas?"
    r"(?: page| list)?|here|more|read more|details|link(?:-\d)?|click here|see more|list|"
    r"(?:google summer of code|gsoc)(?: 20\d\d)?(?: (?:project )?ideas?(?: page| list)?)?)$",
    re.I,
)
# The text may hold a short aside in parentheses: ML4SCI's "Physics-Informed Neural Network
# Diffusion Equation (PINNDE)" was read as its file name, GENIE5.
_ONLY_LINK_RE = re.compile(
    r"[-*\s]*((?:[^()\n]|\((?![^()\n]*https?://)[^()\n]{1,40}\)){2,160}?)\s*\((https?://[^)\s]+)\)\s*"
)
# Pages about the program itself, never one organization's ideas.
_PROGRAM_SITES = ("summerofcode.withgoogle.com", "developers.google.com/open-source/gsoc")
# What people wrote about the projects, not the ideas: UC OSPO's 2026 page lists news
# posts, contributors' reports and their authors' pages above its 22 projects. They took
# the 40 links kept, and `ideas` read one report's headings ("Thank You") as ideas.
_POST_PATH_RE = re.compile(r"/(?:posts?|blogs?|news|reports?|authors?|tags?|categor(?:y|ies))/")


def _parses(url: str) -> bool:
    """False for a link urllib cannot split. "http://[::1/x" on an ideas page (a bracket
    left open) raised ValueError and stopped `ideas` for the whole page."""
    try:
        urlparse(url)
    except ValueError:
        return False
    return True


def _is_post(url: str) -> bool:
    """A blog post, report, or author, tag or category page. One about ideas or projects
    ("/news/gsoc-2026-projects/") still counts."""
    low = url.lower()
    return bool(_POST_PATH_RE.search(urlparse(low).path)) and not re.search(r"idea|project", low)


def _links_to_post(heading: str) -> bool:
    """A heading that is a link to a post ("Final Report: ... (https://.../report/...)")."""
    urls = _URL_RE.findall(heading)
    return bool(urls) and _parses(urls[0]) and _is_post(urls[0])


def _lead_name(line: str) -> str:
    """'CMS (http://cms.cern/) is a high-energy physics experiment...' -> 'CMS'."""
    # Only the start of the line can hold the name. Uncut, a line of 100,000 spaces
    # was read again from each space and took 20 seconds (audit, 2026-12-09).
    text = re.sub(r"\s*\(https?://[^)]*\)", "", line[:2000]).strip(" -*")
    match = re.match(r"(?:The\s+)?(.{2,60}?)(?:\s+(?:is|are|was|focuses|aims)\b|[.:;,]|$)", text)
    return _clean(match.group(1)) if match else ""


def _slug_name(url: str) -> str:
    """'.../project_EXXA.html' -> 'EXXA'."""
    stem = urlparse(url).path.rstrip("/").rsplit("/", 1)[-1].rsplit(".", 1)[0]
    stem = re.sub(r"^(?:project|proposals?|ideas?)[_-]", "", stem, flags=re.I)
    return stem.replace("_", " ").replace("-", " ").strip()


def _sub_pages(lines: list[str]) -> list[dict[str, str]]:
    """Outbound links grouped under headings: the shape of an umbrella index page."""
    pages: list[dict[str, str]] = []
    current = ""
    previous = ""
    seen: set[str] = set()
    generic_links: Counter[str] = Counter()  # per heading
    # Above the page's own title is the site's menu. Open Science Labs' menu has headings,
    # and its links took the 40 places before the sub-projects' ideas pages.
    start = next(
        (
            n
            for n, x in enumerate(lines)
            if (h := _heading(x)) and h[0] == 1 and _is_page_title(h[1].lower())
        ),
        0,
    )
    for line in lines[start:]:
        head = _heading(line)
        if head:
            current = _without_urls(head[1])
            previous = ""
            continue
        if _is_nav_heading(current):
            continue
        titles = {url.rstrip(".,;:)"): text for text, url in _MD_LINK_RE.findall(line)}
        # A line that is nothing but one HTML link renders as "text (url)".
        # The pattern backtracks across the whole line, so one 400 KB line took 8 s.
        only_link = _ONLY_LINK_RE.fullmatch(line) if "(http" in line and len(line) <= 2000 else None
        if only_link:
            titles.setdefault(only_link.group(2).rstrip(".,;:)"), only_link.group(1))
        for url in _URL_RE.findall(line):
            cleaned = url.rstrip(".,;:)")
            if cleaned in seen or any(site in cleaned for site in _PROGRAM_SITES):
                continue
            if not _parses(cleaned):
                continue  # not followed, and the sort by host in service.py would raise on it
            if _is_post(cleaned):
                continue
            if re.search(r"github\.com/[^/]+/[^/]+/(?:edit|commit)/", cleaned):
                # "Improve this page" links to the page's own source, and a commit is a
                # change, not a page: Haskell.org's "example submission" read as ideas.
                continue
            seen.add(cleaned)
            text = _clean(titles.get(cleaned) or "")
            generic = ""
            if text and _GENERIC_LINK_TEXT.match(text):
                # The sentence before names the project ("CMS is a ... experiment"), but
                # only if it mentions the page's own name; "This project" does not.
                lead, slug = _lead_name(previous), _slug_name(cleaned)
                squash = re.compile(r"[^a-z0-9]")
                fits = (
                    lead[:1].isupper()  # not "purpose of EXXA"
                    and slug
                    and squash.sub("", slug.lower()) in squash.sub("", lead.lower())
                )
                text, generic = (lead, "") if fits else ("", slug or lead)
                generic_links[current] += 1
            title = text or current or cleaned
            pages.append({"title": title, "url": cleaned, "section": current, "generic": generic})
        previous = line
    # A generic link ("ideas", "GSoC 2026") is named after its heading when the heading
    # covers one sub-project (Python's "pocketpy": chat, homepage, ideas). A heading with
    # several generic links lists many projects ("List of proposals" beside each of
    # ML4SCI's), so each is named after the page it leads to.
    for page in pages:
        fallback = page.pop("generic")
        if fallback and (not page["section"] or generic_links[page["section"]] > 1):
            page["title"] = fallback
    if any(page["section"] for page in pages):
        # Links above the first heading are the site's menu ("Getting Started",
        # "Mentors", other years' pages), not its projects. A page with no headings
        # at all keeps them: there the links are the content.
        pages = [page for page in pages if page["section"]]
    # "page.html#contact" is a part of a page, not another page, and "formentors/" is
    # "formentors" (UC OSPO links both).
    kept: list[dict[str, str]] = []
    bases: set[str] = set()
    for page in pages:
        base = page["url"].split("#", 1)[0].rstrip("/")
        if base in bases:
            continue
        bases.add(base)
        kept.append(page)
    return kept[:40]


def ideas_from_link_list(doc: IdeasDocument, *, page_url: str, section: str) -> list[ProjectIdea]:
    """A page that only lists its ideas as links, one per idea, on the same site.

    ML4SCI's project pages list each proposal as a link under "Project Proposals". The
    titles are the ideas; every proposal page holds the details.
    """
    host = urlparse(page_url).netloc
    ideas: list[ProjectIdea] = []
    for page in doc.sub_pages:
        where = urlparse(page["url"])
        if where.netloc != host:
            continue
        # The link's own address must name a proposal or idea: ML4SCI links its project
        # pages as project_*.html (each holds several ideas) and each idea as
        # proposal_*.html, as CERN-HSF does.
        if not re.search(r"proposal|idea", where.path, re.I):
            continue
        if not re.search(r"proposal|idea|project", page.get("section", ""), re.I):
            continue
        title = page["title"]
        if not title or title == page.get("section") or _GENERIC_LINK_TEXT.match(title):
            title = _slug_name(page["url"])  # the page's own name, such as "BOA"
        if not title or _GUIDANCE_RE.search(title) or _IDEAS_YEAR_RE.search(title):
            # "Main GSoC page: How to apply, deadlines, ..." (The Linux Foundation), and
            # each past year's ideas page in the menu of OSGeo's wiki.
            continue
        # A proposal the page links to is an idea, not a heading that may be one, so it
        # is not marked "?" (every row of ML4SCI's table was). Liquid Galaxy's one link,
        # "gsoc 2026 project ideas", is still a maybe.
        named = len(title.split()) >= 3 and not _GENERIC_LINK_TEXT.match(title)
        ideas.append(
            ProjectIdea(
                title=title,
                section=section,
                links=[page["url"]],
                source_url=page_url,
                confidence="medium" if named else "low",
            )
        )
    return ideas


# A link to a year's ideas page: "Google Summer of Code 2025 Ideas", "2008 SoC Merged Ideas".
_IDEAS_YEAR_RE = re.compile(r"\b20\d\d\b.*\bideas\b|\bideas\b.*\b20\d\d\b", re.I)

_TEMPLATE_TITLES = {
    *("title", "project title", "idea title", "your title", "name of the project"),
    *("title of idea", "a descriptive title", "one line project"),
}
# A place for the reader's own idea, or a blank to fill in: "Your Own Idea" (stdlib),
# "{Your own project}" (JabRef), "Or Create Your Own" and "[PLACEHOLDER] Project name"
# (Django), "Add {your research idea} to GRASS", "[Your Project Here] (175 hours)".
# Not "Bring your own Adventure or RPG Reimplementation" (ScummVM), which names the work.
_OWN_IDEA_RE = re.compile(
    r"\byour own (?:project |research )?(?:projects?|ideas?)\b|\bcreate your own\W*$|"
    r"\badd your idea\b|\bcustom project proposals?\b|"
    r"[\[{<]\s*(?:your\b[^\]}>]*\b(?:idea|project)|placeholder\b|project title: e\.g)",
    re.I,
)


# Headings that tell applicants what to send, not what to build.
_GUIDANCE_RE = re.compile(
    r"\bhow to apply\b|\bapply as a\b|\bwhat to include\b|\byour (?:proposal|application)\b|"
    r"\b(?:proposal|application) (?:template|guidelines?|format|pdf)\b",
    re.I,
)


def _is_template(idea: ProjectIdea) -> bool:
    """A blank template for new ideas, or advice on what to put in a proposal."""
    title = re.sub(r"[<>\[\]{}]", "", idea.title).strip().lower()
    title = re.sub(r"\s*\([^()]*\)$", "", title)  # Synfig: "A descriptive title (175 hrs)"
    section = (idea.section or "").strip().lower()
    return (
        title in _TEMPLATE_TITLES
        or bool(_OWN_IDEA_RE.search(idea.title))
        or "template" in section
        or title.startswith("template")
        or bool(_GUIDANCE_RE.search(f"{section} / {title}"))
    )


# A list item that opens with a bold name, after an optional short tag: GCC's
# "- **Rust Front-End**. GCC's front-end ..." and "- [Lower prio] **Fortran ...**". The
# name ends at the marker that opened it, so "**Port to x86_64**" keeps its underscore.
_BOLD_LEAD_RE = re.compile(
    r"(\s*)(?:[-*+•]|\d+[.)])\s+(?:\[[^\[\]\n]{1,30}\]\s*)?(\*\*|__)(?=\S)(.{3,200}?)(?<=\S)\2"
)
_BOLD_SPAN_RE = re.compile(r"(\*\*|__)(?=\S)(.{3,200}?)(?<=\S)\1")
# The one heading such a list sits under: "Project Ideas", "Selected Project Ideas",
# "Ideas for 2026". Not "Proposing your own ideas", "Ideas from previous years" or "How
# to apply with one of our ideas": their bold items are steps and old projects.
_IDEAS_LIST_HEADING_RE = re.compile(
    r"(?:list of )?(?:(?:the|our|selected|suggested|proposed|possible|potential|current|open|"
    r"available|new|featured|other|more|additional|gsoc|google summer of code|20\d\d)\s+)*"
    r"(?:project\s+)?ideas?(?:\s+list)?"
    r"(?:\s+for\s+(?:(?:gsoc|google summer of code)\s+)?20\d\d|\s+20\d\d)?"
)
# A bold lead that is a year ("2026", "GSoC 2025 ideas") names a list, not an idea.
_YEAR_LEAD_RE = re.compile(
    r"(?:(?:gsoc|summer of code|ideas?|projects?|list|for)\W+)*(?:19|20)\d\d"
    r"(?:\W+(?:gsoc|ideas?|projects?|list))*\W*",
    re.I,
)
_FIELD_WORD_RE = re.compile(r"difficult|\bhours?\b|\bsized?\b|\bmentor|\bskills?\b", re.I)
_SIZE_STATED_RE = re.compile(
    r"\b(?:sized?|length|duration)\b|\b(?:small|medium|large)\b[\w ,/()-]{0,40}\bprojects?\b", re.I
)
MIN_BOLD_LEAD_IDEAS = 3
MIN_BOLD_LEAD_WORDS = 6


def _is_field_lead(lead: str) -> bool:
    """A bold lead that states a field, not a name: "Medium difficulty", "Expected
    outcome", "Small", "175 hours", "Mentors:"."""
    words = len(lead.split())
    return len(lead) <= 80 and bool(
        lead.rstrip().endswith(":")
        or _norm_label(lead) in _LABEL_LOOKUP
        or _HOURS_RE.search(lead)
        or (words <= 3 and _FIELD_WORD_RE.search(lead))
        or (words <= 2 and (normalize_size(lead)[0] or normalize_difficulty(lead)))
    )


def _prose_words(body: list[str]) -> int:
    """Words an item says about itself, links and their addresses left out."""
    text = " ".join(line[:2000] for line in body[:40])
    text = _URL_RE.sub(" ", re.sub(r"\[[^\]\n]{0,300}\]\([^)\n]{0,2000}\)", " ", text))
    return len(re.findall(r"[^\W\d_]{2,}", text))


def _bold_lead_ideas(lines: list[str], *, source_url: str) -> list[ProjectIdea]:
    """Ideas written as list items under one heading about ideas, each opening in bold.

    GCC's 2026 page keeps its ten ideas as such items under "## Selected Project
    Ideas", and Submitty's seven sit under "### Project Ideas". Read by headings alone
    the GCC page looked like an index of links, so `ideas` opened a manual it links to
    and listed that manual's sections ("Known issues", "Troubleshooting") as GCC's
    ideas (audit, 2026-12-09).

    The rule is narrow on purpose, because a page it reads is no longer followed as an
    index. A first version read any three bold items under a heading with "ideas" in
    it, and took a list of years linking to each year's page, linked sub-project names,
    the steps under "Proposing your own ideas", a Small/Medium/Large legend and a list
    of mentors for ideas (review, 2026-12-10). So: the heading is a list of ideas; an
    item is at the list level of the first one; its bold lead is not a link, a year, or
    a field; it says at least a few words about itself; and half the items state a
    size, difficulty, mentor or skill, as an idea does and a menu does not.
    """
    blocks: list[tuple[str, list[str]]] = []
    section: list[tuple[str, list[str]]] = []
    level: int | None = None
    inside = False

    def close() -> None:
        kept = [(t, b) for t, b in section if _prose_words(b) >= MIN_BOLD_LEAD_WORDS]
        if len(kept) >= MIN_BOLD_LEAD_IDEAS:
            blocks.extend(kept)

    for line in lines:
        head = _heading(line)
        if head:
            close()
            section, level = [], None
            inside = bool(_IDEAS_LIST_HEADING_RE.fullmatch(head[1].lower().strip(" :#")))
            continue
        if not inside:
            continue
        lead = _BOLD_LEAD_RE.match(line[:400])
        title = lead.group(3).strip(" .") if lead else ""
        rest = line[lead.end() :] if lead else ""
        if (
            lead
            and len(lead.group(1)) == (len(lead.group(1)) if level is None else level)
            # "**[Kernel](url)**" and "**Kernel ideas** (url)": the lead is a link.
            and not re.search(r"https?://|\]\(", title)
            and not re.match(r"\s*\(https?://", rest)
            and not _YEAR_LEAD_RE.fullmatch(title)
            and not _is_field_lead(title)
        ):
            level = len(lead.group(1))
            section.append((title, [rest.lstrip(" .:-\u2013")]))
        elif section:
            # A deeper item that opens with a field's name is that field: "  - **Expected
            # outcome** a faster parser" reads as "Expected outcome: a faster parser".
            labelled = lead and _norm_label(title) in _LABEL_LOOKUP
            section[-1][1].append(f"{title}: {rest}" if labelled else line)
    close()
    ideas: list[ProjectIdea] = []
    for title, body in blocks:
        idea = _parse_block(title, body, section=None, source_url=source_url)
        for text in body:
            flat = text[:2000]
            for found in _BOLD_SPAN_RE.finditer(flat):
                span = found.group(2)
                # Only a statement counts: "**Medium difficulty**", "**175 hours**",
                # "a **medium or large** project". Any bold word did at first, and "a
                # **hard requirement** is Rust ... a **small part**" read as a small,
                # hard project (review, 2026-12-10).
                graded = bool(re.search(r"\bdifficulty\b", span, re.I))
                if graded and not idea.difficulty:
                    _assign(idea, "difficulty", span)
                hours = _HOURS_RE.search(span) or _ANY_HOURS_RE.search(span)
                # "**Medium difficulty** project" states no size.
                after = re.sub(r"\*\*|__", "", flat[found.start() : found.end() + 24])
                if not idea.size and (hours or (not graded and _SIZE_STATED_RE.search(after))):
                    _assign(idea, "size", span)
        idea.confidence = "high" if _labelled(idea) >= 2 else "medium"
        ideas.append(idea)
    if sum(1 for idea in ideas if _labelled(idea)) * 2 < len(ideas):
        return []
    return ideas


def _or_bold_leads(doc: IdeasDocument, lines: list[str]) -> IdeasDocument:
    """`doc`, with its bold-lead list items as the ideas when headings gave none."""
    listed = _bold_lead_ideas(lines, source_url=doc.source_url)
    if listed:
        doc.layout, doc.ideas, doc.fallback_ideas = "headings", listed, []
    return doc


def extract_ideas(lines: list[str], *, source_url: str) -> IdeasDocument:
    """Read the ideas on a page that is already split into lines.

    The result's `layout` says what was found: "headings", with the ideas in
    `ideas`; "index", a page that mostly links to other pages, with those pages in
    `sub_pages` and the page's own blocks in `fallback_ideas` when they may still
    be the ideas; or "unstructured", when nothing read as an idea. `ai_policy`
    holds the page's sentences about AI use that sit outside any idea block.
    """
    doc = IdeasDocument(source_url=source_url, fetched_url=source_url)
    doc.headings = [h[1] for line in lines if (h := _heading(line))][:60]
    levels = _candidate_levels(lines)
    if not levels:
        doc.sub_pages = _sub_pages(lines)
        # A page that is mostly links to other pages, such as an umbrella
        # organization's list of its projects, is an index even without headings.
        # Label lines ("Mentors: ...") split out of a paragraph are not more prose.
        prose = sum(1 for line in lines if not _label(line))
        mostly_links = len(doc.sub_pages) >= 3 and len(doc.sub_pages) * 3 >= prose
        doc.layout = "index" if mostly_links else "unstructured"
        doc.ai_policy = ai_policy_sentences("\n".join(lines))
        return _or_bold_leads(doc, lines)

    # Try every candidate level; keep the one whose blocks carry the most labelled fields.
    best: tuple[tuple[int, ...], int, list[ProjectIdea], list[str]] | None = None
    # The first heading that calls itself an idea gives one more reading: only such
    # headings are ideas. It wins when the best other reading found fields only under
    # headings that do not: Open Science Labs' sub-projects write "## Project Idea 1: ..."
    # and state the fields under "### Details".
    marked = next((h[0] for x in lines if (h := _heading(x)) and _NUMBERED_RE.match(h[1])), None)
    readings = [(level, False) for level in levels]
    if marked:
        readings.append((marked, True))
    numbered = False
    for level, by_number in readings:
        blocks, outside = _split_blocks(lines, level, numbered=by_number)
        ideas: list[ProjectIdea] = []
        sections: list[str] = []
        for t, b, s in blocks:
            if _links_to_post(t):
                continue
            if _NO_IDEAS_UNDER_RE.match(s or "") or _FINISHED_RE.match(t):
                continue
            if _is_page_part(t, b, source_url):
                # A page's own section can still state its AI policy: OpenVINO's sits
                # under "Application Template", so the page read as having none.
                sections.extend(_policy_text(b))
                continue
            ideas.append(_parse_block(t, b, section=s, source_url=source_url))
            sections.extend(_policy_text(b, ai_rules_only=True))
        yield_ = sum(_labelled(i) for i in ideas)
        # When as many blocks carry as many fields, the deeper level wins: LibreOffice's
        # "## Filters" holds one "### Add JPEG XL import support", and its empty groups
        # ("## Draw") are not ideas. With no fields anywhere, more blocks still win.
        labelled = sum(1 for i in ideas if _labelled(i))
        key = (yield_, labelled, level if labelled else len(ideas), len(ideas), level)
        if by_number and ideas and best:
            stated = [i for i in best[2] if _labelled(i)]
            numbered = not stated or (
                # Not a part of a named idea: UC OSPO's Omni-ST has a "Project Idea:" below it.
                level <= best[1]
                # Nor a group: "Project 1: Compiler" above two ideas of its own.
                and (
                    len({i.title for i in stated}) <= len(ideas)
                    or (len(ideas) == 1 and level < best[1])
                )
                and not any(_NUMBERED_RE.match(i.title) for i in stated)
                and yield_ >= max(map(_labelled, stated))
            )
        if best is None or numbered or (key > best[0] and not by_number):
            best = (key, level, ideas, [*outside, *sections])
    assert best is not None
    _, level, ideas, outside = best
    # Some pages put ideas at two heading levels: ListenBrainz's 2026 page has three
    # under "## Ideas" as ### and its two Android ideas as ##. A heading above the
    # ideas' level whose own text, before the next heading, holds two idea fields is an
    # idea too. Headings below it ("Prerequisites", "Expected Outcome:") are parts of one.
    known = {i.title.lower() for i in ideas}
    parents = {_without_urls(_clean(i.title)).lower() for i in ideas}
    for depth, title, body, parent in _leaf_sections(lines, level=level):
        if depth == level or _is_non_idea(title) or title.rstrip().endswith(":"):
            continue
        if depth > level and _without_urls(_clean(parent)).lower() in parents:
            continue  # a part of an idea: its "Prerequisites" or "Expected Outcome"
        if _label(title) or _without_urls(_clean(title)).lower() in known:
            continue
        extra = _parse_block(title, body, section=None, source_url=source_url)
        if _labelled(extra) >= 2:
            ideas.append(extra)
            known.add(extra.title.lower())
    for idea in ideas:
        if idea.section and _is_list_heading(idea.section):
            idea.section = None  # "Ideas List / Cronjob Optimization" says nothing more
    # omegaUp's "# Communications" holds "## If you have questions about ...": a block
    # under a section that is not about ideas, with no idea fields, is not an idea.
    ideas = [i for i in ideas if not (_is_aside(i.section) and not _labelled(i))]
    doc.ai_policy = ai_policy_sentences("\n".join(outside))

    # Pages show a blank template for new ideas ("Template / Title", mentors "Mentor,
    # Info"); it has every label and none of the content.
    ideas = [i for i in ideas if not _is_template(i)]
    labelled_blocks = sum(1 for i in ideas if _labelled(i))
    if ideas and labelled_blocks * 2 >= len(ideas):
        # On a mostly labelled page, a block with no recognised field at all is a
        # section heading (intro, collaborations, how to apply), not an idea.
        ideas = [i for i in ideas if i.labelled_fields or i.links]
    with_links = sum(1 for i in ideas if i.links)
    high_blocks = sum(1 for i in ideas if i.confidence == "high")
    own = [i for i in ideas if not _is_section_title(i)]
    first = next((n for n, i in enumerate(own) if i.labelled_fields), 0)
    if 0 < first <= high_blocks and all(i.labelled_fields for i in own[first:]):
        # Every idea on this page states its fields, so what stands above the first one is
        # the page's own text: libssh's "Requirements before starting search for mentor:",
        # AnkiDroid's three sentences on whom to ask. GCC's first idea, "Rust Front-End",
        # states none and stays, because another of its ideas states none either.
        ideas = own[first:]
    if ideas and not numbered and high_blocks == 0 and with_links >= max(1, len(ideas) // 2):
        # No block is clearly an idea and most link elsewhere: an index of other
        # pages. A stray label in prose does not change that.
        doc.layout = "index"
        doc.sub_pages = _sub_pages(lines)
        # Blocks with some labels or paragraphs of prose may still be the ideas
        # themselves; keep them for when the links lead nowhere.
        prose = sum(len(i.description) for i in ideas) / len(ideas) >= 240
        # Prose alone is not enough on a page that never says "project" or "idea": the
        # address of Gambit's 2026 ideas now shows its home page.
        named = any(re.search(r"idea|project", heading, re.I) for heading in doc.headings)
        if labelled_blocks or (prose and named):
            doc.fallback_ideas = [i for i in ideas if not _is_section_title(i)]
        return _or_bold_leads(doc, lines)
    stated = [i for i in ideas if i.labelled_fields]
    about_ideas = any(re.search(r"\bideas\b", h, re.I) for h in [*doc.headings, source_url])
    if not (about_ideas or numbered or high_blocks) and len(stated) * 4 < len(ideas):
        # Hardly any block says anything an idea says: these are the sections of a page
        # about something else. Open Science Labs' menu led to its incubation policy, and
        # its 22 headings ("Graduation Review Workflow") became the organization's ideas.
        # A page that says it is about ideas keeps them: some state no field at all.
        ideas = stated
    ideas = [i for i in ideas if not _is_section_title(i)]
    if not ideas:
        doc.layout = "unstructured"
        doc.sub_pages = _sub_pages(lines)
        return _or_bold_leads(doc, lines)
    doc.layout = "headings"
    doc.ideas = ideas
    return doc


# ---------------------------------------------------------------- ranking


def rank_ideas(
    ideas: list[ProjectIdea],
    *,
    skills: list[str] | None = None,
    size: str | None = None,
    difficulty: str | None = None,
    interests: list[str] | None = None,
    experience: str | None = None,
    hours_per_week: int | None = None,
) -> list[ProjectIdea]:
    """Order ideas by fit; never drops any, so the user sees the whole page.

    Skills are matched as concepts ("reactjs" is React, "C/C++" counts once), and
    each idea says which skills it would teach.
    """
    from git_into_gsoc.matching.concepts import label
    from git_into_gsoc.matching.ideas import fit_idea, idea_concepts, known_skills, required_skills
    from git_into_gsoc.matching.profile import build_profile

    person = build_profile(
        technologies=skills,
        interests=interests,
        experience=experience,
        hours_per_week=hours_per_week,
    )
    ranked = []
    for idea in ideas:
        score = 0.0
        reasons: list[str] = []
        learn: list[str] = []
        if not person.empty:
            skill_keys, domain_keys = idea_concepts(
                skills=idea.skills, text=f"{idea.title} {idea.description}"
            )
            fit = fit_idea(person, skill_keys=skill_keys, domain_keys=domain_keys)
            if fit.have:
                score += 10 * len(fit.have)
                reasons.append("Skills match: " + ", ".join(fit.have))
            if fit.topics:
                score += 6
                reasons.append("About " + ", ".join(fit.topics))
            learn = fit.to_learn
            # Each skill to learn makes the idea a little harder to start.
            score -= 2 * len(learn)
            # A skill the page says is required counts for more than one it mentions.
            required = required_skills(" ".join([idea.description, *idea.skills]))
            missing = [c for c in required if c not in known_skills(person)]
            if missing:
                score -= 8 * min(2, len(missing))
                reasons.append(
                    "Requires " + ", ".join(label(c) for c in missing) + ", which you did not list"
                )
            elif required:
                score += 4
                reasons.append("You have the skills it says are required")
        if size and idea.size == size:
            score += 6
            reasons.append(f"{idea.hours or ''}h size fits".replace(" h ", " "))
        if difficulty and idea.difficulty == difficulty:
            score += 5
            reasons.append(f"Difficulty {difficulty}")
        if idea.confidence == "high":
            score += 2
        if idea.mentors:
            score += 1
        ranked.append(
            idea.model_copy(
                update={"match_score": score, "match_reasons": reasons, "skills_to_learn": learn}
            )
        )
    ranked.sort(key=lambda i: (-i.match_score, i.title))
    return ranked


# ------------------------------------------------------------------ fetch


def _read_as_linked_page(doc: IdeasDocument, lines: list[str], title: str) -> None:
    """Settle what a page linked from an index holds: several ideas, one idea, or none.

    On a page of ideas one block states two idea fields, or most blocks state one
    (HoloViz), or the headings number them (FURY), or a heading says "GSoC ideas"; that
    held for every such page of the 2026 organizations. On GeomScale and DBpedia each
    page is one idea instead, with a heading for each field ("Size", "Skills"), so the
    link names it. Any other page is about something else: Zulip's guide to writing
    integration docs gave "Be easy to follow" as an idea.
    """
    labelled = sum(1 for i in doc.ideas if _labelled(i))
    if labelled >= max(2, len(doc.ideas) / 2) or any(
        i.confidence == "high" or _NUMBERED_RE.match(i.title) for i in doc.ideas
    ):
        return
    if doc.ideas and any(_is_page_title(heading.lower()) for heading in doc.headings):
        return
    doc.ideas, doc.fallback_ideas = [], []
    fields = {_norm_label(h) for h in doc.headings} & _LABEL_LOOKUP.keys()
    if len(fields) >= 2 and len(title.split()) >= 3 and not _GENERIC_LINK_TEXT.match(title):
        idea = _parse_block(title, lines, section=None, source_url=doc.source_url)
        if idea.confidence == "high":
            doc.layout, doc.ideas = "headings", [idea]


def fetch_ideas_document(
    http: CachedHttpClient, url: str | None, ttl: int, *, linked_as: str | None = None
) -> IdeasDocument | None:
    """Fetch and parse an ideas page; None when it cannot be read as a document.

    `linked_as` is the text of the link that led here from an index page.
    """
    target = ideas_document_url(url) if url else None
    if not url or not target:
        return None
    try:
        raw, target = get_page(http, target, ttl)
    except NotFoundError:
        # The raw file name is a guess. A GitHub wiki page can live in a folder
        # (CGAL's GSoC/Project-Ideas.md), differ in case (AboutCode), or be Org mode
        # (R): the page itself, as GitHub renders it, is then the way in. Any other
        # failure (blocked, rate-limited) would fail there too. Only wiki pages: a
        # missing file's page is GitHub's app around nothing.
        if target == url.split("#", 1)[0] or not _GITHUB_WIKI_RE.match(url):
            return None
        try:
            target = url.split("#", 1)[0]
            raw = http.get_text(target, ttl=ttl)
        except HttpError:
            return None
        body = _github_wiki_body(raw, target)
        if body is None:
            return None
        raw = body
    except HttpError:
        return None
    if _GITHUB_REPO_PAGE_RE.match(target) and not _has_github_readme(raw):
        return None
    wiki = _RAW_WIKI_RE.match(target)
    if wiki:
        raw = _wiki_links(
            raw[:MAX_CHARS], f"https://github.com/{wiki.group(1)}/{wiki.group(2)}/wiki/"
        )
    lines = to_lines(raw, base_url=target)
    doc = extract_ideas(lines, source_url=url)
    doc.fetched_url = target
    if not doc.ai_policy:
        _read_linked_policy(http, doc, lines, ttl)
    if _looks_like_html(raw):
        # R lists its projects in a table: Proposal, Hours, Status, Mentors, Languages.
        # Flattened into lines, every cell reads as text and nothing as an idea.
        rows = table_ideas(raw, source_url=url)
        if len(rows) >= MIN_IDEAS_FOR_LAYOUT and len(rows) > len(doc.ideas):
            doc.ideas, doc.fallback_ideas, doc.sub_pages = rows, [], []
            doc.layout = "table"
        listed = script_ideas(raw, source_url=url)
        if len(listed) >= MIN_IDEAS_FOR_LAYOUT and len(listed) > len(doc.ideas):
            doc.ideas, doc.fallback_ideas, doc.sub_pages = listed, [], []
            doc.layout = "script"
    if _MEDIAWIKI_RE.search(raw[:20_000]):
        # OpenStreetMap writes each idea as a {{GSoC idea |title=... |skills=...}}
        # template. The rendered page shows them as boxes this cannot tell apart from
        # the wiki's own; the wikitext names every field.
        wikitext_url = target + ("&" if "?" in target else "?") + "action=raw"
        try:
            ideas = wiki_template_ideas(http.get_text(wikitext_url, ttl=ttl), source_url=url)
        except HttpError:
            ideas = []
        if len(ideas) >= MIN_IDEAS_FOR_LAYOUT:
            doc.ideas, doc.fallback_ideas, doc.sub_pages = ideas, [], []
            doc.layout = "templates"
            doc.fetched_url = wikitext_url
    if linked_as and not ideas_from_link_list(doc, page_url=url, section=linked_as):
        _read_as_linked_page(doc, lines, linked_as)
    return doc


_GITHUB_WIKI_RE = re.compile(r"https?://(?:www\.)?github\.com/[^/]+/[^/]+/wiki/", re.I)
_RAW_WIKI_RE = re.compile(r"https://raw\.githubusercontent\.com/wiki/([^/]+)/([^/]+)/")
# GitHub wiki links: [[Page Name]] or [[link text|Page Name]]. OpenVINO's page links
# its 2026 ideas as [[here|Project ideas for 2026]], which read as no link at all.
# No "[" inside: with it, a line of "[[" repeated scanned to its end from every
# position, and 20,000 of them took 18 seconds (review probe, 2026-11-03).
_WIKI_LINK_RE = re.compile(r"\[\[([^\[\]|\n]+)(?:\|([^\[\]\n]+))?\]\]")


# Jenkins' 2026 ideas page says nothing about AI. It links its GSoC hub, /projects/gsoc,
# and the hub links the rules at /projects/gsoc/ai-usage-policy ("a ban from
# contributing" on a second offence).
_POLICY_PATH_RE = re.compile(r"(?:^|[/_-])(?:ai|llm|genai)(?:[_-][a-z]+){0,2}[_-]polic", re.I)
_HUB_PATH_RE = re.compile(r"(?:gsoc|summer[-_]?of[-_]?code)/?$", re.I)


_SHARED_HOSTS = frozenset({"github.com", "gitlab.com"})


def _site(url: str) -> tuple[str, str]:
    """Host, plus the owner on hosts every project shares: another owner's repository
    on github.com is a different site, and its AI rules are not this org's."""
    parts = urlparse(url)
    host = parts.netloc.lower().removeprefix("www.")
    # A wiki page is read from raw.githubusercontent.com, but links to its own policy
    # on github.com: both are the same owner's GitHub.
    if host == "raw.githubusercontent.com":
        host = "github.com"
    if host not in _SHARED_HOSTS:
        return host, ""
    segments = [s for s in parts.path.split("/") if s]
    if segments[:1] == ["wiki"]:  # raw.githubusercontent.com/wiki/<owner>/<repo>/...
        segments = segments[1:]
    return host, (segments[0].lower() if segments else "")


def _same_site_links(lines: list[str], page: str) -> list[str]:
    home = _site(page)
    links = (
        found.rstrip(".,;:)").split("#", 1)[0] for line in lines for found in _URL_RE.findall(line)
    )
    return [link for link in dict.fromkeys(links) if link != page and _site(link) == home]


def _policy_page(
    http: CachedHttpClient, lines: list[str], page: str, ttl: int
) -> tuple[list[str], str] | None:
    """The sentences of the first AI policy page that `page` links to, and its address."""
    for link in _same_site_links(lines, page):
        if _POLICY_PATH_RE.search(urlparse(link).path):
            try:
                raw, link = get_page(http, link, ttl)
            except HttpError:
                return None
            # On a page that is all policy, a heading is its title, not a rule: Jenkins'
            # "Google Summer of Code (GSoC): AI Usage Policy for Jenkins Contributions".
            text = "\n".join(line for line in to_lines(raw, base_url=link) if not _heading(line))
            return ai_policy_sentences(text), link
    return None


def _read_linked_policy(
    http: CachedHttpClient, doc: IdeasDocument, lines: list[str], ttl: int
) -> None:
    """Quote the AI rules from a policy page on the same site, linked from the ideas
    page or from the GSoC hub page above it. At most three extra requests.

    shortcut: matches link paths only, not link text ("our AI rules"); widen it
    when a real page names its policy page some other way.
    """
    page = doc.fetched_url.split("#", 1)[0]
    found = _policy_page(http, lines, page, ttl)
    if found is None:
        path = urlparse(page).path.rstrip("/")
        hubs = [
            link
            for link in _same_site_links(lines, page)
            if _HUB_PATH_RE.search(urlparse(link).path)
            and path.startswith(urlparse(link).path.rstrip("/") + "/")
        ]
        if hubs:
            try:
                raw, hub = get_page(http, hubs[0], ttl)
            except HttpError:
                return
            found = _policy_page(http, to_lines(raw, base_url=hub), hub, ttl)
    if found and found[0]:
        doc.ai_policy, doc.ai_policy_url = found


def _wiki_links(raw: str, wiki_url: str) -> str:
    """GitHub wiki links written as markdown links to the pages they name."""

    def link(match: re.Match[str]) -> str:
        text, page = match.group(1).strip(), (match.group(2) or match.group(1)).strip()
        if "://" in page:
            return f"[{text}]({page})"
        name = page.split("#", 1)[0]  # [[Ideas#2026]] is a section of the Ideas page
        return f"[{text}]({wiki_url}{quote(name.replace(' ', '-'))})"

    return _WIKI_LINK_RE.sub(link, raw)


# A repository's front page or one of its folders, as GitHub renders it.
_GITHUB_REPO_PAGE_RE = re.compile(
    r"https?://(?:www\.)?github\.com/[^/?#]+/[^/?#]+(?:/tree/[^?#]*)?/?(?:[?#].*)?$", re.I
)


def _has_github_readme(html: str) -> bool:
    """Whether a GitHub repository or folder page shows a README.

    Without one, only GitHub's own labels are left: LabLua's 2026 folder gave
    "Directory actions", "Latest commit" and "History" as ideas. The page around a
    README stays: reading the README alone split cvxpy's one idea into its parts.
    """
    return '<article class="markdown-body' in html


def is_missing_wiki_page(html: str, url: str) -> bool:
    """True when GitHub answered a wiki page's address with the wiki's Home instead."""
    return _github_wiki_body(html, url) is None


def _github_wiki_body(html: str, url: str) -> str | None:
    """The page's own text from a rendered GitHub wiki page, or None when it is gone.

    GitHub sends a missing wiki page to the wiki's Home (Libreswan's 2026 ideas link),
    and its menus ("Navigation Menu", "Clone this wiki locally") are headings that
    hide R's table of projects.
    """
    parsed = urlparse(url)
    if parsed.netloc.lower().removeprefix("www.") != "github.com" or "/wiki/" not in parsed.path:
        return html
    page = parsed.path.rstrip("/").rsplit("/", 1)[-1].lower()
    # ".../wiki/" names the wiki itself, whose page is Home.
    if page not in ("home", "wiki") and re.search(r"<title>\s*Home\s*·", html):
        return None
    start = html.find('id="wiki-body"')
    if start == -1:
        return html
    end = html.find('id="wiki-footer"', start)
    return "<div " + html[start : end if end != -1 else len(html)]


class _TableParser(HTMLParser):
    """Rows of every table: each cell's text and its first link."""

    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.tables: list[list[list[tuple[str, str | None]]]] = []
        self._cell: list[str] | None = None
        self._link: str | None = None
        self._depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self._depth += 1
            if self._depth == 1:
                self.tables.append([])
        elif self._depth == 1 and tag == "tr":
            self._save()
            self.tables[-1].append([])
        elif self._depth == 1 and tag in ("td", "th") and self.tables and self.tables[-1]:
            self._save()
            self._cell, self._link = [], None
        elif tag == "a" and self._cell is not None and self._link is None:
            href = dict(attrs).get("href")
            if href and not href.startswith("#"):
                self._link = urljoin(self.base_url, href) if _parses(href) else None
        elif tag == "br" and self._cell is not None:
            self._cell.append(", ")

    def _save(self) -> None:
        # HTML lets a cell end where the next cell, row, or the table does, without </td>.
        if self._cell is not None and self.tables and self.tables[-1]:
            text = " ".join("".join(self._cell).split())
            self.tables[-1][-1].append((text, self._link))
        self._cell = None

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th"):
            self._save()
        elif tag == "table" and self._depth:
            if self._depth == 1:
                self._save()
            self._depth -= 1

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)


# Table headers, by the field their column fills. "Project", "Proposal", or "Idea"
# needs one more idea field beside it; "Topic", "Title", or "Name" needs two, since an
# event's agenda (Topic, Speaker, Duration) is a table too.
_TABLE_COLUMNS = (
    ("title", re.compile(r"proposal|project|idea|title|topic|^name$", re.I)),
    ("mentors", re.compile(r"mentor", re.I)),
    ("size", re.compile(r"hours|size|length|duration", re.I)),
    ("difficulty", re.compile(r"difficult|level|complexity", re.I)),
    ("skills", re.compile(r"skill|language|technolog|stack|tools|tech\b", re.I)),
)
_STRONG_TITLE = re.compile(r"proposal|project|idea", re.I)
# GCC's wiki lists past years' accepted projects as Project, Student, Mentors.
_PAST_COLUMN = re.compile(r"student|contributor|participant|accepted|\byear\b", re.I)


def table_ideas(html_text: str, *, source_url: str) -> list[ProjectIdea]:
    """Ideas from every table with a title column and enough idea fields.

    CCExtractor keeps one table per area, so all of them count, in page order.
    """
    parser = _TableParser(source_url)
    try:
        parser.feed(html_text[:MAX_CHARS])
    except (ValueError, AssertionError):
        # What html.parser raises on a broken page. A bug in _TableParser itself
        # must surface, not read as "this page lists no ideas".
        return []
    ideas: list[ProjectIdea] = []
    seen: set[str] = set()
    for rows in parser.tables:
        if len(rows) < 2:
            continue
        header = [text.lower() for text, _ in rows[0]]
        if any(_PAST_COLUMN.search(name) for name in header):
            continue
        columns: dict[str, int] = {}
        for index, name in enumerate(header):
            for field, pattern in _TABLE_COLUMNS:
                if field not in columns and pattern.search(name):
                    columns[field] = index
                    break
        if "title" not in columns:
            continue
        needed = 1 if _STRONG_TITLE.search(header[columns["title"]]) else 2
        if len(columns) - 1 < needed:
            continue
        for row in rows[1:]:
            if len(row) <= columns["title"]:
                continue
            title, link = row[columns["title"]]
            # R's first row is "MENTORS-COPY-THIS-TEMPLATE".
            low = title.lower()
            if not title or "template" in low or low in _TEMPLATE_TITLES or low in seen:
                continue
            seen.add(low)
            idea = ProjectIdea(title=_clean(title)[:200], source_url=source_url)
            if link:
                idea.links.append(link)
            for field, index in columns.items():
                if field != "title" and index < len(row) and row[index][0]:
                    _assign(idea, field, row[index][0])
            idea.confidence = "high" if _labelled(idea) >= 2 else "medium"
            ideas.append(idea)
    return ideas


# OpenAstronomy's page is an app that draws its ideas from a list in its own script:
# `var projects = [{"name": ..., "desc": ..., "difficulty": ..., "project_size": [...]}]`.
_SCRIPT_PROJECTS_RE = re.compile(r"\bvar\s+projects\s*=\s*(?=\[)")
_SCRIPT_FIELDS = {
    "desc": "description",
    "difficulty": "difficulty",
    "project_size": "size",
    "tags": "skills",
    "requirements": "skills",
    "mentors": "mentors",
    "issues": "links",
}


def script_ideas(html_text: str, *, source_url: str) -> list[ProjectIdea]:
    """Ideas from a list of projects that a page's own script draws (OpenAstronomy)."""
    text = html_text[:MAX_CHARS]
    match = _SCRIPT_PROJECTS_RE.search(text)
    if not match:
        return []
    try:
        items, _ = json.JSONDecoder().raw_decode(text, match.end())
    except (ValueError, RecursionError):  # a list nested 100,000 deep
        return []
    ideas: list[ProjectIdea] = []
    for item in items if isinstance(items, list) else []:
        title = _clean(str(item.get("name") or "")) if isinstance(item, dict) else ""
        if not title:
            continue
        projects = item.get("collaborating_projects")
        idea = ProjectIdea(
            title=title[:200],
            section=str(projects[0]) if isinstance(projects, list) and projects else None,
            source_url=source_url,
        )
        for key, field in _SCRIPT_FIELDS.items():
            if key == "requirements" and item.get("tags"):
                continue  # sentences ("Proficiency in Python") where tags already name skills
            value = item.get(key)
            joined = ", ".join(map(str, value)) if isinstance(value, list) else str(value or "")
            _assign(idea, field, joined if field != "links" else joined.replace(",", " "))
        idea.confidence = "high" if _labelled(idea) >= 2 else "medium"
        ideas.append(idea)
    return ideas


_MEDIAWIKI_RE = re.compile(r'<meta name="generator" content="MediaWiki', re.I)
# Template parameters, by the field they fill (OpenStreetMap's {{GSoC idea}} uses
# title, summary, skills, useful_skills, length, difficulty, mentors).
_WIKI_PARAMS = {
    "title": "title",
    "name": "title",
    "project": "title",
    "summary": "description",
    "description": "description",
    "skills": "skills",
    "required_skills": "skills",
    "useful_skills": "skills",
    "preferred_skills": "skills",
    "length": "size",
    "size": "size",
    "duration": "size",
    "hours": "size",
    "difficulty": "difficulty",
    "level": "difficulty",
    "mentors": "mentors",
    "mentor": "mentors",
    "possible_mentors": "mentors",
    "outcome": "outcome",
    "expected_outcome": "outcome",
    "expected_results": "outcome",
    "deliverables": "outcome",
}


def _wiki_blocks(text: str) -> list[tuple[int, str]]:
    """(start, body) of each top-level {{...}} template, braces balanced."""
    blocks: list[tuple[int, str]] = []
    depth, start, i = 0, 0, 0
    while i < len(text) - 1:
        pair = text[i : i + 2]
        if pair == "{{":
            if depth == 0:
                start = i
            depth += 1
            i += 2
        elif pair == "}}" and depth:
            depth -= 1
            if depth == 0:
                blocks.append((start, text[start + 2 : i]))
            i += 2
        else:
            i += 1
    return blocks


def _wiki_params(body: str) -> dict[str, str]:
    """`key=value` parameters of one template, split on top-level pipes only."""
    parts: list[str] = []
    depth, current = 0, list[str]()
    for i, char in enumerate(body):
        pair = body[i : i + 2]
        if pair in ("{{", "[["):
            depth += 1
        elif pair in ("}}", "]]") and depth:
            depth -= 1
        if char == "|" and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
    parts.append("".join(current))
    params: dict[str, str] = {}
    for part in parts[1:]:
        key, sep, value = part.partition("=")
        if sep:
            params[key.strip().lower()] = value.strip()
    return params


def _wiki_text(value: str) -> str:
    """Wiki markup to plain text: [[User:A|A]] is A, [https://x text] is text."""
    # No pattern reads past the next opening bracket: when one could, a field of
    # 100,000 "[" was read to its end from every bracket and `ideas` took 90 seconds
    # (audit, 2026-12-09).
    value = re.sub(r"\{\{[^{}]*\}\}", " ", value)
    value = re.sub(r"\[\[(?:[^\[\]|]*\|)?([^\[\]]*)\]\]", r"\1", value)
    value = re.sub(r"\[(?:https?|mailto):[^\s\[\]]+\s+([^\[\]]+)\]", r"\1", value)
    value = re.sub(r"\[(https?://[^\s\[\]]+)\]", r"\1", value)
    value = re.sub(r"'{2,}|<[^<>]+>", " ", value)
    return " ".join(value.split())


def wiki_template_ideas(wikitext: str, *, source_url: str) -> list[ProjectIdea]:
    """Ideas written as MediaWiki templates with a title parameter, one per template."""
    # Read line by line: one pattern for "== Title ==" tried every split of a long run
    # of spaces or "=" signs, so a 5 KB line of "==" and spaces took 38 seconds.
    headings: list[tuple[int, str]] = []
    position = 0
    for line in wikitext[:MAX_CHARS].splitlines(keepends=True):
        text = line.rstrip()
        title = text.strip("=").strip()
        if title and len(text) <= 300 and text.startswith("==") and text.endswith("=="):
            headings.append((position, title))
        position += len(line)
    heading_starts = [start for start, _ in headings]
    ideas: list[ProjectIdea] = []
    for start, body in _wiki_blocks(wikitext[:MAX_CHARS]):
        params = _wiki_params(body)
        title = _wiki_text(params.get("title") or params.get("name") or params.get("project") or "")
        if not title:
            continue
        above = bisect_left(heading_starts, start)
        heading = headings[above - 1][1] if above else ""
        # Every value here is text strangers wrote: it goes through _clean, as the
        # parameters do in _assign.
        section = _clean(_wiki_text(heading))[:120] or None
        idea = ProjectIdea(title=_clean(title)[:200], section=section, source_url=source_url)
        for key, value in params.items():
            field = _WIKI_PARAMS.get(key)
            if field and field != "title" and (text := _wiki_text(value)):
                _assign(idea, field, text)
        for url in _URL_RE.findall(body):
            cleaned = url.rstrip(".,;:]")
            if cleaned not in idea.links:
                idea.links.append(cleaned)
        idea.links = idea.links[:10]
        idea.confidence = "high" if _labelled(idea) >= 2 else "medium"
        ideas.append(idea)
    return ideas
