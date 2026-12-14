"""Read-only simulation cache audit and reissue proposal; no live writes.

Candidate for MASTER_STEPS/STEP_SHARED. Run with simulation owners stopped.
A report is not publication authority. Existing metadata/hash formats retained.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from decimal import Decimal, InvalidOperation


def number_id(value):
    try:
        d = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        raise ValueError(f'Invalid step ID: {value!r}') from None
    if not d.is_finite() or d <= 0 or d != d.to_integral_value():
        raise ValueError(f'Invalid step ID: {value!r}')
    return int(d)


def chain(row):
    return tuple(number_id(row[f'step_{i}_id']) for i in range(1,11))


def stage(root, i):
    return root / f'STEP_{i}_TO_{i+1 if i < 10 else "FINAL"}'


def name(ids):
    return 'SIM_RUN_' + '_'.join(f'{v:03d}' for v in ids)


def path_ids(path):
    if not path.name.startswith('SIM_RUN_'):
        raise ValueError(f'Invalid run directory: {path.name}')
    return tuple(number_id(v) for v in path.name[8:].split('_'))


def same(a,b):
    try:
        a,b=float(a),float(b)
    except (TypeError, ValueError):
        return False
    return math.isfinite(a) and math.isfinite(b) and abs(a-b) <= 1e-12+1e-9*abs(b)


def fingerprint(meta):
    # Exact current repository upstream fingerprint contract; no hash migration.
    raw=json.dumps({k:meta.get(k) for k in ('step','config_hash','upstream_hash')},sort_keys=True,default=str,ensure_ascii=True)
    return hashlib.sha256(raw.encode()).hexdigest()


def read_meta(directory):
    if not directory.is_dir() or directory.is_symlink():
        raise ValueError(f'Not a regular run directory: {directory}')
    if list(directory.glob('.*.publication.json')):
        raise ValueError('Interrupted publication')
    manifests=sorted(directory.glob('*.chunks.json'))
    single=sorted(directory.glob('*.pkl.meta.json'))+sorted(directory.glob('*.csv.meta.json'))
    candidates=manifests+single
    if len(candidates)!=1:
        raise ValueError(f'Expected one authoritative metadata record, found {len(candidates)}')
    p=candidates[0]
    if p.is_symlink():
        raise ValueError('Symlink metadata')
    payload=json.loads(p.read_text())
    if p in manifests:
        chunks=payload.get('chunks'); count=payload.get('row_count')
        if (type(count) is not int or count < 0 or not isinstance(chunks,list)
                or not all(isinstance(c,str) for c in chunks) or len(set(chunks))!=len(chunks)
                or bool(chunks)!=(count>0)):
            raise ValueError('Invalid manifest row_count or chunks')
        seen=set()
        for chunk in chunks:
            path=Path(chunk)
            if not path.is_absolute(): path=directory/path
            if (not path.is_file() or path.is_symlink() or path.suffix not in ('.pkl','.csv')
                    or not path.resolve().is_relative_to(directory.resolve())):
                raise ValueError(f'Missing or out-of-run chunk: {path}')
            st=path.stat(); identity=(st.st_dev,st.st_ino)
            if identity in seen: raise ValueError('Duplicate chunk inode')
            seen.add(identity)
        meta=payload.get('metadata')
    else:
        data=p.with_name(p.name.removesuffix('.meta.json'))
        if not data.is_file() or data.is_symlink():
            raise ValueError('Missing regular payload')
        meta=payload
    if not isinstance(meta,dict):
        raise ValueError('Missing metadata')
    return meta


def inspect_meta(meta, ids, row):
    """Check every nested stage, not just outer directory or STEP10 hash."""
    problems=[]; warnings=[]; current=meta; lineage={}
    for i in range(len(ids),0,-1):
        if not isinstance(current,dict) or current.get('step')!=f'STEP_{i}':
            problems.append(f'missing STEP_{i} metadata'); break
        lineage[i]=current
        try:
            if path_ids(Path(current['sim_run']))!=ids[:i]:
                problems.append(f'STEP_{i} sim_run mismatch')
            if number_id(current[f'step_{i}_id'])!=ids[i-1]:
                problems.append(f'STEP_{i} local ID mismatch')
        except (ValueError, KeyError, TypeError):
            problems.append(f'STEP_{i} invalid identity')
        if i>1:
            upstream=current.get('upstream')
            if not isinstance(upstream,dict) or not current.get('upstream_hash') or current['upstream_hash']!=fingerprint(upstream):
                problems.append(f'STEP_{i} upstream fingerprint mismatch')
            current=upstream
    one=lineage.get(1,{})
    cfg=one.get('config',{})
    if not isinstance(cfg,dict): cfg={}
    for key in ('cos_n','flux_cm2_min'):
        if not same(cfg.get(key),row.get(key)):
            problems.append(f'STEP_1 {key} mismatch: {cfg.get(key)!r} vs {row.get(key)!r}')
    # Legacy STEP1 manifests may omit effective n_tracks. Never infer it from
    # output count because generation can discard the last second.
    tracks=cfg.get('n_tracks',one.get('n_tracks'))
    if tracks is None:
        warnings.append('STEP_1 effective n_tracks not recorded; verify exact registry/config provenance')
    else:
        try: matched=number_id(tracks)==number_id(row['n_tracks'])
        except (ValueError,KeyError): matched=False
        if not matched: problems.append('STEP_1 n_tracks mismatch')
    if len(ids)>=2:
        two=lineage.get(2,{})
        z=two.get('z_positions_raw_mm')
        if not isinstance(z,list) or len(z)!=4 or not all(same(v,row.get(f'z_p{i}')) for i,v in enumerate(z,1)):
            problems.append('STEP_2 raw plane geometry mismatch or unavailable')
    if len(ids)>=3:
        cfg3=lineage.get(3,{}).get('config',{})
        eff=cfg3.get('efficiencies') if isinstance(cfg3,dict) else None
        if not isinstance(eff,list) or len(eff)!=4 or not all(same(v,row.get(f'eff_p{i}')) for i,v in enumerate(eff,1)):
            problems.append('STEP_3 efficiency mismatch or unavailable')
    return problems,warnings,lineage


def pending(row):
    v=str(row.get('done','')).strip()
    if v in ('','0','0.0'): return True
    if v in ('1','1.0'): return False
    raise ValueError(f'Unexpected done flag {v!r}')


def key(row,fields):
    values=tuple(Decimal(str(row[f])) for f in fields)
    if not all(v.is_finite() for v in values): raise ValueError('Nonfinite mesh parameter')
    return values


def audit(root, rows, *, historical_high_water=0):
    """Reserve identities and report affected pending rows; never delete stale data."""
    if type(historical_high_water) is not int or historical_high_water < 0:
        raise ValueError("Invalid historical STEP_1 high-water mark")
    prefixes={}; issues=[]; warnings=[]; high=historical_high_water; cached={}; assignments={}
    for n,row in enumerate(rows):
        ids=chain(row); high=max(high,ids[0]); live=pending(row)
        for i,fields in ((1,('cos_n','flux_cm2_min','n_tracks')),(2,tuple(f'z_p{j}' for j in range(1,5))),(3,tuple(f'eff_p{j}' for j in range(1,5)))):
            k=key(row,fields); ref=(i,ids[i-1]); assignments.setdefault(ref,{}).setdefault(k,[]).append(n)
        if live:
            for i in range(1,11): prefixes.setdefault(ids[:i],[]).append(n)
    for ref,keys in assignments.items():
        if len(keys)>1:
            issues.append({'kind':'mesh_id_collision','step':ref[0],'id':ref[1],'rows':sorted(n for ns in keys.values() for n in ns)})
    for i in range(1,11):
        folder=stage(root,i)
        if not folder.exists(): continue
        for run in sorted(folder.glob('SIM_RUN_*')):
            if not run.is_dir(): continue
            ids=path_ids(run)
            if len(ids)!=i: raise ValueError(f'Unexpected native ID chain {run}')
            high=max(high,ids[0])
            if ids not in prefixes: continue
            try:
                meta=read_meta(run); cached[ids]=meta
                for n in prefixes[ids]:
                    problems,notes,_=inspect_meta(meta,ids,rows[n])
                    if problems: issues.append({'kind':'cache_mismatch','run':str(run),'rows':[n],'details':problems})
                    if notes: warnings.append({'run':str(run),'rows':[n],'details':notes})
            except (OSError,ValueError,KeyError,TypeError) as exc:
                issues.append({'kind':'unverifiable_cache','run':str(run),'rows':prefixes[ids],'details':[str(exc)]})
        registry=folder/'sim_run_registry.json'
        if registry.exists():
            if registry.is_symlink(): raise ValueError('Symlink registry')
            for entry in json.loads(registry.read_text())['runs']:
                ids=path_ids(Path(entry['sim_run'])); high=max(high,ids[0])
    # Existing hash omits stochastic realization identity. When parent is still
    # present compare exact nested metadata, including created_at; never infer
    # equivalence from matching config hash alone.
    for ids,meta in cached.items():
        if len(ids)>1 and ids[:-1] in cached and meta.get('upstream')!=cached[ids[:-1]]:
            issues.append({'kind':'parent_realization_mismatch','run':name(ids),'rows':prefixes[ids]})
    affected=sorted({n for item in issues for n in item['rows'] if pending(rows[n])})
    proposals=[]
    for n in affected:
        row=rows[n]
        if any(str(row.get(k,'')).strip() not in ('','None','nan','<NA>') for k in ('param_set_id','param_date')):
            continue
        high+=1
        proposals.append({'row':n,'old_step_1_id':str(row['step_1_id']),'proposed_step_1_id':f'{high:03d}',
                          'physical_parameters_unchanged':True,'requires_external_history_and_owner_review':True})
    return {'issues':issues,'warnings':warnings,'proposals':proposals,'affected_pending_rows':affected,
            'notice':'Metadata-only read-only candidate; not permission to modify a mesh or publish data. Missing n_tracks and non-mesh settings require qualification.'}


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--intersteps',type=Path,required=True); p.add_argument('--mesh',type=Path,required=True); p.add_argument('--historical-high-water',type=int,default=0); a=p.parse_args()
    raw=a.mesh.read_bytes(); rows=list(csv.DictReader(raw.decode('utf-8').splitlines())); report=audit(a.intersteps,rows,historical_high_water=a.historical_high_water)
    report['mesh_sha256']=hashlib.sha256(raw).hexdigest(); print(json.dumps(report,indent=2)); return 2 if report['issues'] else 0

if __name__=='__main__': raise SystemExit(main())
