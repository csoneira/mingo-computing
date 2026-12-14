import json, tempfile, unittest
from pathlib import Path
from lineage_guard import audit, fingerprint, name, stage, number_id

def row(flux='2.171161820654806', tracks='1000', ident='007'):
    r={'cos_n':'2','flux_cm2_min':flux,'n_tracks':tracks,'done':'0','param_set_id':'','param_date':''}
    r.update({f'step_{i}_id':ident if i==1 else '001' for i in range(1,11)})
    r.update({f'z_p{i}':str(i*100) for i in range(1,5)});r.update({f'eff_p{i}':'0.95' for i in range(1,5)})
    return r

def meta(i, ids, flux='2.171161820654806',tracks=1000):
    r={'step':f'STEP_{i}','sim_run':name(ids[:i]),f'step_{i}_id':ids[i-1],'config_hash':f'cfg{i}','created_at':'2026-01-01'}
    if i==1:r.update(config={'cos_n':2,'flux_cm2_min':flux,'n_tracks':tracks},upstream_hash=None)
    else:
        u=meta(i-1,ids,flux,tracks);r.update(upstream=u,upstream_hash=fingerprint(u),config={})
    if i==2:r['z_positions_raw_mm']=[100,200,300,400]
    if i==3:r['config']['efficiencies']=[.95]*4
    return r

class Test(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.ids=(7,)+(1,)*9
    def write(self,i,m,ids=None):
        p=stage(self.root,i)/name((ids or self.ids)[:i]);p.mkdir(parents=True,exist_ok=True);(p/'x.chunks.json').write_text(json.dumps({'version':1,'row_count':0,'chunks':[],'metadata':m}));return p
    def test_exact_incident(self):
        self.write(10,meta(10,self.ids,'1.536822954212545'));r=audit(self.root,[row()]);self.assertEqual(r['affected_pending_rows'],[0]);self.assertEqual(r['proposals'][0]['proposed_step_1_id'],'008');self.assertIn('flux_cm2_min',str(r['issues']))
    def test_valid(self):
        self.write(10,meta(10,self.ids));self.assertFalse(audit(self.root,[row()])['issues'])
    def test_tracks_distinct(self):
        self.assertIn('mesh_id_collision',str(audit(self.root,[row(),row(tracks='2000')])['issues']))
    def test_parent_different_realization_same_hash(self):
        a=meta(1,self.ids);a['created_at']='2026-02-01';self.write(1,a);self.write(2,meta(2,self.ids));self.assertIn('parent_realization_mismatch',str(audit(self.root,[row()])['issues']))
    def test_bad_upstream_hash(self):
        a=meta(2,self.ids);a['upstream_hash']='bad';self.write(2,a);self.assertIn('fingerprint mismatch',str(audit(self.root,[row()])['issues']))
    def test_assigned_never_reissue(self):
        self.write(10,meta(10,self.ids,1.5));r=row();r['param_set_id']='12';self.assertFalse(audit(self.root,[r])['proposals'])
    def test_registry_high_water(self):
        self.write(10,meta(10,self.ids,1.5));(stage(self.root,10)/'sim_run_registry.json').write_text(json.dumps({'runs':[{'sim_run':name((42,)+(1,)*9)}]}));self.assertEqual(audit(self.root,[row()])['proposals'][0]['proposed_step_1_id'],'043')
    def test_missing_tracks_not_inferred(self):
        m=meta(1,self.ids);del m['config']['n_tracks'];self.write(1,m);self.assertIn('not recorded',str(audit(self.root,[row()])['warnings']))
    def test_unrelated_artifact_not_blocking(self):
        ids=(44,)+(1,)*9;self.write(10,{},ids);self.assertFalse(audit(self.root,[row()])['issues'])
    def test_ambiguous_meta(self):
        p=self.write(1,meta(1,self.ids));(p/'y.chunks.json').write_text('{}');self.assertIn('unverifiable_cache',str(audit(self.root,[row()])['issues']))
    def test_missing_chunk(self):
        p=self.write(1,meta(1,self.ids));(p/'x.chunks.json').write_text(json.dumps({'version':1,'row_count':5,'chunks':[str(p/'missing.pkl')],'metadata':meta(1,self.ids)}));self.assertIn('Missing or out-of-run chunk',str(audit(self.root,[row()])['issues']))
    def test_outside_chunk(self):
        p=self.write(1,meta(1,self.ids));outside=self.root/'outside.pkl';outside.write_bytes(b'fake');(p/'x.chunks.json').write_text(json.dumps({'version':1,'row_count':5,'chunks':[str(outside)],'metadata':meta(1,self.ids)}));self.assertIn('Missing or out-of-run chunk',str(audit(self.root,[row()])['issues']))
    def test_fractional_nonfinite_id(self):
        for x in ('1.5','inf','nan','0','-1'):
            with self.assertRaises(ValueError):number_id(x)
    def test_done_no_reissue(self):
        self.write(10,meta(10,self.ids,1.5));r=row();r['done']='1';self.assertFalse(audit(self.root,[r])['proposals'])
if __name__=='__main__':unittest.main()
