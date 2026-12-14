"""Synthetic argv and signal sink; never inspect or signal actual workers."""
import os
from pathlib import Path
import subprocess


SCRIPT = Path(__file__).resolve().parents[1] / "watchdog_process_counts.sh"


def test_wrappers_are_not_workers_and_only_duplicate_worker_is_signalled(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    ps = bin_dir / "ps"
    ps.write_text("""#!/bin/sh
cat <<'EOF'
100 200 /bin/bash /private/guide_raw_to_corrected.sh --station 1
101 190 /bin/bash /private/run-job.sh -- /bin/bash /private/guide_raw_to_corrected.sh --station 1
102 180 /bin/bash /private/cron_run_logged.sh log -- /bin/bash /private/guide_raw_to_corrected.sh --station 1
103 100 /bin/bash /private/guide_raw_to_corrected.sh --station 1
104 90 /bin/bash -c /private/guide_raw_to_corrected.sh --station 1
EOF
""")
    ps.chmod(0o755)
    signal_log = tmp_path / "signals"
    signal_bin = bin_dir / "fake_kill"
    signal_bin.write_text("#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$SIGNAL_LOG\"\n[ \"$1\" != '-0' ]\n")
    signal_bin.chmod(0o755)
    env = {**os.environ, "DATAFLOW_ROOT": str(tmp_path), "BASE_DIR": str(tmp_path),
           "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"],
           "WATCHDOG_LOCK_FILE": str(tmp_path / "watchdog.lock"),
           "WATCHDOG_CRON_REPORT_ENABLED": "0", "WATCHDOG_GRACE_SECONDS": "0",
           "WATCHDOG_KILL_BIN": str(signal_bin), "SIGNAL_LOG": str(signal_log)}
    env.pop("WATCHDOG_DRY_RUN", None)
    dry = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, timeout=15)
    assert dry.returncode == 0, dry.stderr
    assert not signal_log.exists()
    log = tmp_path / "CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/CRON_LOGS/ANCILLARY/OPERATIONS/WATCHDOG_PROCESS_COUNTS/watchdog_process_counts.log"
    assert "found=2" in log.read_text()
    assert "103" in log.read_text()
    assert "observation only" in log.read_text()
    env["WATCHDOG_DRY_RUN"] = "invalid"
    invalid = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, timeout=15)
    assert invalid.returncode == 2
    assert not signal_log.exists()
    env["WATCHDOG_DRY_RUN"] = "0"
    live = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, timeout=15)
    assert live.returncode == 0, live.stderr
    assert signal_log.read_text().splitlines() == ["-TERM 103", "-0 103"]
