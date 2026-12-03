"""Tests for brain.py. Run: python3 -m unittest discover -s tools"""
import datetime as dt
import io
import os
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import brain  # noqa: E402


def write(root: Path, path: str, text: str) -> Path:
    p = root / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


class Skeleton(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "vault"
        self.root.mkdir()
        self.cache = tempfile.TemporaryDirectory()
        os.environ["BRAIN_CACHE"] = self.cache.name
        # Clean up with addCleanup instead of tearDown: cleanups run in reverse order, so idx.close from
        # the test runs first, then the deletion. Windows cannot delete a search database that is still open.
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.cache.cleanup)
        self.addCleanup(os.environ.pop, "BRAIN_CACHE", None)
        write(self.root, "AGENTS.md", "# Contract\n")
        write(self.root, "Inbox/README.md", "# Inbox\n")
        write(self.root, "Home.md", "# Home\n\n- [[Areas/Work]]\n")
        write(self.root, "Areas/Work.md", '---\nup: "[[Home]]"\n---\n# Work\n')


class Capture(Skeleton):
    def test_creates_and_never_overwrites(self):
        now = dt.datetime(2026, 10, 1, 9, 30)
        # Mühlbach is a German place name: the file name spells the umlaut out (ü -> ue).
        a = brain.capture(self.root, "claude-linux-laptop", "Idea: Mühlbach", "Text A", now)
        b = brain.capture(self.root, "claude-linux-laptop", "Idea: Mühlbach", "Text B", now)
        self.assertEqual(a.name, "2026-10-01-idea-muehlbach-claude-linux-laptop.md")
        self.assertEqual(b.name, "2026-10-01-idea-muehlbach-claude-linux-laptop-2.md")
        self.assertIn("Text A", a.read_text(encoding="utf-8"))
        self.assertIn("agent: claude-linux-laptop", b.read_text(encoding="utf-8"))

    def test_addendum_as_new_note(self):
        a = brain.capture(self.root, "codex-win-pc", "Measurement", "first value")
        b = brain.capture(self.root, "codex-win-pc", "Measurement addendum", "second value", predecessor=a.name)
        self.assertIn(f'predecessor: "{a.stem}"', b.read_text(encoding="utf-8"))
        self.assertEqual(a.read_text(encoding="utf-8").count("value"), 1)

    def test_agent_required(self):
        with self.assertRaises(brain.BrainError):
            brain.capture(self.root, " ", "x", "y")


class Search(Skeleton):
    def test_finds_umlaut_variants_and_line(self):
        # The note spells the place name with an umlaut, the query without it.
        write(self.root, "Projects/holiday-flat/Holiday flat.md",
              "---\nup: \"[[Areas/Work]]\"\n---\n# Holiday flat\n\n## Guests\n\nThe flat at Mühlbach has three rooms.\n")
        idx = brain.Index(self.root)
        self.addCleanup(idx.close)
        idx.update()
        hits = idx.search("Muehlbach rooms")
        self.assertTrue(hits)
        self.assertEqual(hits[0]["path"], "Projects/holiday-flat/Holiday flat.md")
        self.assertEqual(hits[0]["heading"], "Guests")
        self.assertEqual(hits[0]["line"], 6)

    def test_archive_only_on_request_and_update(self):
        write(self.root, "Archive/Inbox/2026/09/old.md", "# Old\n\nQuasar measurement from September\n")
        idx = brain.Index(self.root)
        self.addCleanup(idx.close)
        idx.update()
        self.assertEqual(idx.search("Quasar"), [])
        self.assertEqual(len(idx.search("Quasar", archive=True)), 1)
        p = write(self.root, "Notes/New.md", "# New\n\nQuasar today\n")
        stat = idx.update()
        self.assertEqual(stat["new"], 1)
        self.assertEqual(idx.search("Quasar")[0]["path"], "Notes/New.md")
        p.unlink()
        self.assertEqual(idx.update()["removed"], 1)

    def test_headings_in_code_do_not_split(self):
        chunks = brain.split_sections("# A\n\n```bash\n# not a heading\necho\n```\n\n## B\n\ntext\n", "t")
        self.assertEqual([c[1] for c in chunks], ["A", "B"])


class Lint(Skeleton):
    def codes(self):
        return {f["code"] for f in brain.lint(self.root)}

    def test_clean_skeleton_is_clean(self):
        self.assertEqual([f for f in brain.lint(self.root) if f["level"] != "hint"], [])

    def test_finds_conflicts_size_links_and_secrets(self):
        write(self.root, "Notes/Plan (Conflicted copy laptop 202609201048).md", "# old\n")
        write(self.root, "Home.md", "# Home\n\n" + ("x" * 9000) + "\n")
        write(self.root, "Notes/Broken.md", '---\nup: "[[Areas/Work]]"\n---\n# B\n\n[[Does not exist]] and `[[in code]]`\n')
        write(self.root, "Notes/Secret.md", '---\nup: "[[Areas/Work]]"\n---\n# S\n\nghp_' + "a" * 36 + "\n")
        findings = brain.lint(self.root)
        codes = {f["code"] for f in findings}
        self.assertTrue({"conflict-copy", "home-too-big", "line-too-long", "broken-link", "secret"} <= codes)
        broken = [f for f in findings if f["code"] == "broken-link"]
        self.assertEqual(len(broken), 1)
        self.assertEqual(broken[0]["path"], "Notes/Broken.md:6")

    def test_up_and_chronicle(self):
        write(self.root, "Projects/p/P.md", "---\nstatus: active\n---\n# P\n" + "\nAddendum: x\n" * 6)
        write(self.root, "Notes/Two.md", '---\nup: "[[Home]] [[Areas/Work]]"\n---\n# T\n')
        codes = self.codes()
        self.assertIn("missing-up", codes)
        self.assertIn("chronicle", codes)
        self.assertIn("invalid-up", codes)

    def test_stale_inbox(self):
        p = write(self.root, "Inbox/2026-01-01-old-claude.md", "# old\n")
        old = time.time() - 30 * 86400
        os.utime(p, (old, old))
        self.assertIn("stale-inbox", self.codes())


class LintMore(Skeleton):
    def codes(self):
        return {f["code"] for f in brain.lint(self.root)}

    def test_area_grouped_label_and_stale_state(self):
        write(self.root, "Areas/Big.md", '---\nup: "[[Home]]"\n---\n# B\n' + ("- line\n" * 2000))
        write(self.root, "Notes/L.md", '---\nup: "[[Areas/Work]]"\n---\n# L\n\nParagraph (Verified/Reported/Inference)\n')
        write(self.root, "Projects/p/P.md", '---\nup: "[[Areas/Work]]"\nstatus: active\nas_of: 2020-01-01\n---\n# P\n')
        codes = self.codes()
        self.assertTrue({"area-too-big", "grouped-label", "stale-state"} <= codes)

    def test_conflict_in_archive_is_resolved(self):
        write(self.root, "Archive/Conflicts/Plan (Conflicted copy x 202609201048).md", "# old\n")
        self.assertNotIn("conflict-copy", self.codes())
        self.assertEqual(brain.status(self.root)["conflict_copies"], [])


class Move(Skeleton):
    def test_moves_without_overwriting_and_only_inside_the_vault(self):
        write(self.root, "Notes/K (Conflicted copy x 1).md", "# k\n")
        e = brain.move(self.root, "Notes/K (Conflicted copy x 1).md", "Archive/Conflicts/Notes/K (Conflicted copy x 1).md")
        self.assertTrue((self.root / e["to"]).exists())
        write(self.root, "Notes/A.md", "# a\n")
        write(self.root, "Notes/B.md", "# b\n")
        with self.assertRaises(brain.BrainError):
            brain.move(self.root, "Notes/A.md", "Notes/B.md")
        with self.assertRaises(brain.BrainError):
            brain.move(self.root, "Notes/A.md", "../outside.md")
        with self.assertRaises(brain.BrainError):
            brain.move(self.root, "Notes/A.md", ".obsidian/A.md")


class Offload(Skeleton):
    def note(self):
        return write(self.root, "Projects/p/P.md",
                     '---\nup: "[[Areas/Work]]"\nstatus: active\n---\n# P\n\n## Current state\n\nAll good now.\n\n'
                     "## Measurement — 2026-09-01\n\nOld A\n\n## Addendum 05.09.2026\n\nOld B\n```\n## not a section 01.01.2020\n```\n\n"
                     "## Finding — 2026-09-25\n\nNew C\n\n## History\n\n- 2026-09-01: created\n")

    def test_dry_run_changes_nothing(self):
        p = self.note(); before = p.read_text(encoding="utf-8")
        e = brain.offload(self.root, "Projects/p/P.md", dt.date(2026, 9, 10))
        self.assertEqual(len(e["moved"]), 2)
        self.assertEqual(p.read_text(encoding="utf-8"), before)

    def test_moves_word_for_word_and_links(self):
        p = self.note()
        e = brain.offload(self.root, "Projects/p/P.md", dt.date(2026, 9, 10), yes=True)
        target = self.root / e["target"]
        self.assertEqual(target.name, "P - History until 2026-09-10.md")
        z = target.read_text(encoding="utf-8"); t = p.read_text(encoding="utf-8")
        self.assertIn("### Measurement — 2026-09-01\n\nOld A", z)
        self.assertIn("## not a section 01.01.2020", z)  # the code block stays unchanged in the moved section
        self.assertNotIn("Old A", t); self.assertIn("New C", t); self.assertIn("All good now.", t)
        self.assertIn("- Sections up to 2026-09-10: [[Projects/p/P - History until 2026-09-10]]", t)
        self.assertEqual([f for f in brain.lint(self.root) if f["code"] == "broken-link"], [])
        # second run: nothing left to do, and an existing target is never overwritten
        self.assertEqual(brain.offload(self.root, "Projects/p/P.md", dt.date(2026, 9, 10), yes=True)["moved"], [])

    def test_head_sections_stay_even_with_a_date(self):
        p = write(self.root, "Notes/N.md", '---\nup: "[[Areas/Work]]"\n---\n# N\n\n## Current state (2026-09-01)\n\nup to date\n\n## Old — 2026-08-01\n\nold\n')
        e = brain.offload(self.root, "Notes/N.md", dt.date(2026, 9, 10), yes=True)
        self.assertEqual(e["moved"], ["## Old — 2026-08-01"])
        self.assertIn("up to date", p.read_text(encoding="utf-8"))

    def test_only_canonical_notes(self):
        with self.assertRaises(brain.BrainError):
            brain.offload(self.root, "AGENTS.md", dt.date(2026, 9, 10), yes=True)


class StartFiles(Skeleton):
    def test_finds_own_start_file_and_checks_the_registry(self):
        home = Path(self.tmp.name) / "home"
        write(home, ".claude/CLAUDE.md",
              f"x\n<!-- brain:start -->\n- Agent ID of this installation: `claude-linux-a` on machine `a`.\n- Vault: `{self.root}`.\n<!-- brain:end -->\n")
        write(self.root, "System/Agent registry.md",
              "| Agent ID | Tool | Machine | Access | Role | Since | Last checked |\n|---|---|---|---|---|---|---|\n"
              "| `claude-linux-a` | Claude Code | a | active | Main | 2026-10-01 | ok |\n")
        sf = brain.start_files(self.root, home)
        self.assertEqual(sf, [{"tool": "claude", "file": str(home / ".claude/CLAUDE.md"), "agent_id": "claude-linux-a",
                               "in_registry": True, "access": "active"}])


class MarkAndArchive(Skeleton):
    def test_mark_archive_and_detect_addendum(self):
        a = brain.capture(self.root, "codex-win-pc", "Finding", "Content")
        b = brain.capture(self.root, "codex-win-pc", "Second", "Content")
        ra, rb = brain.rel(self.root, a), brain.rel(self.root, b)
        brain.mark(self.root, ra, ["Projects/p/P.md"], None, dt.date(2026, 10, 2))
        brain.mark(self.root, rb, [], "nothing new", dt.date(2026, 10, 2))
        with open(b, "a", encoding="utf-8") as f:
            f.write("\nAddendum after processing\n")
        dry = brain.archive(self.root, dry_run=True)
        self.assertEqual(len(dry["moved"]), 1)
        self.assertTrue(a.exists())
        result = brain.archive(self.root)
        self.assertEqual(result["moved"][0]["to"], f"Archive/Inbox/2026/10/{a.name}")
        self.assertEqual(result["changed_since_processing"], [rb])
        self.assertFalse(a.exists())
        self.assertTrue(b.exists())
        # marking again replaces the old fields instead of doubling them
        brain.mark(self.root, rb, [], None, dt.date(2026, 10, 3))
        text = b.read_text(encoding="utf-8")
        self.assertEqual(text.count("processed:"), 1)
        self.assertEqual(brain.archive(self.root)["moved"][0]["from"], rb)

    def test_reappeared_after_archiving(self):
        a = brain.capture(self.root, "codex-win-pc", "Measurement", "Value 42")
        original = a.read_text(encoding="utf-8")
        brain.mark(self.root, brain.rel(self.root, a), ["Notes/X.md"], None)
        brain.archive(self.root)
        a.write_text(original, encoding="utf-8")  # sync brings back the old version
        codes = {f["code"] for f in brain.lint(self.root)}
        self.assertIn("reappeared", codes)

    def test_only_inbox_notes_can_be_marked(self):
        with self.assertRaises(brain.BrainError):
            brain.mark(self.root, "Areas/Work.md", [], None)


class Cli(Skeleton):
    def test_status_and_lint_json(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = brain.main(["status", "--vault", str(self.root), "--json"])
        self.assertEqual(code, 0)
        self.assertIn('"inbox_open": 0', buffer.getvalue())
        with redirect_stdout(io.StringIO()):
            self.assertEqual(brain.main(["lint", "--vault", str(self.root)]), 0)

    def test_missing_vault(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(brain.main(["status", "--vault", str(self.root / "missing")]), 2)


if __name__ == "__main__":
    unittest.main()
