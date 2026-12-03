# Note rules

These rules keep the memory readable for people and cheap in context for agents. Examples for every kind of note are in the template repo under `examples/`.

## Properties

The folder decides the kind of note; there is no separate type field.

| Note | Required | Optional |
|---|---|---|
| Area (`Areas/`) | `up: "[[Home]]"` | `as_of` |
| Project main note (`Projects/<name>/<Name>.md`) | `up` (an area), `status`, `as_of` | `aliases`, `repo` |
| Project subpage (`Templates/Project page.md`) | `up` (the main note or an intermediate node) | `as_of` |
| Knowledge (`Notes/`) | `up` (area, project or parent topic), `as_of` | `aliases` |
| Decision (`Decisions/`) | `date`, `status` (valid, superseded, rejected) | `up`, `superseded_by` (wikilink to the new decision) |
| Person (`People/`) | nothing | `aliases`, `up` |
| Source (`Sources/`) | `url` or where it was found | `date`, `up` |
| Inbox note (`Inbox/`) | nothing | `captured`, `agent`, `predecessor` (for an addendum); later, from the gardener, `processed`, `processed_hash`, `targets` |

- `up:` is exactly one wikilink in quotes, for example `up: "[[Areas/Work]]"`. The child points to the parent, not the other way round.
- `status:` for projects: `active` (being pursued), `maintenance` (running, being maintained), `paused` (put on hold on purpose), `idea` (not started yet), `done`. An old date alone does not pause a project.
- `as_of:` is the date of the newest evidence in the “Current state” section, not the date of the last edit.

## Structure of a project or knowledge note

```markdown
> **Summary:** what it is about, in at most three sentences.

## Current state
The present, at most about 3 KB. Replaced when there is new evidence, not added to.

## Next steps
- [ ] …

## Open items
- …

## (topic sections as needed)

## History
- YYYY-MM-DD: one sentence. (newest at the top, at most about 30 lines)

## References
- Repo, sources, related notes
```

**Replace instead of append.** Example: the current state says “Backup runs at night to the external disk.” New evidence says that it has been running to the NAS since yesterday. Then the sentence in the current state is replaced (“Backup has run to the NAS at night since Oct 12. Verified Oct 13.”) and a line is added to the history (“2026-10-12: Backup moved from the external disk to the NAS”). An extra paragraph “Addendum Oct 13: …” under the old current state is wrong.

**Offload the history.** If the note grows beyond 40 KB or the history beyond about 30 lines, older dated sections move word for word into `<Note> - History until <date>.md` in the same folder. `brain.py offload <note> --until <date>` does this: without `--yes` only a dry run, with `--yes` it moves, checks and links them in the “History” section. The history note has `up` pointing to the main note and at the top the sentence “Historical evidence, not the current state.” Never copy large blocks of text by hand; language models easily change details while doing so.

**Commands and operational details belong in the repo.** Step-by-step commands, configuration files, build and commit lists are in the documentation of the responsible repo. The note explains purpose, current state, decisions and limits, and names the repo.

## Home and areas

- `Home.md` at most 6 KB: exactly one line per area (`- [[Areas/Area]]: one sentence of current state (Mon DD)`), plus “Now” with at most five items. No evidence, no labels, no addenda. Details are in the projects.
- Area note at most 12 KB: purpose in a few sentences, one line per project with status and date, the most important knowledge notes, “Focus now” with at most five items.
- If a project has its own repo or runs in production, it gets its own project note. It is not written into a collection note.

## Links and evidence

- Wikilinks (`[[Note]]`) only for real relationships between topics. No backlinks just for symmetry, no collection pages just for the graph.
- One evidence status per statement, at the start of the line or item, with date and source: `- Verified 2026-10-01: backup test successful (source: 2026-10-01-backup-test-claude-linux-laptop)`. No grouped labels such as “(Verified/Reported)” over whole paragraphs.
- The source is the file name of the inbox note as plain text. It stays unique even when the note later moves to the archive, and it does not create a graph edge.
- External links as normal Markdown links.

## Names

- Note files are named like their title and may contain spaces and accented letters (“Website relaunch.md”).
- Project folders in lowercase with hyphens (`Projects/website-relaunch/`); the main note in them carries the project name.
- Decisions: `YYYY-MM-DD-topic.md`. Inbox notes from agents: `YYYY-MM-DD-topic-<agent-id>.md`. Humans name their inbox notes freely.
- The folder names of the base structure stay as they are, because tools and views rely on them.

## Sizes and limits

| What | Limit | Reported by `brain.py lint` as |
|---|---|---|
| `Home.md` | 6 KB | `home-too-big` |
| Area note | 12 KB | `area-too-big` |
| any other note | 40 KB (guideline 30 KB) | `note-too-big` |
| a single line or paragraph | 1,500 characters | `line-too-long` |
| “addendum” in a note | at most 5 | `chronicle` |
| unprocessed inbox note | 7 days | `stale-inbox` |
| inbox note | 3 KB (guideline 1.5 KB) | `inbox-note-too-big` (hint) |
| current state of an active project | 30 days | `stale-state` (hint) |

The limits are in [[System/Limits]] and can be adjusted there.
