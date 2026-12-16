"""Read-only, bounded incremental histogram and metadata snapshot builder."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
import fcntl

import numpy as np
import pandas as pd

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.completed import (
    CompletedAcquisition, IDENTITY, PREFIXES, WIDTHS, acquisition_identity, align, bit_support, masks,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import MEASUREMENT_COLUMNS
from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.STATUS_GUI.step1_status_timeline_gui import station_roots, metadata_directory
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.QUALITY_ASSURANCE.step1_calibration import read_record, _parameters, _value
from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.STATUS_GUI.simulation_status_timeline_gui import load_sim_exec_records

VERSION = 1
REPO = Path(__file__).resolve().parents[5]
PRODUCTS = {p: i for i, p in enumerate(PREFIXES)}
PRODUCTS.update(selftrigger_raw=0, fitted_science=4)


def signature(path):
    s = path.stat()
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def regular(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Not a regular source: {path.name}")
    return path


def utc(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError("Execution timestamp lacks UTC offset")
    return dt.astimezone(timezone.utc).isoformat()


def number(value):
    try:
        v = float(value)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def write_json(path, obj):
    """Atomic replacement; old readers retain a valid complete snapshot."""
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            json.dump(obj, f, allow_nan=False, separators=(",", ":"))
            f.flush()
            os.fsync(f.fileno())
            f.close()
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def summary_key(station, product, name, identity, *, immutable=False):
    key=f"{station}_{product}_{name}"
    if immutable:
        digest=hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        key+="_"+digest
    return key


def read_json(path):
    return json.loads(regular(path).read_text(encoding="utf-8"))


def cache_directory(path, sources):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("Cache cannot be a symlink")
    path = path.resolve()
    for source in [REPO, *sources]:
        source = Path(source).resolve()
        if path == source or path in source.parents or source in path.parents:
            raise ValueError("Cache must be outside source roots and checkout")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def histogram(values, support, bins=100, *, discrete=False):
    """Legacy equal-quantile bins, with exact counts; never discard valid zeros."""
    v = np.asarray(values, dtype=float)
    support = np.asarray(support, dtype=bool)
    if v.ndim != 1 or support.shape != v.shape or not 1 <= bins <= 500:
        raise ValueError("Invalid histogram inputs")
    x = v[support & np.isfinite(v)]
    result = dict(n_total=len(v), n_inactive=int((~support).sum()),
                  n_nonfinite=int((support & ~np.isfinite(v)).sum()), n_valid=len(x))
    if not len(x):
        return dict(result, kind="discrete" if discrete else "density",
                    edges=[], counts=[], categories=[], mean=None, std=None, median=None)
    if discrete:
        categories, counts = np.unique(x, return_counts=True)
        return dict(result, kind="discrete", edges=[], categories=categories.tolist(),
                    counts=counts.tolist(), mean=number(x.mean()), std=number(x.std()), median=number(np.median(x)))
    edges = np.unique(np.quantile(x, np.linspace(0, 1, bins + 1)))
    if len(edges) < 2:
        center = float(x[0])
        half = max(abs(center) * 1e-6, 0.5)
        edges = np.array([center - half, center + half])
    counts = np.histogram(x, bins=edges)[0]
    if not np.isfinite(edges).all() or not np.all(np.diff(edges) > 0) or counts.sum() != len(x):
        raise ValueError("Invalid histogram edges or count conservation")
    return dict(result, kind="density", edges=edges.tolist(), counts=counts.tolist(), categories=[],
                mean=number(x.mean()), std=number(x.std()), median=number(np.median(x)))


def columns_for(product):
    if product in ("raw", "selftrigger_raw", "cleaned"):
        return [(c, i if product != "cleaned" else i//2, "ns" if c.endswith("_t") else "native charge")
                for i, c in enumerate(MEASUREMENT_COLUMNS)]
    if product == "calibrated":
        return [(f"p{p}_s{s}_{v}_cal", (p-1)*4+s-1, "ns" if v.startswith("t") else "calibrated charge")
                for p in range(1,5) for s in range(1,5) for v in ("qsum","qdif","tsum","tdif")]
    if product == "listed":
        return [(f"p{p}_{v}", p-1, unit) for p in range(1,5)
                for v,unit in (("xpos","mm"),("ypos","mm"),("tsum","ns"),("qsum","calibrated charge"))]
    if product == "fitted":
        return [(c, 0, u) for c,u in (("x0","mm"),("y0","mm"),("t0","ns"),("s","ns/mm"),
                ("xp","1"),("yp","1"),("track_chi2","1"),("track_ndf","1"))]
    if product == "fitted_science":
        return [(f"tim_{kind}_{axis}_{p}", 0, "ns" if axis=="t" else "mm")
                for kind in ("res","ext_res") for axis in ("x","y","t") for p in range(1,5)]
    raise ValueError("Unknown product")


def summarize(view, product, bins):
    task = PRODUCTS[product]
    width = WIDTHS[task]
    specs = columns_for(product)
    names = [c for c,_,_ in specs]
    maskcols = [f"activity_{width}bit_{k}" for k in ("pre","filter","pos")]
    if product == "fitted_science":
        fitted = view.read("fitted", (*IDENTITY, *maskcols, "track_fit_accepted"))
        data = align(fitted, view.read(product, names))
    else:
        data = view.read(product, (*IDENTITY,*maskcols,*names,
                                *(("track_fit_accepted",) if task==4 else ())))
        fitted = data
    pre, _, pos = masks(fitted, task)
    a,b = bit_support(pre,width),bit_support(pos,width)
    accepted = None
    if task==4:
        accepted = fitted.track_fit_accepted.to_numpy()
        if accepted.dtype != bool or np.any(accepted & ~b[:,0]):
            raise ValueError("Track acceptance outside local POS")
    result = {}
    def add(name, values, unit, supports, discrete=False):
        result[name] = dict(unit=unit,populations={
            k: histogram(values, s, bins, discrete=discrete) for k,s in supports.items()})
    for name,bit,unit in specs:
        supports = ({"accepted":accepted} if task==4 else
                    {"PRE":a[:,bit],"POS":b[:,bit],"REJECTED":a[:,bit]&~b[:,bit]})
        add(name,data[name].to_numpy(dtype=float),unit,supports,name=="track_ndf")
    if product == "fitted":
        xp,yp = (data[k].to_numpy(dtype=float) for k in ("xp","yp"))
        add("theta_deg",np.degrees(np.arctan(np.hypot(xp,yp))),"deg",{"accepted":accepted})
        add("phi_deg",np.degrees(np.arctan2(yp,xp)),"deg",{"accepted":accepted})
        ndf = data.track_ndf.to_numpy(dtype=float)
        ratio = np.full(len(ndf),np.nan)
        np.divide(data.track_chi2.to_numpy(dtype=float),ndf,out=ratio,where=ndf>0)
        add("chi2_per_ndf",ratio,"1",{"accepted_ndf_positive":accepted&(ndf>0)})
    if product != "fitted_science":
        allrows = np.ones(len(data),dtype=bool)
        add("active_multiplicity",a.sum(axis=1),"elements",{"PRE":allrows},True)
        result["active_multiplicity"]["populations"]["POS"] = histogram(b.sum(axis=1),allrows,bins,discrete=True)
    hashes = sorted({str(v) for v in fitted.param_hash.dropna() if str(v)})
    view.verify_unchanged()
    return dict(n_rows=len(data), param_hashes=hashes, histograms=result)


def execution(root, station):
    result=[]
    for task in range(5):
        path=metadata_directory(root)/f"task_{task}.csv"
        if not path.exists():
            continue
        before=signature(regular(path))
        with path.open(newline="",encoding="utf-8") as f:
            reader=csv.DictReader(f)
            required={"acquisition","execution_date","completion_fraction"}
            if not required <= set(reader.fieldnames or ()):
                raise ValueError("Invalid execution metadata schema")
            for row in reader:
                name=row["acquisition"]
                if acquisition_identity(name)[0]!=str(station):
                    raise ValueError("Execution station mismatch")
                completion=number(row["completion_fraction"])
                retention=number(row.get("active_retention_fraction"))
                if completion not in (-1,0,1) or retention is not None and (completion!=1 or not 0<=retention<=1):
                    raise ValueError("Invalid completion or retention")
                result.append(dict(station=station,task=task,acquisition=name,
                    time=utc(row["execution_date"]),completion=completion,retention=retention))
        if signature(path)!=before:
            raise RuntimeError("Execution metadata changed while reading")
    return sorted(result,key=lambda r:r["time"])


def calibration(root, station, limit=100):
    paths=sorted(metadata_directory(root).glob("calibration_*.json"),
                 key=lambda p:acquisition_identity(p.stem.removeprefix("calibration_"))[1])[-limit:]
    points=[]
    for path in paths:
        name=path.stem.removeprefix("calibration_")
        item=read_record(regular(path),str(station))
        raw=path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=item["record_sha256"]:
            raise RuntimeError("Calibration changed while reading")
        for family,element,coefficient,unit,value,definition in _parameters(json.loads(raw)):
            v=_value(value)
            points.append(dict(station=station,acquisition=name,time=acquisition_identity(name)[1].isoformat()+"Z",
                family=family,element=element,coefficient=coefficient,unit=unit,value=number(v["value"]),
                status=v["status"],mode=item["mode"],group=item["calibration_group_id"],
                definition=hashlib.sha256(json.dumps(definition,sort_keys=True).encode()).hexdigest()))
    return points


def parameter_rows(path, source, limit):
    before=signature(regular(path))
    df=pd.read_csv(path, dtype={"param_hash":str})
    # Reuse the historical PDF's expansion where efficiencies are present.
    if "efficiencies" in df or all(f"eff_p{i}" in df for i in range(1,5)):
        from PIPELINE.MINGO_DIGITAL_TWIN.PLOTTERS.EXECUTION.MESH.plot_param_mesh import normalize_step_params
        df=normalize_step_params(df)
    total=len(df)
    if source=="mesh" and "done" in df:
        df=df.loc[pd.to_numeric(df.done,errors="coerce")==0]
    selected=len(df)
    rows=[]
    for raw in df.tail(limit).to_dict("records"):
        row={"source":source}
        for key,value in raw.items():
            if isinstance(value,(int,float,np.number)):
                row[key]=number(value)
            elif pd.isna(value):
                row[key]=None
            else:
                row[key]=str(value)
        rows.append(row)
    if signature(path)!=before:
        raise RuntimeError("Parameter table changed while reading")
    return dict(rows=rows,total=total,selected=selected,shown=len(rows))


def refresh(args):
    roots=station_roots(args.station_root)
    external=[Path(p) for p in (args.simulation_times,args.registry,args.mesh) if p]
    cache=cache_directory(args.cache,[*roots.values(),*external])
    with (cache/".refresh.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        backfill=getattr(args,"backfill",False)
        previous=read_json(cache/"index.json") if backfill and (cache/"index.json").exists() else {}
        index=[]; errors=[]; status=[]; points=[]; built=0; reused=0; deferred=0
        inventory={}; stale=[]
        def prior(field,station):
            return [r for r in previous.get(field,[]) if r.get("station")==station]
        for station_index,(station,root) in enumerate(roots.items()):
            station_built=0
            quota=(args.max_new//len(roots)+int(station_index<args.max_new%len(roots))) if backfill else args.max_new
            try:
                events=execution(root,station)
                status.extend(events[-5000:])
            except (OSError,ValueError,RuntimeError) as e:
                errors.append(f"MINGO0{station} execution: {e}"); events=prior("execution",station)
                status.extend(events)
            try:
                points.extend(calibration(root,station,args.calibration_limit))
            except (OSError,ValueError,RuntimeError) as e:
                errors.append(f"MINGO0{station} calibration: {e}")
                points.extend(prior("calibration",station))
            lake=root/"lake/PARQUET_LAKE/TASK_4"
            marker=root/f".essential-step1-v3-station-{station}"
            if backfill and (not lake.is_dir() or not marker.is_file() or marker.is_symlink() or
                             (root/"working/.publishing").exists() or (root/"working/.publishing").is_symlink()):
                errors.append(f"MINGO0{station}: source unavailable or publication active; previous histogram index retained")
                stale.append(station); index.extend(prior("index",station)); continue
            names=[]
            for path in lake.glob("fitted_*.parquet"):
                name=path.stem.removeprefix("fitted_")
                try:
                    if acquisition_identity(name)[0]==str(station):
                        names.append(name)
                except ValueError:
                    continue
            acquired=sorted(set(names),key=lambda n:acquisition_identity(n)[1],reverse=True)
            requested=getattr(args,"acquisition",None)
            if requested:
                wanted={n for n in requested if acquisition_identity(n)[0]==str(station)}
                if not wanted <= set(acquired):
                    raise ValueError(f"Requested acquisition missing at MINGO0{station}")
                acquired=[n for n in acquired if n in wanted]
            latest={}
            available=set(acquired)
            for e in events:
                if e["completion"]==1 and e["acquisition"] in available:
                    latest[(e["task"],e["acquisition"])]=e["time"]
            # Union of newest acquisition and newest successful execution, separately for each task.
            selected={}
            for product,task in PRODUCTS.items():
                recent=sorted((n for n in available if (task,n) in latest),
                              key=lambda n:latest[(task,n)],reverse=True)[:args.limit]
                selected[product]=set(acquired[:args.limit])|set(recent)
            visible=set().union(*selected.values())
            priority=sorted(visible,key=lambda n:acquisition_identity(n)[1],reverse=True)
            candidates=priority+([n for n in acquired if n not in visible] if backfill else [])
            inventory[str(station)]={"completed_candidates":len(acquired),"visible_candidates":len(visible)}
            for name in candidates:
                try:
                    view=CompletedAcquisition(root,name)
                except (OSError,ValueError,RuntimeError) as e:
                    errors.append(f"{name}: {e}"); continue
                for product,task in PRODUCTS.items():
                    show=name in selected[product]
                    if not show and not backfill:
                        continue
                    key=f"{station}_{product}_{name}"
                    try:
                        deps=[product] + (["fitted"] if product=="fitted_science" else [])
                        identity=dict(version=VERSION,bins=args.bins,signatures={p:list(view.signatures[view.paths[p]]) for p in deps})
                        key=summary_key(station,product,name,identity,immutable=backfill)
                        path=cache/(key+".json")
                        # Immutable signature-addressed files need no JSON decoding on reuse.
                        if backfill:
                            cached=path.is_file() and not path.is_symlink()
                        else:
                            old=read_json(path) if path.exists() else {}
                            cached=old.get("identity")==identity
                        if cached:
                            reused+=1
                        elif built<args.max_new and station_built<quota:
                            if backfill:
                                import shutil
                                if shutil.disk_usage(cache).free<getattr(args,"minimum_free_bytes",5368709120):
                                    raise RuntimeError("Cache filesystem reserve reached")
                            summary=summarize(view,product,args.bins)
                            view.verify_unchanged()
                            write_json(path,dict(summary,identity=identity))
                            built+=1; station_built+=1
                        else:
                            deferred+=1
                            if not backfill:
                                errors.append(f"{key}: deferred by refresh budget")
                            continue
                        if show:
                            view.verify_unchanged()
                            index.append(dict(key=key,station=station,task=task,product=product,acquisition=name,
                                acquisition_time=acquisition_identity(name)[1].isoformat()+"Z",
                                execution_time=latest.get((task,name))))
                    except (OSError,ValueError,RuntimeError,KeyError) as e:
                        errors.append(f"{key}: {e}")
        sim=[]; params=[]
        if args.simulation_times:
            try:
                path=regular(Path(args.simulation_times))
                before=signature(path)
                records=load_sim_exec_records(path,lookback=timedelta(days=args.sim_days))
                if signature(path)!=before:
                    raise RuntimeError("Simulation timing source changed")
                sim=[dict(step=r.step,time=r.timestamp.isoformat()+"Z",duration=r.duration)
                     for r in records[-10000:] if math.isfinite(r.duration) and r.duration>=0]
            except (OSError,ValueError,RuntimeError) as e:
                errors.append(f"Simulation timings: {e}")
                sim=previous.get("simulation",[])
        for source,path in (("completed",args.registry),("mesh",args.mesh)):
            if path:
                try:
                    params.append(dict(source=source,**parameter_rows(Path(path),source,args.parameter_limit)))
                except (OSError,ValueError,RuntimeError) as e:
                    errors.append(f"{source} parameters: {e}")
                    params.extend(p for p in previous.get("parameters",[]) if p.get("source")==source)
        snapshot=dict(version=VERSION,updated=datetime.now(timezone.utc).isoformat(),index=index,
            mode="incremental" if backfill else "recent",deferred=deferred,inventory=inventory,stale_stations=stale,
            execution=status,calibration=points,simulation=sim,parameters=params,errors=errors[:50]+([f"{len(errors)-50} additional errors"] if len(errors)>50 else []),
            built=built,reused=reused,limits=dict(acquisitions=args.limit,calibration=args.calibration_limit,
            parameter_rows=args.parameter_limit,simulation_days=args.sim_days))
        write_json(cache/"index.json",snapshot)
        print(json.dumps({k:snapshot[k] for k in ("updated","built","reused","deferred","inventory","stale_stations","errors")}))
        return snapshot


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--station-root",action="append",required=True)
    p.add_argument("--cache",required=True,type=Path)
    p.add_argument("--acquisition",action="append",help="Optional explicit acquisition selection")
    p.add_argument("--bins",type=int,default=100)
    p.add_argument("--limit",type=int,default=5)
    p.add_argument("--max-new",type=int,default=70)
    p.add_argument("--backfill",action="store_true",help="Summarize all published groups progressively; index recent selections only")
    p.add_argument("--minimum-free-bytes",type=int,default=5368709120)
    p.add_argument("--calibration-limit",type=int,default=100)
    p.add_argument("--parameter-limit",type=int,default=2000)
    p.add_argument("--sim-days",type=int,default=7)
    p.add_argument("--simulation-times")
    p.add_argument("--registry")
    p.add_argument("--mesh")
    args=p.parse_args()
    if not (1<=args.bins<=500 and 1<=args.limit<=20 and 1<=args.max_new<=500
            and args.minimum_free_bytes>=1073741824 and 1<=args.calibration_limit<=500 and 1<=args.parameter_limit<=10000 and 1<=args.sim_days<=365):
        p.error("Invalid refresh bounds")
    if args.acquisition:
        try:
            configured=set(station_roots(args.station_root))
            if any(int(acquisition_identity(n)[0]) not in configured for n in args.acquisition):
                p.error("Acquisition station not configured")
        except ValueError as exc:
            p.error(str(exc))
    refresh(args)


if __name__=="__main__":
    main()
