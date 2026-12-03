---
date: "2026-10-02"
status: valid
up: "[[Projects/nas-backup/NAS backup]]"
---
# Backup to the NAS instead of the cloud

## Decision

On 2026-10-02, Alex decided: the nightly backup of all computers runs to the NAS in the basement. The external disk stays as a monthly second copy.

## Why

- The data stays in the house, and after the first full backup there are no running costs.
- The NAS runs around the clock anyway.

## Rejected alternatives

- Cloud backup: running costs, and the first upload would have taken days over the home internet connection.
- External disk only: plugged in too rarely, first read errors in September.

## Consequences

- A copy outside the house is still missing (listed in the project under “Open items”).
