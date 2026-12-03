# Daily use

One page for the human. The agents know the rules from `AGENTS.md` in the vault.

## Capturing

- **In Obsidian:** `Ctrl+N` (Mac: `Cmd+N`). The note lands in `Inbox/`. A title and a few sentences are enough. If you like, use the “Inbox note” template (command palette → “Insert template”).
- **With an agent:** “Remember …” or just work. After larger tasks, the agents record the result in the inbox on their own.
- **On the phone:** with Obsidian Mobile and sync, the same way via “New note”.

Passwords, PINs, keys and seed phrases do not belong in it. That is what the password manager is for.

## Asking

You can ask any connected agent, for example:

- “What is the current state of project X?”
- “What did we decide about Y back then, and why?”
- “What do you know about person Z?”
- “What landed in the inbox this week?”

The agents answer from the notes and say where a statement comes from and when it dates from.

## Overview in Obsidian

- **Home** shows one line per area, plus the inbox, the active projects and the recent decisions.
- **Views/** contains tables: all projects by status, the inbox, the decisions, the people and recently changed notes.
- **System/Gardener log** shows what the gardener did most recently.

## Once a week, ten minutes

1. Read Home: Is the line for each area still right? If not, tell the agent what has changed.
2. Look at the inbox: If something has been there for more than a week, the gardener is probably not running (see `docs/gardener.md`).
3. Go through the active projects: Is something actually paused or done? Tell the agent.
4. Optional: `python3 tools/brain.py lint --vault <path>`, or ask the agent to run “lint” and explain the findings.

## Setting up something new

- **New area:** Tell the agent to create an area “…”. It uses the template and adds the area to Home.
- **New project:** “Create a project … in the area …, the goal is …”. Or just talk about it; the gardener then creates it as soon as it is clearly a project of its own.
- **New machine or new agent:** Clone the repo on the machine and run `setup.py --agents-only` (see `docs/connecting-agents.md`).
- **New rule for all agents:** Have it added to `AGENTS.md` in the vault, short and in the right place. Not in the start files of the individual tools, or the rules will drift apart.

## When something looks odd

- **A note “(Conflicted copy …)” or “sync-conflict” shows up:** The sync had two versions. The gardener merges them. If you want it done right away, tell the agent: “Resolve the conflict copy ….”
- **An agent does not know the memory:** Check the start file (`brain.py status` shows it) and do the read test from `docs/connecting-agents.md`.
- **Something is filed in the wrong place:** Nothing is lost; the inbox note is in the archive. Tell the agent where it belongs.
