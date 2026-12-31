import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ..acquisition_view import detail


class AcquisitionViewTests(unittest.TestCase):
    def test_one_acquisition_provenance_and_retry_duration(self):
        name = "mi0126362012501"
        with TemporaryDirectory() as temporary:
            data = Path(temporary)
            inventory = data / ".database-inventory"
            inventory.mkdir()
            (inventory / "config_database_delivery.yaml").write_text("minimum_backup_age_hours: 1\nmax_source_bytes: 1000\n")
            (inventory / "MINGO01.json").write_text(json.dumps({
                "version": 1, "complete": True, "station": "1", "file_count": 1,
                "observed_at_utc": "2026-12-31T00:00:00Z", "files": [
                    {"path": "backup/" + name + ".hld", "size": 500, "mtime": 1}]}))
            root = data / "MINGO01"
            archive = root / "completed" / name
            archive.mkdir(parents=True)
            (archive / (name + ".dat")).write_bytes(b"data")
            (root / "lake/PARQUET_LAKE/TASK_4/SCIENCE").mkdir(parents=True)
            (root / "lake/PARQUET_LAKE/TASK_4/SCIENCE" / ("fitted_science_" + name + ".parquet")).write_bytes(b"p")
            metadata = root / "metadata"
            metadata.mkdir()
            with (metadata / "task_2.csv").open("w", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(("acquisition", "execution_date", "completion_fraction", "active_retention_fraction"))
                writer.writerows((
                    (name, "2026-12-30T00:00:00+00:00", 0, ""),
                    (name, "2026-12-30T00:00:02+00:00", -1, ""),
                    (name, "2026-12-30T00:01:00+00:00", 0, ""),
                    (name, "2026-12-30T00:01:03+00:00", 1, 0.75),
                ))
            (metadata / ("calibration_" + name + ".json")).write_text(json.dumps({
                "acquisitions": [name], "mode": "make", "calibration_source": "current",
                "calibration": {"tdif_offset_ns": [[0, 1, 2, 3]] * 4}}))
            result = detail(1, name, data=data)
            self.assertEqual(len(result["remote_variants"]), 1)
            self.assertTrue(result["remote_variants"][0]["source_eligible"])
            self.assertEqual(result["local_states"][0]["dat_bytes"], 4)
            self.assertEqual(result["tasks"][2]["metadata"]["coincidence"]["duration_s"], 3)
            self.assertEqual(result["tasks"][2]["metadata"]["coincidence"]["retention"], .75)
            self.assertEqual(result["tasks"][2]["metadata"]["selftrigger"]["status"], "absent")
            self.assertTrue(result["tasks"][4]["products"]["coincidence"]["science_lake"])
            self.assertEqual(result["calibrations"]["coincidence"]["matrices"]["tdif_offset_ns"][0], [0, 1, 2, 3])
            with self.assertRaises(ValueError):
                detail(2, name, data=data)


if __name__ == "__main__":
    unittest.main()
