# Contributing to git-into-gsoc

Thank you for helping people make a good start in open source. This guide takes you from a fresh copy of the code to a merged pull request. You do not need previous open-source experience. If anything here is unclear, open an issue and say so; that is a useful contribution too.

Looking for help using the tool instead? Start with the [beginner guide](docs/README.md).

## What we value

- **Real data over guesses.** Features read official GSoC pages, the community archive, and GitHub. Nothing invents organizations, issues, or deadlines.
- **Help people learn, not farm PRs.** Nothing we ship should encourage mass, low-effort contributions or generic AI-written proposals.
- **Beginner-friendly everywhere.** Clear errors, plain-language help text, and docs that define terms the first time they appear.
- **Small, reviewable changes.** One concern per pull request.

## Ways to contribute

- Tell us how your own preparation went: run `git-into-gsoc feedback`, or fill in the [feedback form](https://github.com/anandkaranubc/git-into-gsoc/issues/new?template=feedback.yml). Knowing where people get stuck is how this project decides what to fix next.
- Watch someone new try the tool for 30 minutes and send us your notes. It needs no code, and it finds problems nothing else does. [How to run the session](docs/watch-someone-try-it.md).
- Report a bug or confusing behavior with a [bug report](https://github.com/anandkaranubc/git-into-gsoc/issues/new?template=bug_report.yml). `git-into-gsoc feedback --bug` fills in your versions.
- Suggest an improvement with a [feature request](https://github.com/anandkaranubc/git-into-gsoc/issues/new?template=feature_request.yml).
- Fix documentation. If an instruction did not work for you, that is a bug in the docs.
- Pick an issue labeled [good first issue](https://github.com/anandkaranubc/git-into-gsoc/labels/good%20first%20issue) or [help wanted](https://github.com/anandkaranubc/git-into-gsoc/labels/help%20wanted). Practise the habit this tool teaches: run `git-into-gsoc issue anandkaranubc/git-into-gsoc#NUMBER` first to see whether someone already claimed it. If nobody has, you do not need to wait to be assigned: comment with what you plan to do, then start. Please take one good first issue at a time, so other newcomers get a chance too.
- Improve the Agent Skill in `skills/git-into-gsoc/` or add an MCP tool.

For larger changes, open an issue first so we can agree on the approach before you spend time on it.

## Set up

You need [Git](https://git-scm.com/downloads), [Python 3.11 or newer](https://www.python.org/downloads/), and a [GitHub account](https://github.com/signup). Fork the repository on GitHub (the **Fork** button at the top right), then run these commands once:

```bash
git clone https://github.com/YOUR_USERNAME/git-into-gsoc.git
cd git-into-gsoc
git remote add upstream https://github.com/anandkaranubc/git-into-gsoc.git
python3 -m venv .venv
source .venv/bin/activate              # Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
pre-commit install
pytest
```

What each line does, in case the words are new:

- A **fork** is your own copy of the repository on GitHub, and `git clone` downloads it to your computer. `YOUR_USERNAME` is your GitHub username.
- Git calls your fork `origin` and the main project `upstream`. New work starts from `upstream`, and your branches are pushed to `origin`.
- `python3 -m venv .venv` creates a **virtual environment**, a folder that keeps this project's Python packages apart from everything else on your computer. `source .venv/bin/activate` turns it on for the current terminal. Run that line again in every new terminal; installing in one terminal does not activate another. On Windows, use `py -3 -m venv .venv` if `python3` opens the Microsoft Store.
- `pip install -e ".[dev]"` installs the tool in **editable** mode, so your edits take effect at once, together with the test and lint tools.
- `pre-commit install` adds a Git hook that formats and checks each commit. Commit from a terminal where `.venv` is active, so the hook uses the project's own versions of the tools.
- `pytest` runs the tests. It takes one to two minutes and ends with a line that counts the passed tests and reports no failures. Then you are ready to change something.

If `./install.sh` was used earlier, the same `.venv` is reused.

## Make a change

1. Start from an up-to-date `main`, on a branch named after the change:

   ```bash
   git fetch upstream
   git switch -c fix/short-description upstream/main
   ```

   Prefixes we use: `feat/`, `fix/`, `docs/`, `test/`, `refactor/`, `ci/`, and `chore/`.

2. Make the change. Keep it to one problem. If behavior changed, update the docs in the page that owns the topic (see [Writing docs](#writing-docs)).

3. Run the checks. CI (continuous integration, the checks GitHub runs on every pull request) runs the same ones:

   ```bash
   ruff check src tests scripts
   ruff format src tests scripts
   mypy src
   pytest
   ```

   While you work, run only the test file you touched, such as `pytest tests/unit/test_next.py`, and run everything once before you push. CI also keeps test coverage at 85% or more and runs `pip-audit`, which looks for known security problems in the dependencies.

4. Commit with a [Conventional Commits](https://www.conventionalcommits.org/) message:

   ```text
   fix(cli): explain how to activate the environment after install
   ```

   Types: `feat` (a new capability for users), `fix` (a bug fix), `docs`, `test`, `refactor`, `perf`, `ci`, and `chore`. Add a scope in parentheses when it helps, such as `cli`, `github`, `gsoc`, `skill`, or `docs`. Releases and the changelog are generated from these messages.

5. Push, then open the pull request against `main`:

   ```bash
   git push -u origin fix/short-description
   ```

   GitHub prints a link that opens the pull request. The template asks what changed, why, and how you tested it. Link the issue with `Fixes #123` when there is one.

## After you open a pull request

- CI runs lint, type checks, and the dependency audit, then the tests on several Python versions on Linux, macOS, and Windows (the matrix is in `.github/workflows/ci.yml`), then both installers. All checks must pass before merging.
- A maintainer reviews the change. Reviews are conversations: ask questions, push follow-up commits to the same branch, and resolve each thread once it is addressed.
- Pull requests are squash-merged: your commits become one commit on `main`, with the PR title as its message, so keep the title in Conventional Commits form. Your branch is deleted after merging.
- [Release Please](https://github.com/googleapis/release-please) opens a release pull request when `main` has new `feat` or `fix` commits. Merging it tags a release and updates `CHANGELOG.md`. Nobody edits version numbers by hand. [Releasing](docs/releasing.md) has the details.
- Dependabot opens weekly update PRs for Python packages, GitHub Actions, and pre-commit hooks.

## Standards

### Code

- Python 3.11 or newer, fully typed, `mypy --strict` clean. Ruff formats and lints; the settings live in `pyproject.toml`.
- Shared logic goes in `service.py` or a focused module. The CLI (`cli.py`) and the MCP server (`mcp_server.py`) are thin layers over it, so they never drift apart.
- Every CLI option has help text. Error messages say what happened and what to try next.
- Tests never touch the network. Mock HTTP with `respx`, a library that returns prepared responses, and keep sample responses in `tests/fixtures/`.
- Everything a person reads, including help text, errors, and tool descriptions, follows the writing rules below.

### Comments

Most of the code explains itself through its names. A comment is for what the code cannot say: why a rule exists, the real case that made it necessary, a limit of a data source, or a trade-off chosen on purpose.

- Say why, not what. `# check the pull requests` repeats the code; this one from `service.py` earns its place: `# Silence would read as "no look-alike pull requests", which is not known.`
- Name the real case. Many comments here cite the organization, issue, or blind test that showed the problem, with a date. Keep that habit: it tells the next reader what would break.
- Every module starts with a docstring that says what it is for. A public function or class gets one when its name does not say it all: what it returns, what it leaves out, and what it raises.
- The docstring of a command in `cli.py` is its `--help` text, so a change there changes what people see in the terminal. Check `git-into-gsoc COMMAND --help` after editing one.
- Do not add comments to tidy an area you are not changing, and do not delete one you do not understand; ask in the pull request.
- Two kinds of text are for models, not people: the MCP tool docstrings in `mcp_server.py` and the skill in `skills/git-into-gsoc/`. Change those only with before-and-after runs of the eval suite (see [Text for models](#text-for-models)).

### Text for models

The skill and the MCP tool descriptions steer an assistant, so a wording change can change what it does. `plugin-evals/` holds behaviour tests for them, run by [`claude plugin eval`](https://code.claude.com/docs/en/plugin-evals), which ships with Claude Code. Each case is a prompt a person might type plus graders: which tools were called and in what order, a regex over the reply, and a short rubric a judge model scores. Tool calls are answered from `plugin-evals/mocks/git-into-gsoc/`, one file per tool with a saved JSON answer, so a run needs no network and no token. `_tools.json` there is the server's tool list with the real descriptions; `python scripts/snapshot_mcp_tools.py` refreshes it, and a test fails while it is stale.

Before and after a change to either text, run the suite once from the repository root and compare the two reports:

```bash
claude plugin eval . --ablation none --max-cost-usd 5
```

It runs each case three times and prints a score per case; the HTML report under `plugin-evals/results/` (ignored by Git) shows every grader's verdict. Add `--runs 1` while you adjust a grader, and `--case NAME` for one case. The run uses your own Claude account, which is why CI does not run it. Paste the before and after scores into the pull request.

### Writing docs

The docs should read as if one person wrote them. These rules keep them that way:

- **One home per fact.** Explain each thing once, in the page that owns it, and link to it from everywhere else. The map: `README.md` is the first two minutes. `docs/README.md` is the index. The guide chapters say what to do and why, in order. `docs/cli.md` and `docs/mcp.md` list every command, tool, and option briefly; a test fails when one is missing. `docs/sources.md` says where data comes from and what it cannot tell you. `docs/troubleshooting.md` is organized by symptom and `docs/configuration.md` by setting. `docs/architecture.md`, `docs/releasing.md`, and `docs/distribution.md` are for people changing the tool.
- **The site shows the same pages.** The Pages workflow renders `docs/` to https://gitintogsoc.me/docs/ with `scripts/build_docs.py`, rewriting relative Markdown links as it goes, so link between pages with relative paths and keep one `#` heading per page: it becomes the page title.
- **Write for someone who has never contributed to open source.** Short sentences. Define a term the first time a page uses it. Say what to do before explaining why.
- **Plain words.** No em dashes; use a comma, a colon, a period, or parentheses. No filler or sales words, the kind that praise the tool instead of saying what it does; `tests/unit/test_docs_style.py` keeps the short list of words we never use.
- **Commands run as written.** Uppercase words such as `OWNER/REPO` are placeholders, and the page says so once. Prefer placeholders to real issue numbers, so nobody acts on an issue they never chose.
- **Describe the tool as it is today.** No dated session notes, audit records, or plans in `docs/`; the changelog and the pull request history keep the record. When behavior changes, change the docs in the same pull request.
- **Challenge every addition.** Before adding a section, ask whether an existing page already owns the topic. Shorter and clearer beats complete.

A test (`tests/unit/test_docs_style.py`) checks what a script can check.

### Commit messages and pull requests

Never write another project's issue or pull request as `owner/repo#123`, or paste its link, in a commit message, PR title, or PR body. GitHub posts a notice on that issue for every push of the commit, so its maintainers hear from this project each time you rebase, and the squash merge copies the PR body onto `main`. Describe it in words instead ("SymPy issue 30671"). This repository's own `#123` is fine.

Never commit tokens or personal data. `.env` is ignored by Git for that reason.

### AI tools

You are welcome to use AI assistants while contributing. You are responsible for every line you submit: understand it, test it, and be able to explain it in review. If an AI tool wrote a substantial part of a change, say so in the pull request so reviewers know where to look closely. No special commit trailers or badges are needed. Assistants that open this repository read [AGENTS.md](AGENTS.md), which points them back here.

### Measuring the site

The site counts page views and a few named clicks with GoatCounter; [docs/privacy.md](docs/privacy.md) says what it keeps. `site/track.js` sends the clicks, each named after the question it answers:

| Event | Question |
|---|---|
| `copy/unix`, `copy/windows` | Which install command gets copied? |
| `install/<app>` | Which one-click assistant install is used? |
| `start/submit`, `start/results` | How often does a run on the start page end with organizations? `start/submit` is one press of the button with at least one answer. `start/results` is one such run that showed organizations. Results divided by submits is the share of runs that finish. A run the page repeats from saved answers counts as neither. |
| `start/org`, `start/hello`, `start/issue` | After an answer, does anyone take a next step: open an organization, read how to write a first message, or read how to find an issue? |
| `org-link/<kind>` | Which links do visitors follow off an organization page (ideas, website, guide, source, contact, issues, ai-policy)? |
| `to-start/<page>` | Which kinds of page (home, orgs, org, docs, video) send visitors to the start page? Answering the home page's first question counts as `to-start/home`. |
| `orgs/filter` | Does anyone use the organization filters (the search box, a technology, or a category), or only scroll? Counted once per visit; nothing typed is sent. |
| `out/<host>` | Where else do visitors leave to? |
| `to-video/<page>` | Which kinds of page send visitors to a video page? |
| `watch/<page>` | Which pages get a video moment played over them (home, 2027, org, org-card, start, guide-01 to guide-08), and which placements nobody opens? |
| `short/<page>`, `short/full` | Which pages get a Short played, and does anyone go on from it to the longer video? |
| `video/play/<slug>`, `video/play`, `video/chapter`, `video/transcript`, `video/note` | Which long video gets played (by slug; Shorts share `video/play`), and from the picture, a chapter, the transcript, or a time in the notes? |
| `video/youtube`, `video/subscribe`, `video/comment` | Do visitors go on to YouTube, follow the channel, or take a question to the comments? |
| `video/try`, `video/next`, `video/start` | After a chapter or a video, does anyone try the step it shows, watch the next one, or answer the start page's questions? |
| `videos/search`, `video/ask`, `videos/none` | Does anyone use the question box on the videos index, open an answer from it, or find nothing (once a visit: a sign of questions no video answers yet)? The words typed are never sent. |
| `short/guide` | Does a Short's "Do this next" lead anyone to the step it names? |
| `film/play`, `film/half`, `film/end`, `film/transcript` | Does the home page film get played, and is it watched past the middle and to the end? Sent by `site/film.js`, once each per visit. |

Add an event only with a question beside it, and never send anything a visitor typed. Local previews are not counted. To keep your own visits out, open https://gitintogsoc.me/#toggle-goatcounter once in each browser. The numbers live in the owner's GoatCounter account.

### Checking the site's layout

The site is laid out for the window it is in, from a 320 pixel phone to a 4K monitor. `site/styles.css` sizes everything in `rem` and writes its breakpoints in `em`, so the page follows the reader's own text size and zoom; keep new rules that way (a test refuses lengths in `px`, apart from hairlines). Past 1536 pixels the text and the page column grow with the window.

`tests/browser` opens the built site in a real browser at fourteen window sizes. It checks that no page scrolls sideways, that a wide screen is used, that a video is never taller than the window, that a laptop's first screen shows what each page is for, that a finger can land on every link that stands alone, and that the Tab key goes down one column before the next. It needs a browser, so the usual `pytest` run skips it. To run it:

```bash
pip install -e ".[dev,site]"
python -m playwright install chromium
pytest tests/browser
```

The "Site layout" job runs the same tests on every pull request. When you change a page's layout, look at it yourself as well, at a phone, a laptop and a wide screen: a passing test says nothing overflows, not that the page looks right.

### Adding a video

Every published video lives in one registry, `src/git_into_gsoc/data/videos.json`. The website (`scripts/build_videos.py`), the `videos` command and the `gsoc_videos` MCP tool all read it, so a video added once appears on its own page, in the videos index and its search, in the CLI, and in assistants. To add one:

1. Publish it on YouTube first, with embedding allowed. List only videos that are public now, never planned ones.
2. Run `python3 scripts/add_video.py https://www.youtube.com/watch?v=VIDEO_ID` (it needs `pip install yt-dlp`, and ImageMagick or ffmpeg for the thumbnail). It reads the public page, refuses a video already in the registry, and writes:
   - the entry, with the title, publish time, length and chapters exactly as YouTube has them;
   - the thumbnail as WebP in `site/videos/` (a 640 pixel copy too, for a long video), so no page asks YouTube for an image;
   - the transcript from the captions in `site/videos/transcripts/`, split at the chapters;
   - for a long video, notes to write in `site/videos/notes/`.
3. Fix its guesses. It prints each one: the slug (keep it short and stable, since it becomes the address), `description` (the search snippet, 160 characters at most), each chapter's journey `phase`, and for a Short its `label`, `question`, `phase` and `from` (the chapter of a long video it was cut from, guessed from shared words). Watch the video while you do this; titles mislead.
4. For a long video, write `answers` for each chapter (one to three questions a newcomer would type that the chapter answers: search ranks by them), a `try` link where one next step is obvious, `outcome` and `for`, and the notes. Notes are Markdown with `##` sections; link a moment to `#t-` and its second (for 2:40, the target is `#t-160`) and it becomes a link that starts the player there. Say only what the video says, and link Google's page for any rule or date. The build fails while the notes still say TODO.
5. If what the video says stops being true on a known date (the organization list comes out, the program year ends), give the video or one chapter `"expires": {"on": "YYYY-MM-DD", "note": "what changed", "href": "where to look"}`. From that day the site, the CLI and the MCP server stop listing it, each placement falls back to its next pick, and the page shows the note. The Pages workflow rebuilds every day, so this happens without a push. `python3 scripts/add_video.py --stale` lists what dates in the next 60 days.
6. To show a moment on the site and in assistants, point a context at it in `placements`: a journey phase (`learn` to `track`, used by the home page's five steps, the guide pages and `gsoc_journey_guide`), `org_page`, `start_results`, `issue_available`, `plan` or `ai_policy`. The first current entry wins. The home page's step links are refreshed from these picks at every build. `orgs` gives an organization a video that shows it, as a card on its page.
7. Run the three site scripts with `--out` pointing at an empty folder, copy `brand/` into it as the Pages workflow does, serve it with `python3 -m http.server -d FOLDER` (YouTube refuses to play inside a `file://` page), and press play.

`python3 scripts/add_video.py --new` lists every upload newer than the registry that is not in it yet, and `--kit SLUG` prints a YouTube description and pinned comment for a long video. The Videos workflow runs `--overdue 3` every Monday: it reads the channel's public feed and fails when a video about GSoC has waited three days without a page, so GitHub's email about the failed run is the reminder to add it. `tests/unit/test_build_videos.py` and `tests/unit/test_videos.py` check every entry: ids and slugs, chapter order, that each `from` and placement names a real chapter start, that every link into a video reaches a page the site builds, and that no page asks YouTube for anything before play.

## Where things live

| Path | What is there |
|---|---|
| `src/git_into_gsoc/` | The Python package: `cli.py`, `mcp_server.py`, and `service.py` on top of modules for GitHub, GSoC data, scoring, matching, progress, and assistant setup |
| `skills/git-into-gsoc/` | The Agent Skill, the only tracked copy; `git-into-gsoc setup` writes the others |
| `docs/` | The beginner guide and the references for people using the tool, plus `architecture.md`, `releasing.md`, and `distribution.md` for people changing it |
| `tests/` | Unit and integration tests with fixtures; no live network |
| `evals/` | Benchmarks for the organization ranking ([evals/README.md](evals/README.md)) |
| `plugin-evals/` | Behaviour tests for the skill and tool text, run by `claude plugin eval` (see [Text for models](#text-for-models)) |
| `scripts/` | Maintainer scripts: generated files, assistant checks, live journeys, the benchmark, the brand kit |
| `examples/`, `brand/`, `site/` | A sample terminal session and prompts; the logo; the project website, with the videos' pictures, notes and transcripts in `site/videos/` |
| `install.sh`, `install.ps1` | The installers people run |
| `.github/` | CI workflows, issue and PR templates, Dependabot |

[docs/architecture.md](docs/architecture.md) explains how the pieces fit together and how to add a command, an MCP tool, a scoring signal, or a skill change. It also lists the generated files (plugin manifests, `server.json`, the install buttons), which are never edited by hand.

## Community and security

Everyone participating agrees to the [Code of Conduct](CODE_OF_CONDUCT.md). To report a security problem, follow [SECURITY.md](SECURITY.md) instead of opening a public issue.
