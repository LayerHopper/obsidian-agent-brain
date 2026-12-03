---
up: "[[Areas/Household]]"
status: active
as_of: 2026-10-12
aliases: [Backup, Data backup]
repo: "github.com/alex/homeserver (folder backup/)"
---
# NAS backup

> **Summary:** All computers in the household back up encrypted to the NAS in the basement every night. Goal: no data loss, even if a device fails or is stolen.

## Current state

- Verified 2026-10-12: since Oct 12, the laptop and the desktop have backed up to the NAS with restic every night at 2 am. The first full backup was 212 GB and took 3 h 40 min (source: 2026-10-12-backup-moved-to-nas-claude-linux-laptop).
- Reported 2026-10-10: the external disk stays as a second copy and is plugged in once a month.
- The commands and schedules are in the repo under `backup/`.

## Next steps

- [ ] Test restoring a single file
- [ ] Transfer the photos from the old laptop once

## Open items

- Is an additional copy outside the house needed (cloud or at friends' place)?

## History

- 2026-10-12: switch from the external disk to the NAS completed
- 2026-10-02: decision for the NAS instead of the cloud ([[Decisions/2026-10-02-backup-to-nas]])
- Older entries: [[Projects/nas-backup/History 2026]]

## References

- [[Notes/Restic backups]]
