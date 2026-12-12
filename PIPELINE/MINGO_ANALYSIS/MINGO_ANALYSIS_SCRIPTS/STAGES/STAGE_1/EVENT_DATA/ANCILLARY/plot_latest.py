"""Hourly-compatible independent dispatcher for ONE diagnostic task.

Explicit isolated station roots only. Never invoke reconstruction, take its
lock, or read scientific data here. Each task remains a standalone process.
"""
import argparse
import csv
import re
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import subprocess
import stat
import sys
import tempfile

from .completed import CompletedAcquisition,acquisition_identity

FIGURES=(
    ("activity_before_after.png","raw_endpoint_charge.png","raw_endpoint_time.png"),
    ("activity_before_after.png","channel_q.png","channel_t.png"),
    ("activity_before_after.png","plane_combinations.png","strip_qsum.png","strip_qdif.png","strip_tsum.png","strip_tdif.png"),
    ("activity_before_after.png","plane_combinations.png","plane_charge_and_hit_maps.png"),
    ("activity_before_after.png","track_distributions.png","track_quality.png","timtrack_res.png","timtrack_ext_res.png"),
)
STATIONS=("0","1","2")
PROFILE="correlation-v1"
MATRIX_TABLES={"matrix_index.csv","pattern_counts.csv","pair_statistics.csv"}


def directory(path):
    if path.is_symlink() or not path.is_dir():
        raise ValueError(f"Require regular directory: {path}")
    return path


def separate_paths(output,roots):
    """Output base must already exist and be disjoint from all input roots."""
    output=directory(Path(output)).resolve(strict=True)
    checkout=next(p.parent for p in Path(__file__).resolve().parents if p.name=="PIPELINE")
    for root in (*roots,checkout):
        root=Path(root).resolve(strict=True)
        if output==root or output in root.parents or root in output.parents:
            raise ValueError("Diagnostic output must be disjoint from input roots and checkout")
    return output


def latest_name(root,station):
    """Latest encoded start among fitted publications, never filesystem mtime."""
    root=directory(Path(root)).resolve(strict=True)
    marker=root/f".essential-step1-v3-station-{station}"
    if marker.is_symlink() or not marker.is_file():
        raise ValueError("Require station-specific v3 root")
    working=directory(root/"working")
    guard=working/".publishing"
    if guard.exists() or guard.is_symlink():
        raise RuntimeError("Publication in progress or interrupted")
    lake=directory(directory(directory(root/"lake")/"PARQUET_LAKE")/"TASK_4")
    names={}
    for path in lake.iterdir():
        if not (path.name.startswith("fitted_") and path.suffix==".parquet"):
            continue
        name=path.stem.removeprefix("fitted_")
        label,stamp=acquisition_identity(name)
        if label!=station or stamp in names:
            raise ValueError("Wrong station or ambiguous acquisition timestamp")
        names[stamp]=name
    return names[max(names)] if names else None


def expected_files(task):
    return set(FIGURES[task])|{"activity_counts.csv"}|({"residual_summary.csv"} if task==4 else set())


def _artifact(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size==0:
        raise ValueError(f"Invalid diagnostic artifact: {path}")
    if path.suffix==".png":
        with path.open("rb") as stream:
            if stream.read(8)!=b"\x89PNG\r\n\x1a\n":
                raise ValueError(f"Invalid PNG signature: {path}")


def _rows(path,header):
    _artifact(path)
    with path.open(newline="",encoding="utf-8") as stream:
        reader=csv.DictReader(stream)
        if reader.fieldnames!=list(header):
            raise ValueError(f"Invalid diagnostic CSV header: {path}")
        rows=list(reader)
    if any(None in row or any(v is None for v in row.values()) for row in rows):
        raise ValueError(f"Malformed diagnostic CSV: {path}")
    return rows


def _count(value):
    if not re.fullmatch(r"[0-9]+",value):
        raise ValueError("Invalid diagnostic count")
    return int(value)


def check_matrices(path,task,activity):
    """Check declared inventory against local count summaries, no Parquet reads."""
    directory(path)
    index=_rows(path/"matrix_index.csv",("figure","selection","events","samples"))
    counts=_rows(path/"pattern_counts.csv",("pattern","packed_code","events","accepted_hits"))
    pairs=_rows(path/"pair_statistics.csv",("figure","x","y","n","pearson_r"))
    if len(counts)!=16 or {_count(r["packed_code"]) for r in counts}!=set(range(16)):
        raise ValueError("Require all sixteen pattern counts")
    expected={}
    total=0
    for row in counts:
        code=_count(row["packed_code"])
        label=f"{code:04b}"[::-1]
        if row["pattern"]!=label:
            raise ValueError("Invalid physical plane label")
        n=_count(row["accepted_hits"])
        events=_count(row["events"])
        max_hits=code.bit_count()*(4 if task==2 else 1) if task!=4 else int(code.bit_count()>=2)
        if n>events*max_hits:
            raise ValueError("Pattern count exceeds physical support")
        if n:
            expected[f"pattern_{label}.png"]=n
        total+=n
    if task in (2,3):
        width=16 if task==2 else 4
        if len(activity)!=width or {_count(r["bit"]) for r in activity}!=set(range(width)):
            raise ValueError("Invalid element activity inventory")
        n_elements=0
        for row in activity:
            bit=_count(row["bit"])
            key=f"p{bit//4+1}_s{bit%4+1}" if task==2 else f"p{bit+1}"
            n=_count(row["pos_count"])
            n_elements+=n
            if n:
                expected[f"element_{key}.png"]=n
        if n_elements!=total:
            raise ValueError("Pattern/element sample count mismatch")
    elif total:
        expected["tracks_all.png"]=total
    if task==4 and (len(activity)!=1 or total>_count(activity[0]["pos_count"])):
        raise ValueError("Accepted track count exceeds detector POS")
    declared={}
    for row in index:
        name=row["figure"]
        if name in declared or name not in expected or _count(row["events"])<=0:
            raise ValueError("Unexpected or duplicate matrix name")
        declared[name]=_count(row["samples"])
    if declared!=expected:
        raise ValueError("Incomplete matrix inventory")
    labels={
        2:("Qsum (cal.)","Qdif (cal.)","Tsum (ns)","Tdif (ns)"),
        3:("X (mm)","Y (mm)","Tsum (ns)","Qsum (cal.)"),
        4:("X0 (mm)","Y0 (mm)","xp","yp","s (ns/mm)")
    }[task]
    required={(name,x,y) for name in expected for i,y in enumerate(labels) for x in labels[:i+1]}
    seen=set()
    for row in pairs:
        key=(row["figure"],row["x"],row["y"])
        if key not in required or key in seen or _count(row["n"])!=expected[key[0]]:
            raise ValueError("Invalid matrix cell support")
        seen.add(key)
        if row["pearson_r"]:
            r=float(row["pearson_r"])
            if not -1.000000000001<=r<=1.000000000001:
                raise ValueError("Invalid Pearson coefficient")
    if seen!=required or {p.name for p in path.iterdir()}!=MATRIX_TABLES|set(expected):
        raise ValueError("Unexpected or incomplete matrix products")
    for name in expected:
        _artifact(path/name)


def source_identity(view,task):
    return {"profile":PROFILE,"root":str(view.root),"station":view.station,
            "acquisition":view.name,"task":task,
            "input_stat":{str(p.relative_to(view.root)):list(sig) for p,sig in view.signatures.items()}}


def check_output(path,task,identity):
    """Require the exact product inventory and matching immutable input identity."""
    directory(path)
    entries={p.name:p for p in path.iterdir()}
    expected=expected_files(task)|{"source.json"}|({"correlations"} if task>=2 else set())
    if set(entries)!=expected:
        raise ValueError("Unexpected or incomplete diagnostic inventory")
    for name in expected-{"correlations"}:
        _artifact(entries[name])
    if json.loads(entries["source.json"].read_text(encoding="utf-8"))!=identity:
        raise ValueError("Diagnostic source identity mismatch")
    if task>=2:
        activity=_rows(entries["activity_counts.csv"],
                       ("task","bit","pre_count","pos_count","conditional_retention"))
        check_matrices(entries["correlations"],task,activity)


def run_station(task,station,root,output,timeout,*,execute=subprocess.run):
    root=directory(Path(root)).resolve(strict=True)
    name=latest_name(root,station)
    if name is None:
        return {"station":station,"status":"empty"}
    # Metadata-only completion barrier, even if a figure already exists.
    view=CompletedAcquisition(root,name,task=task)
    identity=source_identity(view,task)
    parent=output/PROFILE
    parent.mkdir(exist_ok=True)
    directory(parent)
    parent=parent/f"mingo0{station}"
    parent.mkdir(exist_ok=True)
    directory(parent)
    parent=parent/f"TASK_{task}"
    parent.mkdir(exist_ok=True)
    directory(parent)
    destination=parent/name
    if destination.exists() or destination.is_symlink():
        check_output(destination,task,identity)
        view.verify_unchanged()
        return {"station":station,"acquisition":name,"status":"already_rendered","output":str(destination)}
    # Stage in a private external directory. On error, remove only this attempt;
    # after success rename the complete leaf atomically within the output FS.
    with tempfile.TemporaryDirectory(prefix=".attempt-",dir=parent) as temporary:
        leaf=Path(temporary)/"figures"
        argv=[sys.executable,"-m",f"{__package__.removesuffix('.ANCILLARY')}.COIN_TRIGGER.TASK_{task}.final_plots_task_{task}",
              "--root",str(root),"--acquisition",name,"--output",str(leaf)]
        if task==4:
            argv.append("--by-plane-combination")
        env={**os.environ,"OPENBLAS_NUM_THREADS":"1","BLAS_NUM_THREADS":"1",
             "MKL_NUM_THREADS":"1","OMP_NUM_THREADS":"1","MPLBACKEND":"Agg"}
        execute(argv,env=env,check=True,timeout=timeout)
        view.verify_unchanged()
        directory(leaf)
        # Exclusive output-only file; never follow an unexpected symlink.
        with (leaf/"source.json").open("x",encoding="utf-8") as stream:
            json.dump(identity,stream,sort_keys=True)
        check_output(leaf,task,identity)
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(destination)
        leaf.rename(destination)
    return {"station":station,"acquisition":name,"status":"rendered","output":str(destination)}


def run(task,station_roots,output,timeout=600,*,execute=subprocess.run):
    if task not in range(5) or not station_roots or set(station_roots)-set(STATIONS):
        raise ValueError("Require task 0..4 and explicit station 0/1/2 roots")
    if type(timeout) is not int or timeout<=0:
        raise ValueError("Timeout must be positive seconds")
    output=separate_paths(output,station_roots.values())
    roots=[Path(p).resolve(strict=True) for p in station_roots.values()]
    if any(a==b or a in b.parents or b in a.parents for i,a in enumerate(roots) for b in roots[i+1:]):
        raise ValueError("Station roots must be distinct and disjoint")
    # Only ancillary jobs share this nonblocking lock. No reconstruction
    # lock is acquired. Limit overlap of expensive plotting across tasks.
    fd=os.open(output/".diagnostics.lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Invalid diagnostics lock file")
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return [{"status":"busy","task":task}]
        result=[]
        for station,root in sorted(station_roots.items()):
            try:
                result.append(run_station(task,station,root,output,timeout,execute=execute))
            except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
                result.append({"station":station,"status":"error","error":str(exc)})
        return result
    finally:
        os.close(fd)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task",type=int,choices=range(5),required=True)
    parser.add_argument("--station-root",nargs=2,action="append",metavar=("STATION","ROOT"),required=True)
    parser.add_argument("--output-root",type=Path,required=True)
    parser.add_argument("--timeout",type=int,default=600)
    args=parser.parse_args()
    roots=dict(args.station_root)
    if len(roots)!=len(args.station_root):
        parser.error("Duplicate station")
    records=run(args.task,roots,args.output_root,args.timeout)
    print(json.dumps({"utc":datetime.now(timezone.utc).isoformat(),"task":args.task,"stations":records}),flush=True)
    return int(any(record["status"]=="error" for record in records))


if __name__=="__main__":
    sys.exit(main())
