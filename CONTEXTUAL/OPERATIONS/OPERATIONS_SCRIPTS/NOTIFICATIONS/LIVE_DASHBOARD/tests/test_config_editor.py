from pathlib import Path
import tempfile
import unittest

import yaml

from .. import config_editor as editor


class ConfigEditorTests(unittest.TestCase):
    def test_selection_preview_cas_and_backup(self):
        with tempfile.TemporaryDirectory() as temp:
            data = Path(temp) / "data"
            path = data / ".database-inventory/config_database_delivery.yaml"
            path.parent.mkdir(parents=True)
            path.write_text("stations: [2]\nselection_mode: random\ndate_range: {start: null, end: null}\nlookback_days: 30\n")
            original = path.read_bytes()
            source = editor.load("stage0_selection", data=data)
            fields = {"stations": [2, 4], "selection_mode": "date_range",
                      "date_start": "2026-01-01", "date_end": "2026-02-01"}
            backups = Path(temp) / "backups"
            preview = editor.update("stage0_selection", source["sha256"], fields, data=data, backups=backups)
            self.assertTrue(preview["changed"])
            self.assertEqual(path.read_bytes(), original)
            saved = editor.update("stage0_selection", source["sha256"], fields, commit=True, data=data, backups=backups)
            self.assertTrue(saved["saved"])
            self.assertEqual((backups / saved["backup"]).read_bytes(), original)
            history = editor.history("stage0_selection", backups=backups)
            self.assertEqual(history["backups"][0]["backup"], saved["backup"])
            self.assertEqual(len(history["backups"][0]["saved_at_utc"]), 22)
            self.assertEqual(yaml.safe_load(path.read_text())["stations"], [2, 4])
            with self.assertRaisesRegex(ValueError, "changed"):
                editor.update("stage0_selection", source["sha256"], fields, commit=True, data=data, backups=backups)

    def test_station_enable_requires_clear_working_and_inbox(self):
        with tempfile.TemporaryDirectory() as temp:
            data = Path(temp) / "data"
            data.mkdir()
            path = data / "station2-operations.yaml"
            path.write_text("activation_enabled: false\nstations: {'2': {enabled: false, root: /some/root}}\n")
            source = editor.load("station_2", data=data)
            fields = {"activation_enabled": True, "station_enabled": True}
            with self.assertRaisesRegex(ValueError, "working"):
                editor.update("station_2", source["sha256"], fields, data=data, backups=Path(temp) / "backups")
            for name in ("working", "inbox"):
                (data / "MINGO02" / name).mkdir(parents=True)
            (data / "MINGO02" / "working" / "interrupted").touch()
            with self.assertRaisesRegex(ValueError, "occupied working"):
                editor.update("station_2", source["sha256"], fields, data=data, backups=Path(temp) / "backups")


if __name__ == "__main__":
    unittest.main()
