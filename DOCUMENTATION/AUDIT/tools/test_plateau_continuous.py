"""P106 hardware-free tests for continuous LIP command-line contract."""
from pathlib import Path
import subprocess
import unittest
ROOT=Path(__file__).resolve().parents[3]
SCRIPT=ROOT/"FOR_MINGO_SYSTEMS/station_automation_scripts/hv_analysis/plateau_continuous_CLI.sh"
ARGS=["-s","5.600","-e","6.050","-i","0.050","-t","1440","-f","5.975","-w","300"]

class Scan(unittest.TestCase):
    def run_script(self,*args):
        return subprocess.run(["bash",str(SCRIPT),*ARGS,*args],capture_output=True,text=True,timeout=10)
    def test_syntax(self):
        subprocess.run(["bash","-n",str(SCRIPT)],check=True)
    def test_plan(self):
        result=self.run_script("--dry-run","--yes")
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(result.stdout.count("DRY RUN: set "),10)
        self.assertIn("DRY RUN: set 6.050",result.stdout)
        self.assertIn("DRY RUN: restore 5.975",result.stdout)
        self.assertIn("867000 seconds",result.stdout)
    def test_live_requires_approval(self):
        result=self.run_script("--yes")
        self.assertNotEqual(result.returncode,0)
        self.assertIn("independently approved",result.stderr)
    def test_approved_limit(self):
        result=self.run_script("--dry-run","--approved-max","6.000")
        self.assertNotEqual(result.returncode,0)
        self.assertIn("exceeds approved",result.stderr)
if __name__=="__main__":unittest.main()
