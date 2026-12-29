# Keep track of your progress

A few notes help you remember what you learned and choose a next step. Start whenever useful; you do not need to finish the earlier steps first.

```bash
git-into-gsoc progress summary
```

The summary is a short checklist: the ten phases, with a check mark on the ones you finished and `(next)` on the first one you have not, then your shortlist, the repositories and issues you track, and how recent your weekly notes are. A fresh installation starts at `0/10 phases done`. It is a personal checklist, not an application status or a measure of readiness.

## Save something you want to revisit

```bash
git-into-gsoc progress shortlist_org --value "MDAnalysis"
git-into-gsoc progress track_repo --value OWNER/REPO
git-into-gsoc progress track_issue --value https://github.com/OWNER/REPO/issues/NUMBER
git-into-gsoc progress note --value "Read the setup guide. Next: run the project locally."
git-into-gsoc progress complete_phase --phase track
```

The tool saves the text you provide; it does not assign the issue to you. Re-run `git-into-gsoc issue <link>` before you start work on a tracked issue, because availability changes daily during GSoC season.

The ten phase names are `learn`, `discover`, `evaluate`, `orient`, `community`, `find_issues`, `contribute`, `iterate`, `proposal`, and `track`. [Commands by step](../journey.md) says what each one is for and when it is done. Mark a phase complete when its goal is satisfied for you; you can revisit any of them.

There is no CLI command to remove an entry or undo a completed phase. The store is local, does not sync between computers, and does not send updates to mentors. Share a useful update yourself through the community's preferred channel.

## Keep a weekly note

```bash
git-into-gsoc log --goal "Reproduce #NUMBER" --done "Built the project, found the failing test" \
  --links https://github.com/OWNER/REPO/issues/NUMBER --stuck "Fixture missing" --next "Ask in the channel"
git-into-gsoc log            # shows your recent notes
```

Each note has the structure mentors expect in progress updates: goal, what you tried or finished, links, what you learned, where you are stuck, and the next small step. To read everything later, open `progress.json` in the data directory shown by `doctor`. See [local data](../configuration.md) for backup and editing instructions.

## Ask what to do next

```bash
git-into-gsoc next
```

`next` reads the program calendar, your profile, your phases, and your shortlist, re-checks every tracked issue live (and tells you if one was claimed since you last looked), and prints the next few actions with the exact commands. Run it at the start of each session.

**Ready to keep going:** you have a weekly note habit, and `git-into-gsoc next` gives you one next step whenever you sit down.

[Command reference](../cli.md)
