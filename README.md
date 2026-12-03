# obsidian-agent-brain

[![tests](https://github.com/LayerHopper/obsidian-agent-brain/actions/workflows/tests.yml/badge.svg)](https://github.com/LayerHopper/obsidian-agent-brain/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

A shared second brain in Obsidian for you and your AI agents. The agents (Claude Code, Codex, Gemini CLI and others) read the same rules at every start, record their results on their own and find each other's knowledge again. A **gardener**, a scheduled agent, files new material and keeps everything lean. You see it all in Obsidian.

![You and your agents capture into Inbox/. The scheduled gardener integrates it into one main note per topic and keeps one-line summaries in Areas and Home.](docs/images/how-it-works.svg)

## Why this exists

This template comes out of a vault that one human and about a dozen agents on five machines have used together for months. Without firm rules, it degraded fast:

- **The home page grew to 91 KB,** with a single line of 48,000 characters. It made up three quarters of what every agent read at every start, about 30,000 tokens.
- **One project note grew from about 120 to 350 KB in a week.** The current state sat at the very bottom, under dozens of addenda.
- **33 conflict copies piled up,** probably because two sync programs took turns on the same folder.
- **The gardener agent wrote a bad habit into its own instructions:** append instead of rewrite, while the home page was already growing by about 9 KB a day.

Each of these problems has a fix built in here: one contract for all agents, one writer for existing notes, hard size limits and checks that catch drift early. The full list is in [`docs/why-this-way.md`](docs/why-this-way.md).

The repo contains **only the structure**, no content. Your areas, projects and people are created during setup, in conversation with your own agent.

## Setup: one sentence to your agent

1. Get the repo into a permanent folder, for example:
   ```bash
   git clone https://github.com/LayerHopper/obsidian-agent-brain.git ~/Code/obsidian-agent-brain
   ```
   (or unpack the ZIP to that place)
2. Start your agent in the repo folder, for example `claude`, `codex` or `gemini`.
3. Say: **“Read SETUP.md and set up my memory with me.”**

The agent then guides you step by step through everything else: creating the vault, opening Obsidian, choosing a sync method, creating areas and projects in conversation, connecting and testing itself, setting up the gardener. You need Obsidian (free, https://obsidian.md), Python 3.10 or later and at least one agent with file and shell access.

## How it works

- **Capture is open to all:** Everyone writes into the inbox, without a form and without sorting.
- **One does the upkeep:** Only the gardener changes existing notes in the background. This prevents agents from overwriting each other.
- **Present, not chronicle:** Notes have a current state at the top that is replaced, not added to. History is kept short in the History section.
- **Keep it small:** Home at most 6 KB, areas 12 KB, notes 40 KB. `brain.py lint` keeps watch.
- **Evidence:** Every statement carries a status and a date (`Verified`, `Reported`, `Inference`, `Option`, `TBD`).

## What is in the repo

| Path | Contents |
|---|---|
| [`SETUP.md`](SETUP.md) | the setup task for your agent |
| [`vault/`](vault/) | the skeleton that is copied into the new vault: contract `AGENTS.md`, home page, folders, templates, views, rules |
| [`setup.py`](setup.py) | creates the vault and connects agents (`--dry-run` shows beforehand what will happen) |
| [`tools/brain.py`](tools/brain.py) | search with location, capture, structure check, archiving, word-for-word offloading of old sections; Python standard library only |
| [`gardener/`](gardener/) | starts the gardener with Claude Code or Codex; its run instructions |
| [`examples/`](examples/) | made-up example notes that show what finished notes look like |
| [`docs/`](docs/) | background: daily use, connecting agents, gardener, sync and backup, design decisions |

## Updating later

```bash
git pull                                                        # get the new version of the template
python3 setup.py --update --vault ~/Documents/Brain --dry-run   # shows what would change
python3 setup.py --update --vault ~/Documents/Brain             # applies it
```

Only system files (contract, rules, templates, views) that are unchanged since the setup are replaced. Each old version is first backed up under `Archive/Template backups/`. Your own changes stay in place; `setup.py` only shows the difference. The update never touches content. What has changed is in [`CHANGELOG.md`](CHANGELOG.md).

## Short glossary

| Term | Meaning |
|---|---|
| Vault | the Obsidian folder with all notes |
| Contract | `AGENTS.md` in the vault, the rules for all agents |
| Start file | the file an agent tool loads at every start (`~/.claude/CLAUDE.md` etc.). It names the agent ID and the vault |
| Agent ID | name of one installation, for example `claude-linux-laptop` |
| Inbox | the `Inbox/` folder |
| Gardener | the one scheduled agent that integrates the inbox and does the upkeep |
| Current state | the present-tense section of a note; it is replaced instead of added to |
| History | a note's short history, offloaded into a separate file when needed |
| Evidence status | `Verified`, `Reported`, `Inference`, `Option` or `TBD` on a statement |
| Conflict copy | a copy that the sync creates when there are two versions at the same time |

## Development

```bash
python3 -m unittest discover -s tools      # tests for brain.py, setup.py and gardener.py
python3 tools/brain.py lint --vault vault  # the template itself must be clean
```

GitHub Actions runs both on Linux, macOS and Windows with Python 3.10 and 3.13, for every push and pull request.

## License

MIT, see [`LICENSE`](LICENSE).
