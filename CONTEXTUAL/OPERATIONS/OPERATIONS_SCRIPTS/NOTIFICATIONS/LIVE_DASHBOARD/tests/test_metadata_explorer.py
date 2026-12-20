import tempfile
import unittest
from pathlib import Path

from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD.metadata_explorer import catalog, plot, quality, MAX_BYTES


class MetadataExplorerTest(unittest.TestCase):
    def test_allowed_file_and_numeric_history(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / "MINGO01/STAGE_1_PRODUCTS/EVENT_DATA/METADATA/TASK_2"
            folder.mkdir(parents=True)
            file = folder / "task_2_metadata_filter.csv"
            file.write_text("filename_base,execution_timestamp,param_hash,removed_pct\n"
                            "a,2026-12-01_10.00.00,first,1.2\n"
                            "b,2026-12-01_11.00.00,second,nan\n"
                            "c,2026-12-01_12.00.00,second,3.4\n")
            files = catalog(root)
            self.assertEqual(len(files), 1)
            self.assertEqual(catalog(root, station=1, task=2), files)
            self.assertEqual(catalog(root, station=2, task=2), [])
            self.assertEqual(files[0]["columns"], ["removed_pct"])
            qa = quality(1, root)
            self.assertEqual(qa["tasks"][2]["files"], 1)
            self.assertEqual(qa["tasks"][2]["unreadable_or_invalid"], 0)
            self.assertEqual(qa["files"][0]["columns"], 1)
            values = plot(1, 2, "filter", "removed_pct", root)
            self.assertEqual((values["rows"], values["numeric_rows"], values["shown"]), (3, 2, 2))
            self.assertEqual([r["value"] for r in values["points"]], [1.2, 3.4])
            with self.assertRaises(ValueError):
                plot(1, 2, "../filter", "removed_pct", root)
            with self.assertRaises(ValueError):
                plot(1, 2, "filter", "filename_base", root)
            file.unlink()
            file.symlink_to(root / "outside.csv")
            self.assertEqual(catalog(root), [])
            self.assertEqual(quality(1, root)["tasks"][2]["unreadable_or_invalid"], 1)
            self.assertEqual(quality(1, root)["unadmitted_files"], [{"task": 2, "file": file.name, "reason": "symlink source"}])
            file.unlink()
            with tempfile.TemporaryDirectory() as external:
                outside = Path(external)
                (outside / file.name).write_text("execution_timestamp,removed_pct\n2026-12-01_10.00.00,9\n")
                folder.rmdir()
                folder.symlink_to(outside, target_is_directory=True)
                self.assertEqual(catalog(root), [])
                with self.assertRaises(FileNotFoundError):
                    plot(1, 2, "filter", "removed_pct", root)

    def test_quality_classifies_limits_without_reading_file_bodies(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / "MINGO02/STAGE_1_PRODUCTS/EVENT_DATA/METADATA/TASK_2"
            folder.mkdir(parents=True)
            wide = folder / "task_2_metadata_wide.csv"
            wide.write_text(",".join(f"c{i}" for i in range(2501)) + "\n")
            large = folder / "task_2_metadata_large.csv"
            with large.open("wb") as stream:
                stream.truncate(MAX_BYTES + 1)
            reasons = {item["file"]: item["reason"] for item in quality(2, root)["unadmitted_files"]}
            self.assertEqual(reasons[wide.name], "header exceeds 2500 columns")
            self.assertEqual(reasons[large.name], "file exceeds 32 MiB catalog cap")


if __name__ == "__main__":
    unittest.main()
