# 5. Pick a repository and an issue

A GitHub **repository**, often shortened to **repo**, holds a project's files and history. An **issue** is a discussion about a bug, question, or requested change. A **pull request (PR)** proposes changes for maintainers to review. When maintainers accept a pull request they **merge** it (people also say it **lands**). A **commit** is one saved change in the project's history, and **continuous integration (CI)** is the set of automated tests that runs on each pull request.

The examples use SymPy only to show what the commands print ([why only an example](04-find-organizations.md)); run them on your own shortlist. `OWNER/REPO#NUMBER` stands for an issue you chose: organization, repository, and issue number.

## Which of the organization's repositories?

Many organizations own dozens of repositories, and only a few are where mentors spend their time.

```bash
git-into-gsoc repos "SymPy" --language python
```

The table ranks the organization's active repositories. The strongest signal is whether the organization's GSoC ideas page names the repository. After that come open, unassigned beginner issues, recent pushes, stars, and whether the repository is written in your language. The caption tells you whether the ideas page could be read; some wikis block automated readers, in which case the ranking uses activity and beginner issues only. You can also pass a GitHub organization login directly, such as `repos sympy`.

## Will a newcomer's PR land here?

```bash
git-into-gsoc repo sympy/sympy
```

Expect a grade from A to F, the evidence behind it, and setup hints.

The signals that matter most:

- **Merges outside contributors' PRs.** The share of pull requests merged from people without write access. A high overall merge rate can be all core-team work, so this looks only at outsiders.
- **Different outside authors merged recently.** Direct proof that newcomers get through.
- **Time to a first human reply.** How long an outside PR waits for a comment from someone other than its author or a bot. This is the number that predicts whether newcomers keep contributing.
- **People who landed a single commit last year.** Many means newcomers really do get through. A **bus factor** of one (one person behind more than half of the commits) is flagged as a warning.
- **Typical outside PR size.** How big a first pull request usually is there.
- **Open beginner issues** under the repository's own beginner label, counting only issues nobody is assigned to.
- **CONTRIBUTING guide, Code of Conduct, issue and PR templates, CI.**
- **Recent pushes.** When nothing has been pushed for over a year, the tool says so first and grades the repository D at best, because a new pull request there may get no reply.

### What the grade means

The signals add up to 100 points, and the grade, the advice, and the suggested next command follow the score. "Where it lost points" names each signal that fell short, and why. [Sources and limitations](../sources.md#how-the-repository-grade-is-worked-out) has the point table, the grade boundaries, and the two rules that can hold a grade down.

Read the README and CONTRIBUTING on GitHub before writing code; [step 6](06-first-contribution.md#set-up-the-project) uses the output's "Getting set up" part. A high grade does not guarantee mentoring, and a missing file can mean the guide lives elsewhere. If the repository is archived, look for the project's current repository before continuing.

```bash
git-into-gsoc repo sympy/sympy --track          # same check, and saves the repo to your progress
```

When you have one or two repositories you want to work in, mark the step done:

```bash
git-into-gsoc progress complete_phase --phase evaluate
```

## Get your bearings in the repository

```bash
git-into-gsoc orient sympy/sympy
```

Before you look for an issue, spend one session learning how the project is put together. `orient` prints a code map with entry points, the command CI really runs for tests, who writes most of the code (commit authors and CODEOWNERS), and the rules to follow before opening a pull request (sign-offs, commit style, templates, AI disclosure), each with the file it came from.

**CODEOWNERS** is a file in `.github/`, the repository root, or `docs/` that names who reviews each path. A **sign-off** is a commit-message line, usually `Signed-off-by: Your Name <you@example.com>`, saying you have the right to submit the change.

Then clone the repository, build it, run its test suite once, and read the files behind the feature you care about. When you can say where a change would go and how you would test it, mark the phase done:

```bash
git-into-gsoc progress complete_phase --phase orient
```

## Introduce yourself to the community

Before you claim an issue, say hello in the organization's public channel: the chat or mailing list that `org` lists. A short introduction that mentions something concrete you read or ran with `orient` makes your later comment on an issue land better, and [Google's advice to applicants](https://developers.google.com/open-source/gsoc/help/student-advice) is never to open a pull request without contacting the organization first. Some organizations do not want messages months before applications open, and their guide says when to start. Do not write to mentors on private channels such as LinkedIn ([GSoC FAQ](https://developers.google.com/open-source/gsoc/faq)).

```bash
git-into-gsoc draft intro --org "SymPy"
```

`draft intro` and `draft question` give you a short, specific structure for a first message; fill it in with your own words. When you have written your message, `git-into-gsoc draft intro --check my-message.md` checks it before you post: placeholders you forgot to replace, phrases that read as machine-written, or a first message that is only a greeting. Read recent conversations to learn how the project talks and decides. When you ask for help, say what you tried, the exact error without private data, and the relevant versions. Ask in public rather than messaging maintainers privately, do not send the same request to several people, and give volunteers time to reply.

```bash
git-into-gsoc progress complete_phase --phase community
```

## Find an issue that is actually free

```bash
git-into-gsoc issues --repo sympy/sympy -n 5
git-into-gsoc issues --language python -n 10
```

Without `--repo` or `--org`, it searches repositories of GSoC organizations that use your language (`--scope all` searches all of GitHub). It looks for open, unassigned "good first issue" or "help wanted" issues with no linked PR, updated in the last year, then checks the top ones' timelines for claims.

Each result has a status:

| Status | Meaning | What to do |
|---|---|---|
| `available` | Open, unassigned, no open PR, no recent claim | Read the thread, reproduce the problem, then comment with a plan |
| `claimed` | Someone asked for it in the last 30 days, a maintainer approved a claim active in the last 60, or a label marks it taken. A claim stays active while its author or a maintainer keeps commenting, so an old approval no longer counts | Pick another issue; do not compete |
| `contested` | Three or more people asked in the last 60 days | Avoid; this is the GSoC-season trap |
| `likely_taken` | An open PR references the issue, or a comment points at an open PR that covers it | Choose another unless the PR is abandoned |
| `not_open` | A label such as "Idea for Discussion" or "on hold", or the project itself, says it is not taking claims yet, or the repository is archived (read-only) | Choose another; do not comment asking for it |
| `assigned` | GitHub shows an assignee | Choose another unless maintainers invite collaboration |
| `stale` | No activity for a year and no maintainer engagement | Ask whether it is still relevant before investing time |
| `closed` | Issue is closed | Look for another |
| `unknown` | The tool could not fetch the timeline | Open GitHub and check manually |

To see where to start reading for an issue, ask for pointers:

```bash
git-into-gsoc pointers OWNER/REPO#NUMBER
```

It lists the files the issue names, past fixes of similar issues and the files they touched, and how big a typical fix is. It never proposes a fix; it tells you where to look.

Before you comment, check one issue in depth:

```bash
git-into-gsoc issue OWNER/REPO#NUMBER
git-into-gsoc issue https://github.com/OWNER/REPO/issues/NUMBER
```

It lists linked PRs with their state and author, every claim with its age and whether a maintainer approved it, whether maintainers have engaged, and caveats, then a short checklist to finish before you write in the thread. Two caveats ask you to act. An open PR that references the issue but has been quiet for 90 days or more: ask its author in the thread before you start. An earlier PR that said it fixes the issue but was closed without merging: read its review comments first, because they show what the maintainers expect. A PR that only mentions the issue is marked "mentions this issue", so you can tell it from work on it.

Availability is an estimate from public data. The tool reads up to 500 timeline events, so very long threads may hide a claim. Read the discussion yourself before starting. Results are cached briefly; add `--output json` to see the full assessment.

## Choose one understandable task

Look for a clear problem, steps to reproduce it, and an explanation of the expected outcome. Documentation and tests are useful contributions too. Choose something small enough that you can explain the planned change.

Before commenting, read the project's assignment policy. If confirmation is needed, say what you tried and what you plan to do, in your own words:

```text
I reproduced this using [version and steps]. I think the relevant code is
[file or function], and I would like to [specific change]. Does that
approach fit, or is there a direction you would prefer?
```

Replace the brackets with real observations. Do not post the template unchanged, and never post a bare "can I work on this?". `git-into-gsoc draft claim --issue OWNER/REPO#NUMBER` prints a skeleton that already respects the repository's claim rules; fill it with what you found. If someone is already working on it, find another issue or ask whether they welcome help.

```bash
git-into-gsoc issue OWNER/REPO#NUMBER --track   # same check, and saves the issue to your progress
```

When you have one issue you can reproduce and explain, mark the step done:

```bash
git-into-gsoc progress complete_phase --phase find_issues
```

**Ready to move on:** you can explain the problem, have introduced yourself in the project's channel, have checked the discussion, and know the project's contribution process.

[Next: make your first contribution](06-first-contribution.md) · [Guide contents](../README.md)
