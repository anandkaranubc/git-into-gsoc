# Ranking benchmarks

These datasets measure how well `orgs` and `recommend` rank GSoC organizations for real kinds of contributors. They run offline against the organization data shipped in the package, so anyone gets the same numbers.

```bash
python scripts/eval_matching.py                 # both rankers, dev, test, and all
python scripts/eval_matching.py --split dev --ranker current --detail
python scripts/eval_matching.py --json
```

`baseline` is the keyword ranker used up to release 0.11; `current` is the ranker in `src/git_into_gsoc/matching/`.

## `personas.json`

34 contributor personas across ecosystems (Python data science, web, Android, C and kernels, Rust, Go and cloud, robotics, bioinformatics, astronomy, healthcare, compilers, graphics, music, GIS, climate, and more), experience levels (`new`, `some`, `experienced`), and weekly hours (5 to 30). Two are deliberately hard: one types `pyhton` and the vague interest `ai`, and one knows only HTML and CSS.

Each persona has graded judgments for the official GSoC 2026 organizations: 3 (strong fit: the work matches the interests, the main stack uses the person's skills, and it is realistic for their level), 2 (good), and 1 (partial). Anything not listed is 0. Each also lists up to eight `wrong_top5` organizations: ones a keyword matcher would likely surface (they share a language tag, for example) that should not be in the person's top five.

The judgments were made by a reviewer who never saw the ranking code, working from the official listings (tags, categories, tagline, description, ideas page link, 2026 project count) and, for uncertain cases, the organizations' 2026 ideas pages. `judge_notes` says how each persona was judged.

Metrics: **nDCG@10** (agreement between the top ten and the graded judgments, 1 is perfect; Järvelin and Kekäläinen, 2002), **P@5** (share of the top five graded 2 or 3), **strong@10** (share of grade-3 organizations found in the top ten), **wrong@5** (`wrong_top5` organizations in the top five, summed), and **empty** (personas with no results).

## `accepted_2026.json`

240 real GSoC 2026 accepted projects, sampled with at most two per organization (a fixed seed) from the [community archive](https://api.gsocorganizations.dev/organizations.json). For each, a writer who could not see the organization read the project's title and description and wrote the profile the contributor might have typed months earlier: one to four technologies and one to three interests in plain words, never the name of the organization, its product, or a library specific to it. The case keeps only the organization, project title, project link, and that profile; no contributor names.

The organization that accepted the project is the answer. Metrics: **hit@k** (it is in the top k) and **MRR** (mean reciprocal rank). Two cases name organizations missing from the 2026 list under the same name and are skipped.

This is a fair but strict test: other organizations may suit the same profile just as well, so absolute numbers understate quality, and differences between rankers are what matter.

## Dev and test halves

Each dataset has a `split`. Weights in `matching/rank.py` and `matching/orgs.py` were tuned only on the dev half; the test half was looked at only after each round of tuning (three times so far). To keep it honest, tune on `--split dev` and look at `--split test` only to confirm. `holdout2.json` is a newer set of personas from a second blind reviewer, never used for tuning but no longer blind. `holdout3.json` is a third set, sealed until one reading of it decided a change, so it is no longer blind either. `holdout4.json` to `holdout7.json` are later sets, all sealed (see below). The next change is decided on `holdout7`.

| Test half | Keyword ranker | Now |
|---|---|---|
| Personas: nDCG@10 | 0.643 | **0.810** |
| Personas: P@5 | 0.537 | **0.637** |
| Personas: strong@10 | 0.763 | **0.885** |
| Personas: wrong@5 | 14 | **6** |
| Accepted projects: hit@5 | 0.521 | **0.664** |
| Accepted projects: hit@10 | 0.622 | **0.765** |
| Accepted projects: MRR | 0.363 | **0.455** |

`holdout2.json` (12 personas in ecosystems the first set does not cover: Swift, Elixir, Scala and Spark, Lua, MATLAB, C#, embedded Rust, NLP, D3 with no language named, Java and Spring, documentation only, several with misspellings) was written and graded by a second reviewer who never saw the code or the first set. At its first and only blind look, the keyword ranker scored nDCG@10 0.451 (P@5 0.317, wrong@5 21) and the current ranker 0.566 (P@5 0.483, wrong@5 11). Its typed words then showed four vocabulary gaps (Phoenix, NLTK, Leaflet, "realtime chat"), now fixed, which moved it to 0.573; treat it as no longer blind. It is harder by design: four of its personas have no strong fit among the 2026 organizations.

## `dev2.json` (a second development set)

15 personas from a fourth reviewer who, like the others, saw only the official 2026 list and the organizations' own pages. They are the kinds of people `holdout3` showed the ranker handles worst, but different ones: bioinformatics pipelines, game scripting, screen readers, digital humanities, climate models in Fortran, database internals, real-time operating systems, R dashboards, computer vision in C++, speech models, hospital software in Java, music notation, software supply chain security, a React developer who typed "open source AI tools", and a Java student who typed only "backend". Three have no strong fit among the 2026 organizations.

It is for tuning, so its per-persona rows can be read. Like `holdout3` and `holdout4` it is left out of `all`. Its first look, and the changes it led to:

| `dev2` | Keyword ranker | First look | After round 5 |
|---|---|---|---|
| nDCG@10 | 0.347 | 0.550 | **0.623** |
| P@5 | 0.173 | 0.307 | **0.347** |
| strong@10 | 0.672 | 0.889 | **0.911** |
| wrong@5 | 14 | 9 | **8** |

Round 5 made general fixes it pointed to:

- **Tags with hyphens.** These are read both with and without the hyphen. "r-project" and "objective-c" are spellings only with it, so the R project did not count as using R.
- **Software supply chain security** is now its own subject under security. Before, an SBOM or signing interest matched any security organization as strongly as one that works on supply chains.
- **Phrases that name a common and a rare subject.** In "audio machine learning", the rare subject counts most. A match on machine learning alone now counts for less.
- **A small penalty when most of an organization's active code is in a language the person did not list.** It was already a caveat; now it is a small score penalty too.
- **New spellings:** "camera pipelines" and "archiving".

Round 6 came from reading the wrong picks on `dev2`, `holdout2` and `holdout3`, so neither held-out set is blind for it; their numbers below are weak evidence. The blind checks are `test`, read once, and the sealed `holdout4`.

- **Words that narrow an interest.** Someone who types "music notation", "database internals" or "realtime chat" means something narrower than the subject it reads as (music, databases, communication). The words beyond the subject's name ("notation", "internals", "storage engine", "chat") now count: an organization whose listing or ideas never name one of them matches that interest 15% less, and one that does says so in its evidence. A word only counts when at most 15% of organizations name it, so a common word changes nothing.
- **Two readings fixed.** A "quantum chemistry" tag is chemistry, not quantum computing, and "routing protocols" or "packet capture" is networking, not maps.

Tuned on `dev` and `dev2`. `test` was read twice, each time after the change had been chosen and only to check nothing got worse: after the narrowing words (personas unchanged, accepted-project MRR 0.455 to 0.471), and after the two readings (unchanged). Neither read chose between options.

| | Before | After |
|---|---|---|
| `dev` nDCG@10 | 0.804 | 0.804 |
| `dev2` nDCG@10 | 0.623 | **0.644** |
| `test` nDCG@10, P@5, wrong@5 | 0.810, 0.637, 6 | 0.810, 0.637, 6 |
| `holdout2` nDCG@10, wrong@5 (not blind) | 0.568, 10 | 0.578, 9 |
| `holdout3` nDCG@10, wrong@5 (not blind) | 0.493, 6 | 0.529, 5 |
| Accepted projects MRR, `test` | 0.455 | **0.471** |
| Accepted projects MRR, all | 0.510 | **0.525** |

No persona on `test` moved, so its gain is in the accepted projects only.

### Deciding the 2026-10-22 ideas refresh (written before the deciding reads)

The monthly snapshot refresh reads ideas pages with the shared reader, which finds real ideas on many more pages (Julia 5 to 67, ML4SCI 3 to 67, CERN-HSF 0 to 38) and drops junk (74 blog posts at UC OSPO). LibreOffice's count (4 to 106) includes past projects in this snapshot; most are its "Successfully Implemented Ideas" section, and the next reader fix corrects it. On the original grades it lowered P@5 on most splits, mostly because organizations it surfaced had never been graded, so they counted as misses. To score both versions fairly, the top ten of each, for every `dev`, `dev2` and `test` persona, were pooled, and every pair no reviewer had graded was graded blind (136 pairs), the way TREC completes judgments. The graders saw the persona, the earlier grades for calibration, the official listing, and the organization's ideas page when unsure. They never saw a ranking or which version surfaced an organization.

Before reading `test` personas or `holdout4`, the rule is fixed. The refresh ships together with round 6 if all three hold:

1. `holdout4`, read once on the refreshed data with round 6: nDCG@10 at least 0.459 (its first look, 0.469, less 0.01) and wrong@5 at most 13 (its first look, 12, plus 1).
2. `test` personas on the completed grades, refreshed data: P@5 at least 0.60 and nDCG@10 at least 0.77, the floors.
3. Accepted-project MRR over `dev` and `test` together is not lower with the refreshed data than with the shipped data, both with round 6.

If any fails, the refresh does not ship and the numbers go to the owner; nothing is re-tuned to pass. Already read before this rule was written: `dev` and `dev2` on the completed grades (shipped 0.822 and 0.681 nDCG@10, refreshed 0.822 and 0.673; `dev2` wrong@5 8 against 11), and once, by mistake, the accepted projects of `test` (MRR 0.471 shipped, 0.481 refreshed). That reading chose nothing.

The result, read once on the refreshed data with round 6 (`main` plus the shared reader's fixes):

| | Shipped data | Refreshed data |
|---|---|---|
| `holdout4` nDCG@10, P@5, strong@10, wrong@5 | 0.469, 0.200, 0.778, 12 (first look) | 0.472, 0.227, 0.811, 12 |
| `test` personas on completed grades | 0.829, 0.637, 0.885, 6 | 0.832, 0.600, 0.919, 7 |
| Accepted projects MRR, `dev` and `test` | 0.525 | 0.542 |
| `dev2` on completed grades (read before the rule) | 0.681, 0.387, 0.911, 8 | 0.673, 0.373, 0.911, 11 |

All three conditions held, so the refresh ships. It finds more of the strong matches and puts accepted projects' organizations higher, at the cost of a slightly less precise top five: `test` P@5 falls from 0.637 to 0.600 whether or not the new grades are counted, and `dev2` gains three wrong picks at rank five (MetaBrainz, Ruby and Meshery, each from real new evidence). Keeping only grades made without an ideas page points the same way on every split. The floors were reset around the new result, as for every earlier round: `test` P@5 to 0.58 and `dev2` wrong@5 to 12.

### Deciding the 2026-11-03 reader fixes (written before the deciding read)

Four reader fixes find real ideas on pages that read as empty: Confluence wikis read through their REST API (OpenMRS 0 to 9, JBoss 0 to 15, Mifos 0 to 40), redirect-only pages followed (preCICE, Swift, GNU XaoS), OpenAstronomy's project list read from its page script (0 to 8), and GitHub wiki links followed (OpenVINO 0 to 45, The Linux Foundation 3 to 30). They change no shipped data. The first monthly snapshot after they merge carries them.

What was read before this rule, with fresh readings for those organizations spliced into the shipped data:

- The tuning and test splits on completed grades, after the 14 pairs the readings newly brought into a top ten were graded blind and added to `completed_grades.json`:

| Split | Shipped nDCG@10, P@5 | With the readings |
|---|---|---|
| `dev` | 0.816, 0.778 | 0.809, 0.767 |
| `dev2` | 0.674, 0.413 | 0.661, 0.413 |
| `test` | 0.846, 0.625 | 0.826, 0.613 |

- Accepted-project hit@10 rose on `dev` (0.874 to 0.882) and `test` (0.739 to 0.756), and MRR fell a little (0.588 to 0.578, and 0.490 to 0.485).
- Pass or fail only, from `tests/unit/test_match_benchmark.py`: `holdout5` and `holdout6` pass, and `holdout4` fails both its floor and its margin over the keyword baseline. No sealed number and no sealed row was read.

The changes are small reorderings among graded organizations, not one cause. Tightening the cloud concept's free-text words did not help (below, under "Tried and not kept").

The rule, fixed before that snapshot exists. The snapshot ships, and the floors are reset around its result as for every earlier round, if all four hold:

1. Pairs that the snapshot brings into a `dev`, `dev2` or `test` top ten without a grade are graded blind first, the same way as above.
2. On completed grades, `dev`, `dev2` and `test` nDCG@10 are each at most 0.03 below the shipped data's.
3. Accepted-project MRR over `dev` and `test` together is at most 0.01 below the shipped data's.
4. `holdout4`, read once: nDCG@10 at least 0.44 (its first look, 0.469, less 0.03), P@5 at least 0.16, and wrong@5 at most 14, the keyword ranker's. `holdout5` and `holdout6` keep their floors.

If any fails, the snapshot does not ship, the numbers go to the owner, and nothing is re-tuned to pass. That read uses `holdout4` to decide, so a new sealed set then replaces it, as its section says.

The result, on the snapshot of 2026-12-13 (`main` 07cb612 plus only the new data), with `holdout4` read once.

The first monthly snapshot was made on 2026-12-07 and was never scored. It predates the reader fixes of 2026-12-10, and it read a link to a commit on Haskell.org's emptied page as two ideas. That reading was fixed on 2026-12-13, and the snapshot was made again the same day. The decision is on that one.

Seven pairs reached a `dev`, `dev2` or `test` top ten without a grade. They were graded blind before the sealed read (three partial fits, four with no fit) and added to `completed_grades.json`.

| Condition | Limit | Result |
|---|---|---|
| 2. `dev` nDCG@10, completed grades | at least 0.786 (shipped 0.816) | 0.809 |
| 2. `dev2` nDCG@10, completed grades | at least 0.644 (shipped 0.674) | 0.671 |
| 2. `test` nDCG@10, completed grades | at least 0.816 (shipped 0.846) | 0.827 |
| 3. Accepted projects MRR, `dev` and `test` | at least 0.529 (shipped 0.539) | 0.545 |
| 4. `holdout4` nDCG@10 | at least 0.44 | 0.490 |
| 4. `holdout4` P@5 | at least 0.16 | 0.240 |
| 4. `holdout4` wrong@5 | at most 14 | 14, on the limit |
| 4. `holdout5` floors (0.54, 0.46, 6) | | 0.594, 0.460, 4: P@5 on its floor |
| 4. `holdout6` floors (0.60, 0.43, 6) | | 0.636, 0.453, 4 |

All four conditions held, so the snapshot ships. Two held with nothing to spare. `holdout4` has 14 wrong picks, as many as the keyword ranker. `holdout5` P@5 is 23 good picks in 50 places, exactly 0.46.

What it costs and what it gains:

- nDCG@10 fell a little on every open set. `test` fell most, by 0.019 of the 0.03 allowed.
- P@5 on the open sets did not fall (`test` 0.625 to 0.637, the others unchanged).
- Accepted projects' organizations sit a little higher (MRR 0.539 to 0.545).
- The sealed sets were not read on the shipped data, so there is no like-for-like comparison. Against their last documented reads, on older code and data, `holdout5` has two fewer good picks in its top fives (0.500 at round 7) and `holdout4` one more wrong pick (13 at round 7). Strong@10 is 0.833, 0.583 and 0.893 for `holdout4`, `holdout5` and `holdout6`.
- The data itself is fuller: six organizations whose pages read as empty now have ideas, and the file holds 2,118 ideas, up from 1,981.

The floors stay as they are, on purpose. The usual reset would lower `holdout5` P@5 to 0.44 and allow `holdout4` a 15th wrong pick, more than the keyword ranker has. So both now have no room: one pick the wrong way in a later snapshot fails the test. If that happens, the numbers go to the owner. The floors are not to be loosened to make a snapshot pass.

Two checks in `tests/unit/test_match_benchmark.py` changed to match the rule. `holdout4` may now tie the keyword ranker on wrong picks, but not exceed it. P@5 is compared with room for rounding, because the mean of ten shares came out 0.45999999999999996 for 0.46.

Owed after this read: a new sealed set, written before the next change is decided. This read decided on `holdout4`, which had already retired as a deciding set. It was also the second read of `holdout5` and the first of `holdout6` since their first looks. That set is `holdout7.json`, below.

## `completed_grades.json` (grades for pairs the reviewers never graded)

A reviewer grades the organizations they looked at, so an organization a better ranker or better data brings into a top ten often has no grade, and it counts as a miss. Before the 2026-10-22 refresh, only 57% of `dev2`'s top-ten entries had any grade (88% on `dev`), so a version that surfaced new organizations looked worse than it was.

`completed_grades.json` holds 174 blind grades for such pairs (`dev` 34, `dev2` 97, `test` 43), from pooling the top ten of compared versions, as TREC does. Each grader saw the persona, the reviewer's grades and notes for calibration, the official listing, and the organization's 2026 ideas page when unsure, never a ranking or which version surfaced an organization. A reviewer's own grade or wrong pick is never overridden, and the held-out sets have none.

`--grades completed` scores with them; `judged@10` (in every result) is the share of each top ten that has any grade. The documented numbers and the floors use the reviewers' grades alone. When a change brings new organizations into a top ten, grade the new pairs the same way before comparing, and add them here.

| Shipped data, round 6 | Reviewers' grades | Completed grades |
|---|---|---|
| `dev` nDCG@10, P@5, judged@10 | 0.801, 0.767, 0.88 | 0.818, 0.778, 1.00 |
| `dev2` nDCG@10, P@5, judged@10 | 0.618, 0.320, 0.57 | 0.657, 0.373, 1.00 |

## `holdout3.json` (no longer blind)

15 personas written and graded by a third reviewer who saw only the official 2026 list and the organizations' own pages: never the code, the earlier sets, or the tool's output. They cover kinds of people the other sets miss: quantum computing, browser engines, networking, cheminformatics, brain imaging, FPGA and open hardware, video codecs, Qt desktop apps, Vue or Angular with six hours a week, React Native, symbolic math, privacy and cryptography, translation and localization, someone who types almost nothing, and a career changer who knows SQL and Excel. Two have a typo on purpose, and two have no strong fit among the 2026 organizations.

It was **sealed** so that a later round of changes still had a blind test:

- Only its totals were shown. `--detail` and `--json` leave out its per-persona rows, and `all` leaves it out, so the numbers above keep their meaning.
- It was never tuned on, and the ranker's output for its personas was never read. Changes were judged on `dev` first, then these totals were read once.
- Once it had been used to choose between changes, a new sealed set replaced it: `holdout4.json`, below.

At its first look, before any change was made for it:

| `holdout3` | Keyword ranker | Current |
|---|---|---|
| nDCG@10 | 0.332 | **0.488** |
| P@5 | 0.227 | **0.320** |
| strong@10 | 0.589 | **0.667** |
| wrong@5 | **5** | 6 |

The current ranker finds more of the right organizations, but it puts one more wrong one in a top five than the keyword ranker. That is a real weakness on unseen kinds of people, and the test keeps it visible instead of hiding it.

Second look, once, after round 5 was tuned on `dev` and `dev2` and before anything else changed: nDCG@10 0.493 (from 0.488), P@5 0.320 (unchanged), strong@10 0.700 (from 0.667), wrong@5 6 (unchanged). The round carried over only a little to these people, and the wrong-pick gap remains. It was not used to choose between changes, so it stays sealed for one more round. Third and last look, after the x0.95 cost above: nDCG@10 0.484, strong@10 0.667, wrong@5 6. That reading was used to take the cost out, so `holdout3` is no longer blind; a new sealed set replaces it for later rounds.

## `holdout4.json` (sealed)

15 personas written and graded by a fifth reviewer who saw only the official 2026 list and the organizations' own pages: never the code, the earlier sets, or the tool's output. They cover GPU programming in CUDA, R packages for genomics, open hardware and circuit board tools, map routing in C++, Rust command line tools at six hours a week, package managers in Go, documentation sites, browser extensions, block coding for children, server-side Swift, LaTeX tooling, web accessibility testing, board game AI, data journalism at eight hours a week, and a newcomer who typed only "python, ml" and "anything". Two have a typo on purpose. Seven have no strong fit among the 2026 organizations, and the notes say why; for example, no 2026 ideas list has server-side Swift work.

It is **sealed**, the way `holdout3` was:

- Only its totals are ever shown. `--detail` and `--json` leave out its per-persona rows, and `all` leaves it out.
- Never tune on it, and never read the ranker's output for its personas. Judge a change on `dev` and `dev2` first, then look at these totals once.
- When it has been used to choose between changes, say so here and write a new sealed set.

At its first look, on the ranker and data in the package after `holdout3`'s last reading, before any change was made for it:

| `holdout4` | Keyword ranker | Current |
|---|---|---|
| nDCG@10 | 0.298 | **0.469** |
| P@5 | 0.120 | **0.200** |
| strong@10 | 0.656 | **0.778** |
| wrong@5 | 14 | **12** |

It is the hardest set so far: few organizations fit these people well, so P@5 is low for both rankers, and the current ranker still puts 12 organizations the reviewer called wrong into a top five.

Measured on 2026-10-21 with the data shipped then, after the fifth round of changes. Round 5 added one wrong pick on the test half (5 to 6) and improved every other number there. A later change, after a blind beginner test, cost an organization a little (x0.95) when most of its ideas need a skill the person did not list. It helped the sets it was tuned on (`dev` nDCG@10 0.804 to 0.815, `dev2` 0.623 to 0.635) and accepted-project MRR (0.510 to 0.518), but made both held-out sets worse (`holdout2`: one more wrong pick, P@5 0.500 to 0.483; `holdout3`: nDCG@10 0.493 to 0.484, strong@10 0.700 to 0.667). It did not generalize, so it was taken out; the caveat that names the missing skill stays. Before that, the third round made matching stricter so evidence never overstates (a skill no longer counts through a neighbouring skill or a subject), which cost a little on the test half (nDCG@10 0.804 to 0.790) in exchange for evidence a live reviewer could trust. `tests/unit/test_match_benchmark.py` keeps the current ranker above floors a little under these numbers and above the baseline, so the monthly evidence refresh or a code change cannot quietly make recommendations worse.

## `dev3.json` and `holdout5.json` (common beginners)

The earlier sets lean toward specialists. These 30 personas are the most common kinds of people who try GSoC:
- 7 Python and machine learning
- 5 JavaScript or TypeScript web
- 4 data science
- 3 Java
- 3 C or C++
- 2 Go or cloud
- 2 who know only HTML and CSS
- 2 who typed only a language and "open source"
- a Flutter developer and a Python web backend developer

Three have a typo and three have 5 hours a week or fewer. Most are `new` or `some`. A sixth reviewer wrote and graded them, seeing only the official 2026 list and the organizations' own pages, never the code, the other sets, or the tool's output. Common profiles fit many organizations, so each persona has 7 to 34 graded ones, and nDCG@10 is lower than on the specialist sets for the same quality of ranking.

Before anyone read them, a fixed seed split them: `random.Random(20261022)` shuffled the sorted ids, the first 20 became `dev3`, and the last 10 became `holdout5`.
- `dev3` is for tuning, so its rows can be read. It is left out of `all`.
- `holdout5` is sealed, the way `holdout4` is: only its totals are shown, nobody tunes on it, and it is read only under a rule written before the reading. Its file's sha256 at sealing was `a589aa41bd66543443fb95ead780a3fbc321b5a4d54b1779e8019a1edc836415`.

First look, on `main` after the 0.22.0 release, before any change was made for them:

| | Keyword ranker | Current |
|---|---|---|
| `dev3` nDCG@10, P@5, strong@10, wrong@5 | 0.353, 0.340, 0.347, **8** | **0.459, 0.420, 0.550**, 10 |
| `holdout5` nDCG@10, P@5, strong@10, wrong@5 | 0.476, 0.440, 0.467, 10 | **0.554, 0.480, 0.550, 5** |

On common beginners the current ranker finds more of the right organizations than the keyword ranker, but on `dev3` it puts two more wrong ones in a top five. That is the weakness these sets were added to work on.

Their floors follow the convention of the other sets: the first look less 0.01 nDCG@10 and 0.02 P@5, and one more wrong pick (`dev3` 0.44, 0.40, 11; `holdout5` 0.54, 0.46, 6).

## Round 7: a language family counts together (written up after the one read)

Reading `dev3`'s wrong picks showed organizations whose code is in a language the person does not know reaching common beginners' top fives. The check that notes this, and costs x0.95 (`OTHER_MAIN_LANGUAGE`, the main code language; not the ideas cost #288 removed), rarely fired. It took the single largest GitHub language, so TypeScript and JavaScript split an organization below the 40% cut (Accord Project: 11 TypeScript and 7 JavaScript of 33 repositories), and documentation sites in HTML could come out on top. Now a language family counts together (TypeScript, Vue and Svelte with JavaScript), and HTML and CSS are left out. The cost itself is unchanged: changing it from x0.95 to x0.6 never fixed `dev3`.

Tuned on `dev`, `dev2` and `dev3`: wrong@5 31 to 28 in total (out: Ruby, MariaDB, the D Language Foundation, Accord Project; in: Unikraft and AOSSIE, both graded 3), `dev2` nDCG@10 0.618 to 0.625, `dev3` 0.459 to 0.457, `dev` unchanged. One real cost: Jenkins, graded 3 for two web beginners, leaves their top fives, because its code is mostly Java even though some of its ideas are web work.

The rule was written before any held-out read: both arms pinned (before: main a444f90 plus only the new data; after: that plus only this change) and read once in the same run. `holdout5` and `holdout4` had to show no more wrong picks and at most 0.01 less nDCG@10, and `test` had to keep its floors.

| One read, same run | Before | After |
|---|---|---|
| `holdout5` nDCG@10, P@5, strong@10, wrong@5 | 0.554, 0.480, 0.550, 5 | **0.567, 0.500, 0.583, 4** |
| `holdout4` nDCG@10, P@5, strong@10, wrong@5 | 0.477, 0.227, 0.811, 13 | 0.479, 0.227, 0.811, 13 |
| `test` nDCG@10, P@5, strong@10, wrong@5 | 0.816, 0.600, 0.927, 7 | 0.821, 0.600, 0.927, 7 |

All held, so it ships. This was `holdout5`'s first reading after its first look, and `holdout4`'s third (after its first look and the ideas refresh decision). With three readings, `holdout4` retires as a deciding set, as `holdout3` did: it stays in the benchmark, sealed, and its floors still guard against regressions, but the next change is decided on `holdout5` and a new sealed set of specialists.

## `holdout6.json` (specialists, sealed)

15 personas in areas no earlier set covers: compilers, the Linux kernel, robotics with ROS 2, astronomy data pipelines, GIS in Python, security fuzzing, Erlang or Elixir, functional languages, audio DSP, CAD, healthcare data standards for a web developer, a PHP learning platform, formal methods, bioimage analysis, and scientific visualization. Two have a typo. A seventh reviewer wrote and graded them, seeing only the official 2026 list and the organizations' own pages, never the code, the other sets, or the tool's output. A script checked the file before it was added (names on the official list, grades, no organization both graded and a wrong pick, no dashes, links or personal details) without anyone reading the personas.

It is sealed, the way `holdout4` and `holdout5` are, and was added when `holdout4` retired as a deciding set. First look, on `main` a6aa0cb, before any change was made for it:

| `holdout6` | Keyword ranker | Current |
|---|---|---|
| nDCG@10 | 0.498 | **0.612** |
| P@5 | 0.333 | **0.453** |
| strong@10 | 0.747 | **0.827** |
| wrong@5 | 6 | **5** |

Only 56% of the current ranker's top-ten entries had any grade at that look (judged@10 0.56). The reviewer could not read the ideas pages of 8 organizations (RTEMS Project, preCICE, Metaflow, OpenAFS, Open HealthCare Network, KDE Community, ScummVM, Uramaki LAB) and left them ungraded for every persona. An ungraded organization in a top ten counts as a miss here, so when a change brings one of them, or any other ungraded organization, into a top ten, grade the new pairs blind before calling it a regression. Its floors follow the usual convention: 0.60, 0.43, 6.

## `holdout7.json` (sealed, the deciding set)

15 personas of kinds no earlier set covers. Six are common kinds of beginners: a competitive programmer who typed "algorithms", a capture the flag security student, a web3 learner who writes smart contracts, a Ruby on Rails developer, an Arduino and IoT hobbyist, and an economics student interested in game theory. Nine are specialists: hypervisors and emulators, high performance computing with MPI, software defined radio, reverse engineering and malware analysis, knowledge graphs and the semantic web, language servers and IDE tooling, numerical optimization in Julia, epidemiology and disease modelling, and email and chat software. Two have a typo on purpose, two have 6 hours a week or fewer, and three have no strong fit among the 2026 organizations. Five are `new`, eight `some` and two `experienced`.

An eighth reviewer wrote and graded them, seeing only the official 2026 list and the organizations' own pages, never the code, the other sets, the evidence data, or the tool's output. One thing to know: the reviewer's session was also shown this repository's notes for assistants and one-line summaries of past work. Those name the tool and its commands, and hold no code, personas, grades or output. The reviewer reported it and did not use them.

How it was graded:

- The reviewer was asked to grade every organization with any real fit, so each persona has 5 to 26 graded organizations.
- About 60 ideas pages were read in full. About 120 organizations were graded from the listing alone, and none of those got a 3.
- 17 ideas pages could not be read (a bot check, an error, or a page already emptied for 2027). Those organizations were graded from the listing instead of being left out, and the notes say so. Three strong fits rest on the listing for that reason: QEMU, GNU Radio and GNU Mailman.
- A script checked the file before it was added (names on the official list, grades, no organization both graded and a wrong pick, no dashes, links or personal details) without anyone reading the personas. The file's sha256 at sealing was `20172bc0cf8c61cb714f654fc2b9569c110c18cec24d3b1a5fd986ef9c25dd74`.

It is sealed, the way `holdout4`, `holdout5` and `holdout6` are: only its totals are shown, nobody tunes on it, nobody reads the ranker's output for its personas, and it is read only under a rule written before the reading.

It replaces `holdout4` and `holdout5` as the deciding set. Both of those have been read to decide a change, and both have a floor with no room left (see the 2026-12-13 result above). They stay in the benchmark, sealed, and their floors still guard against regressions, as `holdout6`'s does. The next ranking change or snapshot is decided on `holdout7`. When it has been used to choose between changes, say so here and write a new sealed set.

First look, read once on `main` 2204d67 (release 0.29.3, the snapshot of 2026-12-13), on 2026-12-14 UTC, before any change was made for it:

| `holdout7` | Keyword ranker | Current |
|---|---|---|
| nDCG@10 | 0.460 | **0.658** |
| P@5 | 0.280 | **0.427** |
| strong@10 | 0.706 | **0.861** |
| wrong@5 | 7 | **4** |

P@5 is 32 good picks in 75 top-five places. 61% of the current ranker's top-ten entries had a grade at that look (judged@10 0.61). An ungraded organization in a top ten counts as a miss, so when a change brings one into a top ten, grade the new pairs blind before calling it a regression. Its floors follow the usual convention: 0.64, 0.40, 5.

## Tried and not kept

Each was tuned on the development sets only (`dev` and `dev2`, and `dev3` once it existed) and rejected there. No sealed set and not `test` was read for any of them.

- **Ideas evidence weighted by share** ("named in 1 of 34 ideas" counting less than "1 of 3"), 2026-10-22, on the refreshed ideas data. Twelve settings (full weight from 5% to 50% of ideas, square root or linear): none helped both sets; the ones that raised `dev2` nDCG@10 added one to three wrong picks on each set.
- **Ideas evidence weights scaled** (skills ×0.6 to ×1.1, mentions ×0.4 to ×1.2): the best of 25 settings beat the current weights by about one persona. Noise.
- **Breadth counted without ideas evidence**, so a readable ideas page would not make an organization look broader: worse on both sets with the shipped and the refreshed data (`dev2` nDCG@10 on completed grades 0.673 to 0.644 with the refreshed data).
- **A cost for organizations that match no interest directly**, only through a neighbouring subject (×0.7 to ×0.95), after #291 and the refresh. The 14 pairs it newly surfaced were graded blind first. It removed one wrong pick on `dev` and up to two on `dev2`, left P@5 unchanged, and lowered nDCG@10 at every setting (`dev` 0.821 to 0.816 and `dev2` 0.662 to 0.657 on completed grades at ×0.7). It pushed out graded partial fits for broad umbrellas.
- **"Most of its ideas need X" as a ×0.95 cost**: it helped the sets it was tuned on and hurt both held-out sets, so it was taken out (#288). The caveat stays.
- **A stronger main-language cost** (×0.95 down to ×0.6) on `dev`, `dev2` and `dev3`: it never fixed `dev3`'s wrong picks, because the check rarely fired. The structural fix in round 7 replaced it, with the cost unchanged.
- **A "science field you did not name" caveat with a ×0.95 cost** on `dev`, `dev2` and `dev3`. It removed two of `dev3`'s wrong picks (ML4SCI twice) but dropped ML4SCI where `dev`'s grader rates it 3. The caveat was also wrong for about 4 of the 18 organizations it named (Catrobat as physics, Open Food Facts as climate, SymPy as physics, IOOS as biology). A caveat that overstates its evidence is not shipped.

- **The cloud concept's everyday words counted only in tags** (`monitoring`, `telemetry` and `orchestration`, and once also `cloud`), 2026-11-03, on data with the reader fixes above. Those words set the cloud concept on OpenVINO's camera and digital twin ideas. On `dev`, `dev2` and `dev3`, the first change left nDCG@10 and P@5 as they were, lowered MRR by 0.003, and added one wrong pick on `dev3`. Adding `cloud` raised nDCG@10 by up to 0.008 but cost hit@10 (0.882 to 0.874) and MRR (0.578 to 0.571). Neither was kept.

A product experiment, decided by its own rule:

- **Unlabelled small issues as starter tasks** when a person's starter list is empty, 2026-10-22.
  - **Rule:** written before any data (sha256 prefix 74304bf37f38cb90).
  - **Amendment before grading** (19:06:31Z, sha256 prefix fd82f99ccce88a51): every label was hidden, quality was graded from the issue text alone, and a separate checker opened each page only to say whether it was taken.
  - **Result:** coverage passed (13 of 18 empty lists gained a candidate). But 76% of the 34 sampled candidates were graded "no", against 27% of 15 labelled controls, and 14 candidates were already taken. Not shipped. The learning path's step to ask the mentors stays the answer for an empty list.

## Known weak spots

As of 2026-10-22, after round 7. Each was measured or seen in a blind check.

- **Wrong picks for common beginners.** `dev3` still has 8 wrong picks in its top fives, as many as the keyword ranker. Two causes remain:
  - Organizations built around a field of science (ML4SCI, QC-Devs, OpenAstronomy) reach people who asked only for a method, such as machine learning or data analysis. The graders disagree: `dev`'s grader rates ML4SCI 3 for an ML and computer vision learner, and `dev3`'s grader calls it wrong for general ML beginners.
  - Some organizations have only one active GitHub repository (Graphite, the R project), so the check that says their code is in a language you do not know cannot fire.
- **An umbrella organization whose own repositories hold no code.** The `start` demo profile (Python; science and data; 8 hours a week) gets UC OSPO first. Its GitHub owner has only its website repository and one repository with no outside merges in 180 days, because its GSoC projects live in other organizations' repositories, linked from its ideas page. `repos` then has nothing useful to show, so the next step is its ideas page. Found in an independent launch audit of 0.23.0.
- **Jenkins for web beginners.** Since round 7, Jenkins leaves two web beginners' top fives in `dev3`, because its code is mostly Java even though some of its ideas are web work.
- **A less precise top five after the ideas refresh.** `test` P@5 fell from 0.637 to 0.600 when many more ideas pages were read. Strong matches and accepted projects improved.
- **Many people get no starter issue.** In a clean run, 18 of 33 personas got none. Offering unlabelled issues instead was rejected (above).
- **Shown starter issues are often already asked for.** In a blind check, 10 of 15 starter issues `recommend` showed were judged taken: mostly an unanswered request to be assigned, and two already fixed by a merged pull request. #332 marks both cases.
- **Beginner counts and participation statements do not update monthly** until the refresh workflow has a read-only token of its own. The built-in Actions token fails the search canary, so the last values are kept.
- **Reviews by agents.** Every grade here comes from agent reviewers who saw only official listings and ideas pages, never from real beginners.
- **Noise.** The sets have 10 to 20 personas, so a difference under about 0.01 nDCG@10 or one wrong pick is within noise.

## Adding to the benchmark

- A new persona needs the same rubric and a reviewer who has not seen the code; put it in the `test` split unless you also re-tune.
- When the official list for a new year is published, the judgments need redoing for that year's organizations.
- Never add personal details. Profiles describe skills and interests, not people.
