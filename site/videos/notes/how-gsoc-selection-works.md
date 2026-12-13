## Key takeaways

**Four groups take part, and each owns a different part of the program.** Google program administrators run the program: the website, the timeline, choosing organizations, funding and results. Organization administrators are maintainers who apply for their project, coordinate mentors, finalize rankings and request slots. Mentors propose projects and judge the technical and community fit of applicants, and you are the contributor. [0:12](#t-12)

**Google accepts organizations, not contributors.** Karan lists what Google weighs: clear and realistic project ideas, an active community with recent commits, a project established for at least 18 months, enough mentors, past GSoC experience and the quality of the application. He says Google will put more emphasis on security and AI/ML organizations this year. [5:27](#t-327)

**No organization is guaranteed a place.** Organizations must apply again every year, and Google does not look at last year's application. Returning organizations have a good chance but no guarantee. Karan says Google plans to select around 20 first-time organizations this year. [5:38](#t-338), [6:21](#t-381)

**Start with organizations that took part last year.** If you are starting early, Karan suggests looking at last year's accepted organizations and contributing to one that fits you. [5:59](#t-359)

**You can submit at most two proposals in 2027.** This is Google's rule, down from three in earlier years. Karan suggests a main proposal and a backup. The limit counts across all organizations, so two proposals to the same organization use up both. [8:48](#t-528), [17:18](#t-1038)

**Only proposals on the GSoC website count.** Some organizations collect drafts on their own platform for feedback. That is not a submission. Upload your final proposal to the GSoC website, or it will not be considered, even after a full round of feedback. [9:08](#t-548)

**Most proposals are filtered out before a detailed read.** Karan says organizations first remove proposals that are spam or too AI-generated, ignore published guidelines, break the organization's AI usage policy, skip mandatory qualification tasks, or are unrealistic or poorly scoped. [10:12](#t-612)

**Each organization judges by its own criteria.** In the detailed review, mentors and admins look at how well you understand the codebase, how feasible your plan is, the quality (not the number) of your past contributions, how you communicate, community fit, availability and motivation. There is no universal Google scoring system: organizations use their own rubrics, spreadsheets and tools. [10:54](#t-654), [11:36](#t-696)

**Ranking looks at more than the applicant.** Organizations rank the shortlisted proposals by the applicant's strength, feasibility, how important the project is to them, mentor availability, long-term benefit to the project and their ability to support you. [12:16](#t-736)

**A slot is one funded contributor project, and Google sets the count.** The organization sends its ranking and asks for slots. Google decides how many it gives, based on its budget, the number of organizations and how many projects it can fund. If an organization gets fewer slots than it asked for, only the top of its ranking is funded. [13:02](#t-782), [14:24](#t-864)

**More pull requests do not mean selection.** A pull request (PR) is a proposed change you submit to a project. Karan's view is that quality matters more than quantity, because anyone can produce contributions with AI now. Your involvement in the community counts, and the person with the most PRs does not necessarily win. [15:52](#t-952)

**Rejection is not failure.** Karan has met people who were not selected and went on to make great open source contributions. Others stayed with their organization, kept contributing and were selected the next year. [17:40](#t-1060)

Selection criteria differ between organizations, and these are Karan's observations as a mentor. Google's rules and FAQ are authoritative for the proposal limit, project sizes and results.

## Step by step

1. Google opens organization applications. Organization admins find available mentors, write project ideas (title, description, expected deliverables, estimated size) and apply. [2:12](#t-132)
2. Google reviews the applications and announces the accepted organizations, each with a profile page listing technologies, communication channels and project ideas. [6:42](#t-402)
3. The project discussion period: you explore project ideas, pick one that matches your skills, contribute, stay involved in the community and show the maintainers you are the right fit. [7:07](#t-427)
4. The contributor application period: you submit up to two proposals on the GSoC website. [7:43](#t-463)
5. Mentors and admins filter, evaluate and rank proposals, then send the ranking to Google and request slots. [11:56](#t-716)
6. Google allocates slots to each organization. [14:24](#t-864)
7. Results are announced on the GSoC website. This is the first time you learn whether you were selected. [15:12](#t-912)

## Examples from the video

**Project sizes.** Karan describes three sizes: small is 90 hours over an eight-week coding period (about 11 hours a week), medium is 175 hours over 12 weeks (about 15 hours a week), and large is 350 hours over 12 weeks (about 30 hours a week). [3:33](#t-213) He says contributors usually choose large because it pays the most and students are free over the summer. [8:04](#t-484) In the video description he adds a correction to saying every contributor goes for large: in 2025, 53.68% of projects were large, so pick the size that fits the project scope and your availability. [3:56](#t-236)

**What a proposal contains.** The proposed project, the problem statement, your technical approach, expected deliverables, an implementation timeline with milestones and the project size. Also state your availability during the coding period, such as exams, and anything else the organization asks for. [8:04](#t-484)

**The seven-slot example (made up for the video).** An organization gets 100 proposals. The first filter removes 90%, leaving 10. A detailed review leaves 7 meaningful proposals, which are ranked, and the organization asks Google for 7 slots. Google may give all 7 or only 4. With 4, only the top four ranked proposals are funded, and the organization can never get more than the 7 it asked for. [13:23](#t-803)

**Common questions.** Can you be selected without contributing first? In theory yes, but the chances are very low, some organizations require at least one contribution, and it is not the right strategy. [16:37](#t-997) Can you propose a project that is not on the ideas list? Yes, if the organization is interested and someone is willing to mentor it. Can you keep working on your project if you are not selected? Yes. [17:18](#t-1038)

## Commands

With git-into-gsoc, see the official GSoC 2027 dates and the current phase:

```bash
git-into-gsoc program --year 2027
```

With git-into-gsoc, check a proposal draft against a checklist before you submit it:

```bash
git-into-gsoc proposal-check proposal.md
```

## Official sources

- Program rules: https://summerofcode.withgoogle.com/rules
- Eligibility and FAQ, including the proposal limit and project sizes: https://developers.google.com/open-source/gsoc/faq
- Official timeline: https://developers.google.com/open-source/gsoc/timeline
- Google's GSoC 2027 announcement: https://opensource.googleblog.com/2026/12/collaborate-code-create-gsoc-2027-is-here.html
- Mentor guide on selecting contributors, rankings and slots: https://google.github.io/gsocguides/mentor/selecting-students-and-mentors
- Mentor guide on the organization application: https://google.github.io/gsocguides/mentor/org-application
- GSoC website, where proposals are submitted and results announced: https://summerofcode.withgoogle.com/

## Mentioned in the video

- Zulip, Gemini CLI and stdlib, named as examples of organizations whose maintainers apply to GSoC. [0:42](#t-42)
