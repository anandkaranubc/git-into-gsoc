# Pick a repository and an issue

A GitHub **repository**, often shortened to **repo**, holds a project's files and history. An **issue** is a discussion about a bug, question, or requested change. A **pull request (PR)** proposes changes for maintainers to review. When maintainers accept a pull request they **merge** it (people also say it **lands**). A **commit** is one saved change in the project's history, and **continuous integration (CI)** is the set of automated tests that runs on each pull request.

You need a free [GitHub](https://github.com) account. Everything here can be done by reading GitHub; the commands do the same checks for you once you have [installed the free tool](02-install.md). In them, replace `OWNER/REPO#NUMBER` with the organization, repository, and issue number you chose.

## Which of the organization's repositories?

Many organizations own dozens of repositories, and only a few are where mentors spend their time. Start with the ones its GSoC ideas page names. If it names none, look for recent changes and open beginner issues.

```bash
git-into-gsoc repos "MDAnalysis" --language python
```

The table ranks the organization's active repositories, starting with the ones the ideas page names. The caption says when that page could not be read.

## Will a newcomer's PR land here?

Open the repository's closed pull requests on GitHub and look for three things:

- **Outsiders get merged.** People without write access had pull requests accepted in the last few months.
- **A person replies.** New pull requests get a comment from a human within days, not weeks.
- **It is alive.** Something changed this month, and there is a CONTRIBUTING guide.

Then read the README and CONTRIBUTING. If the repository is archived, look for the project's current one.

```bash
git-into-gsoc repo MDAnalysis/mdanalysis
```

`repo` measures the same things and more: it prints a grade from A to F, the evidence behind it, and setup hints. A high grade does not guarantee mentoring, and a missing file can mean the guide lives elsewhere. [Sources and limitations](../sources.md#how-the-repository-grade-is-worked-out) has the point table.

<details>
<summary>Every signal the grade uses</summary>

- **Merges outside contributors' PRs.** The share of pull requests merged from people without write access. A high overall merge rate can be all core-team work, so this looks only at outsiders.
- **Different outside authors merged recently.** Direct proof that newcomers get through.
- **Time to a first human reply.** How long an outside PR waits for a comment from someone other than its author or a bot. This is the number that predicts whether newcomers keep contributing.
- **People who landed a single commit last year.** Many means newcomers really do get through. A **bus factor** of one (one person behind more than half of the commits) is flagged as a warning.
- **Typical outside PR size.** How big a first pull request usually is there.
- **Open beginner issues** under the repository's own beginner label, counting only issues nobody is assigned to.
- **CONTRIBUTING guide, Code of Conduct, issue and PR templates, CI.**
- **Recent pushes.** When nothing has been pushed for over a year, the tool says so first and grades the repository D at best, because a new pull request there may get no reply.

</details>

## Get your bearings in the repository

Before you look for an issue, spend one session learning how the project is put together. Read its setup guide, and the files behind the feature you care about. If you can, clone the repository (copy it to your computer; [the next step](06-first-contribution.md#set-up-the-project) shows how), build it, and run its tests once. You are done when you can say where a change would go and how you would test it.

```bash
git-into-gsoc orient MDAnalysis/mdanalysis
```

`orient` prints a code map with entry points, the command CI really runs for tests, who writes most of the code, and the rules to follow before opening a pull request, each with the file it came from. Two terms you may meet there: **CODEOWNERS** is a file that names who reviews each path, and a **sign-off** is a commit-message line, usually `Signed-off-by: Your Name <you@example.com>`, saying you have the right to submit the change.

## Introduce yourself to the community

Say hello in the organization's public channel, its chat or mailing list, before you claim an issue. [Google's advice to applicants](https://developers.google.com/open-source/gsoc/help/student-advice) is never to open a pull request without contacting the organization first. Read its contributor guide before you write: some organizations do not want messages months before applications open, and the guide says when to start.

Two or three sentences are enough, and simple English is fine. Say who you are, name something concrete you read or ran, and ask one real question:

```text
Hi, I am [name], a [year and subject] student.
I built [project] and read [a page, a file or an idea].
I am trying to understand [one thing]. Is [your question]?
```

Write it in your own words, and read recent conversations first to learn how people talk there. When you ask for help, say what you tried, the exact error without private data, and the versions you use. Ask in public: do not write to mentors on private channels such as LinkedIn ([GSoC FAQ](https://developers.google.com/open-source/gsoc/faq)), do not send the same request to several people, and give volunteers time to reply.

`git-into-gsoc draft intro --org "MDAnalysis"` prints a structure to fill in. `git-into-gsoc draft intro --check my-message.md` looks for placeholders you forgot and phrases that read as machine-written.

## Find an issue that is actually free

Look in the repository's issues for a label such as "good first issue". Then open one and read the whole thread. Pick another if any of these is true:

- someone is assigned to it;
- an open pull request is linked to it;
- somebody asked to work on it in the last month;
- a label or a maintainer says it is not ready to be worked on.

Documentation and tests are useful contributions too. Choose something small, with a clear problem and steps to reproduce it.

```bash
git-into-gsoc issues --repo MDAnalysis/mdanalysis -n 5
git-into-gsoc issues --language python -n 10
git-into-gsoc issue OWNER/REPO#NUMBER
```

`issues` lists beginner issues and checks the top ones for claims. Without `--repo` or `--org`, it searches repositories of GSoC organizations that use your language. `issue` checks one in depth: linked pull requests, every claim with its age, and whether maintainers have engaged. Availability is an estimate from public data, so read the discussion yourself before you start.

<details>
<summary>What each status means</summary>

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

</details>

`git-into-gsoc pointers OWNER/REPO#NUMBER` tells you where to start reading: the files the issue names, past fixes of similar issues, and how big a typical fix is.

## Ask before you start

Read the project's assignment policy. If you need to ask, say what you tried and what you plan to do:

```text
I reproduced this using [version and steps].
I think the relevant code is [file or function], and I would like to [specific change].
Does that approach fit, or is there a direction you would prefer?
```

Replace the brackets with real observations. Do not post the template unchanged, and never post a bare "can I work on this?". `git-into-gsoc draft claim --issue OWNER/REPO#NUMBER` prints a version that respects the repository's own claim rules.

Two cases need care. If an open pull request for the issue has been quiet for 90 days or more, ask its author in the thread before you start. If an earlier one was closed without merging, read its review comments first, because they show what the maintainers expect.

**Ready to move on:** you can explain the problem, have introduced yourself in the project's channel, have checked the discussion, and know the project's contribution process.

[Next: make your first contribution](06-first-contribution.md)
