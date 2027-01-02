## Key takeaways

**Start early.** I have seen GSoC become more competitive in recent years, as a contributor and as a mentor ([2:33](#t-153)). People who started before you will have a head start, so starting later means putting in more effort than them ([3:39](#t-219)). For GSoC 2025, I started looking at organizations in late November to early December ([4:01](#t-241)).

**Know what you enjoy before you look at organizations.** Web or app development, math and science libraries, AI or machine learning: decide first ([4:24](#t-264)). If you work on something you like and are not selected, you still learn from it ([4:44](#t-284)).

**Try a few organizations at the same time.** A good first issue (a small task maintainers set aside for newcomers) in each one shows you how maintainers respond and how long reviews take ([6:32](#t-392), [6:54](#t-414)). I found organizations where I was not a good fit, and others that were inactive or too flooded with contributions to give proper feedback ([7:18](#t-438)).

**Quality matters more than quantity.** A merged PR with no review comments makes both you and the reviewer happy ([11:13](#t-673)). Learn from the comments on your earlier PRs and don't repeat the same mistakes in the next ones ([12:00](#t-720)).

**Be active beyond GitHub.** Join the community channel and any office hours. There is only so much you can learn from comments on your PRs ([12:23](#t-743), [13:27](#t-807)).

**Step out of good first issues once you know the code.** Look for work that is not listed as an issue, which takes digging into the code and into where the organization is heading ([13:47](#t-827), [14:08](#t-848)). Anybody can do good first issues; organizations want to see what you are good at that others are not ([14:52](#t-892)).

**Find the gaps you can fill.** Beyond what interests you, look for what the organization is missing ([16:36](#t-996)). I started looking at issues more than six years old that nobody had taken on, because they were complex or people lacked the expertise ([16:59](#t-1019)). Expect discomfort: more research and more effort than the popular issues ([18:01](#t-1081)).

**Help maintainers, but only where you are confident.** Answering questions in the community channel and reviewing first-time contributors' PRs eases the load on maintainers ([19:07](#t-1147)). I have seen contributors overdo it and review PRs outside their expertise, which confuses the PR author ([19:51](#t-1191)).

**Share your proposal before the wave.** Ask maintainers what they want from the project and get feedback on your draft early ([21:17](#t-1277)). Near the deadline everyone sends proposals, and maintainers have limited time to review them ([21:37](#t-1297), [22:00](#t-1320)).

## Examples from the video

- **The 2024 rejection.** I heard about GSoC from a college friend who was contributing to a big machine learning and AI organization ([0:44](#t-44)). It was already March, when people submit proposals and many applicants have been contributing for months ([1:08](#t-68), [1:28](#t-88)). I spent two or three weeks on an application without knowing the organizations or their tech stack, and was rejected ([1:50](#t-110), [2:10](#t-130)).
- **Choosing an area.** I like math, especially where it meets computer science. I shortlisted four or five organizations doing that kind of work and started on their good first issues ([5:07](#t-307), [5:27](#t-327)).
- **Finding stdlib.** stdlib is a numerical and scientific computing library for JavaScript. Functions like square root, max, sum and log need an implementation behind them, and stdlib writes those; I wanted to know how they work ([8:46](#t-526), [9:08](#t-548), [9:28](#t-568)). It also covers statistics, linear algebra, BLAS routines, WebAssembly and ndarrays ([9:48](#t-588)).
- **About 20 PRs in two days.** stdlib had a long queue of similar good first issues for adding C implementations of statistical functions. In one or two days, I opened about 20 PRs ([10:09](#t-609), [10:31](#t-631)). The review on the first one applied to the other 19, and reviewers do not want to write the same comments again and again ([10:52](#t-652)). I stopped doing that.
- **Weekly office hours.** Besides the group chat, stdlib holds office hours every week, open to anyone who uses or contributes to the library, for questions and feedback ([12:46](#t-766), [13:06](#t-786)).
- **The benchmark fix.** In stdlib's community channel, people discussed that some benchmark implementations were wrong. Nobody had opened an issue ([15:14](#t-914), [15:36](#t-936)). I fixed one of them, opened a PR, then created an issue and linked my PR to it ([15:56](#t-956), [16:16](#t-976)). I call it my major breakthrough as a contributor: my work started to look different from other contributors' and caught the maintainers' attention ([16:16](#t-976), [16:36](#t-996)).
- **The proposal.** The deadline was approaching around February or early March ([20:33](#t-1233)). I submitted my proposal early and got feedback from maintainers and from other contributors, then was selected as a contributor for stdlib ([22:22](#t-1342), [22:43](#t-1363)).
- **Becoming a mentor.** I kept contributing after my project and became a mentor for GSoC 2026. I found that step easier than becoming a contributor, because by then I knew what the organization wanted ([22:43](#t-1363), [23:03](#t-1383), [23:26](#t-1406)). Google's [FAQ](https://developers.google.com/open-source/gsoc/faq) says that once you have been a mentor or an organization admin, you cannot go back to being a GSoC contributor.

## Common mistakes

- Discovering GSoC when proposals are already being submitted, then rushing an application ([1:08](#t-68))
- Opening many near-identical PRs before you have had feedback on the first one ([10:09](#t-609))
- Staying in good first issues long after you know the code ([14:32](#t-872))
- Reviewing other people's PRs in areas where you lack expertise ([19:51](#t-1191))
- Waiting until the last days to share your proposal, when maintainers have little time left ([21:37](#t-1297))

## Commands

With git-into-gsoc, the tool I mention at [7:57](#t-477):

```bash
# See the official dates and the current phase
git-into-gsoc program --year 2027

# Answer four questions about what you like, get three organizations
git-into-gsoc start

# Check a proposal draft against the checklist before you share it
git-into-gsoc proposal proposal.md
```

## Official sources

- [GSoC program site](https://summerofcode.withgoogle.com)
- [GSoC timeline](https://developers.google.com/open-source/gsoc/timeline): Google sets the proposal dates each year. The advice to start in November or December is my experience, not a rule.

## Mentioned in the video

- [stdlib](https://github.com/stdlib-js/stdlib) ([website](https://stdlib.io), [community chat](https://stdlib.zulipchat.com), [weekly office hours](https://github.com/stdlib-js/meetings/issues?q=label%3A%22Office%20Hours%22))
- [git-into-gsoc](https://gitintogsoc.me) ([source on GitHub](https://github.com/anandkaranubc/git-into-gsoc))
- My GSoC projects at stdlib: [2025, as contributor](https://summerofcode.withgoogle.com/archive/2025/projects/Td3c9qv2) and [2026, as co-mentor](https://summerofcode.withgoogle.com/archive/2026/projects/sJ7nndHz)
