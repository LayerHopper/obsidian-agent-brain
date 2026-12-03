---
up: "[[Areas/Tech]]"
as_of: 2026-10-12
aliases: [restic]
---
# Restic backups

> **Summary:** restic is a backup program that backs up encrypted, deduplicated and incrementally. This note records what has worked for us.

## Current state

- Verified 2026-10-12: follow-up backups take less than 5 minutes for us, because only changes are transferred.
- Reported 2026-10-03: without the repository password, a backup cannot be restored. The password is in the password manager, not in the vault.
- Inference 2026-10-12: running `restic check` once a month is enough for our amount of data.

## Open items

- How long should old snapshots be kept (forget rules)?

## History

- 2026-10-12: added first experiences after the switch

## References

- https://restic.readthedocs.io
- [[Projects/nas-backup/NAS backup]]
