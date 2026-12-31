from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from .. import queue_intake as queue


class QueueIntakeTests(unittest.TestCase):
    def test_operator_key_and_idempotent_request(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "queue"
            root.mkdir(mode=0o700)
            (root / "history").mkdir(mode=0o700)
            key = base / "key"
            key.write_text("example-private-key\n")
            key.chmod(0o600)
            self.assertTrue(queue.authorized("example-private-key", key_path=key))
            self.assertFalse(queue.authorized("wrong", key_path=key))
            key.chmod(0o644)
            self.assertFalse(queue.authorized("example-private-key", key_path=key))
            observed = datetime.now(timezone.utc).timestamp()
            operational = {"rows": [{"one_click_blockers": []} for _ in range(5)],
                           "sources": {"database_operations": {"sha256": "a"},
                                       "inventory_settings": {"sha256": "b"}}}
            listing = {"snapshot_observed_at_unix": observed, "matching_acquisitions": 2,
                       "snapshot_source": {"sha256": "c"}}
            with patch.object(queue, "operations", return_value=operational), \
                 patch.object(queue, "inventory", return_value=listing), \
                 patch.object(queue, "read_yaml", return_value=({"refresh_interval_hours": 24}, {})):
                first = queue.submit(2, queue=root, data=base, crontab=b"")
                second = queue.submit(2, queue=root, data=base, crontab=b"")
            self.assertTrue(first["accepted"])
            self.assertFalse(second["accepted"])
            self.assertEqual(first["job"]["id"], second["job"]["id"])
            self.assertEqual(queue.status(2, queue=root, data=base)["status"], "pending")

    def test_queue_only_handoff_stops_at_inbox(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "station"
            (root / "inbox").mkdir(parents=True)
            attempt = base / "attempt"
            attempt.mkdir()
            dat = attempt / "mi0226306011704.dat"
            dat.write_bytes(b"sealed scientific data")
            def sha(path):
                return hashlib.sha256(Path(path).read_bytes()).hexdigest()
            def deliver(source, station_root, station, reserve, run_config):
                target = station_root / "inbox" / source.name
                shutil.copyfile(source, target)
                return target
            db = SimpleNamespace(sha=sha, ingest_step1=SimpleNamespace(deliver_sealed_dat=deliver),
                                 write_json=lambda path,value: Path(path).write_text(json.dumps(value)))
            recorded = []
            result = queue.queue_only_process(db, "2", root, base / "run.csv", base / "step1.yaml", 100,
                                              dat.stem, dat, attempt, recorded.append)
            self.assertEqual(result, ("queued", None))
            self.assertEqual((root / "inbox" / dat.name).read_bytes(), dat.read_bytes())
            self.assertEqual(recorded, ["QUEUED " + dat.stem])
            self.assertEqual(json.loads((attempt / "delivery.json").read_text())["status"], "queued")

    def test_exact_request_requires_snapshot_identity(self):
        name = "mi0226306011704"
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "queue"
            root.mkdir(mode=0o700)
            (root / "history").mkdir(mode=0o700)
            observed = datetime.now(timezone.utc).timestamp()
            operational = {"rows": [{"one_click_blockers": []} for _ in range(5)],
                           "sources": {"database_operations": {"sha256": "a"},
                                       "inventory_settings": {"sha256": "b"}}}
            listing = {"snapshot_observed_at_unix": observed, "matching_acquisitions": 2,
                       "snapshot_source": {"sha256": "c"}}
            match = {"rows": [{"acquisition": name}]}
            with patch.object(queue, "operations", return_value=operational), \
                 patch.object(queue, "inventory", side_effect=[listing, match]), \
                 patch.object(queue, "read_yaml", return_value=({"refresh_interval_hours": 24}, {})):
                result = queue.submit(2, name, queue=root, data=base, crontab=b"")
            self.assertTrue(result["accepted"])
            self.assertEqual(result["job"]["requested_acquisition"], name)
            self.assertEqual(queue.read_job(root / "station_2.json")["requested_acquisition"], name)
            with self.assertRaises(ValueError):
                queue.submit(2, "../../unsafe", queue=root, data=base, crontab=b"")

    def test_exact_selection_preserves_installed_selector(self):
        name = "mi0226306011704"
        other = "mi0226307011704"
        snapshot = {"complete": True, "station": "2", "files": [
            {"path": "a/" + other + ".hld"}, {"path": "a/" + name + ".hld"},
            {"path": "b/" + name + ".hld.tar.gz"}]}
        def original(value, settings, station, parse, compatible, excluded, *, now, rng, limit):
            self.assertEqual(value["station"], "2")
            self.assertEqual(len(value["files"]), 2)
            self.assertTrue(all(name in row["path"] for row in value["files"]))
            self.assertEqual((settings, station, excluded, limit), ({"mode": "date_range"}, "2", {1}, 1))
            self.assertIs(parse, str)
            self.assertIs(compatible, bool)
            return [{"acquisition": name}]
        result = queue.select_exact(original, name, snapshot, {"mode": "date_range"}, "2", str, bool, {1}, limit=1)
        self.assertEqual(result, [{"acquisition": name}])


if __name__ == "__main__":
    unittest.main()
