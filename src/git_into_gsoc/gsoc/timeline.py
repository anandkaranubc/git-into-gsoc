"""GSoC program timelines.

Official milestones come from the GSoC site when Google has published them.
For unpublished years we project the latest official year forward by 52 weeks
(milestones keep their weekday) and attach an uncertainty window measured from
how much each milestone moved between the two most recent official years.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from importlib import resources
from typing import Any

from git_into_gsoc.config import OFFICIAL_GSOC_HOME, OFFICIAL_TIMELINE
from git_into_gsoc.models import Milestone, ProgramPhase

MIN_WINDOW_DAYS = 14
_YEAR = timedelta(weeks=52)

# (milestone that starts the phase, phase id, title, advice)
_PHASES: list[tuple[str, str, str, str]] = [
    (
        "prog_announce",
        "announced",
        "Program announced",
        "Read the rules and FAQ. The organization list is not out yet, so look at "
        "organizations that took part last year. Read each one's contributor guide first: it "
        "says how and when to get in touch, and some ask you to wait. Never send a pull "
        "request before that.",
    ),
    (
        "org_application_start",
        "org_applications",
        "Organizations are applying",
        "Organizations are being selected. Those that took part last year are the "
        "safest bets. Follow each one's contributor guide on when and how to start.",
    ),
    (
        "org_announce_public",
        "org_exploration",
        "Accepted organizations announced",
        "Shortlist accepted organizations, read their ideas pages, introduce yourself "
        "publicly, and get a first meaningful pull request reviewed.",
    ),
    (
        "contributor_proposals_open",
        "proposal_window",
        "Proposal window is open",
        "Share a draft with mentors early, revise from feedback, and submit on the "
        "official site before the deadline.",
    ),
    (
        "proposal_deadline",
        "proposal_review",
        "Proposals under review",
        "Keep contributing and stay responsive in public channels; mentors notice.",
    ),
    (
        "project_announce_public",
        "community_bonding",
        "Community bonding",
        "Meet your mentor, agree on milestones, and get your development setup working.",
    ),
    (
        "project_work_start",
        "coding",
        "Coding period",
        "Deliver something every week, raise blockers early, and keep what you will show at "
        "evaluations visible.",
    ),
    (
        "program_end",
        "complete",
        "Program complete",
        "Write up your work and plan your next step: keep contributing, become a mentor, or "
        "apply once more. Google accepts a contributor at most twice, and a mentor or organization admin cannot go "
        "back to being a contributor.",
    ),
]

_BEFORE = ProgramPhase(
    id="before_announcement",
    title="Before the program is announced",
    advice=(
        "The best time to start. Pick organizations that took part last year, read how "
        "each wants newcomers to begin, and treat every date as an estimate until Google "
        "publishes it."
    ),
)


@lru_cache(maxsize=1)
def load_history() -> dict[int, dict[str, Any]]:
    """Embedded snapshot of official program data (offline fallback + estimates)."""
    raw = resources.files("git_into_gsoc").joinpath("data/program_history.json").read_text("utf-8")
    payload = json.loads(raw)
    return {int(year): program for year, program in payload["programs"].items()}


def _parse(value: str) -> datetime:
    at = datetime.fromisoformat(value.replace("Z", "+00:00"))
    # A stamp with no zone is UTC, like the rest; astimezone alone reads it in the
    # machine's own zone, which moved 18:00 to 12:30 UTC on a laptop in India.
    return at.replace(tzinfo=UTC) if at.tzinfo is None else at.astimezone(UTC)


def _key(item: dict[str, Any]) -> tuple[str, str | None]:
    return str(item.get("name")), item.get("project_size")


def estimate_program(year: int, history: dict[int, dict[str, Any]]) -> dict[str, Any] | None:
    """Project the latest official year before `year` forward to `year`."""
    earlier = sorted(y for y in history if y < year)
    if not earlier:
        return None
    base_year = earlier[-1]
    shift = _YEAR * (year - base_year)
    previous = {
        _key(m): _parse(m["datetime"]) for m in history.get(base_year - 1, {}).get("milestones", [])
    }
    milestones = []
    for item in history[base_year]["milestones"]:
        base_at = _parse(item["datetime"])
        window = MIN_WINDOW_DAYS
        prior = previous.get(_key(item))
        if prior is not None:
            drift = abs((base_at - (prior + _YEAR)).days)
            window = max(MIN_WINDOW_DAYS, drift)
        milestones.append(
            {
                **item,
                "datetime": (base_at + shift).isoformat(),
                "window_days": window,
            }
        )
    return {"milestones": milestones, "estimated_from": base_year}


def build_timeline(
    program: dict[str, Any],
    *,
    official: bool,
    project_size: str = "medium",
    now: datetime | None = None,
) -> list[Milestone]:
    """The program's milestones in date order, each marked past, today, or upcoming.

    Milestones that belong to another project size are left out; those with no
    size apply to every project.
    """
    now = now or datetime.now(UTC)
    items: list[Milestone] = []
    for raw in program.get("milestones", []):
        size = raw.get("project_size")
        if size and size != project_size:
            continue
        at = _parse(raw["datetime"])
        days = (at.date() - now.date()).days
        # The 2026 proposal deadline was 18:00 UTC; at 20:00 the same day it is over,
        # and calling it "today" told people they could still submit.
        status = "past" if at <= now else ("today" if days == 0 else "upcoming")
        items.append(
            Milestone(
                key=str(raw.get("name")),
                label=str(raw.get("label") or raw.get("name")),
                at=at,
                project_size=size,
                official=official,
                status=status,
                days_until=days,
                # Days count UTC dates: at 04:00 in India an 18:00 UTC deadline read as
                # "tomorrow" though it closed that evening, so near dates say hours too.
                hours_until=int((at - now).total_seconds() // 3600),
                window_days=None if official else raw.get("window_days", MIN_WINDOW_DAYS),
            )
        )
    items.sort(key=lambda m: m.at)
    return items


def countdown(milestone: dict[str, Any]) -> str:
    """How far off an upcoming milestone (in its JSON shape) is, in words: "in 5 hours",
    "tomorrow", "in 12 days"."""
    days = int(milestone.get("days_until") or 0)
    hours = milestone.get("hours_until")
    if hours is not None and 0 <= hours < 48:
        return "in under an hour" if hours < 1 else f"in {hours} hour{'s' if hours != 1 else ''}"
    return {0: "today", 1: "tomorrow"}.get(days, f"in {days} days")


def current_phase(timeline: list[Milestone], now: datetime | None = None) -> ProgramPhase:
    """The phase begun by the latest milestone already reached, or the one before any."""
    now = now or datetime.now(UTC)
    reached = {m.key for m in timeline if m.project_size is None and m.at <= now}
    phase = _BEFORE
    for key, phase_id, title, advice in _PHASES:
        if key in reached:
            phase = ProgramPhase(id=phase_id, title=title, advice=advice)
    return phase


def program_status(
    year: int,
    *,
    official_program: dict[str, Any] | None,
    history: dict[int, dict[str, Any]] | None = None,
    project_size: str = "medium",
    now: datetime | None = None,
    offline: bool = False,
) -> dict[str, Any]:
    """Assemble timeline, current phase, and provenance for one program year."""
    now = now or datetime.now(UTC)
    history = load_history() if history is None else history
    official = official_program is not None
    program = official_program
    source_note: str
    # The site can also answer 404 or a changed shape for a year it published, and
    # projecting 2025 forward put the 2026 proposal deadline a week after the real one.
    if program is None and year in history:
        program, official = history[year], True
        reason = "live site unreachable" if offline else "the live site did not return this year"
        source_note = f"Embedded snapshot of official dates ({reason})."
    elif program is None:
        program = estimate_program(year, history)
        # Offline we only know the site did not answer, not that Google has said nothing.
        unknown = (
            "The live site could not be read, so Google may have published dates since."
            if offline
            else "Google has not published this timeline yet."
        )
        source_note = (
            f"ESTIMATE projected from official {program['estimated_from']} dates. {unknown}"
            if program
            else "No official or estimated timeline available."
        )
    else:
        source_note = "Official dates from summerofcode.withgoogle.com."

    timeline = build_timeline(program or {}, official=official, project_size=project_size, now=now)
    upcoming = [m for m in timeline if m.status in {"upcoming", "today"}]
    # Without official dates the program is not known to be announced, whatever the
    # estimate says: the 2026 announcement came six weeks early, and from the estimated
    # date on the 2027 estimate told everyone the program was out. That holds when the
    # site cannot be read too: one 502 on 2026-12-03 would have said "Program announced".
    phase = current_phase(timeline, now) if official else _BEFORE
    return {
        "year": year,
        "dates_are_official": official,
        "source": source_note,
        "official_home": OFFICIAL_GSOC_HOME,
        "official_timeline": OFFICIAL_TIMELINE,
        "program_page": f"{OFFICIAL_GSOC_HOME}/programs/{year}",
        "phase": phase.model_dump(),
        "project_size": project_size,
        "next_milestones": [m.model_dump(mode="json") for m in upcoming[:3]],
        "timeline": [m.model_dump(mode="json") for m in timeline],
        "stats": (program or {}).get("stats") if official else None,
        "disclaimer": (
            source_note
            if official
            else f"{source_note} Verify every date on {OFFICIAL_GSOC_HOME} before acting."
        ),
    }
