import csv
import json
import os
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
            calibrated_archive = archive / "task2" / ("calibrated_" + name + ".parquet")
            calibrated_archive.parent.mkdir()
            calibrated_archive.write_bytes(b"calibrated")
            calibrated_lake = root / "lake/PARQUET_LAKE/TASK_2" / calibrated_archive.name
            calibrated_lake.parent.mkdir(parents=True)
            os.link(calibrated_archive, calibrated_lake)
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
            def signature(path):
                value = path.stat()
                return [value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns]
            cache = data / "cache"
            cache.mkdir()
            (cache / ("1_calibrated_" + name + "_revision.json")).write_text(json.dumps({
                "version": 2, "identity": {"version": 2, "signatures": {"calibrated": signature(calibrated_lake)},
                                            "source_dat": signature(archive / (name + ".dat"))},
                "histograms": {"p1_s1_qsum_cal": {"populations": {
                    "PRE": {"n_total": 10, "n_inactive": 0},
                    "POS": {"n_total": 10, "n_inactive": 2},
                    "REJECTED": {"n_total": 10, "n_inactive": 8}}}}}))
            result = detail(1, name, data=data, cache=cache)
            self.assertEqual(len(result["remote_variants"]), 1)
            self.assertTrue(result["remote_variants"][0]["source_eligible"])
            self.assertEqual(result["local_states"][0]["dat_bytes"], 4)
            self.assertEqual(result["tasks"][2]["metadata"]["coincidence"]["duration_s"], 3)
            self.assertEqual(result["tasks"][2]["metadata"]["coincidence"]["retention"], .75)
            self.assertEqual(result["tasks"][2]["metadata"]["selftrigger"]["status"], "absent")
            self.assertTrue(result["tasks"][4]["products"]["coincidence"]["science_lake"])
            self.assertEqual(result["calibrations"]["coincidence"]["matrices"]["tdif_offset_ns"][0], [0, 1, 2, 3])
            self.assertEqual(result["filter_survival"]["matrices"]["qsum"][0][0]["survival_pct"], 80)
            with self.assertRaises(ValueError):
                detail(2, name, data=data)


if __name__ == "__main__":
    unittest.main()
