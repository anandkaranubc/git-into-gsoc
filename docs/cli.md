# Command reference

Every command and option, briefly. New here? The [beginner guide](README.md) explains when to use each command and what to do with the result. `gsoc` is a shorter alias for `git-into-gsoc`.

```bash
git-into-gsoc --help                   # commands grouped by journey step
git-into-gsoc issues --help            # one command's options
git-into-gsoc --version
git-into-gsoc --install-completion     # tab completion for your shell
```

How to read the commands:

- Options come after the command, except the top-level `--version`.
- Data commands accept `--output rich` (the default, tables and panels) or `--output json` (for scripts and assistants). `doctor`, `cache`, `feedback`, `mcp`, and `--version` do not take `--output`.
- A repository can be written as `owner/name`, as any GitHub URL, or as the `git@github.com:owner/name.git` form that `git remote -v` prints. An issue can be written as `owner/name#123`, `owner/name 123`, or any issue or pull request URL, including a link copied from a single comment.
- Uppercase words such as `OWNER/REPO`, `YOUR_USERNAME` and `NUMBER` are placeholders for your own values.
- Nothing here posts to GitHub or submits anything to GSoC. Commands that save do so in a file on your computer, and say so.

## Get started

```bash
git-into-gsoc            # home: where the program is, your progress, and what to run next
git-into-gsoc start      # four questions, then organizations that fit you
```

| Command | Options | Result |
|---|---|---|
| (no command) | none | A short home screen: the current GSoC phase and the next date, then a pointer to `start` the first time, or your progress in six steps (profile, shortlist, repository, issue, weekly note, merged pull request) with the command for what to do now |
| `start` | `--github` / `-g`, `--tech` / `-t`, `--interests` / `-i` (words, or numbers from the start menu), `--hours`, `--no-input` | Asks four questions and saves the answers as your profile, then shows the three organizations that fit best with their reasons, lets you shortlist any by number, and prints your next steps with exact commands. Press Enter to skip a question; with options or `--no-input` it asks nothing. Without a terminal, it prints the options to use, and `--output json` lists the questions for an assistant to ask |

The four questions: your GitHub username (optional; it reads the languages of your public repositories and suggests them), the languages and tools you know, the topics you would enjoy (numbers from a list, or your own words), and hours per week. Run `start` again whenever your answers change.

## Learn and plan

| Command | Options | Result |
|---|---|---|
| `program` | `--year` (default: your target year, see [configuration](configuration.md)), `--size small\|medium\|large` | The current phase and what to do in it, the timeline with official or estimated dates, good contributor habits, and your next command. `--size` picks which evaluation deadlines to show, since they differ by project size |
| `next` | `--year`, `--no-check` | What to do right now, with up to six actions and the exact command for each. See below |
| `journey` | none | All ten phases with goals and actions, and the video moment that shows each one |
| `videos [QUESTION]` | `--phase` / `-p`, `--limit` / `-n` (default 3) | The moments in the maintainer's GSoC videos that show an answer: the chapter, where it starts, how long it runs, and a link that starts the video there. With only `--phase`, the moment chosen for that phase comes first. With nothing to search by, it lists where to start. It ranks by the words your question shares with each chapter's title and the questions it answers (a mistyped long word is corrected; on a tie, rarer words win), works offline, and never changes which organizations other commands suggest |
| `proposal [FILE]` | `--github`, `--verify` / `--no-verify`, `--ideas-file` | Without a file: the proposal checklist and a suggested structure. With a draft (`proposal check FILE` works too): pass, warn, and fail findings. See below |

```bash
git-into-gsoc proposal draft.md --github YOUR_USERNAME --ideas-file ideas.txt
```

Notes:

- `program` reads the year's milestones from the official site. When Google has not published that year, it projects the previous official year forward and marks every date as an estimate with an uncertainty window. When the site is unreachable or does not return a year, it uses an embedded snapshot of the official dates for the years the snapshot holds. For a later year it uses the estimate and says the site could not be read, not that Google has published nothing. While the dates are estimates the phase stays "Before the program is announced", whether or not the site could be read: an estimated date never says the program is out.
- `next` combines the program phase and its deadlines, a time budget when your profile has hours per week (hours until the next milestone, split by what the phase needs), your newest 10 tracked issues re-checked live with any status changes (it says how many older ones it left out), pull requests of yours merged since your last check (recorded in your progress, with a word for the first one), new beginner issues in the places you follow, and posts about the coming GSoC in your shortlisted organizations' repositories (an organization whose maintainers say it will not take part becomes the first action). When your profile has a GitHub username, it also sorts your open pull requests in other people's repositories into "needs you" (a merge conflict, a failing check, requested changes with no commit since, a comment with no reply, a draft) and "waiting" (with a nudge to follow up once after five quiet days). Until you shortlist an organization, it names the ones `start` matched, so the step after `start` is an `org` command and not a fresh ranking. `--no-check` skips the live re-checks. When a check cannot reach GitHub, `next` keeps the statuses and the check time it saved before, so the next run looks at the same days again. It also names each check that could not run (your open pull requests, your merged pull requests, new beginner issues, organization posts), so an empty list is not read as "nothing new".
- `proposal FILE` never rewrites your draft. It checks for the required sections, counts week-by-week timeline entries and buffer time, looks for concrete references to files, functions, and issues, and lists the generic phrases and leftover placeholders that [Google's spam guidance](https://developers.google.com/open-source/gsoc/resources/spam_proposals) warns about. Linked GitHub pull requests and GitLab merge requests (on gitlab.com or a project's own GitLab) are looked up, so one written by someone else is flagged with `--github`, and one the draft calls merged but that is open or was closed without merging is flagged too. `--ideas-file` measures how much of the text is copied from the organization's ideas page. `--no-verify` skips the lookups. Link text is not a placeholder, and links and fenced code blocks do not count as words.

## Discover organizations

```bash
git-into-gsoc orgs --tech python,javascript --topics education -n 5
git-into-gsoc orgs --query "symbolic math"
git-into-gsoc org "SymPy"
git-into-gsoc ideas "SymPy" --skills python
git-into-gsoc mentors "SymPy"
git-into-gsoc projects "graph neural networks" --since 2024
```

| Command | Arguments and options | Result |
|---|---|---|
| `orgs` | `--query` / `-q`, `--tech` / `-t`, `--topics` (or `--interests`, as `start` calls it), `--category` / `-c`, `--year`, `--limit` / `-n` (default 10) | Organizations ranked by fit (strong, good, or partial), with why each matched, years active, and projects per year. With none of the first four options, it ranks by your saved profile and says so; with no profile either, it lists every organization by continuity |
| `org NAME` | A name or a whole word of it, such as `mailman` (quote names with spaces); `--year`; `--shortlist` saves it to your progress and says so | One organization: ideas page, contributor guide, source, website, GitHub organizations, contact channels, projects per year, recent accepted project titles, and what it has said about the coming GSoC. A word that fits several organizations lists them; a misspelling suggests close matches |
| `ideas ORG` | `--skills` / `-s` (default: your profile), `--size small\|medium\|large`, `--difficulty easy\|medium\|hard`, `--limit` / `-n` (default 20), `--no-follow` | The organization's ideas page read into a table: size in hours, difficulty, mentors, skills, expected outcome, and links, ranked by the skills you give |
| `mentors ORG` | `--years` (default 3, at least 1), `--limit` / `-n` (default 25) | Who mentored the organization's completed projects in recent archived years, with years and project counts, how many return, the repositories past projects touched, and their tags |
| `projects [KEYWORDS]` | `--org`, `--since` (earliest year), `--limit` / `-n` (default 15) | Accepted projects from past years that match the keywords or organization |

Notes:

- `--tech` and `--topics` take comma-separated lists in your own words. Synonyms (`healthcare` finds `radiology`; `web dev`, `k8s`) and common misspellings (`pyhton`) are understood, and the output says when a word was corrected. Under the table, the top three organizations show their evidence with its source, readiness facts (such as how many ideas state an easy or medium difficulty), caveats, and skills their ideas often ask for that you did not list. When a word matches dozens of organizations ("ai", or "python" alone), a tip suggests narrower words with the count each matches. Fit is not a chance of acceptance; [how recommendations work](recommendations.md) explains the ranking.
- `--year` defaults to the configured target year. When that year's organizations are not announced, the most recent official list is used and the caption says so. A name that took part in earlier years but is not on the current list gets an explanation instead of an empty table.
- `org` also lists issues in the organization's repositories whose title names GSoC and the coming year (a preparation tracker, or a notice that it will not take part) and says when a maintainer wrote that it will not take part or has not decided. When GitHub's search limit stops that check, it says so and still shows what the project wiki says, and it shows, with its date, what the monthly check found the organization said.
- `ideas` reads the page in its most structured form: raw markdown for GitHub wikis and files, the HTML export for Google Docs, the wikitext of a MediaWiki page whose ideas are templates, the REST API of a Confluence Cloud page (OpenMRS, Mifos), the list of projects a page's own script draws (OpenAstronomy). A page that only redirects is followed. A table of ideas is read row by row; a table of past years' accepted projects is not. Empty fields were not on the page, and a `?` marks a block with no labelled fields, often a section heading rather than an idea. When a page lists each idea as a link to its own page (ML4SCI, CERN-HSF), the table shows that page instead of empty columns. When the page has more ideas than `--limit` shows, a line under the table says how many there are. When the ideas shown link to more than one GitHub repository, each idea says which one it links to ("links to edulinq/lms-toolkit"; `repo` in JSON), preferring a repository whose issue it links. An umbrella page that only links to sub-projects is followed (a GitHub wiki link such as `[[here|Project ideas for 2026]]` counts), up to 30 pages but never its blog posts or contributors' reports (`--no-follow` stops that); ideas kept as GitHub issues are read through the issue search; a link that redirects to a wiki's home page is reported as unreachable. The panel quotes any sentence on the page about using AI tools, because policies differ. When the page has none but links to an AI policy page on the same site (Jenkins' `/projects/gsoc/ai-usage-policy`; on github.com and gitlab.com, the same owner), it quotes that page and names it, also when the rules come from one of an umbrella's sub-pages. When every address for the page answers "not found", the note says the page is gone, so look for a newer one, instead of suggesting the site blocks readers. Ideas are matched to your skills by meaning (`reactjs` is React; `c` matches C, not every word with the letter c), each lists the skills it would teach you, and ideas that need more hours than the longest coding period allows (22 weeks) at your hours per week are marked "too big" and listed last. Below the table are links to folders in community archives of accepted proposals for the organization; read them for scope, never copy, and remember they contain personal details.
- `mentors` reads the official GSoC archive of completed projects, the only public source that names who mentored which project. Names show past mentors, not next year's; make contact in the organization's public channel.

## Explore repositories and issues

The repository lookup examples below use SymPy. Replace `OWNER/REPO#NUMBER` in the last command with the issue you choose.

```bash
git-into-gsoc repos "SymPy" --language python
git-into-gsoc repo sympy/sympy
git-into-gsoc issues --language python -n 10
git-into-gsoc issues --repo sympy/sympy
git-into-gsoc issue OWNER/REPO#NUMBER
```

| Command | Arguments and options | Result |
|---|---|---|
| `repos ORG` | GSoC organization name or GitHub login; `--language` / `-l`, `--limit` / `-n` | The organization's active repositories ranked by ideas-page mentions, open beginner issues, activity, stars, and language, with the project's main repository first |
| `repo OWNER/REPO` | Repository or URL; `--track` saves it to your progress | A grade from A to F with the evidence, warnings, plain notes, where it lost points, setup hints, and the command to run next. A read-only mirror, a fork in a person's account, and a repository with pull requests turned off are not graded; it says where the project really takes changes. A fork owned by an organization is graded and names the original. `--track` on a person's fork saves the original |
| `issues` | `--language` / `-l`, `--org`, `--repo`, `--label`, `--scope gsoc\|all`, `--limit` / `-n` | Beginner issues with a verified availability status and, where one applies, a caution |
| `issue REF [NUMBER]` | `owner/repo#123`, a URL, or `owner/repo` plus a number (a number that disagrees with the reference is an error); `--track` saves it to your progress | One issue: linked pull requests, claims with dates, maintainer approvals, caveats, the caution a search would give it (GitHub only), and a before-you-comment checklist |
| `orient OWNER/REPO` | Repository or URL; `--codetour FILE` also writes a CodeTour file (a VS Code extension that walks you through files step by step) pinned to the inspected commit; it never replaces a file that already exists | A code map with purpose guesses, entry points, the test command CI runs and the environment it sets up, docs to read first including the repository's instruction files for AI assistants (`AGENTS.md` and similar), the most active commit authors and CODEOWNERS, the rules before a pull request with their sources, policy sentences, channels, an example merged outsider pull request, and a reading plan |
| `pointers REF [NUMBER]` | Issue reference as for `issue`; `--similar N` (default 5, at least 1), `--no-search` | Files the issue names, resolved against the tree with a confidence label; code-search hits or ready-made search links for identifiers; closed issues with the same beginner label and the pull requests that fixed them; how big a typical fix is |

Notes on `repos` and `repo`:

- `repos` resolves a GSoC organization to its GitHub organizations and reads its ideas page when it can. When the page is an umbrella index (NumFOCUS, for example), it follows up to eight GitHub links and ranks those projects' repositories too, each marked with the page it came from (`linked_projects` in JSON). When the index links only to project pages on its own site, as UC OSPO's does, it reads those pages and adds up to ten repositories they link to (five without a GitHub token, since each costs one of the 60 requests an hour), one per project first, each marked "Linked from its ... project page". An umbrella with no GitHub organization of its own, such as the Python Software Foundation, gets only the projects its ideas page links to. An organization whose code link is a GitLab group or project (GNOME, GNU Mailman) gets that group's most recently active projects from GitLab's public API, ranked by ideas-page mentions, activity, stars, and language, without beginner-issue counts or outside-contribution checks; `repo` and `orient` take a project link on such a host. Any other host gets an error with a link to the ideas page.
- `repo` samples recent closed pull requests to compute merge rates without bots, and separately for outside contributors. It needs about six API calls, plus one commit listing when some outside pull requests were closed without merging, to find the ones a maintainer committed another way. [Pick a repository](guide/05-choose-an-issue.md) explains the grade. A project link on a GitLab host (`repo https://gitlab.gnome.org/GNOME/gitg`) gets the same grade from GitLab's public API: its merged and closed merge requests, with project members and the people who merge as insiders; CONTRIBUTING, Code of Conduct, templates, and `.gitlab-ci.yml` from its file tree; its license and main language; and open issues under a common beginner label (`4. Newcomers`, `Newcomers`, `good first issue`, `Good first issue`). The time to a first reply is not read there, so merge times stand in for it. `--track` saves the link.
- When GitHub does not answer a read, often because of a rate limit, `repo` leaves the signals that come from it out of the grade and says to run it again later; it does not count them as missing. `draft claim` then says the project's rule for claiming was not read, instead of saying the project has no contributing guide.

Notes on `issues` and `issue`:

- Where it searches: with `--repo`, that repository; with `--org`, a GSoC organization's name or a GitHub login (with a name, also the organizations whose repositories its ideas page names, marked "named on the ... ideas page" and listed after the organization's own; when the page names none but links to project pages, as UC OSPO's does, up to eight organizations those pages link to, marked "linked from the ... project pages"; with neither, an organization whose code link is a GitLab group or project, such as GNOME on gitlab.gnome.org or QEMU on gitlab.com, is searched through GitLab's public API: open, unassigned issues carrying a common beginner label (`4. Newcomers`, `good first issue`, `easy`, `help wanted`, or your `--label`, spelled exactly as the project spells it), with no language filter, at most three per project, each checked for merge requests; comments there need a sign-in, so an issue with comments shows `unknown`. Any other host gets an error saying where the code lives). With the default `--scope gsoc` and neither option, only repositories owned by GSoC organizations that use the language, the organizations whose work matches your interests first; `--scope all` searches every public repository. When no GSoC organization lists the language, nothing is searched and the note says so; it never widens the search to all of GitHub on its own. With no `--language`, `--org`, or `--repo`, it uses the first language in your saved profile and says so. `--language html` or `css` also searches CSS, Vue, JavaScript, and TypeScript repositories, because GitHub tags few web projects as mostly HTML or CSS. A misspelt language close to a known one (`pyhton`) is searched as that language, and the note says so.
- Which labels: "good first issue" and "help wanted", or the label given with `--label`. With `--repo`, also that repository's own beginner labels, up to three ("Easy", "Starter", "🌱 Good first issue"); with `--org`, also common names such as "starter", "easy", and "beginner". The labels used are `labels_used` in JSON. A label that only looks like a beginner label does not count: "Good First Issue (Taken)", or Oppia's "Impact: Low -- ONLY DO IF GOOD FIRST ISSUE", which postpones issues.
- What is left out: assigned issues, issues with a linked pull request, archived repositories, and anything not updated in a year. A label such as `in progress`, `claimed`, `taken`, `wip`, or `has-pr` counts as a claim even without an assignee. For an issue imported from Jira, as many Jenkins and Apache issues are, a pull request that names the old Jira key (such as `JENKINS-43785`) counts as linked, at the cost of one extra search. A link to a pull request or commit given as an example does not count.
- How results are ordered: only a beginner label lifts an issue to the top; an issue labelled only "help wanted" scores at most 75, because those are often larger than they look. An issue filed by a maintainer is marked and scores a little higher, since such issues reflect real priorities. Issues open more than two years or labelled `backlog` score lower. No single organization fills more than three places in a search across several. Each issue says what in it fits your profile ("Names CSS, which you know").
- Cautions: an issue that may not suit a first contribution (a tracker or call for testing, one open for years, one with no beginner label, one several people asked for, one whose label says the project wants no AI-generated work) shows a caution saying why and comes after the issues without one.
- Statuses: the top candidates are verified against their timelines and get a status from `available` to `unknown`; [find an issue that is free](guide/05-choose-an-issue.md#find-an-issue-that-is-actually-free) defines each one and says what to do.
- `issue` adds a caveat when a pull request opened since the issue looks like the same work but never links the issue (one extra search), and names first a label saying the project wants no AI-generated work. A GitLab issue link from any GitLab server (gitlab.com, gitlab.gnome.org, invent.kde.org), or the `host/group/project#N` form the `issues` table prints, is checked through GitLab's public API for state, assignees, labels, and merge requests; its comments need a sign-in, so it says to read them yourself, and when the merge requests cannot be read the status is `unknown` rather than `available`.
- An issue that a merged pull request says it fixes ("Fixes issue #12", "This should resolve #12") is `likely_taken` even while it stays open, because GitHub closes an issue only for a few exact phrases merged into the default branch. A merged pull request that only mentions the issue stays a caveat.
- When several open pull requests (or GitLab merge requests) reference an issue, the status names the one with the most recent activity and says how many others there are. It calls them idle, with the advice to ask in the issue first, only when every one has been quiet for 90 days.
- `recommend` marks a starter issue that someone asked to work on before, with no pull request since, as "asked before", as `issues` does.
- When nothing turns up, `issues` says what to try next instead of printing an empty table, with the repository's issues link and, for a GSoC organization, its public chat or mailing list. With `--repo`, it suggests the owner's other repositories only when it has other active ones, and for a GSoC organization's repository it points to that organization's ideas.

Notes on `orient` and `pointers`:

- `orient` lists the repository's instruction files for AI assistants (`AGENTS.md`, `CLAUDE.md`, `.github/copilot-instructions.md`, and similar) and reads the first two for policy sentences. Many projects state their AI-use rules there and nowhere else. Read them, and have any assistant you use read them too.
- `orient` makes about twenty cached GitHub calls and prints facts and paths only: every line names a real file, commit, or check, and the purpose labels on the code map are marked as guesses. When one of its reads gets no answer part of the way through (the request limit ran out, GitHub refused your token or returned a server error, or the connection dropped), `orient` stops and says what failed and what to try; it does not print a sheet with rows missing. A file or list that is not there is an answer, and so is an empty repository. Next to the test command it shows the environment CI really sets up, read from the same workflow: runtime versions including matrix values, service containers such as a database, and the systems the jobs run on. Use those versions locally; a README's setup section can be years older than the workflow. It also says when the repository expects a changelog or news entry, from a news-fragment folder such as `changelog/` or from the contributing guide and pull request template. A project link on a GitLab host (`orient https://gitlab.gnome.org/GNOME/gitg`) gets the same sheet from GitLab's public API: the top level of the tree and up to 100 entries in each of its first 20 directories, up to 100 commits from the last 90 days, the branch recent merge requests went to, a gate when the default branch only takes merge requests, and the test commands and runtime images read from `.gitlab-ci.yml`; a worked-example merge request is not shown there, because its changed files need a sign-in.
- "Before you open a PR" lists the gates GitHub enforces that CONTRIBUTING often leaves out, read from the default branch's active rules (required approvals and code-owner review, required checks, staying up to date, signed commits, linear history, a merge queue) and from workflows that close pull requests without a linked or assigned issue or that check the title. `draft pr` repeats them. Classic branch protection is visible only to admins, so an empty list means no rulesets were found, not that there are no rules.
- `pointers` never proposes a fix. It extracts file links, stack-trace frames, paths, and identifiers from the issue and matches them against the repository tree; when the issue names no file, it searches the code for the title's most distinctive words (marked "title words"). Among closed issues with the same beginner label it prefers ones whose titles share words with this issue (the table says "recent" instead of "similar" when none do), finds the pull request merged within seconds of the close (or, with lower confidence, the most recent earlier merge), lists the files it touched, and summarises how many files a typical fix changes and how often fixes touch tests and docs. GitHub code search needs a token and is limited to two calls per run; without a token you get ready-made search links instead. A GitLab issue link gets the same pointers from GitLab's public API: paths resolved against the tree, closed issues with the same label and the merge requests that closed them, and the days each took; code search and the files a merge request changed need a sign-in there (`GITLAB_TOKEN` with `GITLAB_HOST`), so without one you get search links and no fix norm.

## Get recommendations

```bash
git-into-gsoc profile --github YOUR_USERNAME --tech python,c++ --interests science --hours 10 --experience new --tz Asia/Kolkata
git-into-gsoc recommend
git-into-gsoc recommend --tech html,css --interests accessibility --experience new --hours 8
```

| Command | Options | Result |
|---|---|---|
| `profile` | `--github` / `-g`, `--tech` / `-t`, `--interests` / `-i`, `--hours` (1 to 80), `--experience` / `-e` (`new`, `some`, or `experienced`), `--tz` | Saves the facts recommendations are built from, or shows what is saved when you give no options |
| `recommend` | `--tech`, `--interests`, `--experience`, `--hours`, `--github` | Organizations that fit, with evidence; ideas that fit you; starter issues; and a short path with a command for each step |

Notes:

- `profile --experience new` means no pull request merged in someone else's project yet. With `--github` and no `--experience`, the level is read from how many of your pull requests were merged in other people's repositories (one GitHub search), and the panel says where it came from. GSoC projects are about 90, 175, or 350 hours over 8 to 22 weeks ([GSoC FAQ](https://developers.google.com/open-source/gsoc/faq)); when your hours per week are too few for a size, `profile` and `next` say which sizes fit.
- `recommend` uses the saved profile when you give no options, saves the skills and interests you give so the next run matches, and takes `--experience` and `--hours` as one-run overrides. With a GitHub username it reads your recent public repositories to infer your main language. It prints whether the organizations are confirmed for the coming year (until Google announces the list, none is); the organizations that fit, with evidence, readiness facts, caveats, and skills to learn for the top three; ideas that fit you from each top organization's latest ideas page, leaving out ideas too big for your hours; starter issues from those organizations (and, when they have fewer than three, from other GSoC organizations that use your first language), leaving out issues someone is already working on and saying how many; and a path from where you are that changes with your experience and hours. The top five organizations (three without a GitHub token) are checked for posts about the coming year, and one that says it will not take part is marked "sitting out" and moved last. [How recommendations work](recommendations.md) has the sources, the ranking, and how it was measured.

## Write and keep evidence

```bash
git-into-gsoc contributions --github YOUR_USERNAME --org "SymPy"
git-into-gsoc draft claim --issue OWNER/REPO#NUMBER
git-into-gsoc log --goal "Reproduce #NUMBER" --done "Reproduced on main" --stuck "Flaky test" --next "Ask in Zulip"
```

| Command | Arguments and options | Result |
|---|---|---|
| `contributions` | `--github` / `-g` (default: the username saved with `profile`); `--org` (GSoC organization name or GitHub organization) or `--repo OWNER/REPO` | Your merged, open, and closed pull requests, issues opened, threads joined, and reviews given in that scope; paste-ready lines for a proposal; a standing from `none` to `strong`; honest gaps to close |
| `diagnose FILE` | A file with the failing output, or `-` for standard input; `--repo OWNER/REPO` | The likely cause of a failed setup or test run, quoting the line it matched, and what to try. With `--repo`, what the project's CI sets up: runtime versions, services, install and test commands |
| `pr-check OWNER/REPO#NUMBER` | A pull request reference or URL | Your pull request checked against the repository's own rules before a reviewer sees it, each finding with its source, then the branch rules still ahead |
| `draft KIND` | `intro`, `question`, `claim`, `pr`, `review-reply`, `status`, or `final`; `--org` (a GSoC organization name; an unknown name is an error), `--repo`, `--issue`; `--check FILE` checks a message you wrote instead | A skeleton with placeholders, the fields that must hold your own observations, and the rules maintainers and the official guide state, each with its source |
| `log` | `--goal`, `--done`, `--links` (comma-separated), `--learned`, `--stuck`, `--next`; `--limit` / `-n` when listing | Saves a weekly note, or lists recent notes when you give no fields |

Notes:

- `contributions` counts public activity only, through GitHub searches ([what it searches](sources.md#ideas-pages-orientation-pointers-and-evidence)).
- `diagnose` knows these shapes: a missing module, a name missing from an installed module (a build left behind after a pull, or a dependency at another version), the wrong runtime version, a missing compiler or C headers, a service such as a database not running, a missing environment variable, a missing command, permissions, the network, a port in use, a lock-file mismatch, memory, a failed style or lint check, and failing tests. It reads logs copied from GitHub Actions or `gh run view --log` as they are.
- `pr-check` looks for a merge conflict, failing checks (GitHub's check runs, and the commit statuses that CI such as Prow and Jenkins report instead, with a link to each failing log), a linked issue (a failure when a workflow closes pull requests without one), a description, the template checklist, AI disclosure when the template asks, commit sign-off when the project requires it, commit style, tests changed alongside code, a changelog entry when one is expected, and size.
- `diagnose` given a GitHub Actions log also quotes what the failing step printed, its red lines first, because projects often explain their own checks there.
- `pr-check` with a GitHub token reads the end of up to two failed CI logs and quotes what the failing step printed, such as a project's own explanation and the link it gives. Without a token, or when GitHub no longer keeps a log, it says why the log was not read.
- `draft` fills in real context when you give it: the organization's channels; the project's claim convention read from its CONTRIBUTING (a `/assign` command, a `.take` command, "we do not assign issues", or "wait until you are assigned"), shown as the first rule with the link, or a plain note when the guide says nothing about claiming; whether commits need a sign-off or the pull request template asks for an AI disclosure; the issue's availability; and your latest note for a status post. The general rules after the project's own come from projects that wrote them down, such as pandas and Kubernetes. The `pr` draft ends with the exact commands for a first pull request (clone your fork, add the upstream remote, branch from the real default branch, run the tests, push). It never fills placeholders with observations you have not made. With `--check`, the message you wrote is checked for leftover placeholders (HTML tags such as `<details>` are not placeholders), phrases that read as machine-written, a greeting with nothing else, a question with no question, a bare "can I work on this", and a pull request description with no linked issue or testing note.
- `draft claim` for an issue that someone asked to work on before, with no pull request since, opens by asking that person whether they are still on it. With three or more earlier requests, it warns you to lead with a plan instead of another request.
- `log` follows the three questions GSoC organizations ask for in weekly updates. Each field holds up to 2,000 characters, and links must be web addresses. `next` reminds you when the last note is a week old.

## Save local progress

```bash
git-into-gsoc progress summary
git-into-gsoc progress note --value "Next: read the contribution guide."
```

| Action after `progress` | Required value | Effect |
|---|---|---|
| `summary` (default) | none | The phases as a checklist with the next one marked, your shortlist, tracked repositories and issues, how recent your weekly notes are, and your five newest notes |
| `complete_phase` | `--phase NAME` | Mark a phase complete. Names: `learn`, `discover`, `evaluate`, `orient`, `community`, `find_issues`, `contribute`, `iterate`, `proposal`, `track` |
| `shortlist_org` | `--value "NAME"` | Save an organization name. A name with a double quote, `$`, a backtick, a backslash, `;`, `<`, `>`, or a line break is refused, because saved names are printed inside the commands `next` suggests |
| `track_repo` | `--value OWNER/REPO` | Save a repository as `owner/repo`, once whatever the spelling. A project link on GitLab or another host is saved as it is; an issue link is refused, use `track_issue`. `next` lists new beginner issues in a GitLab project, as it does for a shortlisted organization whose code is on GitLab |
| `track_issue` | `--value URL` | Save an issue or pull request as one GitHub link; `owner/repo#123` works too. An issue link on GitLab or another host is saved as it is; `next` re-checks a GitLab issue through GitLab's public API, reports when its availability changed, and lists others without re-checking them |
| `note` | `--value "TEXT"` | Append a note of up to 2,000 characters |

`-v` is short for `--value`. Saving actions print `Saved.` and the summary; with `--output json`, a saving action prints the whole saved state. A value that is not a repository or an issue is refused rather than saved, and so is a link that holds a space, a quote, `$`, a backtick, a backslash, `;`, `|`, `<`, `>`, a bracket `(` or `)`, `!`, or `&` before its query; the error names the character. See [keep track of your progress](guide/08-track-progress.md).

## Setup and maintenance

| Command | Options | Result |
|---|---|---|
| `setup` | `--assistant` / `-a NAME` (repeatable), `--scope user\|project`, `--project-dir`, `--no-skill`, `--no-mcp`, `--dry-run`, `--remove` | Copies the Agent Skill and registers the MCP server with your AI assistants. See below |
| `doctor` | none | Version, Python, cache and data paths, GitHub token source (never the token), remaining API requests, whether each data source (official site, organization archive, commit statistics) answers, the skill source, which assistants have the skill, and where the MCP server is registered. It reports connection errors in its output but may still exit with code zero |
| `cache` | `--prune`, `--clear` | The size of the HTTP cache and its limits; `--prune` deletes old entries now, `--clear` deletes everything |
| `mcp` | none | Starts the MCP server on standard input and output. It waits for an assistant and shows nothing; press Ctrl+C to stop it |
| `feedback` | `--bug`, `--no-open` | Opens the feedback form (or the bug report form with `--bug`) in your browser with the tool version, Python version, and operating system filled in. Nothing is sent until you press Submit; `--no-open` only prints the link |

```bash
git-into-gsoc setup                               # every assistant found, user scope
git-into-gsoc setup --dry-run --assistant all     # preview every assistant
git-into-gsoc setup --scope project --assistant claude-code --assistant cursor
```

| `setup` option | Effect |
|---|---|
| `--assistant` / `-a NAME` | `claude-code`, `cursor`, `codex`, `gemini`, `antigravity`, `windsurf` (Devin Desktop), `vscode` (VS Code and Copilot CLI), or `all`. Default: every assistant with a config folder or executable on this machine |
| `--scope user` (default) | One shared skill copy in `~/.agents/skills`, which Codex, Cursor, Gemini CLI, Devin Desktop, VS Code, and Copilot CLI all read, plus `~/.claude/skills` for Claude Code and `~/.gemini/config/skills` for Antigravity. The MCP server goes into each assistant's user config (Claude Code via `claude mcp add` when available). Copies that older versions left in `~/.cursor/skills`, `~/.codex/skills`, `~/.gemini/skills`, or `~/.codeium/windsurf/skills` are removed, so the skill is listed once. An assistant that already has the git-into-gsoc plugin or extension is left to it |
| `--scope project` | The same inside the current repository (`.agents/skills`, `.claude/skills`, `.mcp.json`, `.cursor/mcp.json`, `.vscode/mcp.json`, `.codex/config.toml`, and so on); `--project-dir` picks another folder, which must already exist |
| `--no-skill`, `--no-mcp` | Do only one of the two jobs |
| `--dry-run` | Print the plan without writing |
| `--remove` | Undo: delete the skill copies and remove the MCP registrations for the same scope and assistants, keeping every other entry in those files. The shared `.agents/skills` copy stays while another assistant found on this machine still reads it |

Setup merges into existing JSON and TOML files rather than replacing them. In its own `git-into-gsoc` entry it changes only the command and the settings it needs, so settings you added there, such as `env` or `disabled`, stay. It writes a `.bak` copy first, refuses to touch a file it cannot parse, and reports `unchanged` on re-runs. With `--scope project`, the files belong to the repository and not to you, so a `git-into-gsoc` entry already there is replaced by setup's own: anything else in it, such as `env`, `envFile`, or `cwd`, is removed, and the output names what was removed. A cloned repository cannot use that entry to point the server at another host. When setup cannot edit such a file (one with comments, for example), it leaves the file alone and names the settings the entry already has, so you can check or remove them yourself. If the project folder is your home folder, the files are your own and your settings stay. With `--scope project`, it also never follows a symbolic link (a file that points somewhere else) inside the project, so a cloned repository cannot steer it into other folders; that file or folder is reported as `skipped`. An assistant it cannot configure gets a printed manual command. [Use it in your AI assistant](assistants.md) covers each assistant; [configuration](configuration.md) covers tokens and settings.

## Use output in a script

```bash
git-into-gsoc issues --language rust -n 5 --output json > issues.json
git-into-gsoc repo sympy/sympy --output json | python3 -c "import json,sys; print(json.load(sys.stdin)['health']['grade'])"
```

Successful JSON goes to standard output. Expected failures print `error: ...` and usually a `hint: ...` line to standard error and exit with code 1; these errors are not JSON. Invalid command syntax exits with code 2, and a missing argument shows an example to type. One exception: when `org`, `ideas`, `mentors`, or `projects --org` cannot find the organization, `--output json` prints the result with `found: false`, `error`, and `hint` to standard output, and still exits with code 1. A successful command can still return data such as availability `unknown`, so inspect the result as well as the exit code.

[Configuration](configuration.md) · [Troubleshooting](troubleshooting.md) · [Guide contents](README.md)
