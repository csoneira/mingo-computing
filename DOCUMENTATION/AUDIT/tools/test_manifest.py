import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from worktree_manifest import build_manifest, classify, tree_entries


class ManifestTests(unittest.TestCase):
    def test_exact_classification(self):
        base = dict(kind="regular", git_blob="a"*40, size=3, mode=0o644,
                    nlink=1, normal_owner=True, xattrs={})
        entry = ("100644", "a"*40, 3)
        index = [("100644", "a"*40, "0")]
        self.assertEqual(classify(entry, index, False, base), "BASE")
        for changes in ({"size":4}, {"git_blob":"b"*40}, {"mode":0o600},
                        {"nlink":2}, {"normal_owner":False}, {"xattrs":{"user.test":"00"}},
                        {"kind":"symlink"}):
            self.assertEqual(classify(entry, index, False, base | changes), "RETAIN")
        self.assertEqual(classify(entry, index, True, base), "RETAIN")
        self.assertEqual(classify(entry, [], False, base), "RETAIN")
        self.assertEqual(classify(None, index, False, base), "RETAIN")

    def test_real_git_fixture_and_json(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo, store, work = root/"repo", root/"store.git", root/"work"
            def git(*args):
                return subprocess.check_output(["git", *map(str,args)], stderr=subprocess.DEVNULL)
            git("init", repo)
            git("-C",repo,"config","user.name","Fixture")
            git("-C",repo,"config","user.email","fixture@example.invalid")
            for name in ("base", "changed", "hard", "deleted", "stage", "odd\nname", "private-mode"):
                (repo/name).write_bytes(b"abc")
                (repo/name).chmod(0o644)
            (repo/".gitignore").write_text("*.ignored\n")
            (repo/".gitignore").chmod(0o644)
            git("-C",repo,"add",".")
            git("-C",repo,"commit","-m","fixture")
            head=git("-C",repo,"rev-parse","HEAD").decode().strip()
            git("clone","--bare","--no-local",repo,store)
            git("-C",repo,"worktree","add","--detach",work,head)
            # Git checkout permissions depend on the caller's umask. Make only
            # the synthetic fixture deterministic; never chmod a real source.
            for name in ("base", "changed", "hard", "deleted", "stage", "odd\nname", "private-mode", ".gitignore"):
                (work/name).chmod(0o644)
            (work/"changed").write_bytes(b"xyz")
            os.link(work/"hard",work/"hard.ignored")
            (work/"deleted").unlink()
            (work/"stage").write_bytes(b"xyz")
            git("-C",work,"add","stage")
            (work/"stage").write_bytes(b"abc")
            (work/"private-mode").chmod(0o600)
            (work/"new.ignored").write_bytes(b"evidence")
            (work/"sym").symlink_to("/unavailable")
            (work/"empty").mkdir()
            plan=json.loads(json.dumps(build_manifest(work,store,head)))
            rows={r["path"]:r for r in plan["entries"]}
            for name in ("base","odd\nname",".gitignore"):
                self.assertEqual(rows[name]["disposition"],"BASE", rows[name])
                self.assertEqual(rows[name]["size"], tree_entries(store,head)[name][2])
            for name in ("changed","hard","hard.ignored","stage","private-mode","new.ignored","sym"):
                self.assertEqual(rows[name]["disposition"],"RETAIN", rows[name])
            self.assertEqual(rows["empty"]["disposition"],"DIRECTORY")
            self.assertIn("deleted",plan["absent_head_paths"])
            self.assertNotIn(".git",rows)
            self.assertEqual(plan["source"],str(work))


if __name__ == "__main__":
    unittest.main()
