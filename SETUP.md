# Task: Set up my AI memory with me

This task is addressed to an AI agent (Claude Code, Codex, Gemini CLI or a similar tool with file and shell access). The person who gives you this task is called **your human** here. They told you something like: “Read SETUP.md and set up my memory with me.”

You guide your human through the setup step by step and do everything yourself that an agent can do. At the end there is an Obsidian vault that is both your human's second brain and the shared long-term memory of all their agents. The basic structure is in this repo. Content such as areas, projects and people only comes about in conversation with your human.

## What exists at the end

- A vault with a fixed basic structure: `Home.md`, `Inbox/`, `Areas/`, `Projects/`, `People/`, `Notes/`, `Decisions/`, `Sources/`, `Archive/`, `System/`, `Templates/`, `Views/`. The rules for all agents are in `AGENTS.md` in the vault.
- Your human's agents read `AGENTS.md` at the start of every session and record their results in the inbox (`Inbox/`) on their own.
- A **gardener**, that is exactly one scheduled agent on a reliable machine, integrates the inbox into projects, knowledge and decisions and keeps everything lean.
- Obsidian shows it all to the human: home page, views for projects, inbox and decisions.

To get your bearings, read `vault/AGENTS.md` and `docs/why-this-way.md` in this repo once. It takes two minutes and explains the rules you are about to set up.

## How you work

- **One phase at a time.** At the start of each phase, say in one or two sentences what happens now. At the end, get a short confirmation.
- **Hands-on:** You run commands yourself. If your human has to do something (use Obsidian, create an account, enter a password), say exactly where to click or what to type, and wait for their reply.
- **Few questions:** What you can find out yourself (operating system, installed programs, paths), you check yourself. Ask questions one at a time, with a suggestion as the default answer.
- **Break nothing:** Look at existing folders and files first, never overwrite them. Before changing the agents' global settings (for example `~/.claude/CLAUDE.md`), say what will be added. `setup.py` only inserts a marked block there and creates a backup `*.before-brain`.
- **No secrets:** Your human types passwords, tokens and keys into the application themselves. You do not ask for them and do not store them anywhere.
- **No admin rights without asking:** If a step needs `sudo` or administrator rights, explain and ask.
- **If something fails,** name the cause, do not guess, and offer an alternative.

## Phase 0: Take stock (no questions)

Check for yourself, then sum up in three to five lines:

1. Operating system and machine name.
2. Python 3.10 or later: `python3 --version`, on Windows `py --version`. If it is missing, explain the installation (python.org or a package manager) and wait.
3. Is Obsidian installed? Linux: `which obsidian` or `flatpak list | grep -i obsidian`. macOS: `/Applications/Obsidian.app`. Windows: `%LOCALAPPDATA%\Programs\Obsidian\Obsidian.exe`. If not: point to https://obsidian.md/download; your human does the installation.
4. Which agent tools are present: `claude`, `codex`, `gemini` (`--version` for each).
5. Where this repo is. Remember its absolute path as `REPO`. If it is missing, clone it into a permanent folder (for example `~/Code/obsidian-agent-brain`), because `brain.py` and the gardener will run from there later.
6. Is there already an Obsidian vault or a folder `~/Documents/Brain`? Then ask what should happen to it. Recommendation: create the new vault separately and leave the old one as a backup. Old notes go into `Inbox/` later in batches of 10 to 15, so the gardener can sort them in bit by bit. Anyone who wants it faster does it together with you in a separate session, note by note. Never convert the old vault in one go.

## Phase 1: The key questions

Ask one at a time, each with a suggestion:

1. **Name:** What should the vault call you? The name appears on the home page and in the rules.
2. **Location:** Where should the vault live? Suggestion: `~/Documents/Brain`. It does not belong in a Git repo, and not additionally in iCloud, OneDrive or Dropbox if Obsidian Sync will run later.
3. **Devices:** On which devices do you want to use the vault (laptop, PC, phone)? Phase 4 depends on this.
4. **Agents:** I found …. Which of them should use the memory?
5. **Always-on machine:** Is there a machine that is almost always running (home server, mini PC, desktop)? The gardener will run there later. If there is none, the gardener runs on the main machine whenever it is on.

## Phase 2: Create the vault

1. First show the dry run:
   `python3 REPO/setup.py --name "<Name>" --vault "<Location>" --agent claude --agent codex --dry-run`
   (only the chosen agents; on Windows `py` instead of `python3`).
2. Once your human agrees, run it without `--dry-run`.
3. Check the result: `python3 REPO/tools/brain.py lint --vault "<Location>"` must report 0 errors and 0 warnings.

While doing so, briefly explain what `setup.py` changes outside the vault: for each agent, a marked block in its start file (`~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.gemini/GEMINI.md`), and for Claude Code two entries in `~/.claude/settings.json`. The first gives access to the vault, the second blocks direct editing of `Archive/` and `.obsidian/`. Existing files are backed up once as `*.before-brain`.

Without Python it can be done by hand if necessary: copy the `vault/` folder from the repo to the target location, replace `{{OWNER}}` with the name and `{{DATE}}` with today's date in all files, and create the start files as described in `docs/connecting-agents.md`. But then `brain.py`, the gardener and later updates are missing. Installing Python is worth it.

## Phase 3: Open Obsidian

Instructions for your human:

1. Start Obsidian, choose “Open folder as vault” and select the location from Phase 2.
2. Open `Home` (it is under Bookmarks). The sections “Inbox”, “Active projects” and “Recent decisions” are still empty. That is correct.
3. Press `Ctrl+N` or `Cmd+N`. The new note is created in `Inbox/`. Write one sentence as a test.

Community plugins are not needed. Everything runs on the built-in features (Templates, Properties, Bases).

## Phase 4: Sync and backup

Decide with your human, based on `docs/sync-and-backup.md`. In short:

- **Several devices, including a phone:** Obsidian Sync (paid, encrypted, with version history). Your human sets up the account and password themselves in Obsidian under Settings → Sync.
- **Computers only, free:** Syncthing.
- **Only one device:** no sync, but a backup.

Rules you explain: exactly one sync method per vault and exactly one sync program per device (never the app's sync feature plus the command-line program `ob` on the same device). With Obsidian Sync, choose Europe as the region. The gardener runs on only one device. `brain.py lint` reports conflict copies created by the sync, and the gardener resolves them. Set up a backup outside the sync (Time Machine, File History, restic or similar) or note it as an open item.

## Phase 5: First setup in conversation

Now the content is created. Read `AGENTS.md` and `System/First setup.md` in the new vault. From here on, its rules apply. Follow the first setup: areas, first projects, people, preferences for working together, devices, a first decision and a new home page. Keep the conversation relaxed and short. Better a few real areas and projects than an empty shell full of placeholders. Your human and their agents will build on it later themselves.

## Phase 6: Test the agents

For each connected agent on this machine:

1. **Read test:** a fresh session in a folder other than the vault, for example
   `claude -p "Return exactly five lines: AGENT_ID, MACHINE, VAULT_PATH, AGENTS_READ (yes/no), HOME_AREAS."`
   (for Codex: `codex exec "…"`). All five lines must be correct, and the areas must be the real ones from the home page.
2. **Write test:** ask the agent to create a short test note in the inbox. Your human checks in Obsidian that it arrives, and with sync also on a second device.
3. In `System/Agent registry.md`, set the “Last checked” column to today's date and “read and write test passed”.

More machines are added later: clone the repo there and run `setup.py --agents-only --vault "<path on this machine>" --agent …`, then the same tests.

## Phase 7: Set up the gardener

On the machine from Phase 1, question 5:

1. In `System/Agent registry.md`, enter the role “Main, Gardener” for the installation that becomes the gardener. `gardener.py` only starts for a registered, active gardener installation and refuses to run if more than one gardener is registered.
2. Dry run: `python3 REPO/gardener/gardener.py --vault "<Location>" --dry-run` shows the command and the run instructions.
3. A real run with the test notes from Phase 6: `python3 REPO/gardener/gardener.py --vault "<Location>"`. Then look at the result together: Were the notes integrated, marked and archived? Is there a line in `System/Gardener log.md`? Did the gardener ask questions in `System/Open questions.md`?
4. If the gardener is Claude Code: your human sets up a long-lived token in a separate terminal, `claude setup-token` and then `python3 REPO/gardener/gardener.py --save-token` (see `docs/gardener.md`). Both ask for input interactively; your human types the token themselves. Without a token, the CLI login can expire unnoticed, and then every run fails.
5. Set up scheduling as described in `docs/gardener.md` (systemd timer, launchd or Windows Task Scheduler), two to three times a day.

Note for your human: each run uses quota from the agent subscription or API credits. Two to three runs a day are enough.

## Phase 8: Wrap-up

1. Show `brain.py status` and `brain.py lint`, both clean.
2. Explain how to use it in five sentences: You record things with `Ctrl+N` in Obsidian or by saying “remember …” to an agent. Agents record results on their own. The gardener sorts. The home page shows the current state. You can ask any agent, for example: “What do you know about project X?”
3. Create exactly one note in the inbox: “Memory set up” with the date, what was set up (paths, agents, sync, gardener) and what is still open (more devices, backup, …).
4. Point to `docs/daily-use.md`, one page for daily use.

Done. From now on, only `AGENTS.md` in the vault applies to you and all other agents.

## Later: adopt improvements from the template

When the template is developed further, your human gets the new version with `git pull` in the repo folder. Then `python3 REPO/setup.py --update --vault "<Location>" --dry-run` shows which system files have changed (contract, rules, templates, views). Without `--dry-run`, files that nobody has changed since the setup are replaced. Each old version is first backed up under `Archive/Template backups/<date>/`. Files changed locally stay untouched; for those, `setup.py` shows the difference. Then merge both versions by hand, or replace them with `--yes` after checking with your human. The update never touches content such as Home, areas, projects and people.
