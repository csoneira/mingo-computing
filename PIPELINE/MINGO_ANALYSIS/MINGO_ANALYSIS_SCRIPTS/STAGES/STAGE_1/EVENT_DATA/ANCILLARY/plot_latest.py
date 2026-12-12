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
import hashlib

from .completed import CompletedAcquisition,acquisition_identity
from .plot_profile import GROUPS, default_path, load_profile

FIGURES=(
    ("activity_before_after.png","raw_endpoint_charge.png","raw_endpoint_time.png"),
    ("activity_before_after.png","channel_q.png","channel_t.png"),
    ("activity_before_after.png","plane_combinations.png","strip_qsum.png","strip_qdif.png","strip_tsum.png","strip_tdif.png"),
    ("activity_before_after.png","plane_combinations.png","plane_charge_and_hit_maps.png"),
    ("activity_before_after.png","track_distributions.png","track_quality.png","timtrack_res.png","timtrack_ext_res.png"),
)
STATIONS=("0","1","2","3","4")
PROFILE="configured-v1"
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


def expected_files(task,profile):
    groups=profile.groups
    figures={f"{group}.{fmt}" for group in groups if group not in
             {"element_correlations","pattern_correlations","element_pattern_correlations",
              "track_correlations","by_plane_combination"} for fmt in profile.formats}
    if task==4 and "by_plane_combination" in groups:
        figures.discard("by_plane_combination.png")
        figures.discard("by_plane_combination.pdf")
    if "activity_before_after" in groups:
        figures.add("activity_counts.csv")
    if task==4 and groups&{"timtrack_res","timtrack_ext_res"}:
        figures.add("residual_summary.csv")
    return figures


def _artifact(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size==0:
        raise ValueError(f"Invalid diagnostic artifact: {path}")
    if path.suffix==".png":
        with path.open("rb") as stream:
            if stream.read(8)!=b"\x89PNG\r\n\x1a\n":
                raise ValueError(f"Invalid PNG signature: {path}")
    if path.suffix==".pdf":
        with path.open("rb") as stream:
            if stream.read(5)!=b"%PDF-":
                raise ValueError(f"Invalid PDF signature: {path}")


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


def check_matrices(path,task,profile):
    """Check selected matrix inventory and cell counts without event-payload reads."""
    directory(path)
    index=_rows(path/"matrix_index.csv",("figure","selection","events","samples"))
    counts=_rows(path/"pattern_counts.csv",("pattern","packed_code","events","accepted_hits"))
    pairs=_rows(path/"pair_statistics.csv",("figure","x","y","n","pearson_r"))
    pattern_enabled=bool(profile.groups&{"pattern_correlations","element_pattern_correlations","by_plane_combination"})
    if len(counts)!=(16 if pattern_enabled else 0):
        raise ValueError("Invalid pattern-count inventory")
    if counts and {_count(r["packed_code"]) for r in counts}!=set(range(16)):
        raise ValueError("Incomplete pattern counts")
    for row in counts:
        code=_count(row["packed_code"])
        label=f"{code:04b}"[::-1]
        if row["pattern"]!=label:
            raise ValueError("Invalid physical plane label")
        n=_count(row["accepted_hits"])
        events=_count(row["events"])
        max_hits=code.bit_count()*(4 if task==2 else 1) if task!=4 else 1
        if n>events*max_hits:
            raise ValueError("Pattern count exceeds physical support")
    declared=set()
    allowed_prefixes=({"element_"} if "element_correlations" in profile.groups else set())
    allowed_prefixes|={"pattern_"} if pattern_enabled else set()
    allowed_prefixes|={"tracks_all"} if task==4 else set()
    for row in index:
        name=row["figure"]
        stem=Path(name).stem
        if name in declared or not any(stem.startswith(prefix.rstrip(".")) for prefix in allowed_prefixes) or _count(row["events"])<=0:
            raise ValueError("Unexpected or duplicate matrix name")
        if _count(row["samples"])<=0:
            raise ValueError("Empty matrix sample inventory")
        declared.add(name)
    labels={
        2:("Qsum (cal.)","Qdif (cal.)","Tsum (ns)","Tdif (ns)"),
        3:("X (mm)","Y (mm)","Tsum (ns)","Qsum (cal.)"),
        4:("X0 (mm)","Y0 (mm)","xp","yp","s (ns/mm)")
    }[task]
    required={(name,x,y) for name in declared for i,y in enumerate(labels) for x in labels[:i+1]}
    seen=set()
    for row in pairs:
        key=(row["figure"],row["x"],row["y"])
        samples=next(_count(r["samples"]) for r in index if r["figure"]==key[0]) if key[0] in declared else -1
        if key not in required or key in seen or _count(row["n"])!=samples:
            raise ValueError("Invalid matrix cell support")
        seen.add(key)
        if row["pearson_r"]:
            r=float(row["pearson_r"])
            if not -1.000000000001<=r<=1.000000000001:
                raise ValueError("Invalid Pearson coefficient")
    figures={f"{Path(name).stem}.{fmt}" for name in declared for fmt in profile.formats}
    if seen!=required or {p.name for p in path.iterdir()}!=MATRIX_TABLES|figures:
        raise ValueError("Unexpected or incomplete matrix products")
    for name in figures:
        _artifact(path/name)


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source_identity(view,task,profile,config):
    renderer=Path(__file__).resolve().parents[1]/f"COIN_TRIGGER/TASK_{task}/final_plots_task_{task}.py"
    return {"profile":PROFILE,"root":str(view.root),"station":view.station,
            "acquisition":view.name,"task":task,
            "effective_profile":{"groups":sorted(profile.groups),"formats":list(profile.formats),
                                 "population":profile.population,"mode":profile.mode},
            "config_sha256":_sha(config),
            "renderer_sha256":{str(p.relative_to(renderer.parents[4])):_sha(p) for p in
                               (renderer,Path(__file__),Path(__file__).with_name("plot_common.py"),
                                Path(__file__).with_name("plot_profile.py"),
                                Path(__file__).with_name("completed.py"))},
            "input_stat":{str(p.relative_to(view.root)):list(sig) for p,sig in view.signatures.items()}}


def check_output(path,task,identity,profile):
    """Require the exact product inventory and matching immutable input identity."""
    directory(path)
    entries={p.name:p for p in path.iterdir()}
    correlations=bool(profile.groups&{"element_correlations","pattern_correlations",
                                     "element_pattern_correlations","track_correlations"})
    expected=expected_files(task,profile)|{"source.json"}|({"correlations"} if correlations else set())
    if set(entries)!=expected:
        raise ValueError("Unexpected or incomplete diagnostic inventory")
    for name in expected-{"correlations"}:
        _artifact(entries[name])
    if json.loads(entries["source.json"].read_text(encoding="utf-8"))!=identity:
        raise ValueError("Diagnostic source identity mismatch")
    if correlations:
        check_matrices(entries["correlations"],task,profile)


def run_station(task,station,root,output,timeout,profile,config,*,execute=subprocess.run):
    root=directory(Path(root)).resolve(strict=True)
    name=latest_name(root,station)
    if name is None:
        return {"station":station,"status":"empty"}
    # Metadata-only completion barrier, even if a figure already exists.
    view=CompletedAcquisition(root,name,task=task)
    identity=source_identity(view,task,profile,config)
    parent=output/PROFILE
    parent.mkdir(exist_ok=True)
    directory(parent)
    parent=parent/f"mingo0{station}"
    parent.mkdir(exist_ok=True)
    directory(parent)
    parent=parent/f"TASK_{task}"
    parent.mkdir(exist_ok=True)
    directory(parent)
    digest=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()[:16]
    destination=parent/f"{name}-{digest}"
    if destination.exists() or destination.is_symlink():
        check_output(destination,task,identity,profile)
        view.verify_unchanged()
        return {"station":station,"acquisition":name,"status":"already_rendered","output":str(destination)}
    # Stage in a private external directory. On error, remove only this attempt;
    # after success rename the complete leaf atomically within the output FS.
    with tempfile.TemporaryDirectory(prefix=".attempt-",dir=parent) as temporary:
        leaf=Path(temporary)/"figures"
        argv=[sys.executable,"-m",f"{__package__.removesuffix('.ANCILLARY')}.COIN_TRIGGER.TASK_{task}.final_plots_task_{task}",
              "--root",str(root),"--acquisition",name,"--output",str(leaf),"--config",str(config)]
        env={**os.environ,"OPENBLAS_NUM_THREADS":"1","BLAS_NUM_THREADS":"1",
             "MKL_NUM_THREADS":"1","OMP_NUM_THREADS":"1","MPLBACKEND":"Agg"}
        execute(argv,env=env,check=True,timeout=timeout)
        view.verify_unchanged()
        directory(leaf)
        # Exclusive output-only file; never follow an unexpected symlink.
        with (leaf/"source.json").open("x",encoding="utf-8") as stream:
            json.dump(identity,stream,sort_keys=True)
        check_output(leaf,task,identity,profile)
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(destination)
        leaf.rename(destination)
    return {"station":station,"acquisition":name,"status":"rendered","output":str(destination)}


def run(task,station_roots,output,timeout=600,*,config=None,execute=subprocess.run):
    if task not in range(5) or not station_roots or set(station_roots)-set(STATIONS):
        raise ValueError("Require task 0..4 and explicit station 0..4 roots")
    if type(timeout) is not int or timeout<=0:
        raise ValueError("Timeout must be positive seconds")
    output=separate_paths(output,station_roots.values())
    config=default_path(task) if config is None else Path(config).resolve(strict=True)
    profile=load_profile(task,config)
    if profile.mode=="none" or not profile.groups:
        return [{"station":station,"status":"disabled"} for station in sorted(station_roots)]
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
                result.append(run_station(task,station,root,output,timeout,profile,config,execute=execute))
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
    parser.add_argument("--config",type=Path)
    args=parser.parse_args()
    roots=dict(args.station_root)
    if len(roots)!=len(args.station_root):
        parser.error("Duplicate station")
    records=run(args.task,roots,args.output_root,args.timeout,config=args.config)
    print(json.dumps({"utc":datetime.now(timezone.utc).isoformat(),"task":args.task,"stations":records}),flush=True)
    return int(any(record["status"]=="error" for record in records))


if __name__=="__main__":
    sys.exit(main())
