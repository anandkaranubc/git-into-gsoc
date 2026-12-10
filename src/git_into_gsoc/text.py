"""Make text written by strangers safe to show and short enough to read.

Issue bodies, PR titles, CONTRIBUTING files and ideas pages are untrusted
input. Models and people both read them, so hidden characters, HTML comments
and runaway length are stripped before they reach any output. Nothing here
tries to detect intent; it only removes what no honest text needs.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any


def drop_html_comments(text: str, replacement: str = " ") -> str:
    """The text with each closed `<!-- ... -->` replaced."""
    # A pattern for this scans to the end of the text from every "<!--" that is never
    # closed: 20,000 of them (80 KB) in an ideas page took 9 seconds.
    kept: list[str] = []
    position = 0
    while (start := text.find("<!--", position)) != -1:
        end = text.find("-->", start + 4)
        if end == -1:
            break
        kept += [text[position:start], replacement]
        position = end + 3
    kept.append(text[position:])
    return "".join(kept)


_TAG_RE = re.compile(r"</?(?:script|style|iframe|img|svg|object|embed)[^>]*>", re.I)
# Text GitHub renders as nothing readable: an image shows its picture, not its alt text
# (inline `![alt](url "title")` or reference-style `![alt][ref]`); a link reference
# definition shows nothing at all. A 2026-11-01 review put instructions in both, and
# they reached the model word for word. Each nesting group is unambiguous (a character
# is either plain or opens one bracket pair), so a flood of "![" stays linear.
# shortcut: one level of nested [] in alt text and () in a title, and no shortcut
# reference `![alt]` with a matching definition; upgrade to a parser if a review finds
# instructions getting through either way.
_MARKDOWN_IMAGE_RE = re.compile(
    r"!\[(?:[^\[\]]|\[[^\[\]]*\])*\](?:\((?:[^()]|\([^()]*\))*\)|\[[^\[\]]*\])"
)
# A GitHub footnote (`[^1]: ...`) is rendered at the foot of the page, so it stays.
_LINK_REFERENCE_RE = re.compile(r"^[ \t]*\[[^\]\n^][^\]\n]*\]:[ \t]*\S+.*$", re.M)
# The `hidden` attribute (not `class="visually-hidden"` or `hidden-xs`, which are visible
# text on GitHub) and the two styles GitHub's sanitizer leaves in place. `\w++` is
# possessive: with `\w+`, "<" followed by 20,000 letters and no ">" made the engine hand
# letters back one at a time, 2.6 s there and 25 s on a 64 KB body (review of #426).
_HIDDEN_OPEN_RE = re.compile(
    r"<(\w++)[^<>]*(?:\shidden(?=[\s=/>])|display\s*:\s*none|visibility\s*:\s*hidden)[^<>]*>",
    re.I,
)
_INVISIBLE = {
    "\u200b",  # zero width space
    "\u200c",
    "\u200d",
    "\u2060",
    "\ufeff",
    "\u00ad",  # soft hyphen
    "\u3164",  # Hangul filler: category Lo, so the Cf check misses it; same for the three below
    "\u115f",
    "\u1160",
    "\uffa0",
}


def _is_hidden(char: str) -> bool:
    if char in _INVISIBLE:
        return True
    code = ord(char)
    # Unicode tag characters ("ASCII smuggling") up to U+E007F, and the variation
    # selectors U+E0100 to U+E01EF: nothing draws them, and one per byte after an emoji
    # carries a hidden message to a model (health audit, 2026-12-09). They also pick
    # glyph variants in Japanese names; the character itself stays.
    if 0xE0000 <= code <= 0xE01EF:
        return True
    category = unicodedata.category(char)
    return category in {"Cf", "Cc"} and char not in "\n\t"


# Control characters other than tab and newline, including ESC, which starts the
# terminal escape sequences that can retitle a window or write to the clipboard.
_ASCII_CONTROL_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


# The older selectors U+FE00 to U+FE0F stay, because real text needs them: U+FE0F makes
# a heart or a keycap an emoji, and U+FE00 picks a CJK or maths variant. Real text has
# one after a character, never two in a row, so a run (16 values each, enough to hide
# text) keeps only its first.
_SELECTOR_RUN_RE = re.compile("([\ufe00-\ufe0f])[\ufe00-\ufe0f]+")


def strip_hidden(text: str) -> str:
    """Remove characters that are invisible to people or that control the terminal."""
    if text.isascii():
        return _ASCII_CONTROL_RE.sub("", text)
    kept = "".join(ch for ch in text if not _is_hidden(ch))
    return _SELECTOR_RUN_RE.sub(r"\1", kept)


def strip_hidden_all(value: Any) -> Any:
    """``strip_hidden`` on every string in JSON-like data; other values pass through."""
    if isinstance(value, str):
        return strip_hidden(value)
    if isinstance(value, dict):
        return {strip_hidden_all(key): strip_hidden_all(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [strip_hidden_all(item) for item in value]
    return value


# Phone keyboards and macOS type a curly apostrophe (U+2019) in "I'm"; patterns are
# written with a straight one. Curly double quotes are folded the same way.
_TYPOGRAPHIC = str.maketrans(
    {"\u2019": "'", "\u2018": "'", "\u02bc": "'", "\u201c": '"', "\u201d": '"'}
)


def straight_quotes(text: str) -> str:
    """Text with curly apostrophes and quotes made straight, for pattern matching."""
    return (text or "").translate(_TYPOGRAPHIC)


def _drop_hidden_elements(text: str) -> str:
    """Remove elements with a `hidden` attribute, `display:none` or `visibility:hidden`,
    content included.

    A loop rather than one regex with a backreference: `<p hidden>` repeated 20,000
    times with no closing tag made that regex rescan the text from every opener.
    """
    kept: list[str] = []
    pos = 0
    unclosed: set[str] = set()  # a name with no closing tag ahead is searched once
    for match in _HIDDEN_OPEN_RE.finditer(text):
        if match.start() < pos:
            continue
        name = match.group(1).lower()
        end = match.end()
        if name not in unclosed:
            close = re.compile(rf"</{name}\s*>", re.I).search(text, end)
            if close is None:
                unclosed.add(name)
            else:
                end = close.end()
        kept.append(text[pos : match.start()])
        pos = end
    kept.append(text[pos:])
    return " ".join(kept)


def clean_untrusted(text: str | None, *, limit: int = 400, markdown: bool = True) -> str:
    """Strip hidden characters and text GitHub hides, collapse whitespace, cap length.

    ``markdown=False`` keeps images and link reference definitions, for plain text.
    """
    if not text:
        return ""
    value = drop_html_comments(str(text))
    if markdown:
        value = _MARKDOWN_IMAGE_RE.sub(" ", value)
    value = _drop_hidden_elements(value)
    if markdown:
        value = _LINK_REFERENCE_RE.sub(" ", value)
    value = _TAG_RE.sub(" ", value)
    value = strip_hidden(value)
    value = re.sub(r"[ \t\r\f\v]+", " ", value)
    value = re.sub(r"\n\s*\n+", "\n", value).strip()
    if len(value) > limit:
        value = value[: limit - 1].rstrip() + "…"
    return value


def clean_title(text: str | None, *, limit: int = 256) -> str:
    """``clean_untrusted`` for an issue or pull request title.

    GitHub and GitLab show a title as plain text, so nothing in it is hidden. The
    markdown rules emptied every stdlib title of the form "[RFC]: Add C implementation
    for ...", which reads like a link reference definition.
    """
    return clean_untrusted(text, limit=limit, markdown=False)
