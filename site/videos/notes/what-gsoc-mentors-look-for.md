## Key takeaways

These are patterns I have seen as a contributor and mentor at stdlib. I have not met every mentor, and every organization has its own process. [0:10](#t-10)

**Be interested in the organization, not only in GSoC.** Do you enjoy the work, and do you care about where the project is going? The first thing I look for is commitment. Open source has ups and downs, and real interest keeps you there when it gets hard. [0:48](#t-48), [1:08](#t-68), [1:40](#t-100)

**If you feel forced to work somewhere, step back.** Find the area you like first, then look for organizations that work in it. [2:02](#t-122)

**There is no magic number of pull requests.** A pull request (PR) is a change you propose to a project. I believe quality matters much more than quantity, because anyone can ask an AI tool for 50 PRs now. [2:58](#t-178), [3:24](#t-204)

**Your next PR shows whether you listened.** Review comments on early PRs are normal. What matters is whether you apply them to the next one. Repeating the same mistakes costs you the reviewer's trust. [3:49](#t-229), [5:07](#t-307)

**Check your own work before a reviewer does.** Think through every change you make. I aim for a PR that needs as few review comments as possible. [4:19](#t-259), [5:16](#t-316)

**Go slowly.** Some resources promise selection in a month, or in 10 or 20 days. It could happen, but you learn more by taking your time, and rushing can hurt the impression you make. [5:58](#t-358), [6:16](#t-376)

**Help the people applying next to you.** You do not have to take someone down to earn a place. The best contributors I see also answer questions and help others through their first contributions. [7:35](#t-455), [8:14](#t-494)

**Review only what you know.** Helping with reviews is useful when you have experience in that area. Do not do it for attention. [8:42](#t-522)

**Being a beginner is not a red flag.** Neither is making mistakes or asking questions. Mentors want people they can trust and work with, who can learn. [12:04](#t-724), [12:22](#t-742)

## Four red flags

1. **Chasing the GSoC tag:** contributing only to be selected, earn the stipend and leave. [9:38](#t-578)
2. **Quantity over quality:** sending many PRs that do not meet the project's standards. I mention that some past GSoC organizations have stopped taking PRs from contributors while they decide how to handle the volume. I do not name them in the video. [10:13](#t-613), [10:21](#t-621)
3. **No ownership of feedback:** leaving it to reviewers to find the same mistakes again. [11:04](#t-664)
4. **Following the crowd:** working where you think the attention is, when you are not interested in that work. [11:29](#t-689)

## Examples from the video

- **My 20 PRs.** When I was preparing for GSoC, I opened about 20 PRs for good first issues (small tasks for newcomers) in a day or two. I had not waited for a review on the first one, so every PR had the same mistake. [6:45](#t-405), [7:02](#t-422)
- **3 PRs and 300 PRs.** I say you can find people selected with three PRs and people not selected with 300. That is an illustration. I do not have two verified selection records for the comparison, as the correction in the video description says. [3:11](#t-191)
- **A repeated comment.** If a reviewer points out a mistake I have made before, I feel terrible. I think that is a useful way to look at your own PRs. [4:49](#t-289)

## Check Google's pages

- **Talk first.** The video does not cover this step: Google's FAQ says most projects want you to contact them in their own channels before you open any PR, and that skipping this will likely lead to rejection. Read the project's contributing guide too.
- **The goal of GSoC.** Google says it is to bring new contributors into open source communities where they stay involved for the long term. My first red flag is about the same thing.
- **AI.** Each organization sets its own AI policy, and some allow no AI tools at all.

What I look for is my view, not a Google rule. Following it does not guarantee selection.

## Commands

With git-into-gsoc, check your open PR against the project's own rules. Replace `OWNER/REPO#NUMBER` with your PR:

```bash
git-into-gsoc pr-check OWNER/REPO#NUMBER
```

## Official sources

- [GSoC FAQ](https://developers.google.com/open-source/gsoc/faq), including what to do before your first PR
- [Google's guidance on AI tools](https://developers.google.com/open-source/gsoc/resources/ai_guidance)
- [GSoC timeline](https://developers.google.com/open-source/gsoc/timeline)

## Mentioned in the video

- Claude, as an example of a tool that can produce many PRs quickly. [3:27](#t-207)
