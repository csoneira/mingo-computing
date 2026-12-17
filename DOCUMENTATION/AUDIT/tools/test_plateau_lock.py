"""Hardware-free regression against the exact station script's DAQ launcher."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[3]
SCRIPT=ROOT/"FOR_MINGO_SYSTEMS/station_automation_scripts/hv_analysis/plateau_CLI.sh"

class PlateauLock(unittest.TestCase):
    def test_syntax(self):
        subprocess.run(["bash","-n",str(SCRIPT)],check=True)

    def test_daemon_does_not_inherit_scan_lock(self):
        script=SCRIPT.read_text()
        start=script.index("start_daq() {")
        end=script.index("\nrestore_after_failure()",start)
        function=script[start:end]
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)
            mock=directory/"mock.sh"
            mock.write_text("""#!/bin/bash
if [[ -e /proc/$$/fd/9 ]]; then
    echo inherited > "$TEST_MARKER"
else
    echo closed > "$TEST_MARKER"
fi
echo "$$" > "$TEST_PID"
while [[ ! -e "$TEST_STOP" ]]; do sleep 0.1; done
""")
            harness=r"""
set -Eeuo pipefail
DAQ_DIR="$TEST_DIR"
DAQ_START_SCRIPT="$TEST_DIR/mock.sh"
DAQ_START_LOG="$TEST_DIR/mock.log"
DAQ_START_TIMEOUT_SECONDS=5
DRY_RUN=0
log() { :; }
daq_pids() {
    if [[ -s "$TEST_PID" ]]; then cat "$TEST_PID"; fi
}
exec 9>"$TEST_DIR/scan.lock"
flock -n 9
START_FUNCTION
start_daq
[[ "$(cat "$TEST_MARKER")" == closed ]]
# The parent still holds the lock while the scan is active.
if flock -n "$TEST_DIR/scan.lock" true 9>&-; then exit 31; fi
exec 9>&-
# The simulated DAQ is alive, but the scan lock is now available.
kill -0 "$(cat "$TEST_PID")"
flock -n "$TEST_DIR/scan.lock" true
"""
            env=dict(os.environ,TEST_DIR=tmp,TEST_MARKER=str(directory/"marker"),
                     TEST_PID=str(directory/"pid"),TEST_STOP=str(directory/"stop"))
            try:
                subprocess.run(["bash","-c",harness.replace("START_FUNCTION",function)],
                               env=env,check=True,timeout=15)
            finally:
                (directory/"stop").touch()
                # Allow the mock to see the stop marker before removal.
                import time
                time.sleep(0.3)

if __name__=="__main__":unittest.main()
