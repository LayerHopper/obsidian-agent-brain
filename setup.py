#!/usr/bin/env python3
"""setup.py: creates a new Obsidian vault from this template and connects agents.

Examples:
  python3 setup.py --name Alex
      creates the vault in ~/Documents/Brain
  python3 setup.py --name Alex --vault ~/Brain --agent claude --agent codex
      creates the vault and connects Claude Code and Codex on this machine
  python3 setup.py --agents-only --vault ~/Brain --agent claude
      connects another machine or another tool to an existing vault
  python3 setup.py ... --dry-run
      only shows what would happen

On Windows, use the command py instead of python3. Nothing is overwritten: an existing
target folder that is not empty is left untouched, and in the agents' start files only
setup.py's own marked block is inserted or replaced.
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import hashlib
import json
import platform
import re
import shlex
import shutil
import socket
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
TEMPLATE = REPO / "vault"
BRAIN_PY = REPO / "tools" / "brain.py"
START, END = "<!-- brain:start -->", "<!-- brain:end -->"
# Files that belong to the template and may be updated later. Everything else belongs to the owner.
SYSTEM_FILES = ["AGENTS.md", "CLAUDE.md", "System/Note rules.md", "System/Gardener.md", "System/First setup.md",
                "System/Skills/**/*.md", "Templates/*.md", "Views/*.base", "*/README.md"]
VERSION_FILE = "System/Template version.md"

TOOLS = {
    "claude": ("Claude Code", ".claude/CLAUDE.md"),
    "codex": ("Codex", ".codex/AGENTS.md"),
    "gemini": ("Gemini CLI", ".gemini/GEMINI.md"),
}


class SetupError(RuntimeError):
    pass


def system_short() -> str:
    return {"Linux": "linux", "Darwin": "mac", "Windows": "win"}.get(platform.system(), "os")


def machine_name(wanted: str | None) -> str:
    name = wanted or socket.gethostname().split(".")[0]
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "machine"


def brain_command() -> str:
    """How agents and the gardener call brain.py."""
    if system_short() == "win":
        return f'py "{BRAIN_PY}"'
    return f"python3 {shlex.quote(str(BRAIN_PY))}"


def fill_placeholders(text: str, values: dict) -> str:
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", v)
    return text


def version() -> str:
    return (REPO / "VERSION").read_text(encoding="utf-8").strip()


def checksum(text: str) -> str:
    return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def system_files() -> list[str]:
    paths = set()
    for pattern in SYSTEM_FILES:
        for p in TEMPLATE.glob(pattern):
            if p.is_file():
                paths.add(p.relative_to(TEMPLATE).as_posix())
    return sorted(paths)


def write_version_file(vault: Path, owner: str, installed: str, checksums: dict) -> None:
    rows = "\n".join(f"| `{path}` | `{h}` |" for path, h in sorted(checksums.items()))
    text = f"""---
template: obsidian-agent-brain
version: "{version()}"
owner: "{owner}"
installed: "{installed}"
updated: "{dt.date.today().isoformat()}"
---
# Template version

`setup.py` from the template repo maintains this file. Please do not change it by hand. It records which version of the template the system files come from, so that `setup.py --update` can bring in later improvements without overwriting your own changes.

| File | Checksum at install |
|---|---|
{rows}
"""
    (vault / VERSION_FILE).write_text(text, encoding="utf-8", newline="\n")


def read_version_file(vault: Path) -> dict:
    file = vault / VERSION_FILE
    if not file.exists():
        raise SetupError(f"{file} is missing: the vault was not created with setup.py or is older than version 1.0.0")
    text = file.read_text(encoding="utf-8")
    def field(name):
        m = re.search(rf'^{name}: "?([^"\n]*)"?$', text, re.M)
        return m.group(1) if m else ""
    checksums = dict(re.findall(r"^\| `([^`]+)` \| `([0-9a-f]{64})` \|$", text, re.M))
    return {"owner": field("owner"), "installed": field("installed"), "version": field("version"),
            "checksums": checksums}


def create_vault(target: Path, values: dict, dry_run: bool, output: list) -> None:
    if target.exists() and any(target.iterdir()):
        raise SetupError(f"{target} exists and is not empty. For an existing vault, use --agents-only.")
    output.append(f"Create vault: {target}")
    if dry_run:
        return
    shutil.copytree(TEMPLATE, target, dirs_exist_ok=True)
    for p in target.rglob("*"):
        if p.is_file() and p.suffix in (".md", ".base", ".json"):
            old = p.read_text(encoding="utf-8")
            new = fill_placeholders(old, values)
            if new != old:
                p.write_text(new, encoding="utf-8", newline="\n")
    checksums = {rel: checksum((target / rel).read_text(encoding="utf-8")) for rel in system_files()}
    write_version_file(target, values["OWNER"], values["DATE"], checksums)


def pointer_text(tool: str, agent_id: str, machine: str, vault: Path, brain: str) -> str:
    contract = vault / "AGENTS.md"
    if tool == "claude" and " " not in str(contract):
        # Through the @ import, Claude Code loads the contract into its context by itself at every start.
        reading = (f"- The memory's contract is included here and applies in every session:\n\n@{contract}\n\n"
                   f"- If the contract is missing from the context above (Claude Code does not always load imports "
                   f"from outside the working folder), read `{contract}` yourself. At the start of every session "
                   f"and after every context compaction, also read `{vault / 'Home.md'}`.")
    else:
        reading = (f"- At the start of every session and after every context compaction, first read `{contract}` "
                   f"and follow the steps there.")
    local = ("\n- Project and subject knowledge belongs in the vault, not in this machine's local auto memory. "
             "Keep only quirks of the machine and the tool there.") if tool == "claude" else ""
    return f"""{START}
## Shared memory (Obsidian vault)

- Agent ID of this installation: `{agent_id}` on machine `{machine}`. Never carry this ID over to another machine.
- Vault: `{vault}`.
{reading} If the vault cannot be reached, say so and do not fill anything in from memory.
- After substantial work, record the result as a short note of your own (about 1.5 KB) in `{vault / 'Inbox'}` (rules in the contract), without waiting to be asked to save it.{local}
- Search the vault: `{brain} search "query" --vault "{vault}"`
{END}
"""


def insert_block(file: Path, block: str, dry_run: bool, output: list) -> None:
    old = file.read_text(encoding="utf-8") if file.exists() else ""
    if START in old and END in old:
        before, rest = old.split(START, 1)
        _, after = rest.split(END, 1)
        new = before + block.rstrip("\n") + after
        action = "brain block replaced"
    else:
        new = (old.rstrip("\n") + "\n\n" if old.strip() else "") + block
        action = "brain block added" if old.strip() else "start file created"
    if new == old:
        output.append(f"{file}: unchanged")
        return
    output.append(f"{file}: {action}")
    if dry_run:
        return
    file.parent.mkdir(parents=True, exist_ok=True)
    if old and not (START in old):
        backup = file.with_name(file.name + ".before-brain")
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
    file.write_text(new, encoding="utf-8", newline="\n")


def claude_permissions(home: Path, vault: Path, dry_run: bool, output: list) -> None:
    """Lets Claude Code read and write the vault from other working folders, too."""
    file = home / ".claude" / "settings.json"
    data = {}
    if file.exists():
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
        except ValueError:
            output.append(f"{file}: not valid JSON, please add the vault permission by hand")
            return
    permissions = data.setdefault("permissions", {})
    directories = permissions.setdefault("additionalDirectories", [])
    try:
        base = "~/" + vault.relative_to(home).as_posix()
    except ValueError:
        base = "//" + vault.as_posix().lstrip("/") if system_short() != "win" else None
    rules = [f"Edit({base}/{sub})" for sub in ("Archive/**", ".obsidian/**")] if base else []
    deny = permissions.setdefault("deny", [])
    missing = [r for r in rules if r not in deny]
    if str(vault) in directories and not missing:
        return
    if str(vault) not in directories:
        directories.append(str(vault))
        output.append(f"{file}: vault allowed as an additional directory")
    if missing:
        deny.extend(missing)
        output.append(f"{file}: archive and Obsidian settings protected against direct edits")
    if dry_run:
        return
    file.parent.mkdir(parents=True, exist_ok=True)
    if file.exists():
        backup = file.with_name("settings.json.before-brain")
        if not backup.exists():
            shutil.copy2(file, backup)
    file.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def insert_table_row(file: Path, header_start: str, key: str, row: str, dry_run: bool, output: list) -> None:
    """Appends a row to the first table whose header starts with header_start, if key is missing."""
    if not file.exists():
        output.append(f"{file}: missing, row not added")
        return
    lines = file.read_text(encoding="utf-8").split("\n")
    try:
        header = next(i for i, line in enumerate(lines) if line.startswith(header_start))
    except StopIteration:
        output.append(f"{file}: table not found, please add this row by hand: {row}")
        return
    end = header + 2
    while end < len(lines) and lines[end].startswith("|"):
        if lines[end].split("|")[1].strip().strip("`") == key:
            return
        end += 1
    lines.insert(end, row)
    output.append(f"{file.name}: row added for {key}")
    if not dry_run:
        file.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def connect_agents(vault: Path, tools: list, machine: str, home: Path, dry_run: bool, output: list) -> None:
    today = dt.date.today().isoformat()
    brain = brain_command()
    system = {"linux": "Linux", "mac": "macOS", "win": "Windows"}.get(system_short(), platform.system())
    insert_table_row(
        vault / "System" / "Devices.md", "| Machine |", machine,
        f"| {machine} | {system} | `{vault}` | `{brain}` | fill in | no |", dry_run, output)
    for t in tools:
        name, rel_path = TOOLS[t]
        agent_id = f"{t}-{system_short()}-{machine}"
        target = home / rel_path
        insert_block(target, pointer_text(t, agent_id, machine, vault, brain), dry_run, output)
        if t == "claude":
            claude_permissions(home, vault, dry_run, output)
        insert_table_row(
            vault / "System" / "Agent registry.md", "| Agent ID |", agent_id,
            f"| `{agent_id}` | {name} | {machine} | active | Main | {today} | set up, read test pending |",
            dry_run, output)
        if t == "codex":
            output.append(
                "Codex: if Codex works in folders other than the vault, it needs write access: "
                f'codex --add-dir "{vault}" or permanently in ~/.codex/config.toml under [sandbox_workspace_write] '
                f'writable_roots = ["{vault}"]')


def update(vault: Path, yes: bool, dry_run: bool, output: list) -> None:
    """Brings in newer system files from the template. Unchanged files are replaced, locally changed ones only
    with --yes. Every replaced version is backed up under Archive/Template backups/<date>/ first."""
    state = read_version_file(vault)
    values = {"OWNER": state["owner"], "DATE": state["installed"], "VAULT": str(vault), "BRAIN": brain_command()}
    backup = vault / "Archive" / "Template backups" / dt.date.today().isoformat()
    new_checksums = dict(state["checksums"])
    for rel in system_files():
        new = fill_placeholders((TEMPLATE / rel).read_text(encoding="utf-8"), values)
        target = vault / rel
        current = target.read_text(encoding="utf-8") if target.exists() else None
        if current is not None and checksum(current) == checksum(new):
            new_checksums[rel] = checksum(new)
            continue
        if current is None:
            kind = "new"
        elif state["checksums"].get(rel) == checksum(current):
            kind = "updated"
        elif yes:
            kind = "updated (local change backed up)"
        else:
            diff = "".join(list(difflib.unified_diff(
                current.splitlines(True), new.splitlines(True), f"Vault/{rel}", f"Template {version()}/{rel}"))[:60])
            output.append(f"{rel}: changed locally, NOT replaced. Difference from the new template:\n{diff}")
            continue
        output.append(f"{rel}: {kind}")
        if dry_run:
            continue
        if current is not None:
            (backup / rel).parent.mkdir(parents=True, exist_ok=True)
            (backup / rel).write_text(current, encoding="utf-8", newline="\n")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(new, encoding="utf-8", newline="\n")
        new_checksums[rel] = checksum(new)
    for rel in sorted(set(state["checksums"]) - set(system_files())):
        output.append(f"{rel}: no longer part of the template. Not deleted; move it to Archive/ if needed")
    if not dry_run:
        write_version_file(vault, state["owner"], state["installed"], new_checksums)
        output.append(f"{VERSION_FILE}: version {state['version'] or '?'} -> {version()}")


def main(argv=None, home: Path | None = None) -> int:
    ap = argparse.ArgumentParser(prog="setup.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vault", default=str(Path.home() / "Documents" / "Brain"), help="target folder of the vault")
    ap.add_argument("--name", help="what the owner wants to be called (for Home and the rules)")
    ap.add_argument("--agent", action="append", default=[], choices=sorted(TOOLS),
                    help="connect a tool on this machine (repeatable)")
    ap.add_argument("--machine", help="short name of this machine for the agent ID (default: host name)")
    ap.add_argument("--agents-only", action="store_true", help="use an existing vault, only connect agents")
    ap.add_argument("--update", action="store_true",
                    help="bring newer system files from the template into an existing vault")
    ap.add_argument("--yes", action="store_true", help="with --update, also replace locally changed files (with a backup)")
    ap.add_argument("--dry-run", action="store_true", help="change nothing, only show")
    args = ap.parse_args(argv)
    home = (home or Path.home()).resolve()
    vault = Path(args.vault).expanduser().resolve()
    output: list[str] = []
    try:
        if args.update:
            update(vault, args.yes, args.dry_run, output)
            print(("Dry run, nothing changed:\n" if args.dry_run else "") +
                  ("\n".join(f"- {line}" for line in output) or "- everything up to date"))
            return 0
        if args.agents_only:
            if not (vault / "AGENTS.md").exists():
                raise SetupError(f"{vault} has no AGENTS.md: is this the right vault?")
            if not args.agent:
                raise SetupError("With --agents-only, give at least one --agent")
        else:
            if not args.name:
                raise SetupError("--name is missing (for example --name Alex)")
            values = {"OWNER": args.name.strip(), "DATE": dt.date.today().isoformat(),
                      "VAULT": str(vault), "BRAIN": brain_command()}
            create_vault(vault, values, args.dry_run, output)
        machine = machine_name(args.machine)
        if args.agent and not (args.dry_run and not vault.exists()):
            connect_agents(vault, args.agent, machine, home, args.dry_run, output)
        elif args.agent:
            for t in args.agent:
                output.append(f"{home / TOOLS[t][1]}: brain block for {t}-{system_short()}-{machine}")
    except SetupError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    print(("Dry run, nothing changed:\n" if args.dry_run else "") + "\n".join(f"- {line}" for line in output))
    if not args.agents_only and not args.dry_run:
        print(f"""
Next steps:
1. Open Obsidian, choose “Open folder as vault” and select {vault}.
2. Set up sync for other devices: docs/sync-and-backup.md
3. Start an agent in the vault folder, for example: cd "{vault}" && claude
   and say: “Read AGENTS.md and do the first setup with me.”
4. Set up the gardener on the machine that is always on: docs/gardener.md""")
    return 0


if __name__ == "__main__":
    sys.exit(main())
