# Sync and backup

## Which sync?

| Situation | Recommendation | Cost (as of September 2026) |
|---|---|---|
| Several devices, including a phone (also Windows plus iPhone) | **Obsidian Sync**: end-to-end encrypted, with version history, on all platforms, including a command-line client for servers | “Standard”: $4 a month billed annually, $5 billed monthly; 1 vault, 1 GB, files up to 5 MB, one month of version history. “Plus”: $8 or $10, 10 GB, twelve months of history. Current prices: https://obsidian.md/pricing |
| Only computers and Android, no subscription | **Syncthing**: devices sync directly with each other (Android via Syncthing-Fork, iOS only via the paid app Möbius Sync) | free |
| Only Apple devices | iCloud Drive works, but on Windows Obsidian warns about duplicates | free |
| Only one device | no sync, only a backup | free |

Not recommended for live sync: OneDrive, Dropbox and Git. With many small writes, cloud folders tend to swallow changes or create copies. Git (for example via the Obsidian Git plugin) does not fit several agents writing at the same time and is considered unreliable on mobile devices. As a backup, however, Git works well (below).

For most people with a phone, Obsidian Sync “Standard” is the simplest choice.

## Rules that save trouble

1. **Exactly one sync method per vault.** Never Obsidian Sync plus a cloud folder or Syncthing on the same folder.
2. **Exactly one sync program per device.** The official Obsidian Headless (`ob`) and the sync feature of the Obsidian app must not both sync the same vault on one device. Exactly that created twelve conflict copies in one day in the vault this template grew out of.
3. **The gardener runs on only one device.** See `docs/gardener.md`.
4. **Avoid large, frequently changed notes.** Conflicts arise where several writers change the same file. That is why agents write their own inbox notes, and Home and areas stay small.
5. **Only notes belong in the vault.** By default, Obsidian Sync transfers Markdown, images, audio, video, PDF and Obsidian's own formats (Bases, Canvas), but no other file types and no folders whose names start with a dot, except `.obsidian`. Scripts and programs therefore belong in the Git repo, not in the vault.
6. **Do not sync graph settings.** With Obsidian Sync, under Settings → Sync → “Vault configuration sync”, turn off the core plugin settings if each device should keep its own graph view. Otherwise one device overwrites the colors of the others.

## Setting up Obsidian Sync

1. In Obsidian: Settings → Core plugins → “Sync” is already turned on in this template.
2. Settings → Sync → Log in, “Create new vault” (remote vault). Choose Europe as the region; it can only be changed later by creating a new remote vault. Set your own encryption password and store it in the password manager. Without this password the data is lost.
3. On every other device: install Obsidian, open an **empty** folder as a vault, log in and connect to the same remote vault.
4. Once the sync is done, compare `brain.py status` on both devices: the same number of notes per folder.

### Machines without a screen (home server for the gardener)

There, the official command-line program runs instead of the app (docs: https://obsidian.md/help/sync/headless):

```bash
npm install -g obsidian-headless          # needs Node.js
ob login                                  # once; asks for account and password
ob sync-list-remote                       # find the remote vault
ob sync-setup --path ~/Brain              # connect the folder to the remote vault (options: ob sync-setup --help)
ob sync --path ~/Brain --continuous       # keep syncing
```

As a systemd user service, `~/.config/systemd/user/obsidian-sync.service`:

```ini
[Unit]
Description=Obsidian Headless Sync
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
ExecStart=%h/.local/bin/ob sync --path %h/Brain --continuous
Restart=on-failure
RestartSec=15s
UMask=0077
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=read-only
ReadWritePaths=%h/Brain %h/.config/obsidian-headless

[Install]
WantedBy=default.target
```

Adjust the path to `ob` (`command -v ob`), then run `systemctl --user enable --now obsidian-sync` and `loginctl enable-linger "$USER"`. Do not add a line `After=default.target`: together with `WantedBy=default.target` it creates a cycle, and dependent services no longer start after the next reboot.

## Conflict copies

If the sync had two different versions of a file, it creates a copy, for example `Note (Conflicted copy laptop 202610121030).md`, with Syncthing `Note.sync-conflict-….md`. `brain.py lint` reports it as `conflict-copy`. The gardener merges it within a day: lines found only in the copy go into the original, the copy goes to `Archive/Conflicts/`. If new ones keep appearing, a device almost always has two sync methods (rules 1 and 2).

## Backup

Sync is not a backup. If a device deletes or corrupts something, the sync spreads that to all the others within seconds. Obsidian Sync's version history helps file by file, going back one month with “Standard”. So in addition:

1. **A daily, encrypted backup to another device.** This is easy with Time Machine (macOS), File History (Windows) or restic (all systems). Example with restic to a NAS or a server:

   ```bash
   restic -r sftp:nas:/backup/brain init                  # once; put the password in the password manager
   restic -r sftp:nas:/backup/brain backup ~/Documents/Brain
   restic -r sftp:nas:/backup/brain forget --keep-daily 7 --keep-weekly 4 --keep-monthly 6 --prune
   ```

   Once a month, test a restore into a **separate** folder (`restic restore latest --target /tmp/brain-test`).

2. **Never restore directly into the live vault.** Otherwise the sync spreads the old state to all devices. Always restore into a folder of its own first, then copy back individual files as needed.

3. **Optional: history of the gardener's changes with Git, without `.git` in the vault.** After every gardener run, take a snapshot into a Git directory outside the vault:

   ```bash
   git init --bare ~/brain-history.git                              # once
   git --git-dir="$HOME/brain-history.git" --work-tree="$HOME/Documents/Brain" add -A
   git --git-dir="$HOME/brain-history.git" --work-tree="$HOME/Documents/Brain" commit -qm "Snapshot $(date +%F_%H%M)"
   ```

   That way every change the gardener made can be read as a diff. Do not push this history to GitHub unencrypted: the vault contains personal data and information about other people.

## Privacy

- Every agent sends the notes it reads to its model provider. This also applies to the gardener on every run. Choose the provider deliberately.
- Confidential documents (contracts, health data, ID documents) do not belong in the vault. The note only points to the protected storage location.
- Data about customers, patients or employees from work does not belong in a private memory. Purely private notes fall under the household exemption of the GDPR (Art. 2(2)(c)); work-related data about third parties no longer does. This is a pointer, not legal advice.
- Private GitHub repos are not end-to-end encrypted. The template and code belong in the repo, never the content of the vault.
- Passwords, tokens, seed phrases: never. `brain.py lint` raises an alarm for typical key formats.
