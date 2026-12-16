import tempfile
import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import reconcile_cron as r

HOOK=b"* * * * * /bin/true # mingo-crontab-reconcile\n"
OLD=HOOK+b"0 1 * * * /bin/true\n"
NEW=HOOK+b"0 2 * * * /bin/true\n"

class ReconcileTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state=Path(self.temp.name)
        r.atomic_write(self.state/r.DESIRED,NEW)
        r.atomic_write(self.state/r.APPLIED,OLD)
        self.current=OLD
        self.calls=0
    def read(self): return self.current
    def install(self,raw):
        self.calls+=1
        self.current=raw
        return True,b""
    def run_reconcile(self):
        return r.reconcile(self.state,self.read,self.install)
    def test_change_then_idempotence(self):
        self.assertEqual(self.run_reconcile(),"installed")
        self.assertEqual(self.run_reconcile(),"unchanged")
        self.assertEqual(self.calls,1)
    def test_manual_drift(self):
        self.current=OLD+b"# emergency\n"
        self.assertEqual(self.run_reconcile(),"manual-drift")
        self.assertEqual(self.calls,0)
    def test_hold(self):
        (self.state/"maintenance-hold").touch()
        self.assertEqual(self.run_reconcile(),"held")
        self.assertEqual(self.calls,0)
    def test_rejected_install(self):
        self.assertEqual(r.reconcile(self.state,self.read,lambda raw:(False,b"bad minute")),"install-rejected")
        self.assertEqual((self.state/r.APPLIED).read_bytes(),OLD)
        self.assertEqual((self.state/"last-install.stderr").read_bytes(),b"bad minute")
    def test_interrupted_state_commit(self):
        self.current=NEW
        self.assertEqual(self.run_reconcile(),"adopted-identical")
        self.assertEqual(self.calls,0)
    def test_missing_hook_or_long_line(self):
        for raw in (b"* * * * * /bin/true\n",HOOK+b"* * * * * "+b"x"*1001+b"\n"):
            r.atomic_write(self.state/r.DESIRED,raw)
            with self.assertRaises(ValueError): self.run_reconcile()
        self.assertEqual(self.calls,0)
    def test_symlink_refused(self):
        (self.state/r.DESIRED).unlink()
        (self.state/r.DESIRED).symlink_to(self.state/r.APPLIED)
        with self.assertRaises(OSError): self.run_reconcile()
    def test_concurrent_manual_change(self):
        reads=iter([OLD,OLD+b"# drift\n"])
        self.assertEqual(r.reconcile(self.state,lambda:next(reads),self.install),"concurrent-change")
        self.assertEqual(self.calls,0)

if __name__=="__main__": unittest.main()
