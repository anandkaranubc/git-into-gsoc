## Key takeaways

Gunj Joshi mentored me at stdlib. He was a GSoC contributor there in 2024 and a mentor in 2025 and 2026. We share our own experiences, not Google's or stdlib's position. Each organization evaluates proposals differently.

**Be ready to explain your proposal.** Gunj says maintainers try asking follow-up questions, even about a neatly written proposal: how will you do this, and how would you handle this case? They want to see that you understand the work and did not rely fully on AI. [20:39](#t-1239), [20:56](#t-1256)

**Keep the plan realistic.** Do not promise to cover everything. Gunj looks for a set timeline and ideas that are not too big, with room for future work. [22:23](#t-1343)

**Mentors may ask themselves whether you will stay.** Gunj thinks this is a factor, but is not sure every mentor uses it. Maintainers put time into reviews and hope some contributors stick around. [21:27](#t-1287), [21:56](#t-1316)

**Treat other applicants as peers.** Gunj tried to be consistent, help people in the community channels, comment on or help review others' pull requests (PRs, proposed code changes), and join the weekly office hours. [9:50](#t-590), [10:16](#t-616), [10:43](#t-643)

**Trying to get noticed can backfire.** Asking obvious questions just to look active, or pinging a maintainer five times a day, does not show that you are active. [23:16](#t-1396)

**The 80/20 split is advice, not a rule.** As an applicant, Gunj heard from many people that the proposal is 20% and the work before it is 80%. He focused on his contributions and listed them in the proposal. Your organization may weigh things differently. [11:48](#t-708)

**If you use AI, stay in control.** Gunj is fine with AI-written code when you understand every line and can defend each decision. He also suggests it for research and for comparing benchmarks. He draws the line at asking a tool to open five PRs while you sleep. [26:43](#t-1603), [27:38](#t-1658), [28:28](#t-1708)

**Ignore "crack GSoC in two months" offers.** Gunj warns against them, and I also see GSoC becoming a business for many people. [26:06](#t-1566), [26:23](#t-1583)

## Preparing before the organization list is out

This is what Gunj would do in December:

1. Look through past organizations on gsocorganizations.dev, filter by language, and see what past projects did. [30:30](#t-1830), [31:07](#t-1867)
2. Shortlist a few, maybe two. [31:16](#t-1876)
3. Until the list is published, study other people's projects and past proposals instead of contributing. [31:23](#t-1883), [31:55](#t-1915)
4. Then look for a first-time organization, where fewer people have a head start, and stay with it. [31:49](#t-1909), [32:07](#t-1927)

My own advice differs on steps 3 and 4. In [how to choose your organization](https://gitintogsoc.me/videos/choose-gsoc-organization/), I say that picking an organization because it is new is risky, and I suggest contributing to your top three before you settle on one. Gunj's story shows a risk too: an organization he contributed to was not accepted that year. [6:04](#t-364)

## Examples from the conversation

- **First PRs.** Gunj copied the pattern of merged PRs and did not fully understand what was going on at first. The reviewer explained why things are done a certain way, which kept him motivated. [6:42](#t-402), [7:53](#t-473)
- **Results on a night train.** He set an alarm for 11:30 p.m. India time and saw that he was selected. [13:00](#t-780)
- **The 2024 project.** He ported stdlib's JavaScript math functions to C, and had done a couple of packages before his proposal was accepted. Some work ran late. He kept contributing afterwards, partly because he had not finished everything he proposed. [14:27](#t-867), [14:52](#t-892), [15:18](#t-918), [15:48](#t-948)
- **Becoming a mentor.** There was no single step. He began reviewing PRs in the area he knew. [19:05](#t-1145)
- **Learning a codebase.** Today he would get a broad view of the repository before going deep into one part. [30:00](#t-1800)
- **Beyond GSoC.** Open source took up a large part of his job interviews, and sharing his project led to conference talks. [34:05](#t-2045), [35:10](#t-2110)

## Check Google's pages

- **AI:** some organizations allow no AI at all, including in proposals. Read the organization's policy before you follow any advice here. The mentor advice on Google's page favors AI for research over writing code, and the FAQ says not to use AI to write your proposal.
- **Proposals:** Google lists detailed goals, methodology and a clear timeline, and calls prior interaction with the mentor the most critical factor. It gives no 80/20 split.
- **Backups:** Gunj advises against a backup organization. Google allows up to two proposals, and only one can be accepted.
- **Results:** for 2027, Google lists April 29 at 18:00 UTC, which is 11:30 p.m. in India.

## Commands

With git-into-gsoc, look at past projects, then check your own draft:

```bash
git-into-gsoc projects "numerical computing" --since 2024
git-into-gsoc proposal draft.md
```

## Official sources

- [GSoC FAQ](https://developers.google.com/open-source/gsoc/faq)
- [Google's guidance on AI tools](https://developers.google.com/open-source/gsoc/resources/ai_guidance)
- [GSoC timeline](https://developers.google.com/open-source/gsoc/timeline)

## Mentioned in the video

- [stdlib](https://github.com/stdlib-js/stdlib), [Gunj's 2024 project](https://summerofcode.withgoogle.com/archive/2024/projects/PVwSgrbG) and [our 2025 project](https://summerofcode.withgoogle.com/archive/2025/projects/Td3c9qv2)
- [Gunj's JSNation talk](https://gitnation.com/contents/advanced-mathematics-and-data-analysis-with-javascript)
- [Past GSoC organizations](https://www.gsocorganizations.dev/), a community directory, not a Google page
