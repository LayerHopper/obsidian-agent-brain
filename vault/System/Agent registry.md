# Connected agents

Every installation of an agent (tool × machine) has its own stable ID following the pattern `<tool>-<system>-<machine>`, for example `claude-linux-laptop` or `codex-win-desktop`. The ID shows where a note comes from, not that it is true.

**Access:** `active` may read and capture, `read-only` may not write anything, `paused` is not used. **Role:** `Main` works together with {{OWNER}}. `Gardener` is the one installation that does upkeep in the background.

| Agent ID | Tool | Machine | Access | Role | Since | Last checked |
|---|---|---|---|---|---|---|

## New installation

1. Create the tool's local start file, for example with `setup.py --agents-only` from the template repo, or by hand as described in `docs/connecting-agents.md`. It names the agent ID and the vault path.
2. **Read test** in a fresh session, started outside the vault folder. The agent should return exactly these five lines:
   ```
   AGENT_ID: …
   MACHINE: …
   VAULT_PATH: …
   AGENTS_READ: yes
   HOME_AREAS: … (the areas from Home)
   ```
   If all five are right, the agent really reads the memory.
3. Only then add or update the row above, with the date in “Since” and “Last checked”.

A copy of the start file from another machine always gets a new ID. Do not delete old installations; set them to `paused` and note the reason in “Last checked”.
