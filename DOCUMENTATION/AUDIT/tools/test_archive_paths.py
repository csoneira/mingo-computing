import tempfile
import unittest
from pathlib import Path
from archive_paths import prepare


class ArchivePathTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "workspace"
        for path in (self.root, self.root / "archive", self.root / "archive/manifests", self.root / "archive/worktree-state"):
            path.mkdir(mode=0o700)

    def test_batch_parents_created_before_per_tree_paths(self):
        manifests, states = prepare(self.root, "L002R5")
        self.assertTrue(manifests.is_dir())
        self.assertTrue(states.is_dir())
        (manifests / "id").mkdir(mode=0o700)
        (states / "id").mkdir(mode=0o700)
        self.assertFalse((states / "id/files").exists())
        with self.assertRaises(FileExistsError):
            prepare(self.root, "L002R5")

    def test_unsafe_input_rejected(self):
        with self.assertRaises(ValueError):
            prepare(self.root, "../escape")
        states = self.root / "archive/worktree-state"
        states.rmdir()
        states.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            prepare(self.root, "L002R5")
        self.assertFalse((self.root / "archive/manifests/l002r5").exists())

    def test_existing_destination_rejected_before_creation(self):
        (self.root / "archive/worktree-state/L002R5").mkdir(mode=0o700)
        with self.assertRaises(FileExistsError):
            prepare(self.root, "L002R5")
        self.assertFalse((self.root / "archive/manifests/l002r5").exists())


if __name__ == "__main__":
    unittest.main()
