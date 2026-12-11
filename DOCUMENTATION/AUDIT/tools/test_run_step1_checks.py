import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from run_step1_checks import LOCK, SELECTION, run, runner_lock, selection, snapshot


class RunnerTests(unittest.TestCase):
    def test_isolated_success_and_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            repo, scratch = root / "repo", root / "scratch"
            repo.mkdir()
            scratch.mkdir()
            def git(*args):
                return subprocess.check_output(["git", "-C", str(repo), *args], stderr=subprocess.DEVNULL)
            git("init")
            paths = [f"test_{i:02}.py" for i in range(21)]
            for path in paths:
                (repo / path).write_text("def test_fixture(tmp_path):\n    (tmp_path / 'result').write_text('ok')\n")
            for name in (SELECTION, LOCK):
                (repo / name).parent.mkdir(parents=True, exist_ok=True)
            (repo / SELECTION).write_text(json.dumps({"version": 3, "nonplot_test_paths": paths}))
            (repo / LOCK).write_text("# fixture\n")
            git("add", ".")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-m", "fixture")
            revision = git("rev-parse", "HEAD").decode().strip()
            self.assertEqual(selection(repo), paths)
            self.assertEqual(run(repo, revision, scratch / "pass", scratch), 0)
            self.assertEqual(json.loads((scratch / "pass/run.json").read_text())["postflight"], "PASS")
            (repo / paths[0]).write_text("def test_failure():\n    assert False\n")
            git("add", ".")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-m", "failure")
            revision = git("rev-parse", "HEAD").decode().strip()
            self.assertNotEqual(run(repo, revision, scratch / "fail", scratch), 0)
            self.assertEqual(json.loads((scratch / "fail/run.json").read_text())["postflight"], "PASS")
            with self.assertRaises(ValueError):
                run(repo, revision, repo / "bad", scratch)
            # Successful pytest must not hide a failed isolation postflight.
            (repo / paths[0]).write_text("from pathlib import Path\ndef test_leak():\n    Path('unexpected-output').mkdir()\n")
            git("add", ".")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-m", "leak")
            revision = git("rev-parse", "HEAD").decode().strip()
            self.assertEqual(run(repo, revision, scratch / "leak", scratch), 1)
            result = json.loads((scratch / "leak/run.json").read_text())
            self.assertEqual((result["status"], result["pytest_exit_code"], result["exit_code"]), ("BLOCKED", 0, 1))
            self.assertTrue((repo / "unexpected-output").is_dir())
            (repo / "unexpected-output").rmdir()  # synthetic fixture only
            before = snapshot(repo, revision)
            git("checkout", "--detach", revision)
            self.assertNotEqual(before, snapshot(repo, revision))
            spec = {"version": 3, "nonplot_test_paths": [paths[0]] * 21}
            (repo / SELECTION).write_text(json.dumps(spec))
            with self.assertRaises(ValueError):
                selection(repo)

    def test_lock_excludes_concurrent_runner_and_releases(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            with runner_lock(root):
                with self.assertRaisesRegex(ValueError, "Another Step 1 runner"):
                    with runner_lock(root):
                        self.fail("second lock acquired")
            with runner_lock(root):
                self.assertTrue((root / ".step1-runner.lock").is_file())


if __name__ == "__main__":
    unittest.main()
