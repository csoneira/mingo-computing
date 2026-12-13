"""The installed aggressive CLI must preserve locks without owner proof."""
import os
from pathlib import Path
import subprocess


SCRIPT = Path(__file__).resolve().parents[1] / "solve_stale_locks.py"


def test_aged_unknown_and_legacy_named_locks_are_retained(tmp_path):
    locks = tmp_path / "locks"
    locks.mkdir()
    for name in ("unknown.lock", "step1_station_1.lock", "task_2_station_1.lock"):
        path = locks / name
        path.write_bytes(b"persistent anchor")
        os.utime(path, (1, 1))
    log = tmp_path / "audit.log"
    result = subprocess.run(
        [os.environ.get("PYTHON", "python3"), "-B", str(SCRIPT), "--lock-dir", str(locks),
         "--log-file", str(log), "--force-age-minutes", "1", "--kill-stale-processes"],
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, capture_output=True, timeout=15)
    assert result.returncode == 0, result.stderr
    assert all(path.read_bytes() == b"persistent anchor" for path in locks.iterdir())
    assert log.read_text().count("Retaining unverified lock") == 3
