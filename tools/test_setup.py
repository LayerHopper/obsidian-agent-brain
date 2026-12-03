"""Tests for setup.py and gardener.py. Run: python3 -m unittest discover -s tools"""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "gardener"))
import brain  # noqa: E402
import gardener  # noqa: E402
import setup  # noqa: E402


class Setup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.vault = Path(self.tmp.name) / "Brain"
        os.environ["BRAIN_CACHE"] = str(Path(self.tmp.name) / "cache")

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("BRAIN_CACHE", None)

    def run_setup(self, *args):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            code = setup.main(list(args), home=self.home)
        return code, out.getvalue()

    def test_new_vault_is_clean_and_personalized(self):
        code, _ = self.run_setup("--name", "Kim", "--vault", str(self.vault), "--agent", "claude", "--machine", "Laptop 1")
        self.assertEqual(code, 0)
        self.assertIn("# Kim", (self.vault / "Home.md").read_text(encoding="utf-8"))
        left = [p for p in self.vault.rglob("*.md") if "{{OWNER}}" in p.read_text(encoding="utf-8")]
        self.assertEqual(left, [])
        self.assertEqual([f for f in brain.lint(self.vault) if f["level"] != "hint"], [])
        pointer = (self.home / ".claude/CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("`claude-", pointer)
        self.assertIn("-laptop-1`", pointer)
        # setup.py writes the resolved path (macOS: /private/var instead of /var, Windows: long names).
        self.assertIn(f"@{self.vault.resolve() / 'AGENTS.md'}", pointer)
        settings = json.loads((self.home / ".claude/settings.json").read_text(encoding="utf-8"))
        self.assertIn(str(self.vault.resolve()), settings["permissions"]["additionalDirectories"])
        self.assertTrue(brain.start_files(self.vault, self.home)[0]["in_registry"])

    def test_non_empty_target_stays_untouched(self):
        self.vault.mkdir()
        (self.vault / "mine.md").write_text("important", encoding="utf-8")
        code, _ = self.run_setup("--name", "Kim", "--vault", str(self.vault))
        self.assertEqual(code, 2)
        self.assertEqual(sorted(p.name for p in self.vault.iterdir()), ["mine.md"])

    def test_start_file_is_kept_and_block_is_replaced(self):
        (self.home / ".codex").mkdir(parents=True)
        (self.home / ".codex/AGENTS.md").write_text("# My own rules\n\nThis stays.\n", encoding="utf-8")
        self.run_setup("--name", "Kim", "--vault", str(self.vault), "--agent", "codex", "--machine", "pc")
        self.run_setup("--agents-only", "--vault", str(self.vault), "--agent", "codex", "--machine", "pc")
        text = (self.home / ".codex/AGENTS.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# My own rules"))
        self.assertEqual(text.count(setup.START), 1)
        self.assertTrue((self.home / ".codex/AGENTS.md.before-brain").exists())
        registry = (self.vault / "System/Agent registry.md").read_text(encoding="utf-8")
        self.assertEqual(registry.count("| `codex-"), 1)

    def test_dry_run_changes_nothing(self):
        code, out = self.run_setup("--name", "Kim", "--vault", str(self.vault), "--agent", "claude", "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("Dry run", out)
        self.assertFalse(self.vault.exists())
        self.assertFalse(self.home.exists())


class Update(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.template = base / "template"
        import shutil
        shutil.copytree(setup.TEMPLATE, self.template)
        self.old_template = setup.TEMPLATE
        setup.TEMPLATE = self.template
        self.home = base / "home"
        self.vault = base / "Brain"
        with redirect_stdout(io.StringIO()):
            setup.main(["--name", "Kim", "--vault", str(self.vault)], home=self.home)

    def tearDown(self):
        setup.TEMPLATE = self.old_template
        self.tmp.cleanup()

    def run_update(self, *args):
        with redirect_stdout(io.StringIO()) as out:
            code = setup.main(["--update", "--vault", str(self.vault), *args], home=self.home)
        return code, out.getvalue()

    def test_fresh_vault_is_up_to_date(self):
        code, out = self.run_update()
        self.assertEqual(code, 0)
        self.assertNotIn("updated", out.split("System/Template version.md")[0])

    def test_replaces_unchanged_and_protects_changed_files(self):
        (self.template / "AGENTS.md").write_text((self.template / "AGENTS.md").read_text(encoding="utf-8") + "\nNew rule.\n", encoding="utf-8")
        (self.template / "Templates/Person.md").write_text("# new\n", encoding="utf-8")
        (self.template / "Templates/New.md").write_text("# brand new {{OWNER}}\n", encoding="utf-8")
        (self.vault / "Templates/Person.md").write_text("# my own version\n", encoding="utf-8")
        code, out = self.run_update()
        self.assertEqual(code, 0)
        self.assertIn("AGENTS.md: updated", out)
        self.assertIn("New rule.", (self.vault / "AGENTS.md").read_text(encoding="utf-8"))
        self.assertIn("Templates/Person.md: changed locally, NOT replaced", out)
        self.assertEqual((self.vault / "Templates/Person.md").read_text(encoding="utf-8"), "# my own version\n")
        self.assertEqual((self.vault / "Templates/New.md").read_text(encoding="utf-8"), "# brand new Kim\n")
        backed_up = list((self.vault / "Archive/Template backups").rglob("AGENTS.md"))
        self.assertEqual(len(backed_up), 1)
        # second run: AGENTS.md now counts as unchanged, Person.md stays protected
        code, out = self.run_update()
        self.assertNotIn("AGENTS.md", out.split("System/Template version.md")[0])
        self.assertIn("Templates/Person.md: changed locally", out)
        code, out = self.run_update("--yes")
        self.assertEqual((self.vault / "Templates/Person.md").read_text(encoding="utf-8"), "# new\n")

    def test_clear_message_without_version_file(self):
        (self.vault / "System/Template version.md").unlink()
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
            code = setup.main(["--update", "--vault", str(self.vault)], home=self.home)
        self.assertEqual(code, 2)
        self.assertIn("Template version.md is missing", err.getvalue())


class ClaudePermissions(unittest.TestCase):
    def test_denies_edits_to_archive_and_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            vault = home / "Documents" / "Brain"
            with redirect_stdout(io.StringIO()):
                setup.main(["--name", "Kim", "--vault", str(vault), "--agent", "claude"], home=home)
            permissions = json.loads((home / ".claude/settings.json").read_text(encoding="utf-8"))["permissions"]
            self.assertIn("Edit(~/Documents/Brain/Archive/**)", permissions["deny"])
            self.assertIn("Edit(~/Documents/Brain/.obsidian/**)", permissions["deny"])
            with redirect_stdout(io.StringIO()):
                setup.main(["--agents-only", "--vault", str(vault), "--agent", "claude"], home=home)
            permissions = json.loads((home / ".claude/settings.json").read_text(encoding="utf-8"))["permissions"]
            self.assertEqual(len(permissions["deny"]), 2)


class Gardener(unittest.TestCase):
    def test_command_only_allows_brain(self):
        narrow = gardener.build_command("claude", Path("/v"), restricted=True)
        self.assertIn("--restricted", narrow)
        command = gardener.build_command("claude", Path("/v"))
        self.assertNotIn("--restricted", command)
        deny = json.loads(command[command.index("--settings") + 1])["permissions"]["deny"]
        self.assertIn("Edit(./System/Gardener.md)", deny)
        self.assertIn("Edit(./Archive/**)", deny)
        self.assertNotIn("Edit(./System/Gardener log.md)", deny)
        self.assertIn("dontAsk", command)
        allowed = command[command.index("--allowedTools") + 1:]
        self.assertEqual([a for a in allowed if a.startswith("Bash(")], [f"Bash({gardener.brain_command()}:*)"])

    def test_only_one_registered_gardener_may_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            v = Path(tmp)
            (v / "System").mkdir()
            header = "| Agent ID | Tool | Machine | Access | Role | Since | Last checked |\n|---|---|---|---|---|---|---|\n"
            registry = v / "System/Agent registry.md"
            registry.write_text(header + "| `claude-linux-server` | Claude Code | server | active | Main | 2026-10-01 | ok |\n", encoding="utf-8")
            with self.assertRaises(brain.BrainError):
                gardener.check_gardener(v, "claude-linux-server")
            registry.write_text(header + "| `claude-linux-server` | Claude Code | server | active | Main, Gardener | 2026-10-01 | ok |\n", encoding="utf-8")
            gardener.check_gardener(v, "claude-linux-server")
            with self.assertRaises(brain.BrainError):
                gardener.check_gardener(v, "codex-win-pc")
            registry.write_text(registry.read_text(encoding="utf-8") + "| `codex-win-pc` | Codex | pc | active | Gardener | 2026-10-02 | ok |\n", encoding="utf-8")
            with self.assertRaises(brain.BrainError):
                gardener.check_gardener(v, "claude-linux-server")

    def test_lock_prevents_a_second_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["BRAIN_CACHE"] = tmp
            try:
                first = gardener.acquire_lock(Path(tmp) / "v")
                self.assertIsNotNone(first)
                self.assertIsNone(gardener.acquire_lock(Path(tmp) / "v"))
                first.unlink()
                self.assertIsNotNone(gardener.acquire_lock(Path(tmp) / "v"))
            finally:
                os.environ.pop("BRAIN_CACHE", None)


class GardenerRun(unittest.TestCase):
    """main() with a stand-in tool: failed runs end up in the gardener log."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.vault = Path(tmp.name) / "Brain"
        (self.vault / "System").mkdir(parents=True)
        (self.vault / "AGENTS.md").write_text("# Contract\n", encoding="utf-8")
        (self.vault / "System/Agent registry.md").write_text(
            "| Agent ID | Tool | Machine | Access | Role | Since | Last checked |\n|---|---|---|---|---|---|---|\n"
            "| `claude-test-pc` | Claude Code | pc | active | Main, Gardener | 2026-12-01 | ok |\n", encoding="utf-8")
        self.log = self.vault / "System/Gardener log.md"
        self.log.write_text("# Gardener log\n\nOne line per run, newest at the bottom.\n", encoding="utf-8")
        environment = mock.patch.dict(os.environ, {"BRAIN_CACHE": str(Path(tmp.name) / "cache")})
        environment.start()
        self.addCleanup(environment.stop)
        os.environ.pop("CLAUDE_CODE_OAUTH_TOKEN", None)
        self.token = Path(tmp.name) / "config" / "claude-token"
        token_file = mock.patch.object(gardener, "token_path", return_value=self.token)
        token_file.start()
        self.addCleanup(token_file.stop)
        self.env = None

    def run_gardener(self, code=0, output="", own_line=False, tool_present=True):
        def tool(command, **kw):
            self.env = kw["env"]
            kw["stdout"].write(output)
            if own_line:
                with open(self.log, "a", encoding="utf-8") as f:
                    f.write("- 2026-12-03 07:15 · claude-test-pc · 2 integrated · 2 archived\n")
            return subprocess.CompletedProcess(command, code)
        with mock.patch.object(gardener.shutil, "which", return_value="claude" if tool_present else None), \
                mock.patch.object(gardener, "claude_has_restricted", return_value=False), \
                mock.patch.object(gardener.subprocess, "run", side_effect=tool), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return gardener.main(["--vault", str(self.vault), "--agent-id", "claude-test-pc"])

    def last_line(self):
        return self.log.read_text(encoding="utf-8").splitlines()[-1]

    def test_error_code_ends_up_in_the_log(self):
        self.assertEqual(self.run_gardener(code=1, output="Start\nFailed to authenticate: OAuth session expired\n\n"), 1)
        self.assertRegex(self.last_line(), r"^- \d{4}-\d\d-\d\d \d\d:\d\d · claude-test-pc · FAILED · "
                                           r"Code 1: Failed to authenticate: OAuth session expired$")

    def test_run_without_its_own_line_counts_as_failed(self):
        self.assertEqual(self.run_gardener(code=0, output="done\n"), 1)
        self.assertTrue(self.last_line().endswith("FAILED · ended without its own log line: done"))
        self.assertIn("newest at the bottom.\n\n- ", self.log.read_text(encoding="utf-8"))

    def test_successful_run_adds_nothing(self):
        self.assertEqual(self.run_gardener(code=0, own_line=True), 0)
        self.assertNotIn("FAILED", self.log.read_text(encoding="utf-8"))
        self.assertNotIn("CLAUDE_CODE_OAUTH_TOKEN", self.env)

    def test_token_is_saved_and_only_passed_to_the_run(self):
        with mock.patch.object(gardener.getpass, "getpass", return_value="  example-token-123  "), \
                redirect_stdout(io.StringIO()):
            self.assertEqual(gardener.main(["--save-token"]), 0)
        self.assertEqual(self.token.read_text(encoding="utf-8").strip(), "example-token-123")
        self.assertEqual(self.run_gardener(own_line=True), 0)
        self.assertEqual(self.env["CLAUDE_CODE_OAUTH_TOKEN"], "example-token-123")
        self.assertNotIn("CLAUDE_CODE_OAUTH_TOKEN", os.environ)

    def test_environment_variable_that_is_already_set_wins(self):
        self.token.parent.mkdir()
        self.token.write_text("from-the-file\n", encoding="utf-8")
        os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = "from-the-environment"
        self.run_gardener(own_line=True)
        self.assertEqual(self.env["CLAUDE_CODE_OAUTH_TOKEN"], "from-the-environment")

    def test_invalid_token_is_not_saved(self):
        with mock.patch.object(gardener.getpass, "getpass", return_value="two parts"), redirect_stderr(io.StringIO()):
            self.assertEqual(gardener.main(["--save-token"]), 2)
        self.assertFalse(self.token.exists())

    def test_missing_tool_ends_up_in_the_log(self):
        self.assertEqual(self.run_gardener(tool_present=False), 2)
        self.assertTrue(self.last_line().endswith("FAILED · claude is not on the PATH of this machine"))

    def test_line_endings_are_kept(self):
        self.log.write_bytes("# Gardener log\r\n\r\n- 2026-12-01 19:15 · claude-test-pc · 3 integrated\r\n".encode("utf-8"))
        gardener.report_failed_run(self.vault, "2026-12-03 07:15", "claude-test-pc", "Code 1:  Failed\nto authenticate")
        self.assertEqual(self.log.read_bytes().decode("utf-8"),
                         "# Gardener log\r\n\r\n- 2026-12-01 19:15 · claude-test-pc · 3 integrated\r\n"
                         "- 2026-12-03 07:15 · claude-test-pc · FAILED · Code 1: Failed to authenticate\r\n")


if __name__ == "__main__":
    unittest.main()
