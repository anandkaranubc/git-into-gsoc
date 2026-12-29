"""What an ideas page holds besides ideas: code, parts of an idea, blanks for the reader's
own idea, the page's own sections, and pages about something else.

Read on all 183 organizations on 2026-12-29, 150 stored "ideas" were one of these. Each
fixture has the shape of the page named in its test, with other words.
"""

from __future__ import annotations

import time

import httpx
import pytest
import respx

from conftest import mock_catalog, read_fixture
from git_into_gsoc.gsoc.project_ideas import extract_ideas, markdown_to_lines, to_lines
from git_into_gsoc.models import IdeasDocument
from git_into_gsoc.service import GSoCToolkit

PAGE = "https://wiki.postgresql.org/wiki/GSoC_2026"  # the fixture org's ideas page


def _read(name: str) -> str:
    return read_fixture(f"ideas/{name}")


def _extract(name: str) -> IdeasDocument:
    return extract_ideas(to_lines(_read(name)), source_url="https://example.org/gsoc")


def _titles(name: str) -> list[str]:
    doc = _extract(name)
    return [idea.title for idea in doc.ideas or doc.fallback_ideas]


@pytest.fixture
def api() -> respx.MockRouter:
    with respx.mock(assert_all_called=False) as router:
        mock_catalog(router)
        router.get(url__regex=r"https://api\.github\.com/repos/.*/git/trees/HEAD.*").mock(
            return_value=httpx.Response(404)
        )
        yield router


def _serve(api: respx.MockRouter, pages: dict[str, str]) -> None:
    for url, name in pages.items():
        api.get(url).mock(return_value=httpx.Response(200, text=_read(name)))


def test_code_in_a_fence_is_not_a_heading() -> None:
    # Ruby and P4: the line above a closing fence read as an underlined heading, and a
    # "# comment" as a heading, so the idea around the code was cut in two.
    ideas = _extract("code_blocks.md").ideas
    assert [i.title for i in ideas] == [
        "Project 1: Typed method arguments",
        "Project 2: Python wrappers for the control API",
    ]
    assert [(i.difficulty, i.size) for i in ideas] == [("easy", "small"), ("medium", "medium")]
    assert ideas[1].skills == ["Python", "Rust"]


def test_an_open_fence_or_a_short_underline_hides_nothing() -> None:
    lines = markdown_to_lines("Intro\n\n```\ncode\n\n## A real heading\n")
    assert "## A real heading" in lines
    # Synfig's reStructuredText underlines are up to two marks shorter than the title.
    text = "Free-form deform (175h)\n~~~~~~~~~~~~~~~~~~~~~\n\nText.\n\nNew audio\n~~~~~~~~~\n"
    assert markdown_to_lines(text) == ["### Free-form deform (175h)", "Text.", "### New audio"]


def test_a_heading_that_comes_back_is_a_part_of_each_idea() -> None:
    # Unikraft: "Description" and "Reading & Related Material" outnumbered the 13 ideas
    # above them, so the snapshot stored the second one 13 times.
    assert _titles("repeated_parts.md") == [
        "Run the kernel as a library",
        "Networking on macOS",
        "A server for remote builds",
    ]


def test_fields_under_a_repeated_heading_belong_to_the_idea_above() -> None:
    # LabLua: the fields stand under "Some explorations to get started".
    ideas = _extract("repeated_field_heading.md").ideas
    assert [(i.title, i.hours) for i in ideas] == [
        ("Port the test suite", 90),
        ("Update the database module", 175),
        ("Extend the websocket module", 350),
        ("A library for terminals", 175),
    ]
    assert ideas[1].skills == ["C", "SQL"]


def test_idea_title_is_a_label_for_the_next_line() -> None:
    # HoloViz: "One line project" and "Technical Details" were stored in place of these.
    assert _titles("idea_title_template.md") == [
        "Read labelled arrays in the dashboard",
        "Let assistants build a dashboard",
    ]


def test_on_a_page_made_of_tickets_only_tickets_are_ideas() -> None:
    # Apache: 37 of 114 stored ideas were headings such as "Phase 1: Analysis and Design".
    ideas = _extract("ticket_list.html").ideas
    assert [i.title for i in ideas] == [
        "Export dashboards as forms",
        "Track sessions in the catalog",
        "Streaming transforms for Python",
        "Show the queue in the console",
        "A driver for the query engine",
    ]


def test_a_place_for_your_own_idea_is_not_an_idea() -> None:
    assert _titles("own_idea_slots.md") == [
        "Speed up the parser",
        "Implement your favorite algorithm",
        "Bring your own adventure game to the engine",
    ]


def test_the_page_s_own_sections_are_not_ideas() -> None:
    # libssh, AnkiDroid, MoFA, Django and AiiDA, in that order, then libssh's old projects.
    assert _titles("page_sections.md") == [
        "Introduce a memory-safe parser",
        "Can the client share one connection?",
        "[GSoC 2026] Drain connections before a restart",
    ]


def test_an_idea_above_the_first_labelled_one_stays_when_others_state_no_field() -> None:
    # GCC's first idea, "Rust Front-End", states no field, and neither does a later one.
    fields = "Project size: 175 hours\nDifficulty: hard\n\n"
    page = (
        "## Rust front end\n\nSee https://example.org/rust\n\n"
        f"## Static analysis\n\n{fields}## Data races\n\n{fields}"
        "## Better OpenMP support\n\nSee https://example.org/openmp\n"
    )
    doc = extract_ideas(markdown_to_lines(page), source_url="u")
    assert len(doc.ideas) == 4 and doc.ideas[0].title == "Rust front end"


@pytest.mark.parametrize("name", ["size_groups.md", "policy_page.md"])
def test_a_page_without_separate_ideas_reads_as_unread(name: str) -> None:
    # RTEMS lists its ideas in a tracker, by size; the count was 3.
    assert _titles(name) == []


def test_an_umbrella_s_menu_does_not_hide_its_projects_pages(api: respx.MockRouter) -> None:
    # Open Science Labs: the menu's links came first, its incubation policy was read, and
    # 22 headings such as "Graduation Review Workflow" were stored as the ideas.
    site = "https://umbrella.example.org"
    _serve(
        api,
        {
            PAGE: "menu_umbrella.html",
            f"{site}/projects/alliance/": "policy_page.md",
            f"{site}/projects/incubation/": "policy_page.md",
            f"{site}/projects/list/": "policy_page.md",
            f"{site}/internships/project-ideas/": "policy_page.md",
            "https://compiler.example.net/wiki/Project-Ideas": "numbered_ideas.md",
            "https://clinic.example.net/wiki/Project-Ideas": "bullet_labels.md",
        },
    )
    data = GSoCToolkit().org_ideas("PostgreSQL")
    assert {(i["section"], i["title"]) for i in data["ideas"]} == {
        ("Array Compiler", "Project Idea 1: Read shared memory arrays"),
        ("Clinic Tools", "Add a scheduler plugin"),
        ("Clinic Tools", "Improve the CLI help"),
    }


def test_a_numbered_heading_holds_the_fields_below_it() -> None:
    (idea,) = _extract("numbered_ideas.md").ideas
    assert idea.title == "Project Idea 1: Read shared memory arrays"
    assert (idea.hours, idea.skills, idea.mentors) == (350, ["C++", "Python"], ["Alice Example"])


def test_numbered_ideas_without_fields_are_still_ideas(api: respx.MockRouter) -> None:
    # FURY numbers its ideas and states no field this reader knows.
    page = "# About\n\nWho we are.\n\n# Project Ideas (2)\n\n"
    for name in ("Project 1. Better documentation", "Project 2. Export scenes"):
        page += f"## {name}\n\nThe goal is to do this well.\n\n"
    index = "# Sub-projects\n\n- [Viewer ideas](https://viewer.example.net/wiki/GSoC-2026)\n"
    index += "- [Site](https://viewer.example.net/)\n- [Chat](https://chat.example.net/)\n"
    api.get(PAGE).mock(return_value=httpx.Response(200, text=index))
    api.get("https://viewer.example.net/wiki/GSoC-2026").mock(
        return_value=httpx.Response(200, text=page)
    )
    data = GSoCToolkit().org_ideas("PostgreSQL")
    assert {i["title"] for i in data["ideas"]} == {
        "Project 1. Better documentation",
        "Project 2. Export scenes",
    }


def test_a_linked_page_that_is_one_idea_is_named_by_its_link(api: respx.MockRouter) -> None:
    # GeomScale: nine linked pages gave "Solutions of tests" and "Datasets", not nine ideas.
    # Zulip: a guide to writing docs gave "Be easy to follow".
    _serve(
        api,
        {
            PAGE: "one_idea_index.md",
            "https://example.net/wiki/sampling": "one_idea_page.md",
            "https://example.net/wiki/project-solver": "one_idea_page.md",
            "https://example.net/wiki/project-volume": "one_idea_page.md",
            "https://example.net/wiki/writing-guide": "policy_page.md",
        },
    )
    data = GSoCToolkit().org_ideas("PostgreSQL")
    ideas = {i["title"]: (i["difficulty"], i["hours"], i["skills"]) for i in data["ideas"]}
    read = ("easy", 175, ["C++", "R"])
    assert ideas["Replace the linear programming solver"] == read
    assert ideas["Show the volume of a shape in R"] == read
    assert not any("guide" in title or "Workflow" in title for title in ideas)


def test_links_to_past_years_ideas_are_not_ideas() -> None:
    # OSGeo's wiki links every year's ideas page since 2007.
    from git_into_gsoc.gsoc.project_ideas import ideas_from_link_list

    doc = IdeasDocument(source_url="u", fetched_url="u")
    base = "https://wiki.example.org/wiki"
    doc.sub_pages = [
        {"title": title, "url": f"{base}/{slug}", "section": "Project ideas"}
        for title, slug in (
            ("Summer of Code 2025 Ideas", "Ideas_2025"),
            ("Main page: How to apply, deadlines", "Ideas_apply"),
            ("Write a parser for maps", "Idea_parser"),
        )
    ]
    listed = ideas_from_link_list(doc, page_url=f"{base}/Ideas", section="")
    assert [i.title for i in listed] == ["Write a parser for maps"]


def test_long_and_repeated_headings_are_read_in_time() -> None:
    # CPU seconds: over 60 for the first and 24 for the second; 1 to 2 for each now.
    for page in (("## a" + " " * 190 + "projects ##\n") * 3000, "## Part\nx\n" * 50_000):
        began = time.process_time()
        extract_ideas(markdown_to_lines(page), source_url="u")
        assert time.process_time() - began < 10


def test_ai_guidelines_under_the_only_idea_are_the_page_s_rules() -> None:
    # Gammapy: the rules follow its one idea, at the level of that idea's parts.
    page = (
        "# Library\n\nAbout us.\n\n# Write models to a new file format\n\n"
        "## The details\n\n* Project size: 350 hours\n* Difficulty: hard\n\n"
        "## Project milestones\n\nFirst the reader.\n\n"
        "## AI guidelines\n\nAny use of AI tools should be disclosed in the application.\n"
    )
    doc = extract_ideas(markdown_to_lines(page), source_url="u")
    assert [i.title for i in doc.ideas] == ["Write models to a new file format"]
    assert doc.ai_policy == ["Any use of AI tools should be disclosed in the application."]


# ---- real ideas that these rules must leave alone (review of the change, 2026-12-29)

FIELDS = "Project size: 175 hours\nDifficulty: medium\nSkills: Python\n\n"


def _found(page: str, url: str = "https://example.org/gsoc") -> list[str]:
    return [i.title for i in extract_ideas(to_lines(page), source_url=url).ideas]


@pytest.mark.parametrize(
    ("title", "url"),
    [
        ("GSoC 2027 project ideas", "https://example.org/gsoc"),
        ("Summer 2027", "https://example.org/gsoc/ideas"),
    ],
)
def test_a_page_of_ideas_that_state_no_fields_is_read(title: str, url: str) -> None:
    names = ["Rewrite the parser", "Add a web interface", "Port it to ARM", "Draw maps"]
    page = f"# {title}\n\n" + "".join(f"## {n}\n\nWe want this done well.\n\n" for n in names)
    assert _found(page, url) == names
    # One labelled idea must not hide the others.
    assert _found(page + "## Sort faster\n\nMentor: Ann Example\n", url) == [*names, "Sort faster"]


def test_a_linked_page_of_ideas_that_state_no_fields_is_read(api: respx.MockRouter) -> None:
    index = "# Sub-projects\n\n- [Viewer ideas](https://viewer.example.net/wiki/GSoC-2026)\n"
    index += "- [Site](https://viewer.example.net/)\n- [Chat](https://chat.example.net/)\n"
    page = "# Viewer GSoC 2026 ideas\n\n## Rewrite the parser\n\nText.\n\n## Draw maps\n\nText.\n"
    api.get(PAGE).mock(return_value=httpx.Response(200, text=index))
    api.get("https://viewer.example.net/wiki/GSoC-2026").mock(
        return_value=httpx.Response(200, text=page)
    )
    data = GSoCToolkit().org_ideas("PostgreSQL")
    assert {i["title"] for i in data["ideas"]} == {"Rewrite the parser", "Draw maps"}


@pytest.mark.parametrize(
    "title",
    [
        "How fast can the parser be?",
        "Completed-task archive view",
        "Train on [your data] locally",
        "Better support for large projects",
        "GSoC 2026 Project 2: a new interface",
    ],
)
def test_a_labelled_idea_keeps_an_unusual_title(title: str) -> None:
    assert _found(f"## {title}\n\n{FIELDS}## Faster parser\n\n{FIELDS}") == [title, "Faster parser"]


def test_the_same_title_in_three_projects_is_three_ideas() -> None:
    page = "".join(
        f"## {project}\n\n### Better docs\n\n{FIELDS}### Port {project}\n\n{FIELDS}"
        for project in ("Alpha", "Beta", "Gamma")
    )
    assert _found(page).count("Better docs") == 3


def test_numbered_headings_do_not_swallow_other_ideas() -> None:
    beside = f"## Project 1: Parser\n\nText.\n\n## New command\n\n{FIELDS}## New docs\n\n{FIELDS}"
    assert _found(beside)[-2:] == ["New command", "New docs"]
    below = (
        f"## Project 1: Compiler\n\n### Faster parser\n\n{FIELDS}### Better errors\n\n{FIELDS}"
        f"## Project 2: Editor\n\n### Dark mode\n\n{FIELDS}### Vim mode\n\n{FIELDS}"
    )
    assert _found(below) == ["Faster parser", "Better errors", "Dark mode", "Vim mode"]


def test_a_numbered_page_keeps_its_ai_rule() -> None:
    page = "# Viewer\n\n" + "".join(f"## Project {n}: Part {n}\n\nText.\n\n" for n in (1, 2, 3))
    page += "## How to apply\n\nAI-generated proposals are not allowed.\n"
    doc = extract_ideas(to_lines(page), source_url="u")
    assert len(doc.ideas) == 3
    assert doc.ai_policy == ["AI-generated proposals are not allowed."]


def test_an_inline_command_or_a_short_line_opens_no_fence() -> None:
    page = (
        f"## Parser\n\n```pip install x```\n\n{FIELDS}## Editor\n\n{FIELDS}"
        f"## Docs\n\n```\nmake\n```\nor\n```\nninja\n```\n\n{FIELDS}## Maps\n\n{FIELDS}"
    )
    assert _found(page) == ["Parser", "Editor", "Docs", "Maps"]


def test_details_under_each_idea_does_not_take_its_name() -> None:
    names = ["Parser rewrite", "New command", "Draw maps"]
    below = "".join(f"## {n}\n\nText.\n\n### Details\n\n{FIELDS}" for n in names)
    assert _found(below) == names
    beside = "".join(f"## {n}\n\nMentor: Ann Example\n\n## Details\n\n{FIELDS}" for n in names)
    assert _found(beside) == names


def test_a_three_letter_underlined_title_opens_no_fence() -> None:
    page = "".join(
        f"{title}\n{'~' * len(title)}\n\n{FIELDS}" for title in ("GUI", "Faster parser", "New docs")
    )
    assert _found(page) == ["GUI", "Faster parser", "New docs"]
