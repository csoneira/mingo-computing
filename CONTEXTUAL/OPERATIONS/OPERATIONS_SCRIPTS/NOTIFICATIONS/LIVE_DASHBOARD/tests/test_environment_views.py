import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ..copernicus_view import result
from ..log_view import catalog, detail


class EnvironmentViewsTests(unittest.TestCase):
    def test_copernicus_coverage_and_period(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO02/STAGE_1/COPERNICUS/big_copernicus_data.csv"
            path.parent.mkdir(parents=True)
            path.write_text("Time,temp_ground,temp_100mbar,height_100mbar\n"
                            "2026-12-01 00:00:00,1,-60,16000\n"
                            "2026-12-01 01:00:00,2,-59,16010\n"
                            "2026-12-02 00:00:00,3,-58,16020\n"
                            "bad,4,-57,16030\n")
            item = result(2, start="2026-12-02", end="2026-12-02", principal=root)
            self.assertEqual(item["rows"], 3)
            self.assertEqual(item["invalid_rows"], 1)
            self.assertEqual(item["selected_rows"], 1)
            self.assertEqual(item["points"][0]["temp_ground"], 3)
            self.assertEqual(item["days"], [{"day": "2026-12-01", "hours": 2},
                                            {"day": "2026-12-02", "hours": 1}])
            with self.assertRaises(ValueError):
                result(2, start="2026-12-03", end="2026-12-01", principal=root)

    def test_log_catalog_and_sanitized_tail(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "MAIN_ANALYSIS/STAGE_1/COPERNICUS/copernicus_bring_2.log"
            path.parent.mkdir(parents=True)
            path.write_text("2026-12-31T12:00:00Z [CRON_OUTPUT] password=private\n"
                            "2026-12-31T12:00:01Z [CRON_OUTPUT] ERROR /private/path failed\n"
                            "2026-12-31T12:00:02Z [CRON_RUN] status=error exit_code=1 elapsed_seconds=2\n")
            listed = catalog(root=root)
            self.assertEqual(listed["logs"][0]["station"], 2)
            self.assertEqual(listed["logs"][0]["latest_run"]["duration_s"], 2)
            item = detail(listed["logs"][0]["key"], root=root, errors_only=True)
            self.assertEqual(item["matched_lines"], 2)
            self.assertIn("<PATH>", item["lines"][0])
            self.assertNotIn("private", item["lines"][0])
            with self.assertRaises(ValueError):
                detail("../../etc/passwd", root=root)


if __name__ == "__main__":
    unittest.main()
