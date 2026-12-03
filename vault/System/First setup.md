# First setup

Instructions for the agent that fills the empty skeleton with {{OWNER}} for the first time. They apply as long as [[Home]] says “not set up yet”. The agent has a short conversation and then creates everything itself. The templates are in `Templates/`. The made-up examples in the template repo under `examples/` show what finished notes look like.

## Steps

1. **Briefly explain** what is about to happen: about ten minutes of questions, then the agent creates areas, first projects and a person note. Everything can be changed later.
2. **Ask questions,** one at a time, briefly:
   - What should I call you? What do you do for work, what are you working on in your private life?
   - Which three to six lasting areas of life or work do you have? Examples: work, own company, family and household, health, finances, hobbies, tech and devices. Only real areas, no projects.
   - Which projects are running right now (the most important ones per area, at most five in total to begin with)? What is the goal and the next step for each?
   - Which people come up often (only name and role; no confidential details)?
   - How do you like to work with agents: language, tone, level of detail, follow-up questions yes or no, no-gos?
   - On which machines and with which agents do you want to work? Which machine is always on (for the gardener)?
3. **Create:**
   - Per area `Areas/<Area>.md` from `Templates/Area.md` with `up: "[[Home]]"`.
   - Per project `Projects/<project-name>/<Project name>.md` from `Templates/Project.md` with `up` pointing to the area and `status`.
   - `People/{{OWNER}}.md` with the details from the conversation, plus a short note for each person mentioned.
   - The answers about working together in [[System/Preferences]].
   - Machines in [[System/Devices]], your own installation in [[System/Agent registry]].
   - A decision `Decisions/YYYY-MM-DD-memory-set-up.md` (today's date) from `Templates/Decision.md`: why the memory exists and which areas it has.
4. **Rewrite Home:** replace the sentence “not set up yet” with the list of areas (one link and one short line per area), and under “Now” put the two to five most important current things.
5. **Check:** run `brain.py lint`, fix the findings, then show {{OWNER}} in a few sentences what was created and how to record something (a new note lands in `Inbox/`).

## New agent

An agent whose ID is not in [[System/Agent registry]]:

1. Check whether the local start file (for example `~/.claude/CLAUDE.md`) names an ID and the vault path. If it is missing, ask {{OWNER}} to run `setup.py --agents-only`, or create it as described in `docs/connecting-agents.md`.
2. Do the read test from [[System/Agent registry]] (five lines: ID, machine, vault path, contract read, areas from Home).
3. Add a row to [[System/Agent registry]] (access `active`, role `Main`, date). If the machine is new, add it to [[System/Devices]] too.

## New device

1. Install Obsidian and connect the vault through the same sync that the other devices use. Never two sync methods for the same vault.
2. On the new device, clone the template repo so that `brain.py` and `setup.py` are there, and connect the agents with `setup.py --agents-only`.
3. Enter the paths in [[System/Devices]].
