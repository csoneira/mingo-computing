import csv,hashlib,io,tempfile,unittest
from pathlib import Path
from test_lineage_guard import row,meta,name,stage
from lineage_guard import audit
from reissue_candidate import build_candidate
import json

class TestReissue(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.rows=[row(),row(ident='011')];self.ids=(7,)+(1,)*9
        p=stage(self.root,10)/name(self.ids);p.mkdir(parents=True);(p/'x.chunks.json').write_text(json.dumps({'version':1,'row_count':0,'chunks':[],'metadata':meta(10,self.ids,1.536822954212545)}))
        out=io.StringIO();w=csv.DictWriter(out,fieldnames=list(self.rows[0]),lineterminator='\n');w.writeheader();w.writerows(self.rows);self.raw=out.getvalue().encode();self.report=audit(self.root,self.rows);self.report['mesh_sha256']=hashlib.sha256(self.raw).hexdigest()
    def test_preserves_every_physical_field_and_other_row(self):
        out=list(csv.DictReader(io.StringIO(build_candidate(self.raw,self.report,[0]).decode())))
        self.assertEqual(out[0]['step_1_id'],'012');self.assertEqual(out[1],self.rows[1]);out[0]['step_1_id']='007';self.assertEqual(out[0],self.rows[0])
    def test_changed_mesh_refused(self):
        with self.assertRaisesRegex(ValueError,'changed'):build_candidate(self.raw+b'\n',self.report,[0])
    def test_unrelated_row_refused(self):
        with self.assertRaisesRegex(ValueError,'eligible'):build_candidate(self.raw,self.report,[1])
    def test_duplicate_selection_refused(self):
        with self.assertRaisesRegex(ValueError,'unique'):build_candidate(self.raw,self.report,[0,0])
if __name__=='__main__':unittest.main()
