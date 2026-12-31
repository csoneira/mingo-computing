import json
from pathlib import Path
import tempfile
import unittest
from datetime import datetime, timezone

from ..control_view import acquisition_time, inventory, inventory_timeline, operations, filter_settings, task2_gate


class ControlViewTests(unittest.TestCase):
    def test_task2_current_gate_selects_station_and_disclaims_history(self):
        with tempfile.TemporaryDirectory() as temp:
            principal = Path(temp)
            file = (principal / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/"
                    "STAGE_1/EVENT_DATA/STEP_1/TASK_2/config_calibration_subsample_task_2.yaml")
            file.parent.mkdir(parents=True)
            limits = "\n".join(f"      {name}: {{min: [-10, -9, -8, -7, -6], max: [10, 11, 12, 13, 14]}}"
                               for name in ("qsum", "qdif", "tsum", "tdif"))
            file.write_text("working_sample:\n  final_calibrated_strip_gate:\n    enabled: true\n    limits:\n" + limits +
                            "\ncalibration_flow:\n  charge_pedestal:\n    post_application_filter: {enabled: true, qsum_left: -25, qsum_right: 500}\n"
                            "  t_dif:\n    post_application_filter: {enabled: true, tdif_abs_max: 1.5}\n"
                            "  q_tdif:\n    post_application_filter: {enabled: true, qdif_abs_max: 4}\n"
                            "  t_sum:\n    post_application_filter:\n      enabled: true\n"
                            "      tsum_left: [-30, -29, -28, -27, -26]\n"
                            "      tsum_right: [-1, -2, -3, -4, -5]\n")
            value = task2_gate(2, principal=principal)
            self.assertEqual(value["limits"]["tdif"], {"min": -8, "max": 12})
            self.assertEqual(value["stage_filters"]["tsum"], {"min": -28, "max": -3, "stage": "t_sum"})
            self.assertEqual(value["stage_filters"]["tdif"]["max"], 1.5)
            self.assertEqual(value["historical_provenance"], "not_recorded")

    def test_inventory_deduplicates_variants_and_pages_acquisition_dates(self):
        with tempfile.TemporaryDirectory() as temp:
            data = Path(temp)
            folder = data / ".database-inventory"
            folder.mkdir()
            rows = [
                {"path": "mi0226306011704.dat", "size": 20, "mtime": 10},
                {"path": "mi0226306011704.hld.tar.gz", "size": 30, "mtime": 11},
                {"path": "archive/mi0226307011704.hld", "size": 40, "mtime": 12},
            ]
            (folder / "MINGO02.json").write_text(json.dumps({"version": 1, "complete": True,
                "station": "2", "file_count": len(rows), "observed_at_utc": "2026-12-19T00:00:00Z", "files": rows}))
            first = inventory(2, page=1, limit=1, data=data)
            second = inventory(2, page=2, limit=1, data=data)
            self.assertEqual(first["matching_acquisitions"], 2)
            self.assertEqual(first["rows"][0]["acquisition"], "mi0226307011704")
            self.assertEqual(second["rows"][0]["variant"], ".hld.tar.gz")
            self.assertEqual(inventory(2, start="2026-11-03", data=data)["matching_acquisitions"], 1)
            self.assertEqual(inventory(2, state="unseen", data=data)["matching_acquisitions"], 2)
            (data / "MINGO02/completed/mi0226306011704").mkdir(parents=True)
            self.assertEqual(inventory(2, state="completed", data=data)["rows"][0]["acquisition"], "mi0226306011704")
            self.assertEqual(inventory(2, state="unseen", data=data)["matching_acquisitions"], 1)
            with self.assertRaises(ValueError):
                inventory(2, start="2026-11-05", end="2026-11-01", data=data)
            self.assertIsNone(acquisition_time("mi0226367011704", 2))

    def test_timeline_uses_complete_listing_and_source_age_size_policy(self):
        with tempfile.TemporaryDirectory() as temp:
            data = Path(temp)
            folder = data / ".database-inventory"
            folder.mkdir()
            (folder / "config_database_delivery.yaml").write_text(
                "stations: [2]\nselection_mode: date_range\ndate_range: {start: '2026-11-02', end: '2026-11-03'}\n"
                "minimum_backup_age_hours: 24\nmax_source_bytes: 100\nlookback_days: 30\n")
            rows = [
                {"path": "mi0226306011704.dat", "size": 200, "mtime": 1},
                {"path": "mi0226306011704.hld.tar.gz", "size": 50, "mtime": 1},
                {"path": "mi0226307011704.hld", "size": 50, "mtime": 1},
                {"path": "mi0226307011705.hld", "size": 50,
                 "mtime": datetime(2026, 11, 4, 12, tzinfo=timezone.utc).timestamp()},
                {"path": "notes.txt", "size": 50, "mtime": 1},
            ]
            (folder / "MINGO02.json").write_text(json.dumps({"version": 1, "complete": True,
                "station": "2", "file_count": len(rows), "observed_at_utc": "2026-11-04T00:00:00Z",
                "observed_at_unix": 1793750400, "files": rows}))
            result = inventory_timeline(2, data=data, now=datetime(2026, 11, 5, tzinfo=timezone.utc))
            self.assertEqual(result["snapshot_file_count"], 5)
            self.assertEqual(result["recognized_files"], 4)
            self.assertEqual(result["acquisitions"], 3)
            self.assertEqual(result["source_eligible_acquisitions"], 2)
            self.assertEqual(result["days"], [
                {"day": "2026-11-02", "listed_files": 2, "acquisitions": 1, "source_eligible": 1},
                {"day": "2026-11-03", "listed_files": 2, "acquisitions": 2, "source_eligible": 1},
            ])
            self.assertEqual(result["selection"]["date_start"], "2026-11-02")
            name = "mi0226306011704"
            (data / "MINGO02/completed" / name).mkdir(parents=True)
            science = data / "MINGO02/lake/PARQUET_LAKE/TASK_4/SCIENCE" / f"fitted_science_{name}.parquet"
            science.parent.mkdir(parents=True)
            science.write_bytes(b"published")
            local = inventory_timeline(2, data=data, now=datetime(2026, 11, 5, tzinfo=timezone.utc))
            self.assertEqual(local["local_counts"]["completed"], 1)
            self.assertEqual(local["local_counts"]["fitted_science"], 1)
            self.assertEqual(local["days"][0]["completed"], 1)
            self.assertEqual(local["days"][0]["fitted_science"], 1)

    def test_operations_separates_routes_schedules_and_calibration_modes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            principal = root / "principal"
            data = root / "data"
            paths = {
                "CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/SETUP/database-delivery/operations.yaml":
                    "activation_enabled: true\nstations: {'2': {enabled: true}}\n",
                "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/config_step_1.yaml":
                    "event_data_step1_run_matrix: {enabled: false, stations: {'2': [0, 1, 2]}}\n",
                "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_2/config_task_2.yaml":
                    "charge_side: [file]\ntime_calibration: [make, null, file]\nslewing_correction: true\n",
            }
            for name, content in paths.items():
                path = principal / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
            (data / ".database-inventory").mkdir(parents=True)
            (data / ".database-inventory/config_database_delivery.yaml").write_text(
                "stations: [2]\nselection_mode: random\ndate_range: {start: null, end: null}\n")
            (data / "station2-operations.yaml").write_text(
                "activation_enabled: true\nstations: {'2': {enabled: true}}\n")
            (data / "MINGO02/working").mkdir(parents=True)
            (data / "MINGO02/inbox").mkdir()
            (data / "MINGO02/working/interrupted").mkdir()
            result = operations(principal=principal, data=data,
                crontab=(b"* * * * * /bin/true # mingo-database-delivery-2\n"
                         b"* * * * * /bin/true # mingo-physical-step1-2\n"))
            row = result["rows"][2]
            self.assertTrue(row["in_database_inventory"])
            self.assertTrue(row["database_route_enabled"])
            self.assertTrue(row["database_job_scheduled"])
            self.assertTrue(row["step1_profile_enabled"])
            self.assertTrue(row["automatic_step1_scheduled"])
            self.assertIn("interrupted processing present", row["one_click_blockers"])
            self.assertEqual(row["legacy_event_tasks"], [])
            self.assertEqual(row["task2_modes"]["time_calibration"], "file")
            self.assertEqual(row["task2_modes"]["charge_side"], "make")

    def test_filter_table_labels_overrides_and_linked_rows(self):
        with tempfile.TemporaryDirectory() as temp:
            principal = Path(temp)
            file = (principal / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/"
                    "STAGE_1/EVENT_DATA/STEP_1/TASK_2/config_filter_parameters_task_2.csv")
            file.parent.mkdir(parents=True)
            file.write_text("parameter,default,station_2,source_task\n"
                            "Q_sum_left_cal,-20,-25,\n"
                            "T_side_left_pre_cal_default,,,,task_1_filter\n")
            # A malformed row is rejected instead of shown as an effective value.
            with self.assertRaises((ValueError, KeyError)):
                filter_settings(2, 2, principal=principal)
            file.write_text("parameter,default,station_2,source_task\n"
                            "Q_sum_left_cal,-20,-25,\n"
                            "T_side_left_pre_cal_default,,,task_1_filter\n")
            values = filter_settings(2, 2, principal=principal)["rows"]
            self.assertEqual(values[0]["declared_value"], "-25")
            self.assertEqual(values[0]["declared_source"], "station_2")
            self.assertIsNone(values[1]["declared_value"])
            self.assertEqual(values[1]["source_task"], "task_1_filter")


if __name__ == "__main__":
    unittest.main()
