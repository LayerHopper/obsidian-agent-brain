#!/usr/bin/env python3
"""gardener.py: starts an upkeep run of the gardener in the vault, with Claude Code or Codex.

  python3 gardener/gardener.py --vault ~/Documents/Brain
  python3 gardener/gardener.py --vault ~/Documents/Brain --tool codex
  python3 gardener/gardener.py --vault ~/Documents/Brain --dry-run   # only show what would run
  python3 gardener/gardener.py --save-token                          # once, after `claude setup-token`

Meant for exactly one machine that runs reliably, scheduled with systemd, launchd or
Windows Task Scheduler (see docs/gardener.md). A second run at the same time is skipped.
The output of the last run is kept in the cache folder, not in the vault. If a run fails,
gardener.py adds a line with FAILED to System/Gardener log.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import getpass
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import brain  # noqa: E402

INSTRUCTIONS = Path(__file__).resolve().parent / "run-instructions.md"
LOCK_MAX_HOURS = 4


def fill_placeholders(text: str, values: dict) -> str:
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", v)
    return text


def brain_command() -> str:
    path = REPO / "tools" / "brain.py"
    if platform.system() == "Windows":
        return f'py "{path}"'
    return f"python3 {shlex.quote(str(path))}"


def default_id(tool: str) -> str:
    """ID from the tool's local start file (written by setup.py), otherwise from the host name."""
    start_file = {"claude": ".claude/CLAUDE.md", "codex": ".codex/AGENTS.md"}.get(tool)
    if start_file and (Path.home() / start_file).exists():
        m = re.search(r"Agent ID of this installation: `([^`]+)`", (Path.home() / start_file).read_text(encoding="utf-8"))
        if m:
            return m.group(1)
    system = {"Linux": "linux", "Darwin": "mac", "Windows": "win"}.get(platform.system(), "os")
    machine = "".join(c if c.isalnum() else "-" for c in socket.gethostname().split(".")[0].lower()).strip("-")
    return f"{tool}-{system}-{machine}"


def claude_has_restricted() -> bool:
    """Newer Claude Code versions have --restricted: file tools only in the working folder, no user
    settings, shell only when named explicitly. Older versions run without it."""
    try:
        help_text = subprocess.run(["claude", "--help"], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired):
        return False
    return "--restricted" in help_text


# What the gardener may never change itself: its own rules, the template parts and the archive.
# It puts suggestions about them as a question in System/Open questions.md.
DENIED = [
    "AGENTS.md", "CLAUDE.md", "GEMINI.md",
    "System/Gardener.md", "System/Note rules.md", "System/Limits.md", "System/First setup.md",
    "System/Agent registry.md", "System/Devices.md", "System/Preferences.md", "System/Template version.md",
    "System/Skills/**", "Templates/**", "Views/**", "Archive/**", ".obsidian/**",
]


def deny_settings() -> str:
    return json.dumps({"permissions": {"deny": [f"Edit(./{p})" for p in DENIED]}}, ensure_ascii=False)


def build_command(tool: str, vault: Path, restricted: bool = False) -> list[str]:
    brain_cmd = brain_command()
    if tool == "claude":
        command = ["claude", "-p"]
        if restricted:
            command += ["--restricted", "--tools", "Read,Edit,Write,Glob,Grep,Bash"]
        return command + [
            "--permission-mode", "dontAsk",
            "--settings", deny_settings(),
            "--allowedTools", "Read", "Edit", "Write", "Glob", "Grep", f"Bash({brain_cmd}:*)",
        ]
    if tool == "codex":
        return ["codex", "exec", "--skip-git-repo-check", "-s", "workspace-write", "-C", str(vault), "-"]
    raise brain.BrainError(f"unknown tool: {tool}")


def check_gardener(vault: Path, agent_id: str) -> None:
    """Only a registered, active gardener installation may run, and there may be only one."""
    agents = brain.agent_registry(vault)
    gardeners = sorted(i for i, a in agents.items() if "gardener" in a["role"].lower() and a["access"] == "active")
    entry = agents.get(agent_id)
    if entry is None or entry["access"] != "active" or "gardener" not in entry["role"].lower():
        raise brain.BrainError(
            f"`{agent_id}` is not listed as an active gardener in System/Agent registry.md. Add it first "
            f"(access `active`, role `Main, Gardener`), then start again."
            + (f" Registered gardener: {', '.join(gardeners)}." if gardeners else ""))
    if len(gardeners) > 1:
        raise brain.BrainError(
            f"Several active gardeners are registered ({', '.join(gardeners)}). There may be only one, "
            f"otherwise two machines change the same notes and sync creates conflict copies.")


def acquire_lock(vault: Path) -> Path | None:
    folder = brain.cache_dir()
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / f"gardener-{hashlib.sha1(str(vault).encode()).hexdigest()[:12]}.lock"
    if file.exists() and time.time() - file.stat().st_mtime > LOCK_MAX_HOURS * 3600:
        file.unlink()
    try:
        fd = os.open(file, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return None
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)
    return file


def token_path() -> Path:
    """Where a long-lived token from `claude setup-token` is kept, outside the vault and the repo."""
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "brain" / "claude-token"


def save_token() -> int:
    """Asks for the token without showing it and stores it so that only the current user can read it."""
    token = getpass.getpass("Paste the token from `claude setup-token` (the input stays hidden): ").strip()
    if len(token.split()) != 1:
        print("Not a valid token, nothing saved.", file=sys.stderr)
        return 2
    target = token_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.write(token + "\n")
    os.chmod(target, 0o600)
    print(f"Saved to {target}. The gardener logs in with it from the next run on.")
    return 0


def last_message(output_log: Path) -> str:
    """Last non-empty line of the run output without the header line, usually the error message."""
    try:
        lines = output_log.read_text(encoding="utf-8", errors="replace").splitlines()[1:]
    except OSError:
        lines = []
    for line in reversed(lines):
        if line.strip():
            return line.strip()[:200]
    return "no output"


def report_failed_run(vault: Path, when: str, agent_id: str, reason: str) -> None:
    """Appends `- <time> · <agent-id> · FAILED · <reason>` to System/Gardener log.md. A failed run
    writes nothing there itself; this way it shows up in the vault and in `brain.py status`."""
    log = vault / brain.SYSTEM / "Gardener log.md"
    old = log.read_bytes() if log.exists() else b""
    line_end = "\r\n" if b"\r\n" in old else "\n"  # a file written on Windows keeps CRLF
    text = old.decode("utf-8", errors="replace").replace("\r\n", "\n").rstrip("\n") or "# Gardener log"
    gap = "\n" if text.rsplit("\n", 1)[-1].startswith("- ") else "\n\n"
    line = f"- {when} · {agent_id} · FAILED · {' '.join(reason.split())[:300]}"
    log.write_bytes((text + gap + line + "\n").replace("\n", line_end).encode("utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="gardener.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vault", default=os.environ.get("BRAIN_VAULT"), help="path to the vault")
    ap.add_argument("--tool", choices=("claude", "codex"), default="claude")
    ap.add_argument("--agent-id", help="the gardener's ID as in System/Agent registry.md (default: <tool>-<system>-<machine>)")
    ap.add_argument("--dry-run", action="store_true", help="only show the command and the run instructions")
    ap.add_argument("--save-token", action="store_true",
                    help="ask for the token from `claude setup-token` without showing it and store it for future runs")
    args = ap.parse_args(argv)
    if args.save_token:
        return save_token()
    try:
        if not args.vault:
            raise brain.BrainError("--vault is missing")
        vault = brain.check_vault(args.vault)
        agent_id = args.agent_id or default_id(args.tool)
        now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
        instructions = fill_placeholders(INSTRUCTIONS.read_text(encoding="utf-8"), {
            "VAULT": str(vault),
            "BRAIN": brain_command(),
            "AGENT_ID": agent_id,
            "NOW": now,
        })
        command = build_command(args.tool, vault,
                                restricted=args.tool == "claude" and shutil.which("claude") is not None
                                and claude_has_restricted())
        token = token_path()
        use_token = args.tool == "claude" and not os.environ.get("CLAUDE_CODE_OAUTH_TOKEN") and token.exists()
        if args.dry_run:
            print("Command: " + " ".join(shlex.quote(c) for c in command))
            if use_token:
                print(f"Login: token from {token}")
            print(f"Working folder: {vault}\n\n{instructions}")
            return 0
        check_gardener(vault, agent_id)
        if not shutil.which(command[0]):
            reason = f"{command[0]} is not on the PATH of this machine"
            report_failed_run(vault, now, agent_id, reason)
            raise brain.BrainError(reason)
        lock = acquire_lock(vault)
        if lock is None:
            print("A gardener run is already active, this one is skipped.")
            return 0
        env = dict(os.environ)
        if use_token:
            # Only for this run; other Claude sessions keep their own login.
            env["CLAUDE_CODE_OAUTH_TOKEN"] = token.read_text(encoding="utf-8").strip()
        if args.tool == "codex":
            # The Codex sandbox only allows writing in the vault and in the temp folder.
            env["BRAIN_CACHE"] = str(Path(tempfile.gettempdir()) / "brain-cache")
        output_log = brain.cache_dir() / "gardener-last-run.log"
        before = brain.last_gardener_run(vault)
        try:
            with open(output_log, "w", encoding="utf-8") as log:
                log.write(f"# Gardener run {now} · {agent_id} · {' '.join(command[:2])}\n")
                log.flush()
                result = subprocess.run(command, input=instructions, text=True, cwd=vault, env=env,
                                        stdout=log, stderr=subprocess.STDOUT, timeout=3 * 3600)
        except subprocess.TimeoutExpired:
            report_failed_run(vault, now, agent_id, "aborted after 3 hours")
            raise
        finally:
            lock.unlink(missing_ok=True)
        # A run only counts as successful once the gardener itself has written its line to the log.
        code = result.returncode
        if code != 0 or brain.last_gardener_run(vault) == before:
            cause = f"Code {code}" if code != 0 else "ended without its own log line"
            report_failed_run(vault, now, agent_id, f"{cause}: {last_message(output_log)}")
            code = code or 1
        print(f"Gardener run finished with code {code}, output: {output_log}")
        return code
    except (brain.BrainError, subprocess.TimeoutExpired) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
