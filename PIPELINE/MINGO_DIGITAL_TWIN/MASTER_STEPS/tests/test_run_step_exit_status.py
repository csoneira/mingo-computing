"""Exercise the actual run_step.sh dispatch loop without scientific execution."""
from pathlib import Path
import os
import subprocess
import unittest

SCRIPT = Path(__file__).resolve().parents[2] / "ORCHESTRATOR/core/run_step.sh"
ANCHOR = "while true; do\n  cycle_start_epoch="
STUB = r'''
set -euo pipefail
STEP="$1"
MODE="$2"
CONTINUOUS=""
LOOP=""
DEBUG=""
STRICT_LINE_CLOSURE=0
RUN_STEP_INCLUDE_FINAL_IN_ALL=0
RUN_STEP_MAX_COMPLETED_LINES=1
ARGS=(from 9)
calls=0
log_info() { printf '%s\n' "$*"; }
log_warn() { printf '%s\n' "$*"; }
log_error() { printf '%s\n' "$*"; }
autoclean_conflicting_runs() { :; }
refresh_work_cache_or_disable() { :; }
step_has_cached_work() {
  [[ "$MODE" != empty && "$MODE" != finalfail && "$1" == 10 ]]
}
run_step_with_progress() {
  case "$MODE" in
    fail) return 2 ;;
    noop) return 1 ;;
    progress) return 0 ;;
    *) return 9 ;;
  esac
}
run_step() {
  if [[ "$1" == final && "$MODE" == finalfail ]]; then return 7; fi
  if [[ "$MODE" == fromfail && "$1" == 9 ]]; then return 7; fi
  return 0
}
if [[ "$MODE" == finalfail ]]; then RUN_STEP_INCLUDE_FINAL_IN_ALL=1; fi
'''

class DispatchTests(unittest.TestCase):
    def execute(self, mode, step="all"):
        source=SCRIPT.read_text()
        self.assertEqual(source.count(ANCHOR),1)
        loop=ANCHOR+source.split(ANCHOR,1)[1]
        return subprocess.run(["bash","-c",STUB+"\n"+loop,"test",step,mode],
                              text=True,capture_output=True,timeout=10)
    def test_failed_step_is_not_success(self):
        r=self.execute("fail")
        self.assertEqual(r.returncode,1,r.stdout+r.stderr)
        self.assertIn("failed_steps=1",r.stdout)
    def test_noop_is_not_failure(self):
        r=self.execute("noop")
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        self.assertIn("completed_lines=0, failed_steps=0",r.stdout)
    def test_empty_work_is_not_failure(self):
        r=self.execute("empty")
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
    def test_completed_line_is_success(self):
        r=self.execute("progress")
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        self.assertIn("completed_lines=1, failed_steps=0",r.stdout)
    def test_unexpected_status_is_failure(self):
        r=self.execute("unexpected")
        self.assertEqual(r.returncode,1,r.stdout+r.stderr)
    def test_from_failure_propagates(self):
        r=self.execute("fromfail","from")
        self.assertEqual(r.returncode,1,r.stdout+r.stderr)
    def test_final_failure_propagates(self):
        r=self.execute("finalfail")
        self.assertEqual(r.returncode,1,r.stdout+r.stderr)
        self.assertIn("final step failed",r.stdout)

if __name__=="__main__":
    unittest.main()
