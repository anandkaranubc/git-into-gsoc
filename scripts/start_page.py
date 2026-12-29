"""What the site's start page runs in the browser, and what its test runs natively.

The page (``site/start/``) runs this file in Pyodide, a build of CPython for the
browser, with the real ``git_into_gsoc`` package unpacked beside it. So the ranking
is the matching package itself, not a port of it, and ``tests/unit/test_start_page.py``
runs the same functions in ordinary CPython to show they rank exactly as the CLI does.
Nothing here may import anything outside the package and the standard library: the
browser has only those.
"""

from __future__ import annotations

import json
import re
from typing import Any

from git_into_gsoc.coach import (
    GSOC_LENGTH_URL,
    PROJECT_HOURS,
    fitting_size,
    longest_weeks,
    project_weeks,
    standard_weeks,
)
from git_into_gsoc.matching.profile import build_profile
from git_into_gsoc.matching.rank import OrgIndex, OrgMatch
from git_into_gsoc.models import OrgSummary
from git_into_gsoc.onboarding import next_steps_after_start, parse_topics
from git_into_gsoc.validation import split_csv

# As `start` shows: three organizations, with two spares in case one sits the year out.
LIMIT = 3
SPARES = 2
# Besides letters and digits, what a command's quoted argument may hold: nothing here is
# read specially inside double quotes by sh, bash, zsh, cmd.exe or PowerShell.
_SAFE = frozenset(" -_.,+#/:()&|°'@")


def load_index(data: dict[str, Any]) -> OrgIndex:
    """The ranking index from the JSON ``scripts/build_site.py`` writes beside the page."""
    orgs = [OrgSummary.model_validate(raw) for raw in data["orgs"]]
    return OrgIndex.build(
        orgs,
        descriptions=data["descriptions"],
        signals=data["signals"],
        reference_year=int(data["year"]),
    )


def shell_quote(value: str) -> str:
    """One argument of a command the visitor may paste into a terminal.

    A link to the page can carry the first answer, and `/start/#know=python, $(touch x)`
    once came back as `--tech "python, $(touch x)"`: pasted into sh, the `$(...)` ran.
    Quoting it the POSIX way with single quotes then broke Windows, where the page also
    says to paste: cmd.exe does not read `'` as a quote, so `'a & calc'` ran calc, and
    PowerShell takes a curly quote (U+2019) as the end of a single-quoted string.
    No one way of quoting holds in all five shells, so the value always goes in double
    quotes and every character one of them reads specially inside those is dropped.
    "c++", "C#", "node.js", "R&D" and words in any script come through whole.
    """
    kept = "".join(
        " " if c.isspace() else c for c in value if c.isalnum() or c.isspace() or c in _SAFE
    )
    return '"' + " ".join(kept.split()) + '"'


def ideas_line(ideas: dict[str, Any], year: int | None) -> str:
    """An organization's ideas in one short line; "" when none could be read."""
    count = int(ideas.get("count") or 0)
    if not count:
        return ""
    line = f"{count} idea{'s' if count != 1 else ''}" + (f" in {year}" if year else "")
    difficulty = {k: int(v) for k, v in (ideas.get("difficulty") or {}).items()}
    spread = ", ".join(
        f"{difficulty[d]} {d}" for d in ("easy", "medium", "hard") if difficulty.get(d)
    )
    stated = sum(difficulty.values())
    if not spread:
        return line
    if stated < count:
        return f"{line}; {stated} say how hard: {spread}"
    return f"{line}: {spread}"


def _org(match: OrgMatch, ideas: dict[str, Any], year: int) -> dict[str, Any]:
    # Why it matched, in words; the ideas have a line of their own, and history is on its page.
    history = ("Accepted in", "Took part")
    reasons = [
        r.removeprefix("Topic: ")
        for r in match.reasons()
        if not r.startswith(history) and "ideas page" not in r and " accepted in " not in r
    ]
    return {
        "name": match.org.name,
        "slug": match.org.slug,
        "description": match.org.description,
        "fit": match.fit,
        "why": reasons[:3],
        "ideas": ideas_line(ideas, year),
        "evidence": match.evidence(),
        # What the visitor's hours allow is said once, under the cards (hours_advice): two cards
        # and a paragraph once gave the same warning three times.
        "caveats": [c for c in match.caveats if not SAID_ELSEWHERE.match(c)][:2],
    }


# Caveats another line already gives: the hours (below the cards) and the card's ideas line.
SAID_ELSEWHERE = re.compile(
    r"At \d+ hours a week its |\d+ of the \d+ ideas that state a difficulty"
)


def shared_fit(organizations: list[dict[str, Any]]) -> str | None:
    """The fit every card has, said once above them instead of a badge on each."""
    fits = {org["fit"] for org in organizations}
    return fits.pop() if len(organizations) > 1 and len(fits) == 1 else None


def _and(words: list[str]) -> str:
    return " and ".join(words)


def hours_advice(hours: int | None) -> dict[str, str] | None:
    """Which project sizes fit the visitor's hours, starting with what is possible.

    The sums are the package's own (coach.py), so the page and `start` never disagree; the
    words are the page's, because the terminal's one long sentence read as "you cannot".
    None when every size fits with room to spare.
    """
    if not hours:
        return None
    weeks, fit = project_weeks(hours), fitting_size(hours)
    if not fit["too_long"] and not fit["tight"]:
        return None
    most = longest_weeks(PROJECT_HOURS["small"])
    if "small" in fit["too_long"]:
        return {
            "lead": f"{hours} hours a week is enough to start contributing now.",
            "rest": f"It is not enough for a GSoC project yet: a small one is about "
            f"{PROJECT_HOURS['small']} hours, and Google allows it {most} weeks at most. Apply "
            "when you have about 12 hours a week, or at least 8 if your mentor and the "
            "organization's admin agree to a longer project.",
            "url": GSOC_LENGTH_URL,
        }
    # When every size that fits is tight, only the smallest is worth advising.
    choose = fit["comfortable"] or fit["tight"][:1]
    expect = [
        f"about {weeks[size]} weeks for a {size} one ({PROJECT_HOURS[size]} hours)"
        for size in choose
    ]
    rest = f"Expect {_and(expect)}."
    longer = [s for s in choose if weeks[s] > standard_weeks(PROJECT_HOURS[s])]
    if longer:
        standard = _and([str(standard_weeks(PROJECT_HOURS[s])) for s in longer])
        rest += (
            f" The standard is {standard}, so agree the longer dates with your mentor and the "
            "organization's admin."
        )
    rushed = [s for s in fit["tight"] if s not in choose]
    if rushed:
        rest += (
            f" A {_and(rushed)} one would leave little room for exams or setbacks in the "
            f"{longest_weeks(PROJECT_HOURS[rushed[0]])} weeks Google allows."
        )
    if fit["too_long"]:
        rest += f" A {_and(fit['too_long'])} one does not fit."
    return {
        "lead": f"{hours} hours a week is enough for a {' or '.join(choose)} project.",
        "rest": rest,
        "url": GSOC_LENGTH_URL,
    }


def answer(
    index: OrgIndex,
    *,
    technologies: str = "",
    interests: str = "",
    hours: int | None = None,
    experience: str | None = None,
    limit: int = LIMIT,
) -> dict[str, Any]:
    """Rank for one visitor's four answers, shaped like what `start` prints.

    An organization that said it will not take part in the coming year goes after
    the others and, when that pushes it off the list, is named as set aside, as
    `start` does after its live check.
    """
    hours = int(hours) if hours and int(hours) > 0 else None
    person = build_profile(
        technologies=split_csv(technologies),
        interests=parse_topics(interests),
        experience=experience,
        hours_per_week=hours,
    )
    matches = index.rank(person, limit=limit + SPARES) if not person.empty else []
    sitting_out = [m for m in matches if (m.participation or {}).get("status") == "not_taking_part"]
    ordered = [m for m in matches if m not in sitting_out] + sitting_out
    ideas = {p.org.slug: p.ideas for p in index.profiles}
    year = index.signals_year or index.reference_year
    shown = [_org(m, ideas.get(m.org.slug) or {}, year) for m in ordered[:limit]]
    set_aside = [
        {"name": m.org.name, **(m.participation or {})} for m in ordered[limit:] if m in sitting_out
    ]
    commands = []
    if experience:
        commands.append(f"git-into-gsoc profile --experience {experience}")
    options = [
        *(
            ["--tech", shell_quote(", ".join(w.raw for w in person.skills))]
            if person.skills
            else []
        ),
        *(
            ["--interests", shell_quote(", ".join(w.raw for w in person.interests))]
            if person.interests
            else []
        ),
        *(["--hours", str(hours)] if hours else []),
    ]
    commands.append(" ".join(["git-into-gsoc start", *options]))
    return {
        "matched_on": person.summary(),
        "read_as": person.notes,
        "hours_advice": hours_advice(hours),
        "organizations": shown,
        "shared_fit": shared_fit(shown),
        "set_aside": set_aside,
        "next_steps": next_steps_after_start(shown, []),
        "commands": commands,
    }


def answer_json(index: OrgIndex, answers_json: str) -> str:
    """`answer` over a JSON object of its keyword arguments; what the page calls."""
    return json.dumps(answer(index, **json.loads(answers_json)))
