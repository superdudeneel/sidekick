"""Workspace boundary for file tools, skills, spill files, and bash cwd."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import shlex

from coding_agent_harness import history, skills
from coding_agent_harness.permissions import resolve_in_workspace
from coding_agent_harness.tools import bash, read_file, str_replace, write_file


class WorkspaceSandboxTest(unittest.TestCase):
    def setUp(self):
        self._cwd = Path.cwd()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "workspace"
        self.outside = Path(self.tmp.name) / "outside"
        self.root.mkdir()
        self.outside.mkdir()
        (self.outside / "secret.txt").write_text("secret", encoding="utf-8")
        (self.root / "ok.txt").write_text("hello", encoding="utf-8")
        (self.root / "nested").mkdir()
        os.environ["SIDEKICK_WORKSPACE"] = str(self.root)

    def tearDown(self):
        os.chdir(self._cwd)
        os.environ.pop("SIDEKICK_WORKSPACE", None)
        history.sweep()
        self.tmp.cleanup()

    def test_relative_and_absolute_paths_inside_workspace(self):
        self.assertEqual(read_file("ok.txt"), "hello")
        self.assertEqual(read_file(str(self.root / "ok.txt")), "hello")
        self.assertEqual(read_file("nested/../ok.txt"), "hello")

        wrote = write_file("nested/new.txt", "created")
        self.assertEqual(wrote, "Wrote nested/new.txt")
        self.assertEqual((self.root / "nested" / "new.txt").read_text(encoding="utf-8"), "created")

        absolute = self.root / "abs.txt"
        self.assertEqual(write_file(str(absolute), "abs"), f"Wrote {absolute}")
        replaced = str_replace(str(absolute), "abs", "ABS")
        self.assertEqual(replaced, f"Replaced 1 match(es) in {absolute}")
        self.assertEqual(absolute.read_text(encoding="utf-8"), "ABS")
        self.assertEqual(resolve_in_workspace("ok.txt"), (self.root / "ok.txt").resolve())

    def test_parent_traversal_is_rejected(self):
        escaped = (self.outside / "secret.txt").resolve()
        self.assertEqual(
            read_file("../outside/secret.txt"),
            f"Error: path is outside workspace: {escaped}",
        )
        self.assertEqual(
            write_file("../outside/pwned.txt", "no"),
            f"Error: path is outside workspace: {(self.outside / 'pwned.txt').resolve()}",
        )
        self.assertFalse((self.outside / "pwned.txt").exists())
        self.assertEqual(
            str_replace("../outside/secret.txt", "secret", "nope"),
            f"Error: path is outside workspace: {escaped}",
        )
        self.assertEqual((self.outside / "secret.txt").read_text(encoding="utf-8"), "secret")

    def test_absolute_path_outside_workspace_is_rejected(self):
        escaped = (self.outside / "secret.txt").resolve()
        self.assertEqual(
            read_file(str(escaped)),
            f"Error: path is outside workspace: {escaped}",
        )
        self.assertEqual((self.outside / "secret.txt").read_text(encoding="utf-8"), "secret")

    def test_symlink_escape_is_rejected(self):
        link = self.root / "escape.txt"
        link.symlink_to(self.outside / "secret.txt")
        escaped = (self.outside / "secret.txt").resolve()
        self.assertEqual(
            read_file("escape.txt"),
            f"Error: path is outside workspace: {escaped}",
        )

        linked_dir = self.root / "linked"
        linked_dir.symlink_to(self.outside)
        self.assertEqual(
            read_file("linked/secret.txt"),
            f"Error: path is outside workspace: {escaped}",
        )
        self.assertEqual(
            write_file("escape.txt", "pwned"),
            f"Error: path is outside workspace: {escaped}",
        )
        self.assertEqual((self.outside / "secret.txt").read_text(encoding="utf-8"), "secret")

        inside = self.root / "alias.txt"
        inside.symlink_to(self.root / "ok.txt")
        self.assertEqual(read_file("alias.txt"), "hello")

    def test_bash_cwd_is_workspace_and_can_still_read_outside(self):
        os.chdir(self.outside)
        # Check where a relative write lands; pwd's path format differs under Git Bash.
        bash("echo ok > cwd_marker.txt")
        self.assertTrue((self.root / "cwd_marker.txt").is_file())
        self.assertFalse((self.outside / "cwd_marker.txt").exists())
        # Pragmatic v1: cwd is locked, but the shell stays full-trust.
        secret = (self.outside / "secret.txt").as_posix()
        leaked = bash(f"cat {shlex.quote(secret)}")
        self.assertEqual(leaked.strip(), "secret")

    def test_spill_files_stay_in_the_workspace(self):
        path = Path(history.spill("full output"))
        self.assertTrue(path.resolve().is_relative_to(self.root.resolve()))
        self.assertTrue(path.resolve().is_relative_to((self.root / ".sidekick" / "tmp").resolve()))
        self.assertEqual(path.read_text(encoding="utf-8"), "full output")

    def test_skill_reads_are_limited_to_skill_directories(self):
        skill_dir = self.root / ".sidekick" / "skills" / "demo"
        skill_dir.mkdir(parents=True)
        body = "---\nname: demo\ndescription: A demo skill.\n---\nDo the thing.\n"
        (skill_dir / "SKILL.md").write_text(body, encoding="utf-8")

        outside_md = self.outside / "SKILL.md"
        outside_md.write_text(
            "---\nname: leaked\ndescription: no\n---\nSECRET\n",
            encoding="utf-8",
        )
        escaped = self.root / ".sidekick" / "skills" / "evil"
        escaped.mkdir()
        (escaped / "SKILL.md").symlink_to(outside_md)

        found = skills.find_skills()
        self.assertIn("demo", found)
        self.assertNotIn("leaked", found)

        original = skills.SKILLS
        skills.SKILLS = found
        try:
            loaded = skills.read_skill("demo")
        finally:
            skills.SKILLS = original
        self.assertIn("Do the thing.", loaded)

        skills.SKILLS = {"evil": {"description": "x", "path": outside_md}}
        try:
            rejected = skills.read_skill("evil")
        finally:
            skills.SKILLS = original
        self.assertEqual(
            rejected,
            f"Error: path is outside allowed skill directories: {outside_md.resolve()}",
        )

    def test_read_file_allows_user_skill_directory_only(self):
        home_skills = self.outside / "user-skills"
        note = home_skills / "demo" / "references" / "note.md"
        note.parent.mkdir(parents=True)
        note.write_text("from-home", encoding="utf-8")
        with patch("coding_agent_harness.skills.skill_directories", return_value=[home_skills]):
            self.assertEqual(read_file(str(note)), "from-home")
            denied = write_file(str(note), "nope")
        self.assertEqual(
            denied,
            f"Error: path is outside workspace: {note.resolve()}",
        )
        self.assertEqual(note.read_text(encoding="utf-8"), "from-home")
        self.assertTrue(read_file(str(note)).startswith("Error: path is outside workspace:"))


if __name__ == "__main__":
    unittest.main()
