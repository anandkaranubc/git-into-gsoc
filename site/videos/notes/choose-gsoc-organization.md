## Step by step

1. **Pick your area, not your language.** Decide which kind of work interests you ([3:48](#t-228)). If you don't know yet, that is fine: explore first. For example, if you think you might like app development, watch a couple of tutorials and build one or two small projects to see whether you would enjoy it long-term ([4:33](#t-273)).
2. **Start from the official list.** Open the organizations list on the Google Summer of Code website. The 2027 list is not out yet, so use the 2026 list ([5:38](#t-338)). To improve your guess about who will be back, use the past programs to find organizations selected in each of the last three years. Past selection is not a guarantee for next year ([6:01](#t-361)). You can also ask an organization's maintainers whether they plan to take part in GSoC 2027. Then filter the list by your area ([6:46](#t-406)).
3. **Check if the project is alive.** Read what the organization does on its page and website, then find its code repository ([7:49](#t-469), [8:09](#t-489)). In the repository, look at:
   - the setup instructions and the contributing guide ([9:12](#t-552))
   - open issues, and how recently they were created ([9:32](#t-572))
   - open pull requests (PRs), which are proposed code changes, and how recent they are ([9:54](#t-594))
   - closed PRs: recent merges suggest that a good contribution from you could get reviewed and merged ([10:17](#t-617))
   - a community channel, such as Zulip, Slack or a mailing list, where you can ask questions and introduce yourself ([10:38](#t-638))
   - a "good first issue" label, which marks beginner-friendly tasks ([11:01](#t-661))
4. **Shortlist three.** Don't stop at one organization. Repeat step 3 for as many as you can, and weigh how active the repository and maintainers are and how often people get feedback. Keep the three you would most like to contribute to ([12:05](#t-725), [12:27](#t-747)).
5. **The vibe-matching phase.** Spend a week or two contributing to all three: open PRs, join the community, and see how much response you get ([12:48](#t-768)). By the end, one of them will feel like the best match, the place where you can see yourself in the long run ([13:11](#t-791)).
6. **Go all in and own a niche.** Stop looking at other organizations: the groundwork is done ([13:34](#t-814)). Contribute, communicate, help other contributors, and review their work if you feel confident doing it. Look for tasks that most contributors are not picking up ([14:19](#t-859)). Then pick one subfield and become its subject matter expert in your organization ([14:44](#t-884), [15:05](#t-905)).

## Key takeaways

**Say hello before your first pull request.** [Google's advice to applicants](https://developers.google.com/open-source/gsoc/help/student-advice) is never to send one without first contacting the organization and reading its guide. [How to introduce yourself](https://gitintogsoc.me/docs/guide/05-choose-an-issue/#introduce-yourself-to-the-community) takes a few lines.

**Don't choose an organization just because it is new to GSoC.** Some people look for organizations selected for the first time, hoping fewer contributors know about them ([0:00](#t-0)). I think this might work for a few people, but it is risky and not a long-term way into open source ([0:25](#t-25)).

**The people are what make you stay.** I have contributed to stdlib for over two years. The tasks interest me, but the deciding factor is the community: office hours, talking to maintainers, and the discussions in the community channel ([1:34](#t-94)). I am clear that every organization Google selects is a good one. The goal is to find the one where you feel you belong ([3:04](#t-184)).

**Area first, language second.** Decide whether you want to work on AI and machine learning, web development, cloud computing, security, or something else. I do not see the programming language as a big barrier, because you can learn one quickly today ([4:10](#t-250)).

**Spend real time with three before you pick one.** Contributing to your top three organizations for one or two weeks shows you which one fits you best ([12:48](#t-768)).

**Once you choose, stop looking and go deep.** Pick one subfield inside your organization and become the person others go to for it ([14:44](#t-884)).

## Examples from the video

- **Checking Gemini CLI.** I filter the 2026 list by artificial intelligence, open Gemini CLI, and find its GitHub repository, looking at it for the first time on camera ([7:29](#t-449), [8:52](#t-532)). It has setup instructions and a contributing guide ([9:12](#t-552)). On that day, some issues were created an hour ago, PRs were opened 52 minutes and 20 hours ago, and some PRs were merged the day before and two days before. I read that as an active repository ([9:54](#t-594), [10:17](#t-617)). It had few good first issues at the time ([11:21](#t-681)).
- **stdlib's good first issues.** For contrast, I open the good first issues in stdlib, the repository I contribute to: mostly fixing errors or bugs, plus small feature requests that help you get familiar with the code ([11:21](#t-681), [11:43](#t-703)).
- **The git-into-gsoc demo.** I use git-into-gsoc, a free, open-source tool I built, inside Claude Code. The persona: preparing for GSoC 2027, knows Python, basic Git and some data analysis, interested in AI and machine learning, new to open source. The first prompt asks for three suitable organizations, why each fits, and what to learn ([17:17](#t-1037)). It returns three organizations with reasons ([18:20](#t-1100)).
- **Comparing the three.** The second prompt compares their project ideas, activity, contribution guidelines and how approachable they are for a beginner ([18:20](#t-1100), [18:40](#t-1120)). The answer also reads one organization's AI policy ([19:00](#t-1140)). The side-by-side table shows the language, a repository grade, how many outside PRs were merged, the first human replies on those PRs, and how big a typical merged PR is ([19:20](#t-1160)). All of this is public on GitHub; the tool gathers it in one place ([19:43](#t-1183)).
- **Picking an issue.** The third prompt asks for a good first issue in the strongest candidate, and the tool suggests one ([20:04](#t-1204), [20:28](#t-1228)). I used a fast model for the demo and say a stronger reasoning model gets more out of it ([16:37](#t-997), [16:57](#t-1017)). Your results will differ, and the suggested issue is only an example.

## Common mistakes

- Targeting organizations that are new to GSoC to get ahead of other contributors ([0:00](#t-0))
- Treating the programming language as the main filter instead of the area of work ([4:10](#t-250))
- Committing to one organization before you have tried a few ([12:05](#t-725))
- Choosing an organization by its page alone, without checking its issues, PRs and recent merges ([9:32](#t-572))
- Reviewing other people's contributions before you feel confident about the code ([14:19](#t-859))

## Commands

With git-into-gsoc, the same steps from the command line:

```bash
# Step 1: answer four questions, get three organizations
git-into-gsoc start

# Step 2: filter organizations by what you know and what you enjoy
git-into-gsoc orgs --tech python --topics "machine learning,data analysis"

# Step 3: check whether a repository is active and welcoming
git-into-gsoc repo google-gemini/gemini-cli

# Find beginner issues nobody has claimed
git-into-gsoc issues --language python
```

## Official sources

- [GSoC 2026 organizations list](https://summerofcode.withgoogle.com/programs/2026/organizations), the list used in the video
- [Past programs archive](https://summerofcode.withgoogle.com/archive), to see which organizations are selected year after year
- [GSoC timeline](https://developers.google.com/open-source/gsoc/timeline), where Google publishes the dates for each year

## Mentioned in the video

- [Gemini CLI](https://github.com/google-gemini/gemini-cli), the repository checked in step 3
- [stdlib](https://github.com/stdlib-js/stdlib) and its [good first issues](https://github.com/stdlib-js/stdlib/issues?q=is%3Aissue+is%3Aopen+label%3A%22Good+First+Issue%22)
- [git-into-gsoc](https://gitintogsoc.me) ([source on GitHub](https://github.com/anandkaranubc/git-into-gsoc)), which works as a command-line tool, an MCP tool (a standard way for AI assistants to call tools) and a skill package, so you can add it to Claude Code, Copilot, Cursor or other AI assistants ([16:13](#t-973))
