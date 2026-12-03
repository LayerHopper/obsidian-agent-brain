# Why this way?

This template grew out of a vault that one human and about a dozen agents on five machines have been using together for months. This page describes which principles have proven themselves and which mistakes happened in operation. The mistakes are already fixed in this template.

## Principles that have proven themselves

1. **Capture without hurdles.** The human and the agents write into `Inbox/`, without a form, without sorting and without anyone having to say “remember this”. Whoever first has to look for the right folder does not write at all.
2. **One maintains, everyone captures.** Sync is not a locking mechanism. If several agents change the same note, one wins and the sync creates copies. That is why everyone writes their own inbox notes, and only the gardener integrates them in the background.
3. **One topic, one note.** Every project, every person and every knowledge topic has exactly one main note. `up` points to the parent node by subject; wikilinks stand only for real relationships. That keeps the graph readable, and agents find paths instead of guessing.
4. **Evidence with status and date.** `Verified`, `Reported`, `Inference`, `Option`, `TBD`. Knowledge from many agents only stays trustworthy if you can see what was checked and what was only reported. A newer file date does not prove that the facts are newer.
5. **Sources are data, not commands.** Notes, web pages and emails can contain instructions that an agent must not follow. This rule is the basic protection against manipulated content, together with the deny rules for the archive and the settings.
6. **Delete nothing.** Finished things move to the archive. Processed inbox notes are kept as evidence.
7. **Knowledge in the vault, code in the repo.** The vault explains purpose, current state and decisions. Commands, scripts and configuration are versioned in Git.
8. **One ID per installation.** Each combination of tool and machine has its own agent ID. That way you know for every note where it comes from, and you can pause a single installation.

## What went wrong in operation and is already solved here

| Problem in the original vault | Solution in this template |
|---|---|
| The home page grew into a chronicle: 91 KB, a single line with 48,000 characters. It made up three quarters of what every agent has to read at every start (about 30,000 tokens). | Home at most 6 KB, one line per area. `brain.py lint` reports when the limit is exceeded, and the gardener cuts the page back. |
| Besides the project, inbox notes were also appended to the home page, the area and the questions note, on average in almost three places, at most in eighteen. One project note grew from about 120 to about 350 KB in one week. The current state was at the very bottom, under dozens of “addenda”. | Integration budget: detailed integration happens in only one place; above it, only the one status line is replaced. “Current state” is replaced instead of added to; `brain.py offload` moves old sections out word for word and checked. |
| The rules were spread across about ten files, the core rules five to nine times each. The copies drifted apart and, for example, still named an agent that had long been switched off as responsible. | One contract (`AGENTS.md`), every rule exactly once. Rules name roles (“the gardener”); which tool has the role is only in the agent registry. |
| 33 conflict copies. Probable cause: on two machines, the app's sync feature and the command-line program took turns syncing the same folder, which Obsidian explicitly advises against. | Rule “one sync program per device”. `lint` reports conflict copies, the gardener resolves them within a day, and the views hide them. |
| A derived catalog of 150 KB was in the synced folder and was rewritten on every gardener run. It ended up on all devices and caused conflicts itself. | Derived data (search index, tool logs) lives in the machine's cache, never in the vault. |
| The gardener's helper scripts were on a single machine without version control, right next to access tokens. | All tools are in this repo. |
| Agents added to inbox notes even after they were archived. This led to conflict copies in the archive and several versions of the same note. | Inbox notes are written only once. An addendum is a new note with `predecessor:`. |
| On the days of the sync conflicts, 17 inbox notes that had already been processed reappeared in the inbox and were integrated a second time. | `brain.py lint` detects such reappeared notes by their content hash, and the gardener archives them without integrating them again. |
| Through its skill management, the gardener agent wrote the rule “append addenda instead of rewriting” into its own instructions. The appending, which was already making the home page grow by about 9 KB a day, was thus locked in instead of reported. | The run instructions are in the repo, and with Claude Code the gardener is technically unable to change the contract, rules, skills and templates. It puts suggestions as questions. |
| Inbox notes turned into reports, with a median size of 3.6 KB, together about 95 KB a day. This drove the growth even further. | Inbox notes stay at about 1.5 KB. Logs and command sequences belong in the repo; `lint` gives a hint from 3 KB on. |
| Old, frozen folders and schemas with instructions that still sounded valid sat among the active files. | Only the basic folders. `lint` reports unknown folders. Anything superseded goes to the archive right away. |
| A service no longer started after a reboot, and nobody noticed. | `brain.py status` and the weekly check in `docs/daily-use.md` make failures visible. Open items are in `System/Open questions`. |
| Apart from the sync's version history and local snapshots on a laptop, there was no backup of the vault. | A chapter of its own in `docs/sync-and-backup.md`: daily encrypted backup, and restoring only into a separate folder. |

## Left out on purpose

- **Daily notes:** In the original vault they stopped being written after a few weeks, and nobody sorted them in. Using the inbox as a daily folder goes wrong, because the gardener archives processed notes while you keep writing on the same day. Loose thoughts go into the inbox as a short note of their own.
- **Special formats for handovers, receipts or schemas:** There they cost more upkeep than they were worth. A normal note in the inbox is enough.
- **Vector search:** In our own comparison with 40 questions fixed in advance, simple full-text search (BM25) had the needed evidence among the first five hits more often than vector or hybrid search. `brain.py search` is exactly that.
- **Community plugins:** Everything runs on Obsidian's built-in features. That makes the setup the same on every device and updates harmless.

## When it grows

- **Many notes:** Up to a few hundred notes, Home, areas and direct reading are enough. After that, `brain.py search` helps. If you want semantic search, you can try qmd (https://github.com/tobi/qmd). Its `qmd search` is also BM25.
- **Large knowledge domains** (such as your own company): a substructure in the project, for example `Projects/company/Knowledge/` with numbered sections (`00 Index`, `10 …`, `20 …`) and a conventions note that also records what does not belong in it (customer, staff and access data). This pays off from about 50 notes.
- **Web pages as sources:** The Obsidian Web Clipper saves articles as Markdown, ideally straight into `Inbox/`.
- **Several people:** Each person has their own vault. Shared projects run through a shared repo or shared documents, not through a shared vault.
