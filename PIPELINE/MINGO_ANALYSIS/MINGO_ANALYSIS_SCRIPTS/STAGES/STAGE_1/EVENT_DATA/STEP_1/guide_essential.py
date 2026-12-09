#!/usr/bin/env python3
"""Bounded sequential coincidence acquisitions in an isolated station root.

Scientific operations remain in Tasks 0–4. This runner only selects, moves,
records execution, and verifies completed products. No legacy queue, plots,
automatic deletion, or production directory adoption.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import fcntl
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import yaml

SCRIPTS = next(p for p in Path(__file__).resolve().parents if p.name == "MINGO_ANALYSIS_SCRIPTS")
CHECKOUT = SCRIPTS.parents[2]
sys.path.insert(0,str(CHECKOUT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_raw_mapping import station_matches_file
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_fitted_lake import (
    validate_fitted_product, fitted_manifest_path, require_scratch_lake,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import CONTRACT
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_artifact_identity import (
    sha256_file, checked_input_sha256,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_repo_root

NAMES=("script_0_acq_to_raw","script_1_raw_to_clean","script_2_clean_to_cal",
       "script_3_cal_to_list","script_4_list_to_fit")
PREFIX=("raw","cleaned","calibrated","listed","fitted")
MARKER=".essential-step1.json"
STATUS_FIELDS=("acquisition","execution_date","completion_fraction")
STEP1_CONFIG=SCRIPTS/"SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/config_step_1.yaml"


def load_join_policy(path):
    """Read the single Step 1 grouping policy, independent of batch size."""
    config=yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(config,dict):
        raise ValueError("Require Step 1 YAML mapping")
    count=config.get("joined_analysis_files")
    hours=config.get("joined_analysis_time_tolerance_hours")
    if type(count) is not int or count < 1:
        raise ValueError("joined_analysis_files must be a positive integer")
    if type(hours) not in (int,float) or not math.isfinite(hours) or hours <= 0:
        raise ValueError("joined_analysis_time_tolerance_hours must be finite and positive")
    return count,float(hours)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def atomic_text(path,write):
    """Replace one metadata file atomically on its own filesystem."""
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",newline="",
            dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            write(f)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)


def write_json(path,value):
    def write(f):
        json.dump(value,f,indent=2,allow_nan=False)
        f.write("\n")
    atomic_text(path,write)


def record_status(root,task,acquisition,fraction,execution_date=None):
    """One current row per acquisition per task; 0 started, 1 complete, -1 failed."""
    path=root/"metadata"/f"task_{task}.csv"
    rows={}
    if path.exists():
        with path.open(newline="",encoding="utf-8") as f:
            reader=csv.DictReader(f)
            if tuple(reader.fieldnames or ())!=STATUS_FIELDS:
                raise ValueError(f"Unknown status schema: {path}")
            for row in reader:
                if row["acquisition"] in rows:
                    raise ValueError(f"Duplicate status row: {path}")
                rows[row["acquisition"]]=row
    old=rows.get(acquisition)
    date=execution_date or (old["execution_date"] if old else utc_now())
    rows[acquisition]={"acquisition":acquisition,"execution_date":date,
                       "completion_fraction":fraction}
    def write(f):
        writer=csv.DictWriter(f,fieldnames=STATUS_FIELDS)
        writer.writeheader()
        writer.writerows(rows.values())
    atomic_text(path,write)


def root_identity(root,station):
    return {"contract":"essential-step1-isolated-v1","station":station,
            "root":str(root),"checkout":str(CHECKOUT)}


def prepare_root(root,station,initialize=False):
    if root.is_symlink():
        raise ValueError("Symlink station root")
    root=root.resolve()
    if root==CHECKOUT or root in CHECKOUT.parents or CHECKOUT in root.parents:
        raise ValueError("Require external isolated station root")
    if initialize:
        root.mkdir(exist_ok=False)
        for name in ("inbox","working","completed","metadata"):
            (root/name).mkdir()
        write_json(root/MARKER,root_identity(root,station))
    if not (root/MARKER).is_file() or (root/MARKER).is_symlink():
        raise ValueError("Require explicitly initialized isolated root")
    if json.loads((root/MARKER).read_text())!=root_identity(root,station):
        raise ValueError("Station root identity mismatch")
    for name in ("inbox","working","completed","metadata"):
        path=root/name
        if not path.is_dir() or path.is_symlink():
            raise ValueError(f"Invalid station directory {path}")
    return root


def read_stage(directory,task,source,basename,previous,input_sha256):
    marker=directory/"complete.json"
    data=json.loads(marker.read_text(encoding="utf-8"))
    if data["contract"]!=CONTRACT or Path(data["input"])!=source:
        raise ValueError("Wrong stage source or contract")
    if data.get("input_sha256") != input_sha256:
        raise ValueError("Missing or mismatched stage input content identity")
    output=directory/f"{PREFIX[task]}_{basename}.parquet"
    if not output.is_file():
        raise FileNotFoundError(output)
    if task:
        if data["task"]!=task or data["output"]!=output.name or data["upstream_generation_id"]!=previous["generation_id"]:
            raise ValueError("Broken stage lineage")
        if data["rows"]["coincidence"]!=previous["rows"]["coincidence"]:
            raise ValueError("Coincidence population changed")
    else:
        for prefix in ("selftrigger_raw","auxiliary"):
            if not (directory/f"{prefix}_{basename}.parquet").is_file():
                raise ValueError("Missing original trigger partition")
    if not data["generation_id"]:
        raise ValueError("Missing stage generation")
    return output,data


def choose_work(root,station):
    existing=sorted((root/"working").iterdir())
    if existing:
        if len(existing)!=1 or not existing[0].is_dir() or existing[0].is_symlink():
            raise ValueError("Unexpected working state")
        work=existing[0]
        if not station_matches_file(work.name+".dat",station):
            raise ValueError("Wrong station in working directory")
        source=work/(work.name+".dat")
        if not source.is_file() or source.is_symlink():
            raise ValueError("Incomplete input claim; manual review required")
        return work
    # The inbox is a ready queue: producers must atomically rename completed
    # DATs into it. Never select files still being written.
    ready=sorted(p for p in (root/"inbox").iterdir()
                 if p.is_file() and not p.is_symlink() and p.suffix==".dat" and station_matches_file(p.name,station))
    if not ready:
        return None
    source=ready[0]
    work=root/"working"/source.stem
    target=root/"lake/FITTED_LAKE"/f"fitted_{source.stem}.parquet"
    if any(p.exists() or p.is_symlink() for p in
           (root/"completed"/source.stem,target,fitted_manifest_path(target))):
        raise FileExistsError(f"Acquisition already published or incomplete: {source.name}")
    work.mkdir()
    source.rename(work/source.name)
    return work


def archive_relative_path(root, work, path):
    """Station-relative final path, while the acquisition is still working."""
    if path.is_relative_to(work):
        path = root/"completed"/work.name/path.relative_to(work)
    return path.relative_to(root).as_posix()


def verify_archived_inputs(root, acquisition):
    """Resolve and verify all five consumed input files without historical paths.

    The native completion manifests stay immutable. This reads the acquisition
    completion record after the final rename, and also works on a relocated
    copy of the complete station tree. No reconstruction or repair.
    """
    if Path(acquisition).name != acquisition or acquisition in ("", ".", ".."):
        raise ValueError("Invalid acquisition name")
    root = Path(root).resolve(strict=True)
    archive = root/"completed"/acquisition
    record = json.loads((archive/"complete.json").read_text(encoding="utf-8"))
    return _verify_acquisition_inputs(root, archive, record)


def _verify_acquisition_inputs(root, archive, record):
    """Check the same lineage before archival and during read-only verification."""
    acquisition = archive.name
    if record["acquisition"] != acquisition or len(record["stages"]) != 5 or len(record["generations"]) != 5:
        raise ValueError("Invalid acquisition completion record")
    target = root/"lake/FITTED_LAKE"/f"fitted_{acquisition}.parquet"
    source = archive/(acquisition+".dat")
    inputs = []
    for task, stage in enumerate(record["stages"]):
        manifest = archive/f"task{task}"/"complete.json" if task < 4 else fitted_manifest_path(target)
        if (stage["task"] != task
                or stage["input_path"] != archive_relative_path(root,archive,source)
                or stage["manifest_path"] != archive_relative_path(root,archive,manifest)):
            raise ValueError("Invalid archived stage paths")
        if any(path.resolve(strict=True) != path for path in (source, manifest)):
            raise ValueError("Symlink in archived lineage")
        checked_input_sha256(source, stage["input_sha256"])
        checked_input_sha256(manifest, stage["manifest_sha256"])
        data = json.loads(manifest.read_text(encoding="utf-8"))
        if (data["contract"] != CONTRACT or data["generation_id"] != record["generations"][task]
                or data.get("input_sha256") != stage["input_sha256"]
                or (task and (data.get("task") != task
                    or data.get("upstream_generation_id") != record["generations"][task-1]))):
            raise ValueError("Invalid archived generation lineage")
        inputs.append(source)
        source = archive/f"task{task}"/f"{PREFIX[task]}_{acquisition}.parquet"
    checked_input_sha256(inputs[0], record["source_sha256"])
    if target.resolve(strict=True) != target:
        raise ValueError("Symlink in fitted publication")
    checked_input_sha256(target, record["fitted_sha256"])
    return inputs


def run_task(argv):
    subprocess.run(argv,cwd=CHECKOUT,check=True)


def process_one(root,station,run_config,simulation_registry,execute=run_task):
    work=choose_work(root,station)
    if work is None:
        return None
    basename=work.name
    original=work/(basename+".dat")
    source=original
    source_hash=sha256_file(original)
    identity=work/"source.json"
    expected={"acquisition":basename,"source_sha256":source_hash,"station":station}
    if identity.exists():
        if json.loads(identity.read_text())!=expected:
            raise ValueError("Claimed source changed")
    else:
        write_json(identity,expected)
    manifests=[]
    stages=[]
    previous=None
    for task in range(5):
        output=work/f"task{task}"
        stage_input=source
        argv=[sys.executable,str(Path(__file__).parent/"COIN_TRIGGER"/f"TASK_{task}"/(NAMES[task]+".py")),
              station,"--input-file",str(source)]
        if task in (0,2):
            if run_config is not None:
                argv+=["--run-config",str(run_config)]
            if simulation_registry is not None:
                argv+=["--simulation-registry",str(simulation_registry)]
        target=root/"lake/FITTED_LAKE"/f"fitted_{basename}.parquet"
        try:
            input_sha256=sha256_file(stage_input)
            if task<4:
                if not output.exists():
                    record_status(root,task,basename,0.,utc_now())
                    execute(argv+["--output-dir",str(output)])
                # A partially written stage is not a valid input or a retry
                # candidate. Preserve it for review instead of deleting it.
                source,previous=read_stage(output,task,source,basename,previous,input_sha256)
                manifests.append(previous)
                if task==2:
                    # Complete fitted constants plus actual application policy.
                    write_json(root/"metadata"/f"calibration_{basename}.json",
                        {"acquisition":basename,"source_sha256":source_hash,
                         "generation_id":previous["generation_id"],
                         "config":previous["config"],"geometry":previous["geometry"],
                         "calibration":previous["calibration"]})
            else:
                if not target.exists():
                    record_status(root,task,basename,0.,utc_now())
                    lake=root/"lake"
                    flag="--append-scratch-lake-root" if lake.exists() else "--scratch-lake-root"
                    execute(argv+[flag,str(lake)])
                require_scratch_lake(root/"lake",station)
                fitted,meta=validate_fitted_product(target)
                if (Path(meta["input"])!=source or meta["upstream_generation_id"]!=previous["generation_id"]
                        or len(fitted)!=previous["rows"]["coincidence"]):
                    raise ValueError("Fitted acquisition lineage mismatch")
                manifests.append(meta)
            checked_input_sha256(stage_input,input_sha256)
            checked_input_sha256(original,source_hash)
            if task==4 and meta.get("input_sha256")!=input_sha256:
                raise ValueError("Missing or mismatched fitted input content identity")
            marker=output/"complete.json" if task<4 else fitted_manifest_path(target)
            stages.append({"task":task,
                "input_path":archive_relative_path(root,work,stage_input),
                "input_sha256":input_sha256,
                "manifest_path":archive_relative_path(root,work,marker),
                "manifest_sha256":sha256_file(marker)})
            record_status(root,task,basename,1.)
        except Exception:
            record_status(root,task,basename,-1.)
            raise
    # Keep original source, both other trigger partitions and all stage
    # manifests until a separately approved retention policy exists.
    # The lake is the durable analysis product; never delete from it.
    completed=root/"completed"/basename
    if completed.exists():
        raise FileExistsError(completed)
    record={"acquisition":basename,"source_sha256":source_hash,
        "generations":[m["generation_id"] for m in manifests],
        "stages":stages,
        "fitted_sha256":sha256_file(target),"working_path":str(work),
        "archive_path":str(completed)}
    _verify_acquisition_inputs(root,work,record)
    write_json(work/"complete.json",record)
    work.rename(completed)
    return target


def process_ready(root,station,run_config,simulation_registry,max_files=1,execute=run_task):
    """Yield each completed acquisition; caller holds the station lock.

    No pooling of events or calibration, no retries, and no work after failure.
    """
    if max_files < 1:
        raise ValueError("max_files must be positive")
    for _ in range(max_files):
        target=process_one(root,station,run_config,simulation_registry,execute=execute)
        if target is None:
            return
        yield target


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-s","--station",choices=("0","1","2","3","4"),required=True)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--initialize",action="store_true",help="Create empty isolated station root and exit")
    parser.add_argument("--run-config",type=Path)
    parser.add_argument("--simulation-registry",type=Path)
    parser.add_argument("--max-files",type=int,default=1,help="Maximum independent acquisitions per invocation (default: 1)")
    args=parser.parse_args()
    if args.max_files < 1:
        parser.error("--max-files must be positive")
    if get_repo_root().resolve()!=CHECKOUT:
        parser.error("Path configuration must identify executing checkout")
    try:
        join_count,_=load_join_policy(STEP1_CONFIG)
    except (OSError,ValueError,OverflowError,yaml.YAMLError) as exc:
        parser.error(f"Invalid Step 1 join policy: {exc}")
    if join_count != 1 and not args.initialize:
        parser.error("Joint reconstruction is not implemented; set joined_analysis_files to 1")
    root=prepare_root(args.root,args.station,args.initialize)
    if args.initialize:
        return
    run_config=args.run_config.resolve(strict=True) if args.run_config else None
    registry=args.simulation_registry.resolve(strict=True) if args.simulation_registry else None
    if args.station!="0" and run_config is None:
        parser.error("Real station requires explicit run configuration")
    if args.station=="0" and registry is None:
        parser.error("Simulation requires explicit parameter registry")
    with (root/".step1.lock").open("a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return
        for target in process_ready(root,args.station,run_config,registry,args.max_files):
            print(target,flush=True)


if __name__=="__main__":
    main()
