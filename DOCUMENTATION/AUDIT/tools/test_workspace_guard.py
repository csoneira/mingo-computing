import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from workspace_guard import GuardError, assert_clean_workspace


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Path(self.temp.name).resolve() / "workspace"
        self.repo = self.workspace / "development" / "repository"
        self.repo.mkdir(parents=True)
        (self.workspace / "development" / "scratch").mkdir()
        self.git("init", "-b", "audit")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        (self.repo / ".gitignore").write_text("*.parquet\n")
        (self.repo / "source.py").write_text("VALUE = 1\n")
        self.git("add", ".")
        self.git("commit", "-m", "fixture")
        self.head = self.git("rev-parse", "HEAD").decode().strip()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args], stderr=subprocess.DEVNULL)

    def check(self):
        assert_clean_workspace(self.workspace, "audit", self.head)

    def test_clean(self):
        self.check()
        (self.workspace / "development" / "scratch" / "result.parquet").write_bytes(b"output")
        self.check()

    def test_ignored_product_blocks(self):
        (self.repo / "result.parquet").write_bytes(b"unique evidence")
        with self.assertRaisesRegex(GuardError, "status entries"):
            self.check()
        self.assertEqual((self.repo / "result.parquet").read_bytes(), b"unique evidence")

    def test_modified_or_untracked_blocks(self):
        (self.repo / "source.py").write_text("VALUE = 2\n")
        with self.assertRaises(GuardError):
            self.check()
        (self.repo / "source.py").write_text("VALUE = 1\n")
        (self.repo / "new.py").write_text("VALUE = 3\n")
        with self.assertRaises(GuardError):
            self.check()

    def test_extra_worktree_blocks(self):
        self.git("worktree", "add", "--detach", str(self.workspace / "extra"), self.head)
        with self.assertRaisesRegex(GuardError, "Unexpected registered worktrees"):
            self.check()

    def test_alternates_blocks(self):
        (self.repo / ".git" / "objects" / "info" / "alternates").write_text("/not/accessed\n")
        with self.assertRaisesRegex(GuardError, "alternates"):
            self.check()

    def test_revision_and_branch_blocks(self):
        with self.assertRaisesRegex(GuardError, "HEAD differs"):
            assert_clean_workspace(self.workspace, "audit", "0" * 40)
        with self.assertRaisesRegex(GuardError, "Branch differs"):
            assert_clean_workspace(self.workspace, "wrong", self.head)

    def test_git_environment_blocks(self):
        with patch.dict(os.environ, {"GIT_INDEX_FILE": "/not/accessed"}):
            with self.assertRaisesRegex(GuardError, "redirection"):
                self.check()

    def test_hidden_index_state_blocks(self):
        self.git("update-index", "--assume-unchanged", "source.py")
        with self.assertRaisesRegex(GuardError, "index flags"):
            self.check()

    def test_symlink_scratch_blocks(self):
        scratch = self.workspace / "development" / "scratch"
        scratch.rmdir()
        scratch.symlink_to(self.repo, target_is_directory=True)
        with self.assertRaises(GuardError):
            self.check()


if __name__ == "__main__":
    unittest.main()
