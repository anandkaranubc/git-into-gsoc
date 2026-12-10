"""The program timeline: embedded history, estimates, phases, and the journey overview."""

from __future__ import annotations

import time
from datetime import UTC, datetime

import httpx
import pytest
import respx

from conftest import load_fixture
from git_into_gsoc.gsoc.timeline import (
    build_timeline,
    current_phase,
    estimate_program,
    load_history,
    program_status,
)
from git_into_gsoc.guidance import journey_overview

OCT_2026 = datetime(2026, 10, 20, tzinfo=UTC)

# These tests are about 2027 while it was unpublished; the package now ships its dates.
pytestmark = pytest.mark.usefixtures("dates_before_2027_were_published")


def test_embedded_history_has_official_years() -> None:
    history = load_history()
    assert {2025, 2026} <= set(history)
    keys = {m["name"] for m in history[2026]["milestones"]}
    assert {"contributor_proposals_open", "proposal_deadline", "program_end"} <= keys


def test_estimate_projects_52_weeks_with_measured_windows() -> None:
    history = load_history()
    estimate = estimate_program(2027, history)
    assert estimate is not None
    assert estimate["estimated_from"] == 2026
    by_key = {m["name"]: m for m in estimate["milestones"] if not m.get("project_size")}
    proposals = by_key["contributor_proposals_open"]
    assert proposals["datetime"].startswith("2027-03-15")
    # 2025 → 2026 drift for the announcement was ~6 weeks, so its window is wide.
    assert by_key["prog_announce"]["window_days"] > 30
    assert all(m["window_days"] >= 14 for m in estimate["milestones"])


def test_unpublished_year_is_labelled_estimate() -> None:
    status = program_status(2027, official_program=None, now=OCT_2026)
    assert status["dates_are_official"] is False
    assert "ESTIMATE" in status["disclaimer"]
    assert status["phase"]["id"] == "before_announcement"
    assert all(m["window_days"] for m in status["timeline"])
    assert status["next_milestones"][0]["key"] == "prog_announce"


def test_official_program_drives_phase_and_stats() -> None:
    official = load_fixture("official_program_2026.json")
    status = program_status(2026, official_program=official, now=OCT_2026)
    assert status["dates_are_official"] is True
    assert status["phase"]["id"] == "coding"
    assert status["stats"]["orgs_accepted"] > 100
    assert all(m["window_days"] is None for m in status["timeline"])


def test_offline_falls_back_to_embedded_snapshot() -> None:
    status = program_status(2026, official_program=None, offline=True, now=OCT_2026)
    assert status["dates_are_official"] is True
    assert "snapshot" in status["source"].lower()


def test_published_year_the_site_does_not_return_uses_snapshot() -> None:
    for year in (2025, 2026):
        status = program_status(year, official_program=None, now=OCT_2026)
        assert status["dates_are_official"] is True
        assert "snapshot" in status["source"].lower()
    deadline = next(m for m in status["timeline"] if m["key"] == "proposal_deadline")
    assert deadline["at"].startswith("2026-03-31")


def test_deadline_earlier_today_is_past() -> None:
    history = load_history()
    # The 2026 proposal deadline was 18:00 UTC on March 31.
    after = program_status(
        2026, official_program=history[2026], now=datetime(2026, 3, 31, 20, tzinfo=UTC)
    )
    deadline = next(m for m in after["timeline"] if m["key"] == "proposal_deadline")
    assert deadline["status"] == "past"
    assert "proposal_deadline" not in {m["key"] for m in after["next_milestones"]}
    before = program_status(
        2026, official_program=history[2026], now=datetime(2026, 3, 31, 10, tzinfo=UTC)
    )
    assert before["next_milestones"][0]["key"] == "proposal_deadline"
    assert before["next_milestones"][0]["status"] == "today"


def test_project_size_filters_evaluation_milestones() -> None:
    official = load_fixture("official_program_2026.json")
    small = build_timeline(official, official=True, project_size="small", now=OCT_2026)
    large = build_timeline(official, official=True, project_size="large", now=OCT_2026)
    assert {m.project_size for m in small} <= {None, "small"}
    assert {m.project_size for m in large} <= {None, "large"}


def test_phase_progression() -> None:
    official = load_fixture("official_program_2026.json")
    timeline = build_timeline(official, official=True)
    assert current_phase(timeline, datetime(2025, 11, 1, tzinfo=UTC)).id == "before_announcement"
    assert current_phase(timeline, datetime(2026, 3, 1, tzinfo=UTC)).id == "org_exploration"
    assert current_phase(timeline, datetime(2026, 3, 20, tzinfo=UTC)).id == "proposal_window"
    assert current_phase(timeline, datetime(2026, 5, 10, tzinfo=UTC)).id == "community_bonding"
    assert current_phase(timeline, datetime(2026, 12, 1, tzinfo=UTC)).id == "complete"


@respx.mock
def test_toolkit_switches_to_official_when_published() -> None:
    from git_into_gsoc.service import GSoCToolkit

    official = load_fixture("official_program_2026.json")
    respx.get("https://summerofcode.withgoogle.com/api/program/2026/").mock(
        return_value=httpx.Response(200, json=official)
    )
    respx.get("https://summerofcode.withgoogle.com/api/program/2027/").mock(
        return_value=httpx.Response(404, json={"message": "Program matching query does not exist."})
    )
    toolkit = GSoCToolkit()
    assert toolkit.program_info(2026)["dates_are_official"] is True
    assert toolkit.program_info(2027)["dates_are_official"] is False


@respx.mock
def test_toolkit_survives_official_site_outage() -> None:
    from git_into_gsoc.service import GSoCToolkit

    respx.get("https://summerofcode.withgoogle.com/api/program/2026/").mock(
        return_value=httpx.Response(503)
    )
    info = GSoCToolkit().program_info(2026)
    assert info["dates_are_official"] is True
    assert "snapshot" in info["source"].lower()


def test_journey_overview_complete() -> None:
    overview = journey_overview()
    assert len(overview["phases"]) == 10
    assert list(overview["phases"]) == [
        "learn",
        "discover",
        "evaluate",
        "orient",
        "community",
        "find_issues",
        "contribute",
        "iterate",
        "proposal",
        "track",
    ]


def test_an_estimate_never_says_the_program_is_announced() -> None:
    # The 2027 estimate put the announcement on 2026-12-02, and from then on `next` said
    # "Program announced" while the official site still had no 2027 program.
    later = datetime(2027, 1, 25, tzinfo=UTC)
    status = program_status(2027, official_program=None, now=later)
    assert status["phase"]["id"] == "before_announcement"
    # Offline too: a site that did not answer is no sign that the program is out.
    offline = program_status(2027, official_program=None, now=later, offline=True)
    assert offline["phase"]["id"] == "before_announcement"
    # An unreachable site is not proof that Google has published nothing.
    assert "has not published" in status["source"]
    assert "has not published" not in offline["source"] and "ESTIMATE" in offline["source"]


def test_near_deadlines_count_hours_not_utc_dates() -> None:
    from git_into_gsoc.gsoc.timeline import countdown

    # 22:30 UTC on 30 March is 04:00 on 31 March in India; the 18:00 UTC deadline that
    # evening read as "tomorrow".
    night = datetime(2026, 3, 30, 22, 30, tzinfo=UTC)
    status = program_status(2026, official_program=None, now=night)
    deadline = next(m for m in status["timeline"] if m["key"] == "proposal_deadline")
    assert deadline["days_until"] == 1
    assert deadline["hours_until"] == 19
    assert countdown(deadline) == "in 19 hours"
    assert countdown({"days_until": 12, "hours_until": 290}) == "in 12 days"
    assert countdown({"days_until": 0}) == "today"


def test_the_embedded_snapshot_keeps_its_stats() -> None:
    status = program_status(2026, official_program=None, now=OCT_2026, offline=True)
    assert status["dates_are_official"] is True
    assert status["stats"]


@respx.mock
def test_a_program_in_an_unreadable_shape_counts_as_offline_not_unpublished() -> None:
    # Read as "not published", a changed shape would say "Google has not published
    # this timeline yet" through a whole program Google had announced.
    from git_into_gsoc.service import GSoCToolkit

    respx.get("https://summerofcode.withgoogle.com/api/program/2027/").mock(
        return_value=httpx.Response(200, json={"timeline": []})
    )
    info = GSoCToolkit().program_info(2027)
    assert info["dates_are_official"] is False
    assert "ESTIMATE" in info["source"] and "has not published" not in info["source"]


@respx.mock
def test_an_unreachable_site_never_says_the_program_is_announced() -> None:
    # With every request refused, `next` said "Program announced" from 2026-12-02 and
    # "Organizations are applying" on 2027-01-20, with no official 2027 program in hand.
    from git_into_gsoc.service import GSoCToolkit

    respx.route().mock(side_effect=httpx.ConnectError("offline"))
    for day in ((2026, 11, 25), (2026, 12, 3), (2027, 1, 20)):
        now = datetime(*day, tzinfo=UTC)
        program = GSoCToolkit().next_steps(now=now, recheck=False)["program"]
        assert program["dates_are_official"] is False
        assert program["phase"]["id"] == "before_announcement", day
    # The estimated dates are still there to plan with.
    status = program_status(2027, official_program=None, now=now, offline=True)
    assert status["next_milestones"] and all(m["window_days"] for m in status["timeline"])


@pytest.mark.parametrize("answer", [httpx.Response(502), httpx.Response(200, text="<html>")])
@respx.mock
def test_a_site_error_never_says_the_program_is_announced(answer: httpx.Response) -> None:
    from git_into_gsoc.service import GSoCToolkit

    respx.get("https://summerofcode.withgoogle.com/api/program/2027/").mock(return_value=answer)
    info = GSoCToolkit().next_steps(now=datetime(2027, 1, 20, tzinfo=UTC), recheck=False)
    assert info["program"]["phase"]["id"] == "before_announcement"
    assert "could not be read" in info["program"]["source"]


PROGRAM_2027 = "https://summerofcode.withgoogle.com/api/program/2027/"


@pytest.mark.parametrize(
    "milestones",
    [
        [],
        [{"name": "prog_announce", "datetime": None}],
        [{"name": "prog_announce", "datetime": "soon"}],
        [{"name": "prog_announce"}],
        ["prog_announce"],
    ],
)
@respx.mock
def test_a_program_with_no_dated_milestone_is_not_official(milestones: list[object]) -> None:
    # A milestone with "datetime": null was a traceback in `program` and `next`, and an
    # empty list printed "dates: official" over an empty table.
    from git_into_gsoc.service import GSoCToolkit

    respx.get(PROGRAM_2027).mock(return_value=httpx.Response(200, json={"milestones": milestones}))
    info = GSoCToolkit().program_info(2027)
    assert info["dates_are_official"] is False
    assert info["timeline"] and "could not be read" in info["source"]
    assert GSoCToolkit().next_steps(recheck=False)["program"]["dates_are_official"] is False


@respx.mock
def test_one_milestone_without_a_date_does_not_hide_the_dated_ones() -> None:
    from git_into_gsoc.service import GSoCToolkit

    milestones = [
        {"name": "prog_announce", "datetime": "2027-01-20T18:00:00Z"},
        {"name": "org_apps_open", "datetime": None},
        "not a milestone",
    ]
    respx.get(PROGRAM_2027).mock(return_value=httpx.Response(200, json={"milestones": milestones}))
    info = GSoCToolkit().program_info(2027)
    assert info["dates_are_official"] is True
    assert [m["key"] for m in info["timeline"]] == ["prog_announce"]


@pytest.mark.skipif(not hasattr(time, "tzset"), reason="needs a time zone the test can set")
def test_a_date_with_no_zone_is_read_as_utc(monkeypatch: pytest.MonkeyPatch) -> None:
    # Read in the machine's own zone, 18:00 became 12:30 UTC on a laptop in India.
    monkeypatch.setenv("TZ", "Asia/Kolkata")
    time.tzset()
    try:
        program = {"milestones": [{"name": "prog_announce", "datetime": "2027-03-01T18:00:00"}]}
        at = build_timeline(program, official=True, now=OCT_2026)[0].at
    finally:
        monkeypatch.undo()
        time.tzset()
    assert at == datetime(2027, 3, 1, 18, tzinfo=UTC)
