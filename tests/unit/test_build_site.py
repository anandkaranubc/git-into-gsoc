"""The organization explorer is generated from the bundled snapshot, so it must
cover every official organization and never let data text break the HTML."""

from __future__ import annotations

import json
import re
import shutil
import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import build_site  # noqa: E402
from scripts.build_site import (  # noqa: E402
    ANALYTICS,
    FILTER_SCRIPT,
    KEEP_ANSWER_LOCAL,
    LAST_SUBMISSION,
    PATH,
    PLAN_PATH,
    PLAN_YEAR,
    PYODIDE_URL,
    SITE_URL,
    START_SCRIPT,
    WHEELS,
    beginner_issues_url,
    breadcrumbs,
    build,
    first_contact,
    history_for,
    ideas_line,
    next_list,
    org_facts,
    plan_page,
    related_orgs,
    season_line,
    start_here,
)

from git_into_gsoc.coach import (  # noqa: E402
    GSOC_FAQ_URL,
    PROJECT_HOURS,
    longest_weeks,
    standard_weeks,
)


def test_builds_one_page_per_official_organization(tmp_path: Path) -> None:
    official = json.loads(
        (ROOT / "src/git_into_gsoc/data/official_orgs.json").read_text(encoding="utf-8")
    )
    slugs = build(tmp_path)
    assert len(slugs) == len(official["organizations"])
    index = (tmp_path / "orgs/index.html").read_text(encoding="utf-8")
    for org in official["organizations"]:
        assert (tmp_path / "orgs" / org["slug"] / "index.html").is_file()
        assert f'href="{org["slug"]}/"' in index
    sitemap = (tmp_path / "sitemap.xml").read_text(encoding="utf-8")
    assert sitemap.count("<loc>") == len(slugs) + 5


def test_the_home_page_and_the_guide_name_the_same_five_steps() -> None:
    # The home page counted ten steps, the guide eight and the dates page five.
    home = (ROOT / "site/index.html").read_text(encoding="utf-8")
    guide = (ROOT / "docs/README.md").read_text(encoding="utf-8")
    journey = home.split('<ol class="journey">')[1].split("</ol>")[0]
    assert journey.count("<li>") == len(PATH)
    for number, (name, href, says) in enumerate(PATH, 1):
        assert f'<h3><a href="{href}">{name}</a></h3>' in journey
        source = f"{href.removeprefix('docs/').rstrip('/')}.md"
        assert f"{number}. [{name}]({source}): {says[0].lower()}{says[1:]}" in guide
        assert (ROOT / "docs" / source).read_text(encoding="utf-8").startswith(f"# {name}\n")


def test_the_home_page_says_where_the_season_is_on_every_day_of_it() -> None:
    def on(*day: int) -> str:
        return season_line(2027, now=datetime(*day, tzinfo=UTC))

    assert "organizations are named on 18" in on(2026, 12, 29)
    assert "named on 18" in on(2027, 2, 18, 17) and "are out" in on(2027, 2, 18, 18)
    assert "Proposals open on 15" in on(2027, 3, 1)
    assert "proposals are open until 30" in on(2027, 3, 20)
    assert "proposals are closed" in on(2027, 3, 30, 18)
    # an organization's page and the list of them turn on the same hour
    assert "comes out on" in next_list(2027, now=datetime(2027, 2, 18, 17, tzinfo=UTC))
    assert "Google has named" in next_list(2027, now=datetime(2027, 2, 18, 18, tzinfo=UTC))


def test_every_page_carries_the_same_page_view_counter(tmp_path: Path) -> None:
    build(tmp_path)
    pages = [tmp_path / "orgs/index.html", tmp_path / "start/index.html"]
    pages += [ROOT / "site" / name for name in ("index.html", "brand.html", "404.html")]
    for page in pages:
        text = page.read_text(encoding="utf-8")
        assert text.count(ANALYTICS) == 1, page
        assert text.count('track.js" defer') == 1, page


def test_start_page_ships_the_package_and_asks_the_four_questions(tmp_path: Path) -> None:
    build(tmp_path)
    start = tmp_path / "start"
    page = (start / "index.html").read_text(encoding="utf-8")
    for question in ("1 of 4", "2 of 4", "3 of 4", "4 of 4"):
        assert question in page
    for level in ("new", "some", "experienced"):
        assert f'value="{level}"' in page
    assert 'data-topic="science"' in page
    assert "../orgs/" in page
    worker = (start / "worker.js").read_text(encoding="utf-8")
    assert "cdn.jsdelivr.net/pyodide/v" in worker
    assert "pydantic_settings-" in worker
    assert (start / "page.py").read_text(encoding="utf-8") == (
        ROOT / "scripts/start_page.py"
    ).read_text(encoding="utf-8")
    data = json.loads((start / "orgs.json").read_text(encoding="utf-8"))
    assert data["year"] and len(data["orgs"]) == len(data["descriptions"])
    with zipfile.ZipFile(start / "pkg.zip") as archive:
        names = archive.namelist()
    assert "git_into_gsoc/matching/rank.py" in names
    assert "git_into_gsoc/models.py" in names
    assert all(n.endswith(".py") or n.endswith("py.typed") for n in names)


def test_data_text_is_escaped_and_odd_slugs_are_refused(tmp_path: Path) -> None:
    data = tmp_path / "data"
    data.mkdir()
    orgs = [
        {
            "name": "Ampersand & <Co>",
            "slug": "ampersand-co",
            "tagline": 'Says "hi"',
            "categories": ["Web"],
            "tech_tags": ["c++"],
            "topic_tags": [],
            "ideas_link": "https://example.org/ideas?a=1&b=2",
            "website_url": "javascript:alert(1)",
        },
        {"name": "Escapee", "slug": "../escapee", "categories": [], "tech_tags": []},
    ]
    (data / "official_orgs.json").write_text(
        json.dumps({"year": 2026, "generated": "2026-10-23", "organizations": orgs})
    )
    (data / "org_signals.json").write_text(json.dumps({"organizations": {}}))
    (data / "org_history.json").write_text(
        json.dumps(
            {"organizations": {"Ampersand & <Co>": {"years": {"2025": {"num_projects": 2}}}}}
        )
    )
    out = tmp_path / "site"
    assert build(out, data) == ["ampersand-co"]
    page = (out / "orgs/ampersand-co/index.html").read_text(encoding="utf-8")
    assert "Ampersand &amp; &lt;Co&gt;" in page
    assert 'href="https://example.org/ideas?a=1&amp;b=2" data-out="org-link/ideas"' in page
    # A link from the data is only a link when it is a web address.
    assert "javascript:alert(1)" in page and 'href="javascript:' not in page
    # 2025 is a filled door and every other year a hollow one, so a gap shows as a gap.
    assert '<i class=off title="2024: not in GSoC"></i><i title="2025: 2 projects"></i>' in page
    assert not (tmp_path / "escapee").exists()


def test_ideas_line_says_how_many_state_a_difficulty_only_when_some_do_not() -> None:
    ideas = {"count": 6, "difficulty": {"easy": 4, "medium": 2}, "size": {"small": 3}, "mentors": 1}
    assert ideas_line(ideas, 2026) == "6 ideas in 2026: 4 easy, 2 medium"
    assert ideas_line({"count": 114, "difficulty": {"hard": 9}}, None) == (
        "114 ideas; 9 say how hard: 9 hard"
    )
    assert ideas_line({"count": 1}, 2026) == "1 idea in 2026"
    assert ideas_line({}, 2026) == ""


def test_organization_pages_have_their_own_snippet_breadcrumbs_and_neighbours(
    tmp_path: Path,
) -> None:
    build(tmp_path)
    page = (tmp_path / "orgs/sympy/index.html").read_text(encoding="utf-8")
    title = page.split("<title>")[1].split("</title>")[0]
    description = page.split('name="description" content="')[1].split('"')[0]
    assert title.startswith("SymPy GSoC ")
    assert description.startswith("SymPy in Google Summer of Code ")
    assert len(description) <= 160
    assert "BreadcrumbList" in page
    similar = page.split("<h2>Similar organizations</h2>")[1].split("</ul>")[0]
    assert similar.count('href="../') == 5
    # The first moves are in the order Google's advice gives them: the guide, a hello, an issue.
    steps = page.split("<h2>Start here</h2>")[1].split("</ol>")[0]
    for step in ("#introduce-yourself-to-the-community", "#find-an-issue-that-is-actually-free"):
        assert f'href="../../docs/guide/05-choose-an-issue/{step}"' in steps
    assert steps.index("org-link/guide") < steps.index("org-link/contact")
    assert steps.index("org-link/contact") < steps.index("find-an-issue")
    descriptions = {
        (p / "index.html").read_text(encoding="utf-8").split('name="description" content="')[1]
        for p in (tmp_path / "orgs").iterdir()
        if p.is_dir()
    }
    assert len(descriptions) > 150  # one snippet per organization, not one for all


def test_the_first_moves_name_a_place_even_when_there_is_nothing_to_link() -> None:
    # 21 pages said "say hello in public" with no link, and an old guide was called "its guide".
    def moves(*channels: tuple[str, str], **org: str) -> str:
        listed = [{"name": kind, "value": value} for kind, value in channels]
        return start_here({**org, "direct_comm_methods": listed}, {}, 2026, has_ai_rules=False)

    discord, twitter = ("chat", "https://discord.gg/x"), ("chat", "https://twitter.com/x")
    assert ">Say hello on Discord</a>" in moves(twitter, discord)
    assert "Say hello in the chat (#videolan on Libera.chat)" in moves(
        ("chat", "#videolan on Libera.chat"), ("email", "a@b.org")
    )
    assert "lists only an email address, a@b.org" in moves(twitter, ("email", "a@b.org"))
    assert "Say hello in public" in moves()
    guide = "https://example.org/gsoc/2022/apply"
    assert "</a> (from 2022)." in moves(contributor_guidance_url=guide)
    assert "(from" not in moves(contributor_guidance_url="https://example.org/gsoc/2026")
    assert 'href="https://github.com/x"' in moves(source_code="https://github.com/x")


def test_the_beginner_issue_search_leaves_out_issues_that_are_taken() -> None:
    url = unquote(beginner_issues_url(["laurent22", "joplin"]))
    assert url.startswith("https://github.com/search?type=issues&q=user:laurent22 user:joplin ")
    for part in ("is:open", "no:assignee", "-linked:pr", '"good first issue"'):
        assert part in url


def test_breadcrumbs_keep_a_script_end_tag_in_an_org_name_inert() -> None:
    markup = breadcrumbs([("Evil</script><script>alert(1)</script>", "https://example.org/")])
    assert markup.count("</script>") == 1  # only the block's own end tag
    body = markup.split(">", 1)[1].rsplit("</script>", 1)[0]
    assert json.loads(body)["itemListElement"][0]["name"].startswith("Evil</script>")


def test_history_is_found_under_a_longer_archive_name() -> None:
    # The archive calls them "The Apache Software Foundation" and "Ceph Foundation", and
    # both pages said "Not in the public archive yet" until names matched as the CLI does.
    one = {"years": {"2020": {"num_projects": 2}}}
    two = {"years": {"2019": {"num_projects": 1}, "2020": {"num_projects": 3}}}
    history = {"organizations": {"The Apache Software Foundation": two, "Ceph Foundation": one}}
    assert history_for("Apache Software Foundation", history) == {2019: 1, 2020: 3}
    assert history_for("Ceph", history) == {2020: 2}
    assert history_for("Cephalopod", history) == {}
    # Two archive records under longer names: the one with more years wins.
    history["organizations"]["Ceph Project"] = two
    assert history_for("Ceph", history) == {2019: 1, 2020: 3}


def test_related_orgs_skip_the_organization_itself_and_rank_rare_tags_first() -> None:
    orgs = [
        {"slug": "a", "name": "A", "tech_tags": ["python", "rust"]},
        {"slug": "b", "name": "B", "tech_tags": ["python"]},
        {"slug": "c", "name": "C", "tech_tags": ["rust"]},
        {"slug": "d", "name": "D", "tech_tags": ["go"]},
        {"slug": "e", "name": "E", "tech_tags": ["python"]},
    ]
    near = related_orgs(orgs)
    assert [o["slug"] for o in near["a"]] == ["c", "b", "e"]  # rust is rarer than python
    assert near["d"] == []


def test_plan_page_labels_estimates_and_is_linked_from_every_page(tmp_path: Path) -> None:
    build(tmp_path)
    page = (tmp_path / PLAN_PATH / "index.html").read_text(encoding="utf-8")
    assert f"Google Summer of Code {PLAN_YEAR}" in page
    assert "Give or take" in page or "official" in page
    # Milestones, not an empty table. Counted by their closing tags: a date that has passed
    # gets a class on its row, and counting "<tr><td>" made this test fail from
    # 2027-02-18 18:00 UTC, the hour the organizations are announced.
    assert page.count("</td></tr>") >= 5
    assert "developers.google.com/open-source/gsoc/timeline" in page
    description = page.split('name="description" content="')[1].split('"')[0]
    assert len(description) <= 160
    assert "\u2014" not in page  # no em dashes
    for html in (tmp_path / "orgs/sympy/index.html", ROOT / "site/index.html"):
        assert f'gsoc-{PLAN_YEAR}/"' in html.read_text(encoding="utf-8")


def test_plan_page_calls_published_dates_official(tmp_path: Path) -> None:
    # Google published 2027 on 2026-12-09 and the live page said "Google has not
    # published the dates yet" over an "Estimated dates" table.
    build(tmp_path)
    page = (tmp_path / PLAN_PATH / "index.html").read_text(encoding="utf-8")
    assert (
        'From <a href="https://developers.google.com/open-source/gsoc/timeline">Google&#x27;s timeline</a>.'
        in page
    )
    assert "<td>18 Feb</td><td>Organizations announced</td>" in page
    assert "Each at 18:00 UTC, 23:30 in India." in page
    assert "stimate" not in page


def test_plan_page_says_the_hour_proposals_close() -> None:
    # The live page said "Proposal Deadline 30 Mar 2027" in a UTC column. A reader in India
    # could take that as the whole day; it is 23:30 there.
    close = "2099-03-30T18:00:00Z"
    program = {
        "milestones": [
            {"name": "proposal_deadline", "label": "Proposal Deadline", "datetime": close}
        ]
    }
    page = plan_page(2099, {2099: program}, [])
    assert "Proposals close at 18:00 UTC on 30 Mar 2099." in page
    assert "That is 23:30 on 30 Mar 2099 in India" in page
    assert f'data-local="{close}" hidden' in page
    # An estimate is a day give or take weeks: it never gets an hour.
    estimate = plan_page(2100, {2099: program}, [])
    assert "Proposals close at" not in estimate
    assert "18:00" not in estimate
    # Once it has passed, the sentence goes: "close" would be wrong.
    program["milestones"][0]["datetime"] = "2020-03-30T18:00:00Z"
    assert "Proposals close at" not in plan_page(2099, {2099: program}, [])


def test_plan_page_says_when_a_contributors_own_work_is_due() -> None:
    # "Program End Date, 10 Nov" was the last row, and the standard final deadline is in August.
    due = [("small", "2099-07-26T18:00:00Z"), ("large", "2099-08-23T18:00:00Z")]
    milestones = [
        {"name": "final_submission_deadline", "label": "x", "datetime": at, "project_size": size}
        for size, at in due
    ]
    page = plan_page(2099, {2099: {"milestones": milestones}}, [])
    assert "26 Jul 2099 for a standard small project" in page and "on 23 Aug 2099 for a" in page
    assert "Your final work is due" not in plan_page(2100, {2099: {"milestones": milestones}}, [])
    # A longer project: the table's last row read as its date. Google's timeline has an
    # earlier one ("November 1 - 18:00 UTC Final date for all GSoC contributors to submit"),
    # which the program API does not carry. A year without that date names no date.
    assert "ends later, on the last date for final work in" in page
    real = plan_page(2027, build_site.load_history(), [])
    assert "An approved longer project ends later, and" in real
    assert "no later than 1 Nov 2027</a>, 18:00 UTC." in real
    # Before the program's own last day, always.
    ends = next(
        m for m in build_site.load_history()[2027]["milestones"] if m["name"] == "program_end"
    )
    assert LAST_SUBMISSION[2027].isoformat() < ends["datetime"].replace("Z", "+00:00")


def test_the_dates_page_names_who_cannot_take_part_as_the_rules_do() -> None:
    # The list had embargoed countries and a mentor's family only. The program rules also
    # exclude employees, interns and contractors of Google or the organization, an admin's
    # family, and anyone sharing a home with a mentor or admin; the FAQ names the regions.
    page = plan_page(2027, build_site.load_history(), [])
    assert (
        "work for Google, a GSoC organization or a company tied to either, as an employee" in page
    )
    assert (
        "immediate family of a mentor or admin in the same organization, or live with one" in page
    )
    assert "be from Russia, Belarus or the DNR or LNR regions" in page
    assert "the <a href=" in page and "program rules</a> have the full list" in page


def test_plan_page_puts_the_introduction_before_the_first_pull_request() -> None:
    # The steps said to land a pull request and then say hello. Google tells applicants
    # never to send one before contacting the organization (audit, 2026-12-23).
    page = plan_page(2099, {}, [])
    hello, land = (
        page.index("say hello in its public channel"),
        page.index("Make your first contribution"),
    )
    assert hello < land
    assert "gsoc/help/student-advice" in page
    # The rules carry their source, and the size limits match the ones the tool uses.
    rules = page[page.index('class="plan-rules"') :]
    assert "two proposals at most" in rules and f"{GSOC_FAQ_URL}#eligibility" in rules
    small, large = PROJECT_HOURS["small"], PROJECT_HOURS["large"]
    assert f"runs {standard_weeks(small)} weeks, or {longest_weeks(small)} at most" in rules
    assert f"run {standard_weeks(large)}, or {longest_weeks(large)} at most" in rules


def test_an_organization_page_quotes_its_ai_rules_escaped(tmp_path: Path) -> None:
    # A maintainer asked "is your page right?" must see what applicants are told.
    data = tmp_path / "data"
    data.mkdir()
    org = {"name": "Jenkins", "slug": "jenkins", "categories": [], "tech_tags": []}
    (data / "official_orgs.json").write_text(
        json.dumps({"year": 2026, "generated": "2026-11-21", "organizations": [org]})
    )
    rule = "You may not paste <AI> code."
    ideas = {
        "url": "https://x.org/ideas",
        "count": 0,
        "ai": [rule],
        "ai_url": "https://x.org/ai-policy",
    }
    (data / "org_signals.json").write_text(
        json.dumps({"organizations": {"jenkins": {"ideas": ideas}}})
    )
    (data / "org_history.json").write_text(json.dumps({"organizations": {}}))
    out = tmp_path / "site"
    build(out, data)
    page = (out / "orgs/jenkins/index.html").read_text(encoding="utf-8")
    assert "You may not paste &lt;AI&gt; code." in page
    assert 'href="https://x.org/ai-policy" data-out="org-link/ai-policy"' in page


def _official_page_data(tmp_path: Path, names: dict[str, str]) -> Path:
    data = tmp_path / "data"
    data.mkdir()
    orgs = [{"name": n, "slug": s, "categories": [], "tech_tags": []} for s, n in names.items()]
    (data / "official_orgs.json").write_text(
        json.dumps({"year": 2026, "generated": "2026-12-09", "organizations": orgs})
    )
    (data / "org_signals.json").write_text(json.dumps({"organizations": {}}))
    (data / "org_history.json").write_text(json.dumps({"organizations": {}}))
    return data


def test_an_organization_name_cannot_run_inside_its_terminal_commands(tmp_path: Path) -> None:
    # "Joomla!" in double quotes is history expansion in an interactive bash, and a name
    # is data from the official list, so it gets the same quoting as a visitor's answer:
    # always double quotes, without the characters a shell reads inside them. The lookup
    # is fuzzy, so `org "Joomla"` still finds Joomla!.
    names = {"plain": "Plain Org", "joomla": "Joomla!", "evil": "Evil $(touch x) `id`"}
    out = tmp_path / "site"
    build(out, _official_page_data(tmp_path, names))
    page = (out / "orgs/plain/index.html").read_text(encoding="utf-8")
    assert 'git-into-gsoc org "Plain Org" <span class="nb">--shortlist</span>' in page
    page = (out / "orgs/joomla/index.html").read_text(encoding="utf-8")
    assert 'git-into-gsoc repos "Joomla"\n' in page
    page = (out / "orgs/evil/index.html").read_text(encoding="utf-8")
    assert 'git-into-gsoc issues <span class="nb">--org</span> "Evil (touch x) id"</code>' in page
    assert "org 'Evil" not in page and 'org "Evil $' not in page


def test_the_wall_of_doors_stays_out_of_the_tab_order(tmp_path: Path) -> None:
    # 183 doors repeated the cards' links: 222 presses of Tab to reach the first card.
    build(tmp_path)
    index = (tmp_path / "orgs/index.html").read_text(encoding="utf-8")
    doors = re.findall(r'<a class="door"[^>]*>', index)
    assert len(doors) > 100
    assert all('tabindex="-1"' in door and "href=" in door for door in doors)
    # the note under the wall repeated every door's name to a screen reader
    note = re.search(r"<p[^>]*data-wall-note[^>]*>", index)
    assert note and "aria-live" not in note.group(0)


def test_the_first_answer_leaves_the_address_before_the_counter_reads_it(tmp_path: Path) -> None:
    # The home page's form sends ?know= when home.js has not loaded yet, and the
    # counter's script sends the query string with the page view.
    build(tmp_path)
    page = (tmp_path / "start/index.html").read_text(encoding="utf-8")
    assert page.count(KEEP_ANSWER_LOCAL) == 1
    assert page.index(KEEP_ANSWER_LOCAL) < page.index(ANALYTICS)
    assert 'query.delete("know")' in KEEP_ANSWER_LOCAL and "#know=" in KEEP_ANSWER_LOCAL
    assert KEEP_ANSWER_LOCAL not in (tmp_path / "orgs/index.html").read_text(encoding="utf-8")
    # the page then reads the fragment only
    assert "location.search).get(" not in START_SCRIPT


def test_the_start_page_recovers_from_a_matcher_that_failed() -> None:
    # Offline, the page said "Still loading the matcher" for ever: the dead worker was
    # kept, so a later press of the button never started a new one.
    fail = START_SCRIPT.split("function fail(reason) {")[1].split("\n    }\n")[0]
    assert "worker.terminate();" in fail and "worker = null;" in fail
    assert "press the button to try again" in fail and "browse all organizations" in fail
    # the browser's own words for it go to the console, not to the visitor
    assert "console.warn(" in fail and "say(reason" not in fail
    assert "clearTimeout(slow);" in fail


def test_the_start_page_says_so_when_the_matcher_is_slow_and_keeps_loading() -> None:
    # A CDN that accepts the connection and never answers raises no error, so the page
    # said "Loading the matcher" for ever. A slow phone must not lose a load that works.
    assert (
        "slow = setTimeout(function () { late = true; say(SLOW, true); }, 30000);" in START_SCRIPT
    )
    slow = START_SCRIPT.split('var SLOW = "')[1].split('";')[0]
    for part in ("longer than usual", "keep waiting", "reload", "git-into-gsoc start"):
        assert part in slow, part
    timer = START_SCRIPT.split("slow = setTimeout(")[1].split("\n")[0]
    assert "terminate" not in timer and "fail(" not in timer
    # when the matcher does arrive, the message goes and a waiting run starts
    arrived = START_SCRIPT.split("if (data.ready) {")[1].split("return;")[0]
    assert "clearTimeout(slow);" in arrived and 'say("Matching...", true)' in arrived
    assert 'late ? SLOW : "Still getting ready' in START_SCRIPT


def test_saved_answers_come_back_only_to_the_page_that_ran_them() -> None:
    # A new visit to the start page later in the same tab opened on the last results.
    assert "} else if (history.state && history.state.ran) {\n      restore();" in START_SCRIPT
    assert "history.replaceState({ ran: true }," in START_SCRIPT
    assert START_SCRIPT.count("restore();") == 1
    assert START_SCRIPT.count("fail(") == 3  # the definition, a failed load, a worker error
    assert "event.message + " not in START_SCRIPT and "data.failed + " not in START_SCRIPT


def test_the_start_page_keeps_answers_in_the_tab_and_sends_them_nowhere() -> None:
    assert "sessionStorage.setItem(KEPT, JSON.stringify(kept))" in START_SCRIPT
    assert "JSON.parse(sessionStorage.getItem(KEPT))" in START_SCRIPT
    # The answers are personal free text. The only message the page sends is to its own worker.
    for sender in ("fetch(", "XMLHttpRequest", "sendBeacon", "localStorage", "goatcounter"):
        assert sender not in START_SCRIPT, sender
    assert START_SCRIPT.count("postMessage(") == 1


def test_the_start_page_says_results_arrived_and_scrolls_as_the_visitor_asked() -> None:
    assert 'found + " organization"' in START_SCRIPT
    assert "announce(data.result.organizations.length);" in START_SCRIPT
    # the stylesheet owns smooth scrolling, and turns it off for prefers-reduced-motion
    assert 'behavior: "smooth"' not in START_SCRIPT
    css = (ROOT / "site/styles.css").read_text(encoding="utf-8")
    assert "@media (prefers-reduced-motion: reduce) { html { scroll-behavior: auto; } }" in css


def test_each_counted_event_has_something_to_listen_to_and_a_question(tmp_path: Path) -> None:
    # track.js listened for a select with the id org-category that no page had, so
    # choosing a category on the organizations page was never counted.
    build(tmp_path)
    track = (ROOT / "site/track.js").read_text(encoding="utf-8")
    home = (ROOT / "site/index.html").read_text(encoding="utf-8")
    orgs = (tmp_path / "orgs/index.html").read_text(encoding="utf-8")
    start = (tmp_path / "start/index.html").read_text(encoding="utf-8")
    for wanted in re.findall(r'getElementById\("([^"]+)"\)', track):
        assert f'id="{wanted}"' in orgs + start + home, wanted
    assert ".lane .cat" in track and 'class="lane"><button type="button" class="cat"' in orgs
    assert 'querySelector("form.ask")' in track and '<form class="ask ' in home
    # Enter pressed twice while the door opens is one visit to the start page
    ask = track.split('querySelector("form.ask")')[1].split("\n")[2]
    assert 'count("to-start/"' in ask and ask.rstrip().endswith("{ once: true });")
    # one submit per run the visitor started with answers, one result per run that showed some
    for signal in ("gig-run", "gig-results"):
        assert track.count(f'"{signal}"') == 1 and START_SCRIPT.count(f'"{signal}"') == 1, signal
    assert 'addEventListener("submit", function () { count("start/' not in track
    rules = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    table = rules.split("### Measuring the site")[1].split("\n### ")[0]
    for name in re.findall(r'count\("([a-z-]+/)', track):
        assert f"`{name}" in table, name


def test_the_copy_button_takes_the_install_line_and_nothing_else() -> None:
    # It took three lines: zsh on macOS stopped at "# then, in a new terminal:" with
    # "command not found: #", then ran the last line before the install was on the PATH.
    home = (ROOT / "site/index.html").read_text(encoding="utf-8")
    for panel, opener in (("unix", "curl -fsSL "), ("windows", "irm ")):
        block = home.split(f'<pre id="panel-{panel}"')[1].split("</pre>")[0]
        copied = re.findall(r'<code class="copyable">(.*?)</code>', block, flags=re.S)
        assert len(copied) == 1 and copied[0].startswith(opener) and "\n" not in copied[0]
        assert "then, in a new" in block and block.rstrip().endswith("git-into-gsoc start</code>")


def test_the_privacy_page_names_every_other_site_the_pages_load_from(tmp_path: Path) -> None:
    # It named GoatCounter and YouTube only, while every page asked Google Fonts for a
    # font and the start page asked jsDelivr and PyPI for the matcher.
    build(tmp_path)
    asked = {urlsplit(PYODIDE_URL).hostname, *(urlsplit(wheel).hostname for wheel in WHEELS)}
    for page in (tmp_path / "start/index.html", ROOT / "site/index.html"):
        asked |= set(
            re.findall(
                r'<(?:script|link|img|iframe)\b[^>]*\b(?:src|href)="https://([^/"]+)',
                page.read_text(encoding="utf-8"),
            )
        )
    pictures = (ROOT / "docs/assistants.md").read_text(encoding="utf-8")
    asked |= set(re.findall(r"!\[[^\]]*\]\(https://([^/)]+)", pictures))
    asked -= {urlsplit(SITE_URL).hostname}
    assert {"fonts.gstatic.com", "cdn.jsdelivr.net", "img.shields.io"} <= asked
    privacy = (ROOT / "docs/privacy.md").read_text(encoding="utf-8")
    website = privacy.split("## The website")[1].split("\n## ")[0]
    for host in sorted(asked):
        assert host in website, host
    # the one request that can carry an answer: the home page's form, submitted early
    assert "GitHub, which hosts the site, receives it in that one request" in website


def test_an_organization_page_from_an_older_list_says_so() -> None:
    # Someone who came from a search saw "GSoC 2026" and nothing about 2027 being undecided.
    org = {"name": "Example", "slug": "example", "description": "Tools."}
    plan = build_site.PLAN_YEAR
    before = build_site.org_page(org, {}, {}, plan - 1)
    assert f"does not mean it is in GSoC {plan}" in before
    assert "does not mean" not in build_site.org_page(org, {}, {}, plan)


def test_plan_page_links_the_new_list_only_once_the_site_has_it() -> None:
    # Built on 19 February 2027 it said "Google named the 2027 organizations: see them"
    # over a link to the 2026 list.
    program = {
        "milestones": [
            {
                "name": "org_announce_public",
                "label": "Accepted Orgs Announced",
                "datetime": "2020-02-18T18:00:00Z",
            }
        ]
    }
    behind = plan_page(2020, {2020: program}, [], listed=2019)
    assert "programs/2020/organizations" in behind
    assert '<a href="../orgs/">see them</a>' not in behind
    current = plan_page(2020, {2020: program}, [], listed=2020)
    assert '<a href="../orgs/">see them</a>' in current


def test_an_organization_page_dates_its_ideas_by_when_they_were_read(tmp_path: Path) -> None:
    # A new list arrives weekly but ideas are read monthly, so for a while the pages would
    # have called 2026 ideas "its 2027 ideas page".
    data = tmp_path / "data"
    shutil.copytree(ROOT / "src/git_into_gsoc/data", data)
    path = data / "official_orgs.json"
    official = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(official | {"year": official["year"] + 1}), encoding="utf-8")
    build(tmp_path, data)
    signals = json.loads((data / "org_signals.json").read_text(encoding="utf-8"))
    read = signals["year"]
    # Any organization on the list with ideas: a named one may sit a year out.
    slug = next(
        o["slug"]
        for o in official["organizations"]
        if ((signals["organizations"].get(o["slug"]) or {}).get("ideas") or {}).get("count")
    )
    page = (tmp_path / "orgs" / slug / "index.html").read_text(encoding="utf-8")
    assert f"GSoC {official['year'] + 1}" in page
    assert f"Project ideas from {read}" in page


def test_an_organization_is_never_said_to_have_no_beginner_issues() -> None:
    # The snapshot counts one year of the common labels. Rocket.Chat had 18 older ones open, and
    # SymPy uses "Easy to Fix": both pages said "It labels none for beginners" (2026-12-29).
    for count in (0, None):
        html = start_here(
            {}, {"owners": ["sympy"], "beginner_issues_year": count}, 2026, has_ai_rules=False
        )
        assert "Look for open beginner issues" in html
        assert "If it shows none, ask" in html and "labels none" not in html


def test_the_year_doors_stop_where_the_archive_does() -> None:
    # Google's list can name a year before the archive has it. Every page is for an organization
    # on that list, so a hollow door would say the opposite of the line beside it.
    behind = org_facts({}, {}, {2025: 3, 2026: 5}, 2027)
    assert "2027" not in behind and "of the last 11 years" in behind
    current = org_facts({}, {}, {2025: 3, 2027: 5}, 2027)
    assert "2026: not in GSoC" in current and "of the last 12 years" in current


def test_a_count_from_the_snapshot_never_reaches_the_page_as_markup() -> None:
    # "beginner_issues_year" was the one snapshot value written to the page unescaped. The
    # refresh job writes whole numbers there, but the data arrives in a one-line file nobody
    # can review by eye, and a string planted in it ran as script on the page (2027-01-02).
    planted = '<img src=x onerror="alert(1)">'
    facts = org_facts({}, {"beginner_issues_year": planted}, {2026: 5}, 2026)
    assert "<img" not in facts and "onerror" not in facts
    assert "beginner issue" not in facts
    # A real count still shows, and so does the word "New", which is text too.
    assert "<b>7</b> <span>beginner issues last year</span>" in org_facts(
        {}, {"beginner_issues_year": 7}, {2026: 5}, 2026
    )
    assert "<b>New</b>" in org_facts({}, {}, {}, 2026)


def test_what_the_snapshot_says_is_written_to_the_page_as_text() -> None:
    # The organizations wall rebuilt its note with innerHTML from a data attribute, which
    # decodes the attribute and parses it again: safe only while the fact held numbers.
    assert "innerHTML" not in FILTER_SCRIPT
    # On the start page one result field becomes a link, and only a web address may.
    assert "if (/^https:\\/\\//.test(result.hours_advice.url)) more.href" in START_SCRIPT
    assert "else more.remove();" in START_SCRIPT


def test_a_step_title_in_the_terminal_block_is_read_and_never_pasted() -> None:
    # A next step's title holds an organization's name and sits above its command as a "#"
    # line. zsh, the default shell on a Mac, runs "#" as a command at its prompt and expands
    # the words after it, and the apostrophe in "St. Jude Children's Research Hospital" left
    # the shell waiting at "quote>". A title is one line, in a span the stylesheet keeps out
    # of a selection, so it is not in what a visitor copies.
    assert '"# " + String(step.title).replace(/\\s+/g, " ")' in START_SCRIPT
    assert 'else if (line) code.appendChild(el("span", "c", line));' in START_SCRIPT
    css = (ROOT / "site" / "styles.css").read_text(encoding="utf-8")
    rule = css.split(".term .c {")[1].split("}")[0]
    assert "user-select: none" in rule and "-webkit-user-select: none" in rule


def test_a_hello_is_sent_to_the_place_the_link_opens() -> None:
    def place(kind: str, url: str) -> str | None:
        found = first_contact([{"kind": kind, "value": url}])
        return found["place"] if found else None

    assert place("chat", "https://community.kde.org/Matrix") == "on Matrix"
    assert place("mailingList", "http://chat.metaflow.org/") == "in the chat"
    assert place("mailingList", "https://github.com/ioos/gsoc") == "on GitHub"
    assert place("mailingList", "https://lists.debian.org/debian-outreach") == "on the mailing list"
    assert place("chat", "https://internal-team.matrix.instance") is None


def test_the_dates_page_names_no_deadline_that_has_passed() -> None:
    def page(at: str) -> str:
        program = {"milestones": [{"name": "proposal_deadline", "label": "", "datetime": at}]}
        return plan_page(2099, {2099: program}, [])

    assert "What to do before then" in page("2099-03-30T18:00:00Z")
    after = page("2020-03-30T18:00:00Z")
    assert "How to prepare</h2>" in after and "before then" not in after


def test_the_home_page_example_is_what_the_matcher_answers(tmp_path: Path) -> None:
    # The card was written by hand: "6 ideas in 2026: 4 easy, 2 medium" was true on the day
    # and nothing kept it so. It is one real answer of the matcher now, redrawn at every
    # build. Which answers and which organization to show are choices (EXAMPLE, EXAMPLE_ORG);
    # the reasons, the idea counts and the sources are the matcher's.
    official, signals, _ = build_site.load(build_site.DATA)
    data = build_site.start_data(official, signals)
    found = build_site.answer(build_site.load_index(data), **build_site.EXAMPLE)["organizations"]
    assert found, "the example's answers match no organization"
    shown = next((o for o in found if o["slug"] == build_site.EXAMPLE_ORG), found[0])
    card = build_site.home_example(official, signals)
    assert f"<figcaption>Example: {build_site.EXAMPLE_SAYS}</figcaption>" in card
    assert f"<h3>{shown['name']}</h3>" in card
    for line in shown["evidence"]:
        assert build_site.escape(line) in card
    if shown.get("ideas"):
        assert build_site.escape(shown["ideas"]) in card
    # The words of the caption are the answers the matcher was given.
    for word in build_site.EXAMPLE.values():
        assert word in build_site.EXAMPLE_SAYS.lower()
    # The build puts the card into the home page, and leaves the rest of it alone.
    home = tmp_path / "index.html"
    home.write_text(
        '<p class="season">old</p>\n<figure class="example">\n  <h3>Someone Else</h3>\n'
        "</figure>\n<p>after</p>\n",
        encoding="utf-8",
    )
    build_site.refresh_home(home, card)
    text = home.read_text(encoding="utf-8")
    assert "Someone Else" not in text and f"<h3>{shown['name']}</h3>" in text
    assert text.count('<figure class="example">') == 1 and text.endswith(
        "</figure>\n<p>after</p>\n"
    )
    # An organization that is not among the answers is never shown in its place.
    assert "<h3>" in card and card.count("<h3>") == 1
