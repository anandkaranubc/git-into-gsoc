"""Render the Markdown docs as pages on the site.

    python3 scripts/build_docs.py              # writes site/docs/ and adds the pages to site/sitemap.xml
    python3 scripts/build_docs.py --out DIR    # writes somewhere else (tests)

docs/ stays the only copy of the text. This writes an HTML view of it at deploy time
so a search like "how to find GSoC organizations" can land on the guide itself: search
engines rarely rank a GitHub blob page, and the project site had no indexable text
beyond the home page. The Pages workflow runs this after build_site.py, and the output
is not committed.
"""

from __future__ import annotations

import argparse
import re
from html import escape
from pathlib import Path
from typing import Any

from build_site import (
    DESCRIPTION_CHARS,
    FOOT,
    PATH,
    REPO_URL,
    SITE_URL,
    _head,
    breadcrumbs,
    watch_link,
)
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
LINK = re.compile(r"(?<!!)\]\(([^)\s]+)\)")
# Markup to drop when a paragraph becomes a meta description: link text is kept.
INLINE_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
SKIP_BLOCK = re.compile(r"^(?:#|\||```|>|[-*] |\d+\. )")
LIST_ITEM = re.compile(r"(?m)^\s*(?:[-*]|\d+\.) ")


def slugify(value: str) -> str:
    """GitHub's heading anchor, so links written for GitHub keep working on the site."""
    text = re.sub(r"[^\w\- ]", "", value.strip().lower())
    return text.replace(" ", "-")


# The only raw HTML a docs page may carry: a fold and its label, as GitHub also shows them,
# and a plain comment. CommonMark passes any other tag through untouched, so a pull request
# could add a <script> that GitHub's preview of the page hides and the site runs.
# What is allowed is removed and nothing that starts a tag may be left. Looking for whole
# tags to refuse missed three shapes a browser still runs (found in review, 2027-01-02): a
# tag with no closing bracket, which the browser closes at the next one, and the comment
# forms "<!-->" and "--!>", which end a comment early.
ALLOWED_HTML = re.compile(r"</?(?:details|summary)>|<!--(?!-?>)(?:(?!--)[^>])*-->", re.S)


def refuse_raw_html(tokens: list[Any], page: str = "a docs page") -> None:
    """Stop the build on raw HTML in a docs page other than a fold or a comment."""
    for token in tokens:
        if token.type in ("html_block", "html_inline"):
            left = ALLOWED_HTML.sub("", token.content)
            if "<" in left:
                shown = left[left.index("<") :].strip()[:60]
                raise ValueError(
                    f"Raw HTML {shown!r} in {page}. Only <details>, <summary> and "
                    "<!-- comments --> are allowed: write the rest as Markdown."
                )
        refuse_raw_html(token.children or [], page)


def to_html(text: str, page: str = "a docs page") -> tuple[str, list[tuple[str, str]]]:
    """Markdown to HTML by CommonMark rules with tables, as GitHub renders the docs.

    Also returns the page's second-level headings (anchor, text) for a table of contents.
    Python-Markdown was tried first and follows older rules: a two-space nested list
    flattened and a fenced block inside a list item became inline code.
    """
    md = MarkdownIt("commonmark").enable("table")
    tokens = md.parse(text)
    refuse_raw_html(tokens, page)
    sections: list[tuple[str, str]] = []
    for i, token in enumerate(tokens):
        if token.type == "heading_open":
            children = tokens[i + 1].children or []
            # shortcut: no dedupe of repeated headings, add GitHub's -1 suffix if a page gets one
            heading = "".join(c.content for c in children)
            token.attrSet("id", slugify(heading))
            if token.tag == "h2":
                sections.append((slugify(heading), heading))
    html = md.renderer.render(tokens, md.options, {})
    # A code block scrolls sideways when a line is long, and a keyboard can only scroll
    # what it can focus: 72 blocks in the docs could not be reached. The home page's
    # terminal blocks carry the same attribute.
    # A wide table scrolls sideways the same way; Safari gives a keyboard no other way to reach it.
    html = html.replace("<table>", '<table tabindex="0">')
    return html.replace("<pre>", '<pre tabindex="0">'), sections


# A page with fewer sections than this reads faster without a table of contents.
TOC_MIN = 3
# On a phone the contents are one more thing to scroll past, so only long pages carry them there.
TOC_FOLD_MIN = 6


def _entries(sections: list[tuple[str, str]]) -> str:
    return "".join(f'<li><a href="#{escape(a)}">{escape(t)}</a></li>' for a, t in sections)


def toc(sections: list[tuple[str, str]]) -> str:
    if len(sections) < TOC_MIN:
        return ""
    return f'<nav class="toc" aria-label="On this page"><p>On this page</p><ol>{_entries(sections)}</ol></nav>\n'


def toc_fold(sections: list[tuple[str, str]]) -> str:
    """The same contents folded into the page, for windows with no room beside it. The command
    reference is 50 phone screens long and had no way in."""
    if len(sections) < TOC_FOLD_MIN:
        return ""
    return f'<details class="toc-fold"><summary>On this page</summary><ol>{_entries(sections)}</ol></details>\n'


def nav_title(source: Path) -> str:
    """A page's name in the docs navigation: its first heading, up to a colon."""
    heading = re.match(r"# (.+)", source.read_text(encoding="utf-8"))
    return (heading.group(1) if heading else source.stem).split(":")[0]


# The guide pages about the terminal tool, which nobody needs for the five steps.
TOOL = ("02-install", "03-connect-your-ai-assistant", "08-track-progress")
# Google's rules in plain words: the answers people search for, each quoting its source.
RULES = ("who-can-apply", "how-many-proposals")
# Written for people who change the tool. The guide's first page links them; the list beside
# every page is for readers.
MAINTAINERS = {"architecture", "distribution", "releasing", "research", "watch-someone-try-it"}


def docs_nav(current: Path, root: str) -> str:
    """The pages a reader needs, with the open one marked: the five steps, then the tool, then
    the references.

    Wide screens show it beside the page (site/styles.css, ".docs-nav"), where the same
    space was empty before. Narrow screens leave it out: the line above the title and the
    "Next" link at the foot of each step do the same job there.
    """

    def items(sources: list[Path]) -> str:
        here = ' aria-current="page"'
        return "".join(
            f'<li><a href="{root}{page_path(s)}"{here if s == current else ""}>'
            f"{escape(nav_title(s))}</a></li>"
            for s in sources
        )

    steps = [ROOT / f"{href.rstrip('/')}.md" for _, href, _ in PATH]
    tool = [DOCS / "guide" / f"{name}.md" for name in TOOL]
    rules = [DOCS / f"{name}.md" for name in RULES]
    rest = sorted(p for p in DOCS.glob("*.md") if p.stem not in {"README", *MAINTAINERS, *RULES})
    home = ' aria-current="page"' if current == DOCS / "README.md" else ""
    return (
        '<nav class="docs-nav" aria-label="Guide and reference pages">'
        f'<p><a href="{root}docs/"{home}>Guide</a></p><ul>{items(steps)}</ul>'
        f"<p>Rules in plain words</p><ul>{items(rules)}</ul>"
        f"<p>The free tool</p><ul>{items(tool)}</ul>"
        f"<p>Reference</p><ul>{items(rest)}</ul></nav>\n"
    )


def place(path: str, root: str) -> str:
    """The line above a title: where this page is. The guide's own first page needs none."""
    if path == "docs/":
        return ""
    steps = [href for _, href, _ in PATH]
    where = f" / Step {steps.index(path) + 1} of {len(steps)}" if path in steps else ""
    return f'<nav class="crumbs" aria-label="Breadcrumb"><a href="{root}docs/">Guide</a>{where}</nav>\n'


def page_path(source: Path) -> str:
    """Site path for a docs file: docs/README.md -> docs/, docs/guide/x.md -> docs/guide/x/."""
    rel = source.relative_to(ROOT).with_suffix("")
    if rel.name == "README":
        rel = rel.parent
    return f"{rel.as_posix()}/"


def rewrite_links(text: str, source: Path, root: str) -> str:
    """Point relative links at the rendered page, or at GitHub for files outside docs/."""

    def replace(match: re.Match[str]) -> str:
        target = match.group(1)
        if re.match(r"(?:https?:|mailto:|#)", target):
            return match.group(0)
        file_part, _, fragment = target.partition("#")
        dest = (source.parent / file_part).resolve()
        if dest.suffix == ".md" and dest.is_relative_to(DOCS):
            href = root + page_path(dest)
        else:
            href = f"{REPO_URL}/blob/main/{dest.relative_to(ROOT).as_posix()}"
        return f"]({href}{'#' + fragment if fragment else ''})"

    return LINK.sub(replace, text)


# The browser tab and search result title of a guide step, where the page's own heading
# does not say what a person would type. "Prepare your proposal" and "Find organizations"
# name neither GSoC nor the question. The heading on the page, the breadcrumb and the
# menu keep the short name.
SEARCH_TITLE = {
    "docs/": "GSoC beginner guide, in five steps",
    "docs/guide/01-understand-gsoc/": "What is GSoC, and how does applying work?",
    "docs/guide/04-find-organizations/": "How to find a GSoC organization that fits you",
    "docs/guide/05-choose-an-issue/": "How to pick a repository and a good first issue",
    "docs/guide/06-first-contribution/": "How to make your first open source contribution",
    "docs/guide/07-prepare-a-proposal/": "How to write a GSoC proposal",
    "docs/who-can-apply/": "Who can apply to GSoC 2027? Eligibility in plain words",
    "docs/how-many-proposals/": "How many proposals can you submit to GSoC 2027?",
}


def description(text: str) -> str:
    """The first prose paragraph, plain and cut to a search snippet at a word boundary."""
    blocks = text.split("\n\n")
    for i, block in enumerate(blocks[1:], 1):
        line = block.strip()
        if line and not SKIP_BLOCK.match(line):
            # docs/assistants.md opens "gives an assistant two things:" before a list, and
            # that alone made a 44-character snippet: carry on into the list.
            following = blocks[i + 1].strip() if i + 1 < len(blocks) else ""
            if line.endswith(":") and LIST_ITEM.match(following):
                line += " " + LIST_ITEM.sub("", following)
            plain = (
                INLINE_LINK.sub(r"\1", line.replace("\n", " ")).replace("**", "").replace("`", "")
            )
            if len(plain) <= DESCRIPTION_CHARS:
                return plain
            return plain[:DESCRIPTION_CHARS].rsplit(" ", 1)[0].rstrip(",;:") + "..."
    return ""


# The video moments each guide step shows: (context, section). A context is a journey phase
# or page in videos.json "placements"; a section is a heading's anchor, and the clip goes
# under that section's first paragraph, beside the very thing it shows. None means the top.
WATCH: dict[str, tuple[tuple[str, str | None], ...]] = {
    "01-understand-gsoc": (
        ("learn", "what-applying-involves"),
        ("plan", "where-you-are-in-the-year"),
        ("ai_policy", "ai-assistance"),
    ),
    "04-find-organizations": (("discover", None),),
    "05-choose-an-issue": (
        ("evaluate", "will-a-newcomers-pr-land-here"),
        ("orient", "get-your-bearings-in-the-repository"),
        ("community", "introduce-yourself-to-the-community"),
        ("find_issues", "find-an-issue-that-is-actually-free"),
        ("issue_available", "find-an-issue-that-is-actually-free"),
    ),
    "06-first-contribution": (("contribute", None), ("iterate", "see-it-through-review")),
    "07-prepare-a-proposal": (("proposal", None), ("track", "after-the-results")),
}


def add_watch(body: str, source: Path, root: str) -> str:
    """The page's video moments, each under the first paragraph of the part it shows."""
    places: dict[str | None, list[str]] = {}
    for context, section in WATCH.get(source.stem, ()):
        link = watch_link(context, root, f"guide-{source.stem[:2]}")
        if link and link not in [x for links in places.values() for x in links]:
            places.setdefault(section, []).append(link)
    for section, links in places.items():
        box = f'<p class="watch-box">{" ".join(links)}</p>\n'
        start = 0 if section is None else body.find(f'id="{section}"')
        if start < 0:
            raise ValueError(f"{source.name}: no heading #{section} for its video")
        end = body.find("</p>", start) + len("</p>")
        # Chapter 5's "The signals that matter most for you:" once had its box between it
        # and its list; a lead-in ending in a colon keeps its list or command, so go above it.
        if section is not None and body[end - len("</p>") - 1] == ":":
            end = body.rfind("<p>", start, end)
        body = body[:end] + "\n" + box + body[end:]
    return body


def _path_rows(body: str, root: str) -> str:
    """The five steps as the home page draws them, in place of the plain list."""
    rows = "".join(
        f'<li><h2><a href="{root}{href}">{escape(name)}</a></h2><p>{escape(says)}</p></li>'
        for name, href, says in PATH
    )
    steps = re.sub(r"<ol>.*?</ol>", f'<ol class="journey">{rows}</ol>', body, count=1, flags=re.S)
    return steps.replace("<h1", '<h1 class="pixel"', 1)


def _next_row(match: re.Match[str]) -> str:
    """The way on, as the clearest thing at the end of a step."""
    words = match[2][0].upper() + match[2][1:]
    return f'<p class="next-step">{match[1]}<small>Next</small> {words}</a></p>'


def render(source: Path) -> str:
    """One docs page as a full HTML document."""
    text = source.read_text(encoding="utf-8")
    heading = re.match(r"# (.+)", text)
    title = re.sub(r"^\d+\. ", "", heading.group(1) if heading else source.stem)
    path = page_path(source)
    root = "../" * path.count("/")
    body, sections = to_html(rewrite_links(text, source, root), source.relative_to(ROOT).as_posix())
    body = re.sub(r'<p>(<a href="[^"]+">)Next: ([^<]+)</a></p>', _next_row, body)
    watched = add_watch(body, source, root)
    has_video = watched != body
    body = watched
    if path == "docs/":
        body = _path_rows(body, root)
    # The contents go under the introduction, before the first section.
    if fold := toc_fold(sections):
        first = body.index("<h2")
        body = body[:first] + fold + body[first:]
    crumbs = [("git into gsoc", SITE_URL), ("Guide", f"{SITE_URL}docs/")]
    if path != "docs/":
        crumbs.append((title, f"{SITE_URL}{path}"))
    source_rel = source.relative_to(ROOT).as_posix()
    return (
        # The skip link lands on the article, past the list of pages: aimed at <main> it left a
        # keyboard reader 23 links to step through on a wide screen.
        _head(
            f"{SEARCH_TITLE.get(path, title)} | git into gsoc", description(text), root, path
        ).replace('<a class="skip" href="#main">', '<a class="skip" href="#content">', 1)
        + breadcrumbs(crumbs)
        + f'<div class="wrap doc-grid">\n{docs_nav(source, root)}<article class="doc" id="content" tabindex="-1">\n'
        + place(path, root)
        + body
        + f'\n<p class="fine"><a href="{REPO_URL}/edit/main/{source_rel}">Edit this page on GitHub</a></p>'
        f"\n</article>\n{toc(sections)}</div>\n"
        + (f'<script src="{root}short.js" defer></script>\n' if has_video else "")
        + FOOT
    )


def add_to_sitemap(sitemap: Path, paths: list[str]) -> None:
    """Append the docs pages to the sitemap build_site.py wrote, or start one."""
    urls = "".join(f"<url><loc>{escape(SITE_URL + p)}</loc></url>" for p in paths)
    if sitemap.is_file():
        text = sitemap.read_text(encoding="utf-8")
        if urls and urls[: urls.index("</url>") + 6] in text:
            return
        sitemap.write_text(text.replace("</urlset>", f"{urls}</urlset>"), encoding="utf-8")
    else:
        sitemap.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n',
            encoding="utf-8",
        )


def build(out: Path) -> list[str]:
    """Write every docs page under ``out`` and return their site paths."""
    paths = []
    for source in sorted(DOCS.rglob("*.md")):
        path = page_path(source)
        target = out / path / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render(source), encoding="utf-8")
        paths.append(path)
    # A renamed page would lose its title without a word.
    if unknown := sorted(set(SEARCH_TITLE) - set(paths)):
        raise SystemExit(f"SEARCH_TITLE names pages that docs/ does not have: {unknown}")
    add_to_sitemap(out / "sitemap.xml", paths)
    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render docs/ as pages in the site folder.")
    parser.add_argument("--out", type=Path, default=ROOT / "site", help="site folder to write into")
    args = parser.parse_args(argv)
    paths = build(args.out)
    print(f"wrote {len(paths)} docs pages under {args.out / 'docs'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
