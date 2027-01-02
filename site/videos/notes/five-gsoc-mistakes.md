## Key takeaways

These are mistakes I made myself, in 2024 and while preparing for GSoC 2025. They are my experience, not program rules. [0:12](#t-12)

**A proposal alone was not enough for me.** In 2024 I found out about GSoC in March, when applicants were already sending proposals and getting feedback from maintainers. I sent a proposal to an organization I had not contributed to, and I was not selected. [0:38](#t-38), [1:28](#t-88), [1:55](#t-115)

**Get involved in the community, not only in the code.** Interact with the maintainers. Making code contributions or opening a number of pull requests is not the whole purpose of GSoC or open source. [2:01](#t-121), [2:07](#t-127)

**Quality matters more than the number of pull requests.** A pull request (PR) is a change you propose to a project. I mass created PRs without waiting for reviews, so I made the same mistakes in all of them. Repeating the same mistakes reduces the trust maintainers have in you. [2:53](#t-173), [3:08](#t-188), [3:20](#t-200)

**Aim for a PR that needs no review comments.** Follow the code conventions and the project conventions, and give your best before a reviewer looks. [3:44](#t-224), [3:54](#t-234)

**Discuss your approach before you write code.** I used to start coding as soon as I had read an issue. Without a discussion, you may solve only part of the problem, or miss something important that was said earlier. [4:22](#t-262), [4:37](#t-277), [5:02](#t-302)

**Look for problems, not only issues.** I worked only from the issues listed on GitHub. There can also be security vulnerabilities, code debt that needs to be cleared out, or deprecated (outdated) code that nobody has listed. If you want to stand out, look for these yourself. [5:53](#t-353), [6:10](#t-370), [6:35](#t-395)

**A GSoC project is independent work.** If you only work on listed issues, you rely on someone else to steer you. On your project you will have to evaluate the options and choose the best implementation yourself. [6:45](#t-405), [6:59](#t-419)

**Do not shy away from difficult problems.** I only took issues I thought I could solve easily, because I was thinking about quantity. A GSoC project is complex work. If it were easy, it would already have been completed. [7:26](#t-446), [7:44](#t-464), [8:35](#t-515)

**The contributions that intimidate you can offer the most growth.** Think about the hard problems you have some expertise in and are willing to give time to. [9:33](#t-573), [9:44](#t-584)

## The five mistakes

1. **Thinking a proposal was enough.** [0:29](#t-29)
2. **Opening too many pull requests.** [2:16](#t-136)
3. **Coding before talking to maintainers.** [4:19](#t-259)
4. **Looking for issues instead of problems.** [5:42](#t-342)
5. **Avoiding difficult problems.** [7:21](#t-441)

I sum them up in five lines at the end. [10:03](#t-603)

## Examples from the video

- **March 2024.** I joined an organization only in March. It is very hard to make a good impression when you have not spent much time there. [1:12](#t-72), [1:17](#t-77)
- **PRs overnight.** I say that with AI you can start with a few prompts and wake up to 100, 200 or even 1,000 PRs in the same organization. I learned early to focus on quality instead. [3:57](#t-237), [4:13](#t-253)
- **Easy issues.** I thought a difficult problem would take more time and effort for a single PR, when I could make several contributions on good first issues (small tasks for newcomers) instead. I call that a big blunder. [7:47](#t-467), [7:56](#t-476), [8:04](#t-484)
- **Old issues.** I started picking up issues created five or six years earlier that nobody had solved because they were too complex. I think that became one of the big things that got me selected that year. [9:02](#t-542), [9:14](#t-554)

## Check Google's pages

- **Dates.** I say March is when applicants send proposals. [0:42](#t-42) The dates change every year, and Google's timeline has the current ones.
- **Who can apply.** I say anybody can apply for GSoC and send in proposals. [1:52](#t-112) Google's FAQ says who is eligible.
- **A quick merge is not promised.** I say a PR that follows the conventions will be instantly merged. [5:31](#t-331) The video description adds that discussing your approach with maintainers can improve your contribution, but does not guarantee selection or a quick merge.
- **Each organization has its own rules.** The description says to always follow the organization's contributing guidelines, communication preferences and AI policy.

## Commands

With git-into-gsoc, check your open PR against the project's own rules. Replace `OWNER/REPO#NUMBER` with your PR:

```bash
git-into-gsoc pr-check OWNER/REPO#NUMBER
```

## Official sources

- [GSoC timeline](https://developers.google.com/open-source/gsoc/timeline)
- [GSoC FAQ](https://developers.google.com/open-source/gsoc/faq)
- [Google's advice for prospective contributors](https://developers.google.com/open-source/gsoc/help/student-advice)
- [GSoC contributor guide](https://google.github.io/gsocguides/student/)
- [Google's guidance on AI tools](https://developers.google.com/open-source/gsoc/resources/ai_guidance)

## Mentioned in the video description

- [The pull requests I opened on 5 January 2025](https://github.com/stdlib-js/stdlib/pulls?q=is%3Apr+author%3Aanandkaranubc+created%3A2025-01-05)
- [A pull request that taught me the importance of feedback](https://github.com/stdlib-js/stdlib/pull/4593)
- [The issue originally opened in 2017](https://github.com/stdlib-js/stdlib/issues/122) and [my contribution addressing it](https://github.com/stdlib-js/stdlib/pull/5140)
- [My GSoC 2025 project](https://summerofcode.withgoogle.com/archive/2025/projects/Td3c9qv2)
