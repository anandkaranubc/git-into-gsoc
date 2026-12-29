# Find organizations

You are looking for a community where you can learn and contribute. Two or three to start with is enough.

[Answer four questions](https://gitintogsoc.me/start/) to get three that fit what you know, or [search the whole list](https://gitintogsoc.me/orgs/) by name, language or topic. Until Google announces the next year's organizations, both show the latest official list, because last year's participants are the most likely to return.

## Make a small shortlist

1. Read a project idea or two on its ideas page. What would you need to learn?
2. Read its contributor guide, and its AI policy if it has one.
3. Find its discussion channel and read some recent conversations. Are people answering each other?
4. Write one line on why it fits you, and one on what is still unclear.
5. Once the list for your year is out, check on the [official GSoC site](https://summerofcode.withgoogle.com) that it is taking part.

It is fine to keep only one if the fit is clear. [Lesson 3 of From GSoC Rejection to Mentor](https://gitintogsoc.me/videos/gsoc-rejection-to-mentor/) (6:05) explains why trying a few beats committing to one early. [Introduce yourself](05-choose-an-issue.md#introduce-yourself-to-the-community) in each before you open a pull request there.

## Search from a terminal

The [free tool](02-install.md) asks the same four questions, shows longer lists, and reads things a website cannot. `start` saves your answers on your computer; `orgs` tries other languages and topics.

```bash
git-into-gsoc start
git-into-gsoc orgs --tech python --topics science -n 5
git-into-gsoc org "MDAnalysis"
```

`orgs` prints a table with a fit (strong, good, or partial), why each organization matched, how many years it has mentored, and how many projects it ran in recent years. Fit says how well the work matches you, not your chance of being selected; [how recommendations work](../recommendations.md) explains the order. Shorter names such as `js`, `golang`, or `ml` are understood.

`org` shows one organization's links, technologies, projects per year, and recent project titles. Add `--shortlist` to save it.

### Read the ideas page as a list

```bash
git-into-gsoc ideas "MDAnalysis" --skills python
git-into-gsoc mentors "MDAnalysis"
```

Ideas pages are long, and every organization formats them differently. `ideas` turns the page into a table with each idea's size, difficulty, mentors, and skills, and puts the ones that match your skills first. `mentors` lists who has mentored its completed projects, so you know whose name to look for in discussions. Both are best-effort readings: open the page itself before you decide.

### See what has been funded before

```bash
git-into-gsoc projects "graph neural networks" --since 2024
git-into-gsoc projects --org "Zulip" -n 10
```

Past accepted projects show which organizations fund the kind of work you enjoy, and how big a typical project is. Never copy a past proposal.

### Get a fuller recommendation

```bash
git-into-gsoc recommend
```

`recommend` uses your saved answers. It adds the evidence behind each fit, caveats such as ideas too big for your hours, fitting ideas and starter issues from the top organizations, and a short path with a command for each step.

If results are missing, try a broader `--query`, another technology, or leave out the topic. If a source is down, [troubleshooting](../troubleshooting.md#error-http-404-no-matching-organization-or-no-issues) says what to do.

**Ready to move on:** you have an organization, its current ideas page, and a reason it fits you.

[Next: pick a repository and an issue](05-choose-an-issue.md)
