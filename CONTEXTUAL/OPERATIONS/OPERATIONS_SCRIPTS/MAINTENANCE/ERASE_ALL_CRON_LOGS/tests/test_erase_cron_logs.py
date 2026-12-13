"""Isolated cron log retention tests; no installed cron or real runtime logs."""
import os
from pathlib import Path
import subprocess

SCRIPT = Path(__file__).resolve().parents[1] / "erase_cron_logs.sh"


def test_dry_run_never_compacts_wrapper_owned_log(tmp_path):
    logs = tmp_path / "logs"
    logs.mkdir()
    self_log = logs / "erase_cron_logs.log"
    other_log = logs / "other.log"
    original = b"first\nsecond\nthird\n"
    self_log.write_bytes(original)
    other_log.write_bytes(original)
    cron = tmp_path / "crontab"
    cron.write_text("# isolated fixture\n")
    env = {**os.environ, "DATAFLOW_ROOT": str(tmp_path), "CRON_LOG_PATH": str(self_log)}
    command = ["bash", str(SCRIPT), "--log-dir", str(logs), "--crontab-file", str(cron),
               "--keep-lines", "1"]
    result = subprocess.run([*command, "--dry-run"], env=env, capture_output=True, timeout=15)
    assert result.returncode == 0, result.stderr
    assert self_log.read_bytes() == original
    assert other_log.read_bytes() == original
    # Preserve the scheduled normal-apply behavior, using only private files.
    result = subprocess.run(command, env=env, capture_output=True, timeout=15)
    assert result.returncode == 0, result.stderr
    assert self_log.read_bytes() == b"third\n"
    assert other_log.read_bytes() == b"third\n"
