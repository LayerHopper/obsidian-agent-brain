---
captured: 2026-10-12T09:41
agent: claude-linux-laptop
processed: 2026-10-12
processed_hash: 3f0c2d1e9b8a7c6d5e4f3a2b1c0d9e8f7a6b5c4d3e2f1a0b9c8d7e6f5a4b3c2d
targets:
  - "Projects/nas-backup/NAS backup.md"
  - "Notes/Restic backups.md"
---
# Backup moved to the NAS

## Result

From today, the laptop and the desktop back up to the NAS with restic every night at 2 am. The first full backup has completed.

## Evidence

- Verified 2026-10-12: `restic snapshots` shows one snapshot each for laptop and desktop from 02:00, total size 212 GB, run time 3 h 40 min.

## Open items

- Restoring a file has not been tested yet.

## Suggested target

Projects/nas-backup/NAS backup.md
