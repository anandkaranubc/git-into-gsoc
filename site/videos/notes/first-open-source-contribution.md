## Step by step

1. **Know your area of interest.** Pick a field you enjoy (web, apps, security, machine learning and so on). It keeps you going when contributing gets hard ([1:28](#t-88)).
2. **Read what the project does.** Start with the repository description, and search any term you don't know. I looked up "molecular dynamics simulations" ([4:43](#t-283), [5:47](#t-347)).
3. **Check the project's website and community.** Look for getting-started pages, documentation and where people talk. MDAnalysis has GitHub Discussions and a Discord server ([6:30](#t-390), [7:14](#t-434), [7:56](#t-476)).
4. **Install the library and try its basic example.** I followed the quick start guide and installed with pip, then asked Claude to explain the example "in simple words" ([9:04](#t-544), [10:35](#t-635)).
5. **Read the contributing guide, code of conduct and AI policy.** Note which kinds of contributions the project wants ([11:49](#t-709), [12:33](#t-753), [15:25](#t-925)). For a first contribution, I suggest something small like a bug fix or a docs improvement ([14:16](#t-856)).
6. **Fork the repository.** Click Fork on the project's GitHub page and keep the default settings. A fork is your own copy, where you have write permission ([16:55](#t-1015), [18:41](#t-1121)).
7. **Clone your fork** into a folder on your computer ([19:50](#t-1190)).
8. **Add the upstream remote** from inside the cloned folder, then check it. `origin` is your fork, `upstream` is the original project you will propose changes to ([20:12](#t-1212), [20:32](#t-1232)).
9. **Set up the development environment** the way the guide describes. I used a virtual environment instead of global Python and installed the packages used for testing and linting ([21:15](#t-1275), [23:25](#t-1405)).
10. **Run the tests before you change anything.** MDAnalysis uses pytest. Everything passed, so I knew my setup worked ([23:47](#t-1427)).
11. **Open the Issues tab and filter by the "good first issue" label** ([24:10](#t-1450), [24:51](#t-1491)). For each issue, check who opened it ([25:34](#t-1534)), whether a PR is already linked ([25:55](#t-1555)), and how much discussion it already has ([27:21](#t-1641)).
12. **Find out whether the project assigns issues.** Look at closed issues and maintainer comments ([30:09](#t-1809)). MDAnalysis maintainers said they don't assign issues: you work on it and open a PR ([30:30](#t-1830)).
13. **Create a new branch** so your changes stay separate ([34:28](#t-2068)).
14. **Make the change, matching how the code already does things.** I searched the code in VS Code to confirm the project already used the same function ([35:11](#t-2111)), and copied where other test files put their imports ([37:18](#t-2238)). I removed an import that was no longer used.
15. **Run the checks again** and make sure they pass ([38:22](#t-2302)).
16. **Study a merged reference PR**, then do what it did. A first-time contributor in that PR had added their name to the `AUTHORS` file, so I did too, under 2026 ([38:42](#t-2322), [39:05](#t-2345)).
17. **Stage and commit** with a message in the same style as the reference PR, naming the issue and your file ([39:53](#t-2393), [40:17](#t-2417)).
18. **Push your branch to your fork** and set the upstream branch. Git prints a link to create the PR; follow it ([41:05](#t-2465), [41:25](#t-2485)).
19. **Write the PR description** by adapting the reference PR, complete the checklist, and disclose any AI use as the policy asks ([41:46](#t-2506), [42:28](#t-2548)).
20. **Watch the automated checks (CI).** If any fail, fix them and update the PR before asking for review ([42:51](#t-2571), [43:13](#t-2593)).
21. **Explain anything a reviewer might question** in a PR comment, with a link to your source ([45:24](#t-2724)).
22. **Wait for review.** Give it at least 24 hours. After a few days, politely comment and tag one or two maintainers who merged similar PRs ([43:34](#t-2614), [43:58](#t-2638)).
23. **Move on to harder issues** once good first issues feel easy. That is how you stand out ([47:19](#t-2839)).

## Key takeaways

**Say hello before your first pull request.** [Google's advice to applicants](https://developers.google.com/open-source/gsoc/help/student-advice) is never to send one without first contacting the organization and reading its guide. [How to introduce yourself](https://gitintogsoc.me/docs/guide/05-choose-an-issue/#introduce-yourself-to-the-community) takes a few lines.

**Shortlist a few organizations instead of trying them all.** GSoC 2026 had about 180 organizations, which is too many to try. Pick your top three, contribute to each, and one will become your main organization for GSoC 2027 ([3:14](#t-194)).

**Read the AI policy before you write any code.** At recording, MDAnalysis asked contributors to declare any AI use and did not allow fully AI-generated code ([15:47](#t-947)). The video description notes that the policy was updated after recording, so always read the current version.

**Don't build on top of someone else's open PR.** My first issue was opened by a maintainer, who had already opened a PR by the time I came back, so I moved on ([25:55](#t-1555)). Only work on an issue with an open PR if you find real problems in that PR ([26:18](#t-1578)).

**Do the groundwork before you ask to be assigned.** A bare "please assign me" comment can work, but reproducing the problem and testing a fix first gives the maintainer a reason to pick you, especially when several people want the same issue ([31:11](#t-1871), [32:15](#t-1935)).

**Use AI as a guide, and be able to defend every line.** Reviewers will ask why you made a change, and "the AI said so" is not an answer ([22:42](#t-1362)). Back-and-forth questions beat a one-shot prompt, which tends to lead to more review rounds ([37:39](#t-2259)).

**Copy the shape of a merged PR.** A past merged PR shows the expected commit message, PR description and extra files to touch ([38:42](#t-2322)). Much of open source is finding a good reference and adapting it ([42:07](#t-2527)).

**Green checks first, then patience.** Don't ask for review while checks fail ([43:13](#t-2593)). Wait at least 24 hours, and only after a few days politely ping a maintainer who merged similar work ([43:34](#t-2614)).

## Examples from the video

- **The project.** [MDAnalysis](https://www.mdanalysis.org) is a Python library for analyzing molecular dynamics simulations, and it was a GSoC 2026 organization. I chose it because I had some molecular dynamics experience from university and know Python ([4:00](#t-240), [4:43](#t-283)).
- **The first issue was taken.** It was opened by a maintainer, who then opened his own PR for it. I stepped back, trusting that the maintainer's fix would be better than a first-timer's ([25:55](#t-1555), [26:38](#t-1598)). Another issue, "pull request labeler broken by the policy", already had a draft PR, so I skipped it too ([27:00](#t-1620)).
- **The change.** MDAnalysis issue 3743 asks to modernize test code: replace NumPy's `assert_almost_equal` and `assert_array_almost_equal`, older testing functions the project wants to move away from, with newer tools such as `assert_allclose` ([33:21](#t-2001)). Claude pointed to `test_pqr`, which still used `assert_almost_equal` in three lines ([33:41](#t-2021)). I changed those lines to use `pytest.approx` with an absolute tolerance ([34:48](#t-2088)).
- **The tolerance question.** The old check used `decimal=3`, so I expected a tolerance of 10⁻³, but the suggestion was 1.5 × 10⁻³. NumPy's documentation explains why: `assert_almost_equal` with `decimal=3` checks that the difference is below 1.5 × 10⁻³ ([36:14](#t-2174)). I then added that reasoning as a PR comment ([45:45](#t-2745)).
- **Small fixes along the way.** Running the tests showed pytest was not imported, so I added the import where other files put it, and removed the now unused `assert_almost_equal` import ([36:57](#t-2217), [37:18](#t-2238)).
- **The PR.** [MDAnalysis PR 5574](https://github.com/MDAnalysis/mdanalysis/pull/5574) was open, not merged, at recording ([46:35](#t-2795)). In the PR, I wrote that AI was used for brainstorming and for confirming my changes ([42:28](#t-2548)). The video description adds that this disclosure understated Claude's role: Claude also set up the environment, suggested the issue and file, gave example lines, corrected one line twice, ran tests and linters, and reviewed my commit message and PR description. I typed the changes myself.
- **A caution from the description.** MDAnalysis's GSoC 2027 FAQ (in its GitHub Discussions, [7:35](#t-455)) asks applicants to avoid AI help where possible, says early contributions give no advantage, and says GSoC 2027 participation is not confirmed yet. This video is a general walkthrough, not a strategy for applying to MDAnalysis. Please don't pile onto the issue shown here.

## Common mistakes

- Commenting "can you assign me?" before you understand the issue, can reproduce it, and have a tested fix ([31:11](#t-1871)).
- Opening your own PR on an issue that already has a good one, especially a maintainer's ([26:18](#t-1578)).
- Picking issues that already have long discussions or linked PRs; there may be little left to do ([25:12](#t-1512), [27:41](#t-1661)).
- Letting an AI set things up or write the code without understanding it. You won't be able to explain your work in review ([22:22](#t-1342)).
- Copying code straight from an AI when the project's policy forbids it. Claude declined to write the change, so I asked for an example in the same pattern instead ([35:31](#t-2131)).
- Asking for review while checks are failing ([43:13](#t-2593)).
- Tagging reviewers right after opening a PR, unless you agreed on the change with them first ([43:58](#t-2638), [44:20](#t-2660)).
- Leaving a confusing change unexplained ([45:24](#t-2724)).
- Staying on good first issues for too long ([47:19](#t-2839)).

## Commands

These are the commands the video names. Replace the placeholders with your own values.

```bash
# Clone your fork (your GitHub copy, not the original project)
git clone https://github.com/YOUR-USERNAME/mdanalysis.git

# Move into the cloned folder
cd mdanalysis

# After adding the upstream remote, check both remotes: origin (your fork) and upstream (the original)
git remote -v

# After committing: push your branch to your fork and set it as the upstream branch
git push --set-upstream origin YOUR-BRANCH-NAME
```

The video also installs MDAnalysis with pip, adds the upstream remote, sets up a virtual environment, runs the tests with pytest, creates a branch, and stages and commits, without reading those commands aloud. Follow the exact commands in the [MDAnalysis contributing guide](https://userguide.mdanalysis.org/stable/contributing_code.html) for those steps.

With git-into-gsoc:

```bash
# Is the repository active and welcoming? (step 2)
git-into-gsoc repo MDAnalysis/mdanalysis

# Find the contributing guide, setup and test commands (steps 5 to 10)
git-into-gsoc orient MDAnalysis/mdanalysis

# Is an issue free, or does it already have a linked PR? (step 11)
git-into-gsoc issue OWNER/REPO#123

# Check your branch before opening the PR (step 18)
git-into-gsoc pr-check
```

## Official sources

- Google's [GSoC timeline](https://developers.google.com/open-source/gsoc/timeline) has the official dates.
- Google's [AI guidance for GSoC contributors](https://developers.google.com/open-source/gsoc/resources/ai_guidance).
- Each organization sets its own rules on top of Google's. For MDAnalysis: the [contributing guide](https://userguide.mdanalysis.org/stable/contributing_code.html), the [current AI policy](https://github.com/MDAnalysis/mdanalysis/blob/develop/AI_POLICY.md) (updated after recording) and the [GSoC 2027 FAQ](https://github.com/MDAnalysis/mdanalysis/discussions/5462).

## Mentioned in the video

- [MDAnalysis website](https://www.mdanalysis.org) and [repository](https://github.com/MDAnalysis/mdanalysis)
- MDAnalysis issue 3743, test modernization ([reference only](https://github.com/MDAnalysis/mdanalysis/issues/3743))
- My [MDAnalysis PR 5574](https://github.com/MDAnalysis/mdanalysis/pull/5574)
- [NumPy `assert_almost_equal` documentation](https://numpy.org/doc/stable/reference/generated/numpy.testing.assert_almost_equal.html), the source for the 1.5 × 10⁻³ tolerance
- pytest and `pytest.approx`
- Claude (used for guidance) and VS Code (used to search the code)
- [git-into-gsoc](https://github.com/anandkaranubc/git-into-gsoc)
