import subprocess
import tempfile
import unittest
from pathlib import Path
from registration_guard import registrations, expect_removed


class RegistrationTests(unittest.TestCase):
    def test_sequential_real_removals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            repo = root / "repo"
            def git(*args):
                return subprocess.check_output(["git", *map(str, args)], stderr=subprocess.DEVNULL)
            git("init", repo)
            git("-C", repo, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "--allow-empty", "-m", "fixture")
            paths = [root / name for name in ("one", "two", "three")]
            for path in paths:
                git("-C", repo, "worktree", "add", "--detach", path, "HEAD")
            expected = registrations(repo)
            self.assertEqual(len(expected), 4)
            for path in paths:
                self.assertEqual(registrations(repo), expected)
                git("-C", repo, "worktree", "remove", path)
                expected = expect_removed(expected, registrations(repo), str(path))
            self.assertEqual(set(expected), {str(repo)})

    def test_unexpected_changes_rejected(self):
        before = {"a": (b"HEAD a",), "b": (b"HEAD b",), "c": (b"HEAD c",)}
        for after in ({"a": before["a"]}, {"a": before["a"], "c": (b"HEAD changed",)}, before):
            with self.assertRaises(ValueError):
                expect_removed(before, after, "b")
        with self.assertRaises(ValueError):
            expect_removed(before, before, "missing")


if __name__ == "__main__":
    unittest.main()
