import tempfile
import json
import unittest
from pathlib import Path

from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD.metadata_explorer import catalog, plot, quality, search_columns, filter_snapshots, MAX_TAIL_BYTES


class MetadataExplorerTest(unittest.TestCase):
    def test_recorded_task2_filter_snapshot_requires_valid_boundaries(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "MINGO01"
            folder = root / "metadata"
            folder.mkdir(parents=True)
            (root / ".essential-step1-v3-station-1").write_text("")
            file = folder / "calibration_mi0126301000000.json"
            snapshot = {"version": 1, "gate_limits": {}, "post_tsum": [-28, -3]}
            for name in ("qsum", "qdif", "tsum", "tdif"):
                snapshot["gate_limits"][name] = [-10, 10]
            record = {"station": "1", "acquisitions": ["mi0126301000000"], "filter_boundaries": snapshot}
            file.write_text(json.dumps(record))
            result = filter_snapshots(1, ["mi0126301000000"], base)
            self.assertEqual(result["mi0126301000000"]["snapshot"]["gate_limits"]["tdif"][1], 10)
            snapshot["gate_limits"]["tdif"] = [20, 10]
            file.write_text(json.dumps(record))
            self.assertNotIn("mi0126301000000", filter_snapshots(1, ["mi0126301000000"], base))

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

    def test_wide_header_search_and_large_tail_sample(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / "MINGO02/STAGE_1_PRODUCTS/EVENT_DATA/METADATA/TASK_2"
            folder.mkdir(parents=True)
            wide = folder / "task_2_metadata_wide.csv"
            wide.write_text("filename_base,execution_timestamp,param_hash," + ",".join(f"c{i}" for i in range(2501)) + "\n"
                            "a,2026-12-01_10.00.00,h," + ",".join(str(i) for i in range(2501)) + "\n")
            large = folder / "task_2_metadata_large.csv"
            with large.open("wb") as stream:
                stream.truncate(MAX_TAIL_BYTES + 1)
            reasons = {item["file"]: item["reason"] for item in quality(2, root)["unadmitted_files"]}
            self.assertNotIn(wide.name, reasons)
            self.assertIn(large.name, reasons)
            self.assertEqual(search_columns(2, 2, "wide", "c2500", root)["columns"], ["c2500"])
            self.assertEqual(plot(2, 2, "wide", "c2500", root)["points"][0]["value"], 2500)
            large.write_text("filename_base,execution_timestamp,param_hash,value\n" +
                             "x" * (MAX_TAIL_BYTES + 1) + "\n" +
                             "b,2026-12-01_11.00.00,h,7\n")
            result = plot(2, 2, "large", "value", root)
            self.assertEqual(result["shown"], 1)
            self.assertTrue(result["partial_source"])


if __name__ == "__main__":
    unittest.main()
