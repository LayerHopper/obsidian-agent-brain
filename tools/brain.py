#!/usr/bin/env python3
"""brain.py: tool for an Obsidian memory that a human and AI agents share.

Commands:
  capture   create a new note in the inbox (Inbox/) without overwriting an existing one
  search    full-text search (BM25) with path, line and heading
  lint      structure check: conflict copies, oversized notes, broken links, secrets, stale inbox
  status    short overview of the inbox, sizes and conflicts
  mark      mark an inbox note as processed after integrating it (with a content hash)
  archive   move processed inbox notes that have not changed since to Archive/Inbox/YYYY/MM/
  move      move a file within the vault without overwriting anything
  offload   move dated sections of a large note word for word into a history note

Python standard library only (3.10 or later). The search index lives outside the vault in the
machine's cache folder, so that it is not synced. Nothing is deleted.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

INBOX = "Inbox"
ARCHIVE = "Archive"
SYSTEM = "System"
CANONICAL = ("Areas", "Projects", "People", "Notes", "Decisions", "Sources")
BASE_FOLDERS = set(CANONICAL) | {INBOX, ARCHIVE, SYSTEM, "Templates", "Views", "Attachments"}
ROOT_FILES = {"Home.md", "AGENTS.md", "CLAUDE.md", "GEMINI.md"}
STATUS = {
    "Projects": {"active", "maintenance", "paused", "idea", "done"},
    "Decisions": {"valid", "superseded", "rejected"},
}
UP_RECOMMENDED = ("Areas", "Projects", "Notes", "Decisions")
NEVER_INDEXED = ("Templates", "Views")
HIDDEN = (".obsidian", ".trash", ".git")
INDEX_VERSION = 2

LIMITS = {
    "home_max_kb": 6,
    "area_max_kb": 12,
    "note_max_kb": 40,
    "line_max_chars": 1500,
    "addendum_max": 5,
    "inbox_max_days": 7,
    "inbox_max_kb": 3,
    "as_of_max_days": 30,
}

# "konfliktkopie" catches conflict copies that are named in German.
CONFLICT_RE = re.compile(
    r"conflicted copy|konfliktkopie|\.sync-conflict-|\(conflict\)|conflict[-_ ]\d{6,}", re.I
)
SECRET_RES = [
    ("a private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("an OpenAI or Anthropic key", re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_\-]{24,}")),
    ("a GitHub token", re.compile(r"\b(?:ghp|gho|ghs|ghu|github_pat)_[A-Za-z0-9_]{30,}")),
    ("a Slack token", re.compile(r"\bxox[abpr]-[A-Za-z0-9-]{10,}")),
    ("an AWS key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("a seed phrase", re.compile(r"(?i)\b(?:seed ?phrase|mnemonic)\s*[:=]\s*(?:[a-z]+\s+){11,}")),
]
LABELS = "Verified|Reported|Inference|Option|TBD"
GROUPED_LABEL_RE = re.compile(rf"\((?:{LABELS})(?:\s*[/,+]\s*(?:{LABELS}))+\)")
LINK_RE = re.compile(r"(!?)\[\[([^\]\|#\^]*)(?:[#\^][^\]\|]*)?(?:\|[^\]]*)?\]\]")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
MARK_KEYS = ("processed", "processed_hash", "processed_note", "targets")
# German and English stopwords, because notes can be in any language.
STOPWORDS = set(
    "der die das und oder ein eine einer eines einem einen ist sind war wie was wer wo wann warum "
    "mit von zu zum zur im in am an auf aus bei für fuer über ueber nach vor den dem des nicht "
    "auch noch nur schon es er sie wir ich du ihr man sich hat haben wird werden kann gibt "
    "the a an and or of to in on for is are was what who how when where why with".split()
)


class BrainError(RuntimeError):
    pass


# ---------------------------------------------------------------- basics

def check_vault(path: str) -> Path:
    root = Path(path).expanduser().resolve()
    if not root.is_dir():
        raise BrainError(f"Vault not found: {root}")
    if not (root / "AGENTS.md").exists() and not (root / INBOX).is_dir():
        raise BrainError(f"{root} does not look like a brain vault (neither AGENTS.md nor Inbox/)")
    return root


def load_limits(root: Path) -> dict:
    """Limits from the frontmatter of System/Limits.md (Markdown, so that Obsidian Sync transfers them)."""
    limits = dict(LIMITS)
    file = root / SYSTEM / "Limits.md"
    if file.exists():
        fm, _ = split_frontmatter(read(file))
        for key in LIMITS:
            value = fm_value(fm, key)
            if value not in (None, ""):
                try:
                    limits[key] = int(str(value))
                except ValueError as e:
                    raise BrainError(f"{file}: {key} must be a whole number, not {value!r}") from e
    return limits


def rel(root: Path, p: Path) -> str:
    return p.relative_to(root).as_posix()


def markdown_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in HIDDEN and not d.startswith("."))
        for f in sorted(filenames):
            if f.endswith(".md"):
                yield Path(dirpath) / f


def all_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in HIDDEN and not d.startswith("."))
        for f in sorted(filenames):
            yield Path(dirpath) / f


def top(relpath: str) -> str:
    return relpath.split("/", 1)[0] if "/" in relpath else ""


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace")


def normalize(text: str) -> str:
    """Lowercase, umlauts spelled out, other accents removed (Mühlbach = Muehlbach)."""
    t = text.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        t = t.replace(a, b)
    t = unicodedata.normalize("NFKD", t)
    return "".join(c for c in t if not unicodedata.combining(c))


def slug(text: str, length: int = 60) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", normalize(text)).strip("-")
    return (s[:length].rstrip("-")) or "note"


def split_frontmatter(text: str):
    """Returns (frontmatter lines or None, rest). Only the simple ---/--- format."""
    t = text.replace("\r\n", "\n")
    if not t.startswith("---\n"):
        return None, t
    end = t.find("\n---", 3)
    while end != -1 and not (t.startswith("\n", end + 4) or end + 4 == len(t)):
        end = t.find("\n---", end + 4)
    if end == -1:
        return None, t
    head = t[4:end] if end >= 4 else ""
    return (head.split("\n") if head else []), (t[end + 5:] if t.startswith("\n", end + 4) else "")


def fm_value(fm_lines, key: str):
    """Value of a frontmatter key: string, list or None."""
    if fm_lines is None:
        return None
    for i, line in enumerate(fm_lines):
        m = re.match(rf"^{re.escape(key)}:\s*(.*)$", line)
        if not m:
            continue
        value = m.group(1).strip()
        if value:
            if value.startswith("[") and value.endswith("]"):
                return [v.strip().strip("\"'") for v in value[1:-1].split(",") if v.strip()]
            return value.strip("\"'")
        items = []
        for line2 in fm_lines[i + 1:]:
            m2 = re.match(r"^\s*-\s*(.*)$", line2)
            if not m2:
                break
            items.append(m2.group(1).strip().strip("\"'"))
        return items or ""
    return None


def without_code(text: str) -> str:
    """Blanks out code blocks and inline code; the number of lines stays the same."""
    out, in_block = [], False
    for line in text.split("\n"):
        if line.lstrip().startswith(("```", "~~~")):
            in_block = not in_block
            out.append("")
            continue
        out.append("" if in_block else re.sub(r"`[^`]*`", "", line))
    return "\n".join(out)


class LinkResolver:
    def __init__(self, root: Path):
        self.paths = set()
        self.names: dict[str, int] = {}
        for p in all_files(root):
            r = rel(root, p).lower()
            self.paths.add(r)
            if r.endswith(".md"):
                self.paths.add(r[:-3])
            name = Path(r).name
            for n in {name, name[:-3] if name.endswith(".md") else name}:
                self.names[n] = self.names.get(n, 0) + 1

    def resolves(self, target: str) -> bool:
        t = target.strip().rstrip("\\").strip().lower().lstrip("/")
        if not t:
            return True  # [[#Heading]] points to the note itself
        return t in self.paths or (t + ".md") in self.paths or Path(t).name in self.names


# ---------------------------------------------------------------- capture

def capture(root: Path, agent: str, title: str, text: str, now: dt.datetime | None = None,
            predecessor: str | None = None) -> Path:
    now = now or dt.datetime.now().astimezone()
    if not agent.strip():
        raise BrainError("--agent is missing (your own agent ID, for example claude-linux-laptop)")
    (root / INBOX).mkdir(exist_ok=True)
    base = f"{now:%Y-%m-%d}-{slug(title)}-{slug(agent, 40)}"
    head = f"captured: {now:%Y-%m-%dT%H:%M}\nagent: {agent}\n"
    if predecessor:
        head += "predecessor: " + json.dumps(Path(predecessor).stem, ensure_ascii=False) + "\n"
    content = f"---\n{head}---\n\n# {title.strip()}\n\n{text.strip()}\n"
    for n in range(1, 100):
        target = root / INBOX / (f"{base}.md" if n == 1 else f"{base}-{n}.md")
        try:
            with open(target, "x", encoding="utf-8", newline="\n") as f:
                f.write(content)
            return target
        except FileExistsError:
            continue
    raise BrainError("no free file name found in the inbox")


# ---------------------------------------------------------------- search

def cache_dir() -> Path:
    if os.environ.get("BRAIN_CACHE"):
        return Path(os.environ["BRAIN_CACHE"]).expanduser()
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "brain"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "brain"
    return Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "brain"


def split_sections(text: str, title: str, max_chars: int = 1800):
    """Sections along the headings; long sections are split at paragraph boundaries.
    Returns (start line, heading, text)."""
    lines = text.split("\n")
    chunks, buffer, start, heading = [], [], 1, title
    size, in_code = 0, False

    def flush():
        nonlocal buffer, size
        content = "\n".join(buffer).strip()
        if content:
            chunks.append((start, heading, content))
        buffer, size = [], 0

    for no, line in enumerate(lines, 1):
        if line.lstrip().startswith(("```", "~~~")):
            in_code = not in_code
        m = None if in_code else HEADING_RE.match(line)
        if m or (size > max_chars and not line.strip() and not in_code):
            flush()
            start = no
            if m:
                heading = m.group(2)
        if not buffer and not line.strip():
            start = no + 1
            continue
        buffer.append(line)
        size += len(line) + 1
    flush()
    return chunks


class Index:
    def __init__(self, root: Path):
        self.root = root
        folder = cache_dir()
        folder.mkdir(parents=True, exist_ok=True)
        key = hashlib.sha1(str(root).encode("utf-8")).hexdigest()[:12]
        self.db = sqlite3.connect(folder / f"{key}-v{INDEX_VERSION}.sqlite")
        self.db.execute("PRAGMA journal_mode=WAL")
        try:
            self.db.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5("
                "title, heading, text, pathtext, path UNINDEXED, line UNINDEXED, raw UNINDEXED, "
                "heading_raw UNINDEXED, "
                "tokenize='unicode61')"
            )
        except sqlite3.OperationalError as e:
            raise BrainError(f"SQLite without FTS5 ({sqlite3.sqlite_version}); search is not possible: {e}") from e
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS files (path TEXT PRIMARY KEY, mtime REAL, size INTEGER, hash TEXT)"
        )

    def close(self) -> None:
        self.db.close()

    def update(self) -> dict:
        known = {r[0]: r[1:] for r in self.db.execute("SELECT path, mtime, size, hash FROM files")}
        seen, new, changed = set(), 0, 0
        with self.db:
            for p in markdown_files(self.root):
                r = rel(self.root, p)
                if top(r) in NEVER_INDEXED:
                    continue
                seen.add(r)
                st = p.stat()
                old = known.get(r)
                if old and old[0] == st.st_mtime and old[1] == st.st_size:
                    continue
                data = p.read_bytes()
                h = hashlib.sha256(data).hexdigest()
                if old and old[2] == h:
                    self.db.execute("UPDATE files SET mtime=?, size=? WHERE path=?", (st.st_mtime, st.st_size, r))
                    continue
                self.db.execute("DELETE FROM chunks WHERE path=?", (r,))
                text = data.decode("utf-8", errors="replace").replace("\r\n", "\n")
                _, body = split_frontmatter(text)
                offset = text.count("\n") - body.count("\n")
                title = Path(r).stem
                for line, heading, content in split_sections(body, title):
                    self.db.execute(
                        "INSERT INTO chunks (title, heading, text, pathtext, path, line, raw, heading_raw) "
                        "VALUES (?,?,?,?,?,?,?,?)",
                        (normalize(title), normalize(heading), normalize(content),
                         normalize(r.replace("/", " ")), r, line + offset, content, heading),
                    )
                self.db.execute(
                    "INSERT OR REPLACE INTO files VALUES (?,?,?,?)", (r, st.st_mtime, st.st_size, h)
                )
                changed += 1 if old else 0
                new += 0 if old else 1
            gone = set(known) - seen
            for r in gone:
                self.db.execute("DELETE FROM chunks WHERE path=?", (r,))
                self.db.execute("DELETE FROM files WHERE path=?", (r,))
        return {"new": new, "changed": changed, "removed": len(gone)}

    def search(self, query: str, limit: int = 8, archive: bool = False):
        phrases = [normalize(p) for p in re.findall(r'"([^"]+)"', query)]
        rest = re.sub(r'"[^"]+"', " ", query)
        words = [w for w in re.findall(r"[a-z0-9]{2,}", normalize(rest)) if w not in STOPWORDS]
        parts = []
        if phrases:
            parts.append(" AND ".join('"' + p.replace('"', "") + '"' for p in phrases))
        if words:
            parts.append("(" + " OR ".join(f'"{w}"*' if len(w) >= 4 else f'"{w}"' for w in words) + ")")
        if not parts:
            raise BrainError("The search query contains no usable words")
        expression = " AND ".join(parts)
        sql = (
            "SELECT path, line, heading_raw, raw, bm25(chunks, 8.0, 4.0, 1.0, 3.0) AS s "
            "FROM chunks WHERE chunks MATCH ? ORDER BY s LIMIT ?"
        )
        hits = []
        for path, line, heading, raw, s in self.db.execute(sql, (expression, limit * 4)):
            if not archive and top(path) == ARCHIVE:
                continue
            if "Conflicted copy" in path or CONFLICT_RE.search(path):
                continue
            hits.append({"path": path, "line": int(line), "heading": heading,
                         "score": round(-s, 3), "text": raw})
            if len(hits) >= limit:
                break
        return hits


def snippet(text: str, query: str, length: int = 220) -> str:
    flat = " ".join(text.split())
    words = [w for w in re.findall(r"\w{3,}", query.lower()) if w not in STOPWORDS]
    pos = min((flat.lower().find(w) for w in words if flat.lower().find(w) >= 0), default=0)
    start = max(0, pos - 60)
    piece = flat[start:start + length]
    return ("…" if start else "") + piece + ("…" if start + length < len(flat) else "")


# ---------------------------------------------------------------- lint

def lint(root: Path) -> list[dict]:
    lim = load_limits(root)
    findings = []

    def report(level, code, path, text):
        findings.append({"level": level, "code": code, "path": path, "text": text})

    links = LinkResolver(root)
    now = dt.datetime.now().timestamp()
    archived = {}
    if (root / ARCHIVE / INBOX).is_dir():
        for p in (root / ARCHIVE / INBOX).rglob("*.md"):
            archived.setdefault(content_hash(read(p)), rel(root, p))

    for p in sorted(root.iterdir()):
        if p.name.startswith("."):
            continue
        if p.is_dir() and p.name not in BASE_FOLDERS:
            report("hint", "unknown-folder", p.name,
                   "folder is not part of the base structure: created on purpose? If not, sort its content in")
        elif p.is_file() and p.suffix == ".md" and p.name not in ROOT_FILES and not CONFLICT_RE.search(p.name):
            report("hint", "file-in-root", p.name, "note is in the vault root: move it to Inbox/ or into its folder")

    for p in all_files(root):
        r = rel(root, p)
        if CONFLICT_RE.search(p.name) and top(r) != ARCHIVE:
            report("warning", "conflict-copy", r,
                   "sync conflict copy: merge it with the original, then move it to Archive/Conflicts/")

    for p in markdown_files(root):
        r = rel(root, p)
        t = top(r)
        if t == ARCHIVE or CONFLICT_RE.search(p.name):
            continue
        text = read(p)
        size_kb = len(text.encode("utf-8")) / 1024
        fm, body = split_frontmatter(text)
        plain = without_code(text)

        for name, pattern in SECRET_RES:
            if pattern.search(text):
                report("error", "secret", r, f"looks like {name}: secrets do not belong in the vault")

        if text.startswith("---") and fm is None:
            report("warning", "frontmatter", r, "frontmatter starts with --- but does not end")

        if r == "Home.md" and size_kb > lim["home_max_kb"]:
            report("warning", "home-too-big", r,
                   f"Home has {size_kb:.0f} KB (limit {lim['home_max_kb']} KB): one line per area, details go in the projects")
        elif t == "Areas" and size_kb > lim["area_max_kb"]:
            report("warning", "area-too-big", r,
                   f"{size_kb:.0f} KB (limit {lim['area_max_kb']} KB): one status line per project, details go in the projects")
        elif t in CANONICAL and size_kb > lim["note_max_kb"]:
            report("warning", "note-too-big", r,
                   f"{size_kb:.0f} KB (limit {lim['note_max_kb']} KB): rewrite the current state at the top, offload the history")

        if t in CANONICAL or r == "Home.md":
            longest = max((len(line) for line in text.split("\n")), default=0)
            if longest > lim["line_max_chars"]:
                report("warning", "line-too-long", r,
                       f"longest line has {longest} characters: split it into paragraphs or bullet points")
            n = len(re.findall(r"(?i)\baddendum\b", body))
            if n > lim["addendum_max"]:
                report("warning", "chronicle", r,
                       f"{n}× 'addendum': rewrite the present in the Current state section, history goes in History")
            grouped = len(GROUPED_LABEL_RE.findall(plain))
            if grouped:
                report("hint", "grouped-label", r,
                       f"{grouped}× grouped label such as (Verified/Reported): use one label per statement")
        if t in STATUS and fm is not None and p.name != "README.md":
            status_value = fm_value(fm, "status")
            if isinstance(status_value, str) and status_value and status_value not in STATUS[t]:
                report("warning", "unknown-status", r,
                       f"status: {status_value} (allowed: {', '.join(sorted(STATUS[t]))})")
        if t == "Projects" and fm is not None and fm_value(fm, "status") == "active":
            as_of = fm_value(fm, "as_of")
            try:
                age_days = (dt.date.today() - dt.date.fromisoformat(str(as_of)[:10])).days if as_of else None
            except ValueError:
                age_days = None
            if age_days is not None and age_days > lim["as_of_max_days"]:
                report("hint", "stale-state", r, f"active project, current state last checked {age_days} days ago")

        if t in UP_RECOMMENDED and p.name != "README.md" and fm is not None:
            up = fm_value(fm, "up")
            if up is None or up == "":
                report("hint", "missing-up", r, "no up: (one wikilink to the topical parent note)")
            else:
                values = up if isinstance(up, list) else [up]
                targets = [m.group(2) for v in values for m in LINK_RE.finditer(v)]
                if len(targets) != 1:
                    report("warning", "invalid-up", r, "up: must contain exactly one [[wikilink]]")

        if t not in ("Templates",):
            for no, line in enumerate(plain.split("\n"), 1):
                for m in LINK_RE.finditer(line):
                    if not links.resolves(m.group(2)):
                        report("warning", "broken-link", f"{r}:{no}", f"[[{m.group(2)}]] has no target")

        if t == INBOX and p.name != "README.md" and size_kb > lim["inbox_max_kb"]:
            report("hint", "inbox-note-too-big", r,
                   f"{size_kb:.0f} KB: keep inbox notes short, logs and commands go in the repo, here only where they are")
        if t == INBOX and p.name != "README.md" and content_hash(text) in archived:
            report("warning", "reappeared", r,
                   f"content is already processed in the archive ({archived[content_hash(text)]}): do not "
                   f"integrate it again, move it to Archive/Conflicts/ instead")
        if t == INBOX and p.name != "README.md" and fm_value(fm, "processed") in (None, ""):
            age = (now - p.stat().st_mtime) / 86400
            if age > lim["inbox_max_days"]:
                report("warning", "stale-inbox", r,
                       f"unprocessed for {age:.0f} days: is the gardener running?")
    return findings


# ---------------------------------------------------------------- mark / archive

def without_mark(text: str) -> str:
    """Content without the processing fields; the basis for the content hash."""
    fm, body = split_frontmatter(text)
    if fm is None:
        return body.rstrip() + "\n"
    rest, skipping = [], False
    for line in fm:
        if re.match(rf"^({'|'.join(MARK_KEYS)}):", line):
            skipping = True
            continue
        if skipping and re.match(r"^\s*-\s", line):
            continue
        skipping = False
        rest.append(line)
    head = "---\n" + "\n".join(rest) + "\n---\n" if rest else ""
    return head + body.rstrip() + "\n"


def content_hash(text: str) -> str:
    return hashlib.sha256(without_mark(text.replace("\r\n", "\n")).encode("utf-8")).hexdigest()


def inbox_path(root: Path, path: str) -> Path:
    root = root.resolve()  # compare like with like: symlinks (/var on macOS) and short names (RUNNER~1 on Windows)
    p = (root / path).resolve() if not Path(path).is_absolute() else Path(path).resolve()
    try:
        r = rel(root, p)
    except ValueError as e:
        raise BrainError(f"{path} is not inside the vault") from e
    if top(r) != INBOX or not p.is_file():
        raise BrainError(f"{r} is not a file in the inbox ({INBOX}/)")
    return p


def mark(root: Path, path: str, targets: list[str], note: str | None, today: dt.date | None = None) -> dict:
    root = root.resolve()
    p = inbox_path(root, path)
    today = today or dt.date.today()
    text = read(p).replace("\r\n", "\n")
    base = without_mark(text)
    h = hashlib.sha256(base.encode("utf-8")).hexdigest()
    fm, body = split_frontmatter(base)
    lines = list(fm or [])
    lines.append(f"processed: {today.isoformat()}")
    lines.append(f"processed_hash: {h}")
    if note:
        lines.append("processed_note: " + json.dumps(note, ensure_ascii=False))
    if targets:
        lines.append("targets:")
        lines.extend("  - " + json.dumps(t, ensure_ascii=False) for t in targets)
    new = "---\n" + "\n".join(lines) + "\n---\n" + body.rstrip() + "\n"
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(new)
    return {"path": rel(root, p), "hash": h, "targets": targets}


def archive(root: Path, dry_run: bool = False) -> dict:
    moved, changed, still_open = [], [], []
    for p in sorted((root / INBOX).rglob("*.md")) if (root / INBOX).is_dir() else []:
        if p.name == "README.md":
            continue
        r = rel(root, p)
        text = read(p)
        fm, _ = split_frontmatter(text)
        stored = fm_value(fm, "processed_hash")
        if not stored:
            still_open.append(r)
            continue
        if stored != content_hash(text):
            changed.append(r)
            continue
        date = str(fm_value(fm, "processed") or dt.date.today().isoformat())
        m = re.match(r"(\d{4})-(\d{2})", date)
        year, month = (m.group(1), m.group(2)) if m else (f"{dt.date.today():%Y}", f"{dt.date.today():%m}")
        subpath = p.relative_to(root / INBOX).parent
        target_dir = root / ARCHIVE / "Inbox" / year / month / subpath
        target = target_dir / p.name
        n = 2
        while target.exists():
            target = target_dir / f"{p.stem}-{n}{p.suffix}"
            n += 1
        if not dry_run:
            target_dir.mkdir(parents=True, exist_ok=True)
            p.rename(target)
        moved.append({"from": r, "to": rel(root, target)})
    return {"moved": moved, "changed_since_processing": changed, "open": still_open, "dry_run": dry_run}


def move(root: Path, source: str, dest: str) -> dict:
    """Moves a file within the vault. Never overwrites, never leaves the vault."""
    root = root.resolve()
    src = (root / source).resolve()
    dst = (root / dest).resolve()
    for p in (src, dst):
        try:
            parts = p.relative_to(root).parts
        except ValueError as e:
            raise BrainError(f"{p} is not inside the vault") from e
        if not parts or parts[0] in HIDDEN or parts[0].startswith("."):
            raise BrainError(f"{p} is not an allowed location")
    if not src.is_file():
        raise BrainError(f"{source} is not a file")
    if dst.exists():
        raise BrainError(f"{dest} already exists, nothing is overwritten")
    dst.parent.mkdir(parents=True, exist_ok=True)
    src.rename(dst)
    return {"from": rel(root, src), "to": rel(root, dst)}


# These sections form the head of a note and are never offloaded, even if their heading carries a date.
HEAD_SECTIONS = ("## Current state", "## Next", "## Open", "## History", "## References", "## Summary")
DATE_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})|(\d{1,2})\.(\d{1,2})\.(\d{4})")


def heading_date(line: str) -> dt.date | None:
    """Latest date in a heading (YYYY-MM-DD or DD.MM.YYYY), otherwise None."""
    dates = []
    for m in DATE_RE.finditer(line):
        try:
            if m.group(1):
                dates.append(dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))))
            else:
                dates.append(dt.date(int(m.group(6)), int(m.group(5)), int(m.group(4))))
        except ValueError:
            continue
    return max(dates) if dates else None


def offload(root: Path, path: str, until: dt.date, yes: bool = False) -> dict:
    """Moves H2 sections with a date up to and including `until` word for word (headings one level lower)
    into `<note> - History until <until>.md` next to the note and links them in the History section.
    Without yes=True only a dry run."""
    root = root.resolve()
    p = (root / path).resolve()
    try:
        r = rel(root, p)
    except ValueError as e:
        raise BrainError(f"{path} is not inside the vault") from e
    if top(r) not in CANONICAL or not p.is_file() or p.suffix != ".md":
        raise BrainError(f"{r}: only notes in {', '.join(CANONICAL)} can be offloaded")
    raw = p.read_bytes()
    text = raw.decode("utf-8").replace("\r\n", "\n")
    lines = text.split("\n")
    starts = [i for i, line in enumerate(lines) if re.match(r"^## ", line) and not _in_code(lines, i)]
    if not starts:
        return {"moved": [], "target": None, "dry_run": not yes}
    head = lines[:starts[0]]
    sections = []
    for n, s in enumerate(starts):
        e = starts[n + 1] if n + 1 < len(starts) else len(lines)
        sections.append((lines[s], "\n".join(lines[s:e]).rstrip("\n")))
    out = [(h, b) for h, b in sections if (d := heading_date(h)) and d <= until and not h.startswith(HEAD_SECTIONS)]
    target = p.with_name(f"{p.stem} - History until {until.isoformat()}.md")
    result = {"moved": [h for h, _ in out], "target": rel(root, target), "dry_run": not yes}
    if not out or not yes:
        return result
    if target.exists():
        raise BrainError(f"{rel(root, target)} already exists, nothing is overwritten")
    lower = lambda b: "\n".join(("#" + line) if re.match(r"^#{1,5} ", line) else line for line in b.split("\n"))
    sha = hashlib.sha256(raw).hexdigest()
    target_text = (f'---\nup: "[[{Path(r).with_suffix("").as_posix()}]]"\n---\n\n'
                   f"# {p.stem}: History until {until.isoformat()}\n\n"
                   f"Historical evidence, not the current state. The sections are word for word as in `{r}`, "
                   f"only the headings are one level lower. SHA-256 of the note before offloading: `{sha}`.\n\n"
                   + "\n\n".join(lower(b) for _, b in out) + "\n")
    remaining = [(h, b) for h, b in sections if (h, b) not in out]
    link = f"- Sections up to {until.isoformat()}: [[{target.relative_to(root).with_suffix('').as_posix()}]]"
    new_parts, has_history = ["\n".join(head).rstrip("\n")], False
    for h, b in remaining:
        if h.startswith("## History") and not has_history:
            first, _, rest = b.partition("\n")
            b = first + "\n\n" + link + ("\n" + rest.lstrip("\n") if rest.strip() else "")
            has_history = True
        new_parts.append(b)
    if not has_history:
        new_parts.append("## History\n\n" + link)
    new = "\n\n".join(new_parts) + "\n"
    for _, b in out:  # check before writing: every section is in the target word for word and no longer in the note
        if lower(b) not in target_text or b in new:
            raise BrainError("Check failed, nothing written")
    with open(target, "x", encoding="utf-8", newline="\n") as f:
        f.write(target_text)
    p.write_text(new, encoding="utf-8", newline="\n")
    return result


def _in_code(lines: list, i: int) -> bool:
    return sum(1 for line in lines[:i] if line.lstrip().startswith(("```", "~~~"))) % 2 == 1


# ---------------------------------------------------------------- status

START_FILES = {"claude": ".claude/CLAUDE.md", "codex": ".codex/AGENTS.md", "gemini": ".gemini/GEMINI.md"}


def agent_registry(root: Path) -> dict:
    """Rows of the table in System/Agent registry.md: agent ID -> tool, machine, access, role."""
    file = root / SYSTEM / "Agent registry.md"
    agents = {}
    if file.exists():
        for line in read(file).split("\n"):
            cells = [c.strip().strip("`") for c in line.split("|")]
            if len(cells) > 6 and cells[1] and not cells[1].startswith(("Agent ID", "---")):
                agents[cells[1]] = {"tool": cells[2], "machine": cells[3],
                                    "access": cells[4], "role": cells[5]}
    return agents


def start_files(root: Path, home: Path | None = None) -> list[dict]:
    """Start files of the agents on this machine that point to this vault, checked against System/Agent registry.md."""
    home = home or Path.home()
    registered = {k: v["access"] for k, v in agent_registry(root).items()}
    result = []
    for tool, relpath in START_FILES.items():
        file = home / relpath
        if not file.exists():
            continue
        text = read(file)
        m_id = re.search(r"Agent ID of this installation: `([^`]+)`", text)
        m_vault = re.search(r"- Vault: `([^`]+)`", text)
        if not (m_id and m_vault):
            continue
        try:
            same = Path(m_vault.group(1)).expanduser().resolve() == root.resolve()
        except OSError:
            same = False
        if not same:
            continue
        agent_id = m_id.group(1)
        result.append({"tool": tool, "file": str(file), "agent_id": agent_id,
                       "in_registry": agent_id in registered, "access": registered.get(agent_id)})
    return result


def last_gardener_run(root: Path) -> str | None:
    """Last entry in System/Gardener log.md without the leading dash, or None."""
    log = root / SYSTEM / "Gardener log.md"
    if not log.exists():
        return None
    entries = [line for line in read(log).split("\n") if line.startswith("- ")]
    return entries[-1][2:] if entries else None


def status(root: Path) -> dict:
    folders, largest = {}, []
    for p in markdown_files(root):
        r = rel(root, p)
        t = top(r) or "(root)"
        folders[t] = folders.get(t, 0) + 1
        if top(r) != ARCHIVE:
            largest.append((p.stat().st_size, r))
    still_open, marked, oldest = 0, 0, None
    now = dt.datetime.now().timestamp()
    if (root / INBOX).is_dir():
        for p in (root / INBOX).rglob("*.md"):
            if p.name == "README.md":
                continue
            fm, _ = split_frontmatter(read(p))
            if fm_value(fm, "processed_hash"):
                marked += 1
            else:
                still_open += 1
                age = (now - p.stat().st_mtime) / 86400
                oldest = age if oldest is None else max(oldest, age)
    conflicts = [rel(root, p) for p in all_files(root)
                 if CONFLICT_RE.search(p.name) and top(rel(root, p)) != ARCHIVE]
    return {
        "vault": str(root),
        "notes_per_folder": dict(sorted(folders.items())),
        "inbox_open": still_open,
        "inbox_processed_not_archived": marked,
        "oldest_open_inbox_days": round(oldest, 1) if oldest is not None else None,
        "conflict_copies": conflicts,
        "largest_notes": [{"path": r, "kb": round(s / 1024)} for s, r in sorted(largest, reverse=True)[:5]],
        "last_gardener_run": last_gardener_run(root),
        "start_files_here": start_files(root),
    }


# ---------------------------------------------------------------- CLI

def main(argv=None) -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--vault", default=os.environ.get("BRAIN_VAULT"),
                        help="path to the vault (or the environment variable BRAIN_VAULT)")
    common.add_argument("--json", action="store_true", help="machine-readable output")
    ap = argparse.ArgumentParser(prog="brain.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)

    c = sub.add_parser("capture", parents=[common], help="create a new note in the inbox")
    c.add_argument("--agent", required=True, help="your own agent ID, for example claude-linux-laptop")
    c.add_argument("--title", required=True)
    c.add_argument("--text", help="content; without --text it is read from standard input")
    c.add_argument("--predecessor", help="file name of the inbox note that this note adds to")

    s = sub.add_parser("search", parents=[common], help="full-text search")
    s.add_argument("query")
    s.add_argument("--limit", type=int, default=8)
    s.add_argument("--archive", action="store_true", help="also search Archive/")
    s.add_argument("--full", action="store_true", help="show whole sections instead of snippets")

    li = sub.add_parser("lint", parents=[common], help="structure check")
    li.add_argument("--strict", action="store_true", help="also exit with code 1 on warnings")

    sub.add_parser("status", parents=[common], help="overview")

    m = sub.add_parser("mark", parents=[common], help="mark an inbox note as processed")
    m.add_argument("path", help="path relative to the vault, for example Inbox/2026-10-01-idea-claude.md")
    m.add_argument("--target", action="append", default=[], help="note the content was integrated into (repeatable)")
    m.add_argument("--note", help="short reason, for example why nothing was taken over")

    a = sub.add_parser("archive", parents=[common], help="archive processed inbox notes")
    a.add_argument("--dry-run", action="store_true", help="only show, move nothing")

    of = sub.add_parser("offload", parents=[common], help="move dated sections word for word into a history note")
    of.add_argument("path", help="note relative to the vault, for example Projects/x/X.md")
    of.add_argument("--until", help="latest date that is offloaded (YYYY-MM-DD); default: 14 days ago")
    of.add_argument("--yes", action="store_true", help="really move; without it only a dry run")

    mv = sub.add_parser("move", parents=[common], help="move a file within the vault (never overwrites)")
    mv.add_argument("source", help="path relative to the vault")
    mv.add_argument("dest", help="target path relative to the vault, for example Archive/Conflicts/…")

    args = ap.parse_args(argv)
    try:
        if not args.vault:
            raise BrainError("Vault unknown: pass --vault PATH or set BRAIN_VAULT")
        root = check_vault(args.vault)
        if args.command == "capture":
            text = args.text if args.text is not None else sys.stdin.read()
            target = capture(root, args.agent, args.title, text, predecessor=args.predecessor)
            result = {"created": rel(root, target)}
            print(json.dumps(result, ensure_ascii=False) if args.json else result["created"])
        elif args.command == "search":
            idx = Index(root)
            try:
                idx.update()
                hits = idx.search(args.query, args.limit, args.archive)
            finally:
                idx.close()
            if args.json:
                print(json.dumps({"hits": hits}, ensure_ascii=False, indent=1))
            elif not hits:
                print("No hits.")
            else:
                for h in hits:
                    print(f"{h['path']}:{h['line']}  ({h['heading']})")
                    print("   " + (h["text"] if args.full else snippet(h["text"], args.query)))
        elif args.command == "lint":
            findings = lint(root)
            if args.json:
                print(json.dumps({"findings": findings}, ensure_ascii=False, indent=1))
            else:
                order = {"error": 0, "warning": 1, "hint": 2}
                for f in sorted(findings, key=lambda f: (order[f["level"]], f["code"], f["path"])):
                    print(f"[{f['level']}] {f['code']}: {f['path']}: {f['text']}")
                count = {level: sum(1 for f in findings if f["level"] == level) for level in order}
                print(f"\n{count['error']} errors, {count['warning']} warnings, {count['hint']} hints")
            if any(f["level"] == "error" for f in findings):
                return 1
            if args.strict and any(f["level"] == "warning" for f in findings):
                return 1
        elif args.command == "status":
            st = status(root)
            if args.json:
                print(json.dumps(st, ensure_ascii=False, indent=1))
            else:
                print(f"Vault: {st['vault']}")
                print("Notes: " + ", ".join(f"{k} {v}" for k, v in st["notes_per_folder"].items()))
                oldest = st["oldest_open_inbox_days"]
                print(f"Inbox: {st['inbox_open']} open" + (f" (oldest {oldest} days)" if oldest is not None else "")
                      + f", {st['inbox_processed_not_archived']} processed, not yet archived")
                print(f"Conflict copies: {len(st['conflict_copies'])}")
                for k in st["conflict_copies"]:
                    print(f"  - {k}")
                print("Largest notes: " + ", ".join(f"{n['path']} ({n['kb']} KB)" for n in st["largest_notes"]))
                print(f"Last gardener run: {st['last_gardener_run'] or 'none recorded'}")
                for sf in st["start_files_here"]:
                    where = (f"in the agent registry ({sf['access']})" if sf["in_registry"]
                             else "MISSING from System/Agent registry.md")
                    print(f"Start file {sf['tool']}: {sf['agent_id']}, {where}")
        elif args.command == "mark":
            result = mark(root, args.path, args.target, args.note)
            print(json.dumps(result, ensure_ascii=False) if args.json else f"marked: {result['path']}")
        elif args.command == "offload":
            until = dt.date.fromisoformat(args.until) if args.until else dt.date.today() - dt.timedelta(days=14)
            result = offload(root, args.path, until, args.yes)
            if args.json:
                print(json.dumps(result, ensure_ascii=False, indent=1))
            else:
                word = "moved" if args.yes else "would move"
                for h in result["moved"]:
                    print(f"{word}: {h}")
                if not result["moved"]:
                    print(f"No dated sections up to {until.isoformat()} "
                          f"(head sections such as Current state or Open items always stay).")
                else:
                    print(f"{len(result['moved'])} sections to {result['target']}"
                          + ("" if args.yes else " (dry run, run with --yes to move them)"))
        elif args.command == "move":
            result = move(root, args.source, args.dest)
            print(json.dumps(result, ensure_ascii=False) if args.json else f"moved: {result['from']} -> {result['to']}")
        elif args.command == "archive":
            result = archive(root, args.dry_run)
            if args.json:
                print(json.dumps(result, ensure_ascii=False, indent=1))
            else:
                word = "would move" if args.dry_run else "moved"
                for item in result["moved"]:
                    print(f"{word}: {item['from']} -> {item['to']}")
                for path in result["changed_since_processing"]:
                    print(f"stays (changed after processing): {path}")
                print(f"{len(result['moved'])} {word}, {len(result['changed_since_processing'])} changed, "
                      f"{len(result['open'])} still open")
    except BrainError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
