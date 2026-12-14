"""Prepare a new mesh in external scratch, not a live replacement.

Use only with all simulation writers stopped. No historical publication
identity may be reissued. External history verification remains mandatory.
"""
from __future__ import annotations
import argparse, csv, hashlib, io, json, os
from pathlib import Path
from lineage_guard import audit, chain


def build_candidate(raw, report, selected):
    if report.get('mesh_sha256') != hashlib.sha256(raw).hexdigest():
        raise ValueError('Mesh changed since the audit')
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8'),newline=''))
    fields=reader.fieldnames
    if not fields or len(set(fields))!=len(fields): raise ValueError('Invalid mesh schema')
    rows=list(reader)
    proposals={p['row']:p for p in report['proposals']}
    if not selected or len(set(selected))!=len(selected) or not set(selected)<=set(proposals):
        raise ValueError('Selected rows must be explicit, unique and eligible')
    original=[dict(r) for r in rows]
    for i in selected:
        row=rows[i]; p=proposals[i]
        if row.get('done','').strip() not in ('','0','0.0') or any(row.get(k,'').strip() not in ('','None','nan','<NA>') for k in ('param_set_id','param_date')):
            raise ValueError('Published or assigned row cannot be reissued')
        if row['step_1_id']!=p['old_step_1_id']:
            raise ValueError('Proposal identity differs from mesh')
        row['step_1_id']=p['proposed_step_1_id']
    for i,(before,after) in enumerate(zip(original,rows)):
        if i not in selected and before!=after: raise AssertionError('Unselected row changed')
        if any(before[k]!=after[k] for k in fields if k!='step_1_id'): raise AssertionError('Non-identity changed')
    ids=[chain(r) for r in rows]
    fresh={ids[i][0] for i in selected}
    if len(fresh)!=len(selected) or fresh & {ids[i][0] for i in range(len(rows)) if i not in selected}:
        raise ValueError('Fresh identifier collision')
    out=io.StringIO(newline='');w=csv.DictWriter(out,fieldnames=fields,lineterminator='\n');w.writeheader();w.writerows(rows)
    return out.getvalue().encode('utf-8')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--mesh',type=Path,required=True);p.add_argument('--intersteps',type=Path,required=True);p.add_argument('--expected-sha256',required=True);p.add_argument('--row',type=int,action='append',required=True);p.add_argument('--scratch-output',type=Path,required=True);p.add_argument('--historical-high-water',type=int,default=0);a=p.parse_args()
    root=a.intersteps.resolve(strict=True);src=a.mesh.resolve(strict=True);out=a.scratch_output
    if not out.is_absolute() or out.resolve().is_relative_to(root) or out.resolve().parent==src.parent or out.exists() or out.is_symlink():
        raise ValueError('Output must be a new absolute scratch file outside INTERSTEPS and the mesh directory')
    raw=src.read_bytes();sha=hashlib.sha256(raw).hexdigest()
    if sha!=a.expected_sha256: raise ValueError('Mesh SHA changed')
    rows=list(csv.DictReader(io.StringIO(raw.decode('utf-8'),newline='')));report=audit(root,rows,historical_high_water=a.historical_high_water);report['mesh_sha256']=sha
    candidate=build_candidate(raw,report,a.row)
    if src.read_bytes()!=raw: raise ValueError('Mesh changed during audit')
    with out.open('xb') as f: f.write(candidate);f.flush();os.fsync(f.fileno())
    print(json.dumps({'candidate':str(out),'sha256':hashlib.sha256(candidate).hexdigest(),'rows':a.row,'requires_history_review_before_live_replacement':True},indent=2))
if __name__=='__main__':main()
