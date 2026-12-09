"""Hourly-compatible independent dispatcher for ONE diagnostic task.

Explicit isolated station roots only. Never invoke reconstruction, take its
lock, or read scientific data here. Each task remains a standalone process.
"""
import argparse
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


def check_output(path,task):
    """Validate exact task inventory; never accept a partially rendered directory."""
    directory(path)
    entries={p.name:p for p in path.iterdir()}
    if set(entries)!=expected_files(task):
        raise ValueError("Unexpected or incomplete diagnostic inventory")
    for name,p in entries.items():
        if p.is_symlink() or not p.is_file() or p.stat().st_size==0:
            raise ValueError(f"Invalid diagnostic artifact: {p}")
        if name.endswith(".png"):
            with p.open("rb") as stream:
                if stream.read(8)!=b"\x89PNG\r\n\x1a\n":
                    raise ValueError(f"Invalid PNG signature: {p}")


def run_station(task,station,root,output,timeout,*,execute=subprocess.run):
    root=directory(Path(root)).resolve(strict=True)
    name=latest_name(root,station)
    if name is None:
        return {"station":station,"status":"empty"}
    # Metadata-only completion barrier, even if a figure already exists.
    view=CompletedAcquisition(root,name,task=task)
    parent=output/f"mingo0{station}"
    parent.mkdir(exist_ok=True)
    directory(parent)
    parent=parent/f"TASK_{task}"
    parent.mkdir(exist_ok=True)
    directory(parent)
    destination=parent/name
    if destination.exists() or destination.is_symlink():
        check_output(destination,task)
        return {"station":station,"acquisition":name,"status":"already_rendered","output":str(destination)}
    # Stage in a private external directory. On error, remove only this attempt;
    # after success rename the complete leaf atomically within the output FS.
    with tempfile.TemporaryDirectory(prefix=".attempt-",dir=parent) as temporary:
        leaf=Path(temporary)/"figures"
        argv=[sys.executable,"-m",f"{__package__}.plot_task_{task}",
              "--root",str(root),"--acquisition",name,"--output",str(leaf)]
        env={**os.environ,"OPENBLAS_NUM_THREADS":"1","BLAS_NUM_THREADS":"1",
             "MKL_NUM_THREADS":"1","OMP_NUM_THREADS":"1","MPLBACKEND":"Agg"}
        execute(argv,env=env,check=True,timeout=timeout)
        view.verify_unchanged()
        check_output(leaf,task)
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(destination)
        leaf.rename(destination)
    return {"station":station,"acquisition":name,"status":"rendered","output":str(destination)}


def run(task,station_roots,output,timeout=300,*,execute=subprocess.run):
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
    parser.add_argument("--timeout",type=int,default=300)
    args=parser.parse_args()
    roots=dict(args.station_root)
    if len(roots)!=len(args.station_root):
        parser.error("Duplicate station")
    records=run(args.task,roots,args.output_root,args.timeout)
    print(json.dumps({"utc":datetime.now(timezone.utc).isoformat(),"task":args.task,"stations":records}),flush=True)
    return int(any(record["status"]=="error" for record in records))


if __name__=="__main__":
    sys.exit(main())
