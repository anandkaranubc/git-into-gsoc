# 4. Find organizations you want to join

Start with a language you know and a topic you care about. You are looking for a community where you can learn and contribute, not just the highest score.

If you ran `start` in [step 2](02-install.md), you have seen the three organizations that fit you best. Run it again whenever your answers change, or change one answer with `git-into-gsoc profile`, for example `git-into-gsoc profile --hours 10 --tz Asia/Kolkata`. Your profile stays on your computer.

```bash
git-into-gsoc start
```

To see a longer list, or to try other languages and topics, search directly:

```bash
git-into-gsoc orgs --tech python --topics science -n 5
```

Expect a table with a fit (strong, good, or partial), the organization, why it matched ("Uses python", "Topic: science"), how many years it has mentored, and how many projects it ran in recent years. The caption tells you which year's list you are looking at. Until Google announces the next year's organizations, the tool shows the latest official list, because last year's participants are the best predictor of who returns.

Your skills and interests decide whether an organization matches at all; its track record and size only break ties. Aliases such as `js`, `golang`, or `ml` are understood. Use `--query` to search names and descriptions, and `--category` for GSoC categories such as "Science and medicine".

```bash
git-into-gsoc orgs --query "symbolic math" -n 5
git-into-gsoc org "SymPy"
```

`org` shows one organization's links (ideas page, contributor guide, code, website, chat), technologies, projects per year, and recent accepted project titles. Those titles are there to help you understand the scope organizations fund; never copy a past proposal. SymPy is only an example. In October 2026 a contributor there reported that, after a flood of low-quality AI pull requests, SymPy will likely not take part in GSoC 2027 ([SymPy issue 30671](https://github.com/sympy/sympy/issues/30671)); the official 2027 list is the final word.

## Read the ideas page as a list

```bash
git-into-gsoc ideas "SymPy" --skills python,sympy
git-into-gsoc mentors "SymPy"
```

Ideas pages are long and every organization formats them differently. `ideas` reads the page into a table with each idea's size, difficulty, mentors, and skills, and ranks the ones that match the skills you give. `mentors` lists who has mentored the organization's completed projects and which ones, so you know whose name to look for in discussions. Both are best-effort readings of pages the tool does not control; open the page itself before you decide.

## See what organizations have funded before

```bash
git-into-gsoc projects "graph neural networks" --since 2024
git-into-gsoc projects --org "Zulip" -n 10
```

Searching past accepted projects by keyword tells you which organizations fund the kind of work you enjoy, and how big a typical project is.

## Make a small shortlist

For each interesting result:

1. Check its participation on the [official GSoC site](https://summerofcode.withgoogle.com) for your target year once the list is announced.
2. Open its ideas page and contributor guide from the `org` output. Read a project idea and identify what you would need to learn.
3. Find the community's preferred discussion channel and read recent conversations.
4. Keep a brief note about why it fits you and what remains unclear.

Start with two or three organizations. It is fine to keep only one if you already have a clear fit. [Lesson 3 of From GSoC Rejection to Mentor](https://gitintogsoc.me/videos/gsoc-rejection-to-mentor/) (6:05) explains why testing a few organizations with a small pull request beats committing to one early. [Introduce yourself](05-choose-an-issue.md#introduce-yourself-to-the-community) in each one before you open it.

```bash
git-into-gsoc org "SymPy" --shortlist           # same details, and adds it to your shortlist
```

```text
Organization:
Official program page and current ideas page:
What interests me:
Skills I have / need to learn:
Contribution instructions and discussion channel:
Next thing to investigate:
```

## Optional: a fuller recommendation

```bash
git-into-gsoc recommend
git-into-gsoc recommend --tech python --interests science --experience new --hours 10
```

`recommend` uses your saved profile, or the options you give it. It adds the evidence behind each fit ("topic tag 'astronomy' on its official GSoC listing"), caveats such as ideas too big for your hours, fitting ideas and starter issues from the top organizations, and a short path with a command for each step. `--experience` is `new`, `some`, or `experienced`. `--github YOUR_USERNAME` reads your main language from your public repositories; a new or empty profile is fine.

Fit says how well the work matches you, not your chance of being selected. [How recommendations work](../recommendations.md) explains the ranking and how well it does.

## If results are missing or unhelpful

Try a broader `--query`, another technology, or leave out the topic. If a source is down, [troubleshooting](../troubleshooting.md#error-http-404-no-matching-organization-or-no-issues) says what to do.

When you have a short list with a reason for each organization, mark the step done:

```bash
git-into-gsoc progress complete_phase --phase discover
```

**Ready to move on:** you have an organization, its current ideas page, and a reason it fits you.

[Next: pick a repository and an issue](05-choose-an-issue.md) · [Guide contents](../README.md)
