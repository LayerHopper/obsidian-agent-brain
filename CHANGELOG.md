# Changes

## 2.0.0 (2026-12-03)

- Everything in English: contract, rules, templates, views, tools, gardener and docs.
- Renamed to English: note properties (`as_of`, `processed`, `targets`, …), status values, system files (`System/Gardener.md`, `System/Agent registry.md`, …), lint codes and command options (`--dry-run`, `--yes`, `offload`, …).
- Vaults set up with 1.x keep working with the 1.x tools, but `setup.py --update` cannot convert them.
- The tools compare resolved paths, so they also work when the vault path goes through a symlink or a Windows short name. The tests run on Linux, macOS and Windows.

## 1.3.0 (2026-12-03)

- `gardener.py --save-token`: stores a long-lived token from `claude setup-token` outside the vault and the repo. The gardener gets it only for its own run, as `CLAUDE_CODE_OAUTH_TOKEN`, so it no longer depends on the CLI login, which can expire unnoticed. An environment variable that is already set takes precedence.
- `SETUP.md` and `docs/gardener.md` describe the setup.

## 1.2.0 (2026-12-03)

- `gardener.py` writes failed runs into `System/Gardener log.md` itself: a line with `FAILED` and the reason, if the tool is missing, the time limit is hit, the run ends with an error code, or the gardener did not write its own log line. `gardener.py` then exits with a non-zero code.
- Background: if the tool's login has expired, every run fails. Until now this was only in the log in the cache folder, and nobody noticed it in the vault.
- The tests also pass on Windows: they delete the cache folder only after the search index is closed.

## 1.1.0 (2026-09-27)

- `brain.py offload`: moves dated sections of a large note word for word into `<Note> - History until <YYYY-MM-DD>.md`, checks the result before writing and links it in the “History” section. Without `--yes` it is only a dry run. The gardener and the note rules use the command instead of copying by hand.
- Background: in the original vault, five large notes were split this way on 2026-09-27; text blocks copied by hand are the most common source of errors.

## 1.0.0 (2026-09-27)

First version, derived from a production vault with about a dozen agents on five machines, and from a review of its structure.

- Skeleton: one contract (`AGENTS.md`), a lean home page, folders with a short description, templates with a fixed head (Summary, Current state, Next steps, Open items, History), six Bases views
- `SETUP.md`: setup by your own agent, in conversation
- `setup.py`: create the vault, connect agents (Claude Code, Codex, Gemini CLI), deny rules for Claude, updates with checksums
- `tools/brain.py`: capture, BM25 search with location, structure check with limits, marking and archiving inbox notes, safe moving
- `gardener/`: gardener run with Claude Code (`--restricted`, deny rules for the contract, rules, skills, templates and archive) or Codex, only with file tools and `brain.py`; starts only as the registered, single gardener installation
- Detection of reappeared notes, inbox budget, shared list “Open questions”
- Documentation: daily use, connecting agents, gardener, sync and backup, design decisions
