from datetime import datetime
import json
from pathlib import Path
import random
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import database_inventory as m

class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.settings={"snapshot_root":str(self.root),"refresh_interval_hours":24,
            "selection_mode":"random","lookback_days":30,"date_range":{"start":"2026-01-01","end":"2026-01-01"},
            "max_source_bytes":1000,"minimum_backup_age_hours":24}
        self.now=datetime(2026,12,17)
    def test_complete_listing(self):
        rows=m.parse_listing(b"nested/mi0226001000000.hld\0"+b"500\0"+b"1.0\0"+b"unrelated file\0"+b"0\0"+b"2.0\0")
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[1]["path"],"unrelated file")
        with self.assertRaises(ValueError):m.parse_listing(b"partial\0"+"1".encode())
    def test_snapshot_reuse_and_failed_refresh(self):
        calls=[]
        def listing(*args):
            calls.append(args)
            return b"file\0"+b"1\0"+b"0\0"
        args=(self.settings,"2","user@backup",Path("/archive"))
        value,mode=m.refresh(*args,listing=listing,clock=lambda:100)
        self.assertEqual(mode,"refreshed")
        old=(self.root/"MINGO02.json").read_bytes()
        self.assertEqual(m.refresh(*args,listing=listing,clock=lambda:200)[1],"cached")
        self.assertEqual(len(calls),1)
        def fail(*args):raise RuntimeError("SSH failed")
        with self.assertRaises(RuntimeError):m.refresh(*args,force=True,listing=fail)
        self.assertEqual((self.root/"MINGO02.json").read_bytes(),old)
        self.assertEqual(value["file_count"],1)
    def test_modes_and_variants(self):
        names=["mi0226001000000","mi0226350000000"]
        stamps={names[0]:datetime(2026,1,1),names[1]:datetime(2026,12,16)}
        files=[{"path":n+s,"size":100,"mtime":0} for n in names for s in (".hld",".hld.tar.gz")]
        files.append({"path":"irrelevant","size":20,"mtime":0})
        snapshot={"complete":True,"station":"2","files":files}
        def select(mode,excluded=set()):
            self.settings["selection_mode"]=mode
            return m.select(snapshot,self.settings,"2",lambda n,s:stamps[n],lambda n:True,excluded,now=self.now,rng=random.Random(3))
        self.assertEqual({x["acquisition"] for x in select("random")},set(names))
        self.assertEqual([x["acquisition"] for x in select("recent")],[names[1]])
        self.assertEqual([x["acquisition"] for x in select("date_range")],[names[0]])
        self.assertEqual(select("newest")[0]["acquisition"],names[1])
        self.assertEqual(select("random",{stamps[names[1]]})[0]["path"],names[0]+".hld.tar.gz")
        self.assertEqual(len(snapshot["files"]),5)
    def test_limit_checks_only_needed_compatible_acquisitions(self):
        names=["mi0226001000000","mi0226350000000"]
        stamps={names[0]:datetime(2026,1,1),names[1]:datetime(2026,12,16)}
        snapshot={"complete":True,"station":"2","files":[{"path":n+".hld","size":100,"mtime":0} for n in names]}
        calls=[]
        result=m.select(snapshot,self.settings,"2",lambda n,s:stamps[n],
            lambda n:(calls.append(n) or True),set(),now=self.now,rng=random.Random(3),limit=1)
        self.assertEqual(len(result),1)
        self.assertEqual(len(calls),1)
        self.assertEqual(len(snapshot["files"]),2)

if __name__=="__main__":unittest.main()
