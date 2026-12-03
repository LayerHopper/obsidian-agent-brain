# The gardener

The gardener is an agent that runs on a schedule in the background. It integrates the inbox into the right notes, archives what has been processed and keeps the home page and large notes lean. What exactly it does and does not do is in the vault in `System/Gardener.md`. This page is about how to start it.

## Basic rules

- **Exactly one gardener** for the whole vault, on **one** machine. Two gardeners on two devices would change the same files at the same time, and the sync then creates conflict copies. `gardener.py` checks this: it only starts if its own agent ID is listed in `System/Agent registry.md` as the active gardener and no second gardener is registered. The ID comes from the tool's start file or from `--agent-id`.
- Ideally on a machine that runs reliably: home server, mini PC, desktop. Without such a machine it also works by hand (see below).
- Two to three runs a day are enough. Each run uses quota from the agent subscription or API credits.
- The gardener only has the permissions it needs: read and write files in the vault and call `brain.py`. Other shell commands, web access and changes outside the vault are blocked in its run (`--permission-mode dontAsk` with a fixed list of allowed tools). This also protects against a manipulated note in the inbox talking it into something else.
- Its run instructions are in the repo (`gardener/run-instructions.md`), not in the vault. So it cannot rewrite them itself.
- With Claude Code it also gets deny rules: it may not edit `AGENTS.md`, its own rules under `System/`, skills, templates, views and the archive (list in `gardener/gardener.py`, `DENIED`). Background: in the vault this template comes from, a gardener agent used its skill management to write the rule “append addenda instead of rewriting” into its own instructions. That way it locked in a misbehavior, which was already making the home page grow by about 9 KB a day, instead of reporting it.
- With Codex as the gardener, this protection only exists as an instruction, because the Codex sandbox cannot block individual files. Claude Code is therefore the recommended choice for the gardener.

## A run by hand

```bash
python3 gardener/gardener.py --vault ~/Documents/Brain --dry-run   # shows the command and the instructions
python3 gardener/gardener.py --vault ~/Documents/Brain             # run with Claude Code
python3 gardener/gardener.py --vault ~/Documents/Brain --tool codex
```

Afterwards the output of the run is in `~/.cache/brain/gardener-last-run.log` (macOS `~/Library/Caches/brain/`, Windows `%LOCALAPPDATA%\brain\`). In the vault there is a line in `System/Gardener log.md`. If a gardener is already running, the second start is skipped.

If a run fails because the tool is missing, the three-hour time limit is hit, the run ends with an error code, or the gardener did not write its own log line, `gardener.py` itself writes a line with `FAILED` and the last message into the gardener log. `brain.py status` shows it as the last run, and `gardener.py` exits with a non-zero code so that the scheduler also sees the error.

Without scheduling, it is also enough to say once a week in a normal agent session: “Do a gardener run as described in `System/Gardener.md`.”

## A login that does not expire (Claude Code)

The Claude CLI login can expire, for example if only the desktop app is otherwise used on the machine. Then every run fails with `Failed to authenticate`. The fix is a long-lived token (requires a Claude subscription). It is set up once in a separate terminal, because both commands ask for input:

```bash
claude setup-token                           # log in in the browser; shows the token once
python3 gardener/gardener.py --save-token    # paste the token; the input stays hidden
```

The token is then stored in `~/.config/brain/claude-token` (Windows: `%APPDATA%\brain\claude-token`), so neither in the vault nor in the repo. `gardener.py` passes it only to its own run (`CLAUDE_CODE_OAUTH_TOKEN`); other Claude sessions keep their login. If this environment variable is already set, it takes precedence. `--dry-run` shows whether the token is used. If it expires, `FAILED` appears in the gardener log again; then repeat both commands.

## Scheduling

The examples run at 7:15, 13:15 and 19:15. Adjust the paths: `REPO` is the folder of this repo, `VAULT` is the vault.

### Linux (systemd, as a normal user)

`~/.config/systemd/user/brain-gardener.service`:

```ini
[Unit]
Description=Gardener run for the Obsidian memory

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 REPO/gardener/gardener.py --vault VAULT
TimeoutStartSec=3h
```

`~/.config/systemd/user/brain-gardener.timer`:

```ini
[Unit]
Description=Gardener three times a day

[Timer]
OnCalendar=*-*-* 07,13,19:15:00
Persistent=true

[Install]
WantedBy=timers.target
```

Enable and check:

```bash
systemctl --user daemon-reload
systemctl --user enable --now brain-gardener.timer
systemctl --user list-timers | grep brain
loginctl enable-linger "$USER"   # only needed if the gardener should also run when you are not logged in
```

Note: systemd services do not see the shell's PATH additions. If `claude` or `codex` is in `~/.local/bin`, for example, also set `Environment=PATH=%h/.local/bin:/usr/local/bin:/usr/bin` in the service.

### macOS (launchd)

`~/Library/LaunchAgents/local.brain.gardener.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>local.brain.gardener</string>
  <key>ProgramArguments</key>
  <array>
    <string>/usr/bin/python3</string>
    <string>REPO/gardener/gardener.py</string>
    <string>--vault</string>
    <string>VAULT</string>
  </array>
  <key>EnvironmentVariables</key>
  <dict><key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string></dict>
  <key>StartCalendarInterval</key>
  <array>
    <dict><key>Hour</key><integer>7</integer><key>Minute</key><integer>15</integer></dict>
    <dict><key>Hour</key><integer>13</integer><key>Minute</key><integer>15</integer></dict>
    <dict><key>Hour</key><integer>19</integer><key>Minute</key><integer>15</integer></dict>
  </array>
</dict>
</plist>
```

Load: `launchctl load ~/Library/LaunchAgents/local.brain.gardener.plist`

### Windows (Task Scheduler)

In PowerShell (as a normal user):

```powershell
$action = New-ScheduledTaskAction -Execute "py" -Argument '"REPO\gardener\gardener.py" --vault "VAULT"'
$times = @("07:15","13:15","19:15") | ForEach-Object { New-ScheduledTaskTrigger -Daily -At $_ }
Register-ScheduledTask -TaskName "Brain-Gardener" -Action $action -Trigger $times -Description "Gardener run for the Obsidian memory"
```

Check: `Get-ScheduledTask -TaskName Brain-Gardener`. Start once right away: `Start-ScheduledTask -TaskName Brain-Gardener`.

## Showing the state

`python3 tools/brain.py status --vault <path> --json` returns the state as JSON: open and old inbox notes, conflict copies, largest notes, last gardener run, start files. If you have a dashboard, you can query this every hour, for example, and show it as a tile. That way a stalled gardener gets noticed without anyone having to look into the vault.

## What to do if …

- **The gardener log shows `FAILED`:** The reason is in the line, the full output in `gardener-last-run.log`. Usually the tool is logged out (`Failed to authenticate`): for Codex run `codex login`, for Claude Code set up a token (see “A login that does not expire”). Then start a run by hand.
- **`brain.py lint` reports old inbox notes (`stale-inbox`):** The gardener is not running. Check `gardener-last-run.log` and the scheduling, and start a run by hand.
- **`lint` reports `reappeared`:** The sync has restored an inbox note that was already processed, usually because of two sync programs on one device (`docs/sync-and-backup.md`). The gardener moves it to the archive instead of integrating it a second time.
- **The gardener filed something in the wrong place:** The inbox note is in the archive under `Archive/Inbox/YYYY/MM/`; nothing is lost. Correct the target note or tell the agent what was wrong. A rule that is needed more often belongs in `System/Gardener.md`.
- **The gardener changes too much at once:** Lower the limits per run (15 inbox notes, 5 upkeep notes) in `System/Gardener.md`.
- **Another agent should become the gardener:** Move the role in `System/Agent registry.md`, turn off the old scheduling, and only then set up the new one. Never two at the same time.
