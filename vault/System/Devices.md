# Devices and paths

Where the vault is on which machine and how `brain.py` is called there. Never guess paths: add new devices only after they have actually been set up.

| Machine | System | Vault path | brain.py call | Sync | Gardener |
|---|---|---|---|---|---|

Commands for `brain.py` (call it as shown in the table):

- `… search "query" --vault <path>`: matches with path, line and heading
- `… capture --vault <path> --agent <id> --title "…" --text "…"`: new inbox note
- `… status --vault <path>` and `… lint --vault <path>`: state and structure check

The search index is in the cache folder of each machine, not in the vault.
