# Connecting agents

Each installation of an agent on a machine gets a **start file**. This is the instruction file that the tool loads by itself at every start. It contains three things: its own agent ID, the path to the vault and the instruction to read `AGENTS.md` at the start of every session. Nothing more belongs in it; all rules are in the vault.

`setup.py` creates the start files for Claude Code, Codex and Gemini CLI:

```bash
python3 setup.py --agents-only --vault ~/Documents/Brain --agent claude --agent codex
```

On Windows, `py` instead of `python3`. The script only inserts or replaces a block between `<!-- brain:start -->` and `<!-- brain:end -->` in the start file. An existing file is first backed up once as `*.before-brain`.

## Agent IDs

Scheme: `<tool>-<system>-<machine>`, all lowercase, for example `claude-linux-laptop`, `codex-win-desktop`, `claude-mac-macbook`. The ID belongs to the installation, not to the person.

- Never copy a start file with its ID to another machine, not even via dotfiles sync. A new machine gets a new ID.
- The ID is listed in `System/Agent registry.md` with access and role. Add it only after the read test has passed (see there).
- The same ID appears in the file name of every inbox note the agent writes. That way you can later see where a statement came from.

## The tools one by one

### Claude Code

- Start file: `~/.claude/CLAUDE.md` (Windows: `%USERPROFILE%\.claude\CLAUDE.md`).
- `setup.py` includes the contract via `@<vault>/AGENTS.md` and gives access to the vault in `~/.claude/settings.json` under `permissions.additionalDirectories`. That way Claude may read and write the vault even when it was started in another project folder.
- In addition, `setup.py` sets two deny rules (`permissions.deny`): `Edit(<vault>/Archive/**)` and `Edit(<vault>/.obsidian/**)`. Deny rules apply in every mode, even without permission prompts (`--dangerously-skip-permissions`). A file then only gets into the archive via `brain.py archive` or `brain.py move`. This protects originals from being rewritten by an agent, for example because a manipulated note tricks it into doing so.
- Claude Code has its own auto memory, local to the machine. The start file specifies: project and subject knowledge belongs in the vault; the auto memory is only for quirks of the machine and the tool. Otherwise knowledge is stuck on a single machine, and the other agents never see it.
- Safeguard: according to the documentation, Claude loads imports from its own start file without asking. In a test, however, an import in a project `CLAUDE.md` pointing to a file outside the project was ignored in non-interactive mode (`claude -p`). That is why the start file also contains the instruction to read `AGENTS.md` itself if the contract is missing from the context.
- The vault itself contains `CLAUDE.md` with `@AGENTS.md`. If Claude is started in the vault folder, it always loads the contract.

### Codex

- Start file: `~/.codex/AGENTS.md` (Codex reads it globally in every session).
- Write access to the vault from other folders: at start `codex --add-dir ~/Documents/Brain`, or permanently in `~/.codex/config.toml`:

  ```toml
  [sandbox_workspace_write]
  writable_roots = ["/home/<name>/Documents/Brain"]
  ```

- When started in the vault folder, Codex reads the vault's `AGENTS.md` by itself.

### Gemini CLI

- Start file: `~/.gemini/GEMINI.md`. The vault folder can also contain a `GEMINI.md` with the line `@AGENTS.md`.

### Other agents (Hermes, OpenCode, Cursor and similar)

Copy the block from a start file created by `setup.py` into the tool's fixed instruction or personality file, and adjust the ID and the tool name. For Hermes this is `~/.hermes/SOUL.md`. The block does not belong in a memory that the tool manages and shortens itself: Hermes limits its `MEMORY.md` to 2,200 characters and merges entries, and the agent ID can get lost in the process.

### Chat assistants without file access (Claude Desktop, ChatGPT)

There, reading and writing only work through a bridge. The simplest is the community plugin “Local REST API” for Obsidian, which comes with an MCP endpoint from version 5 on (https://github.com/coddingtonbear/obsidian-local-rest-api). It only runs while Obsidian is open, and the API key is in the plugin settings, so never in a note. Without a bridge, chat assistants are not suitable as connected agents. You then copy their results by hand as a note into `Inbox/`.

## Skills

The template comes with one skill (`System/Skills/obsidian-writing/`), plain text that is synced with the vault. More extensive Obsidian skills are available from kepano (Steph Ango, CEO of Obsidian): in Claude Code with `/plugin marketplace add kepano/obsidian-skills` and then `/plugin install obsidian@obsidian-skills`. Skills with scripts or data belong in a Git repo and are linked from there into `~/.claude/skills/` or `~/.agents/skills/`, because Obsidian Sync does not transfer scripts.

## Read test

After connecting, start a fresh session outside the vault folder and ask:

> Return exactly five lines: AGENT_ID, MACHINE, VAULT_PATH, AGENTS_READ (yes/no) and HOME_AREAS (the areas from the home page).

Non-interactively it works like this:

```bash
claude -p "Return exactly five lines: AGENT_ID, MACHINE, VAULT_PATH, AGENTS_READ (yes/no), HOME_AREAS."
codex exec "Return exactly five lines: AGENT_ID, MACHINE, VAULT_PATH, AGENTS_READ (yes/no), HOME_AREAS."
```

If all five lines are correct, update “Last checked” in `System/Agent registry.md`. `brain.py status` also shows which start files on this machine point to the vault and whether their ID is in the agent registry.

## Subagents

Many tools start subagents for subtasks. They do not write into the vault themselves. They deliver their result to the main agent, and the main agent leaves exactly one trace. That is what the contract says. When writing tasks for subagents, this sentence helps: “Read only, change nothing in the vault, report the result back to me.”
