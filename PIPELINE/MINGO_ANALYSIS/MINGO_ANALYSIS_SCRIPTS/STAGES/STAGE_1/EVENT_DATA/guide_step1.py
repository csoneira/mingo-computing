#!/usr/bin/env python3
"""Essential coincidence guide: filename groups, explicit tasks, guarded publication."""
from __future__ import annotations

import argparse
import csv
from contextlib import contextmanager
from datetime import datetime,timezone
import fcntl
import json
import os
import stat
from pathlib import Path
import subprocess
import sys
import tempfile

SCRIPTS=next(p for p in Path(__file__).resolve().parents if p.name=="MINGO_ANALYSIS_SCRIPTS")
CHECKOUT=SCRIPTS.parents[2]
sys.path.insert(0,str(CHECKOUT))

import pandas as pd
import pyarrow.parquet as pq

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_io import PREFIXES, product_prefix, read_active_retention
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_progress import append_observation, FIELDS as STATUS_FIELDS
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_join_policy import acquisition_timestamp,load_step1_settings,compatible_run_group,load_calibration_deferral
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_geometry import PHYSICS_CONFIG
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip_timing import INSUFFICIENT_TIMING_EXIT
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_raw_mapping import station_matches_file

CONFIG=SCRIPTS/"SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1"
STEP1_CONFIG=CONFIG/"config_step_1.yaml"
NAMES=("script_0_acq_to_raw","script_1_raw_to_clean","script_2_clean_to_cal",
       "script_3_cal_to_list","script_4_list_to_fit")
LEGACY_STATUS_FIELDS=("acquisition","execution_date","completion_fraction")
TASK_LAKE=Path("lake/PARQUET_LAKE")
PUBLISHING=".publishing"



def sync_file(path):
    """Persist new file data/metadata; no content read and no symlink follow."""
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError(f"Cannot synchronize non-regular file: {path}")
        os.fsync(fd)
    finally:
        os.close(fd)


def sync_directory(path):
    """Persist directory entries on the supported Linux local filesystem."""
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def prepare_root(root,station,initialize=False):
    """Scratch-only guard: a station-specific empty sentinel, never parsed."""
    if Path(root).is_symlink():
        raise ValueError("Symlink station root")
    root=Path(root).resolve()
    if root==CHECKOUT or root in CHECKOUT.parents or CHECKOUT in root.parents:
        raise ValueError("Require external isolated station root")
    marker=root/f".essential-step1-v3-station-{station}"
    dirs=("inbox","working","completed","metadata",
          *(TASK_LAKE/f"TASK_{task}" for task in range(5)),TASK_LAKE/"TASK_4"/"SCIENCE")
    if initialize:
        root.mkdir(exist_ok=False)
        for name in dirs:
            (root/name).mkdir(parents=True)
        marker.touch(exist_ok=False)
        sync_file(marker)
        # Persist the new layout bottom-up before advertising it as initialized.
        for directory in sorted({root/name for name in (*dirs,"lake",TASK_LAKE)},
                                key=lambda path:len(path.parts),reverse=True):
            sync_directory(directory)
        sync_directory(root)
        sync_directory(root.parent)
    if not marker.is_file() or marker.is_symlink():
        raise ValueError("Require explicitly initialized isolated station root")
    if any(not (root/name).is_dir() or (root/name).is_symlink() for name in (*dirs,"lake",TASK_LAKE)):
        raise ValueError("Invalid station directory")
    return root


def require_single_filesystem(root):
    """Fail before any claim if the v3 lifecycle crosses filesystem boundaries."""
    directories=(root,*(root/name for name in ("inbox","working","completed","metadata","lake",TASK_LAKE)),
                 *(root/TASK_LAKE/f"TASK_{task}" for task in range(5)),
                 root/TASK_LAKE/"TASK_4"/"SCIENCE")
    if len({path.stat().st_dev for path in directories})!=1:
        raise OSError("Essential station lifecycle must share one filesystem")


def require_free_space(path,minimum_free_bytes,additional_bytes=0):
    """Explicit lower reserve; not a prediction of reconstruction output size."""
    if type(minimum_free_bytes) is not int or minimum_free_bytes<=0:
        raise ValueError("Minimum free bytes must be a positive integer")
    if type(additional_bytes) is not int or additional_bytes<0:
        raise ValueError("Additional bytes must be a nonnegative integer")
    filesystem=os.statvfs(path)
    available=filesystem.f_bavail*filesystem.f_frsize
    if available<minimum_free_bytes+additional_bytes:
        raise OSError(f"Insufficient free space at {path}: {available} available; "
                      f"{minimum_free_bytes+additional_bytes} required")
    if filesystem.f_files and filesystem.f_favail==0:
        raise OSError(f"No free inodes at {path}")
    return available


@contextmanager
def station_lock(root):
    """One cooperating writer for both sealed input delivery and reconstruction."""
    fd=os.open(root/".step1.lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError("Invalid station lock file")
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
        else:
            yield True
    finally:
        os.close(fd)


def task_lake_products(root,name,populations=(1,)):
    """Immutable task products for the processed acquisition populations."""
    for task,prefix in enumerate(PREFIXES):
        if task==0:
            for product in (prefix,"selftrigger_raw","auxiliary"):
                filename=f"{product}_{name}.parquet"
                yield Path("task0")/filename,root/TASK_LAKE/"TASK_0"/filename
            continue
        for population in populations:
            source_dir=Path(f"selftrigger_task{task}" if population==2 else f"task{task}")
            if task==4:
                science_prefix="selftrigger_fitted_science" if population==2 else "fitted_science"
                filename=f"{science_prefix}_{name}.parquet"
                yield source_dir/filename,root/TASK_LAKE/"TASK_4"/"SCIENCE"/filename
            filename=f"{product_prefix(task,population)}_{name}.parquet"
            yield source_dir/filename,root/TASK_LAKE/f"TASK_{task}"/filename


def available_populations(archive,name):
    populations=tuple(pop for pop in (1,2)
                      if (archive/("selftrigger_task2" if pop==2 else "task2")/f"{product_prefix(2,pop)}_{name}.parquet").exists())
    if not populations:
        raise RuntimeError(f"Completed acquisition has no processed population: {name}")
    return populations


def require_regular_file(path):
    if path.is_symlink() or not path.is_file():
        raise RuntimeError(f"Missing or invalid completed product: {path}")


def deferred_names(root,station):
    """Validate the optional deferred archive without opening event data."""
    directory=root/"deferred"
    if not directory.exists() and not directory.is_symlink():
        return []
    if directory.is_symlink() or not directory.is_dir() or directory.stat().st_dev!=root.stat().st_dev:
        raise RuntimeError("Invalid deferred archive")
    names=[]
    for work in directory.iterdir():
        if work.is_symlink() or not work.is_dir():
            raise RuntimeError("Invalid deferred acquisition")
        acquisition_timestamp(work.name,station)
        require_regular_file(work/f"{work.name}.dat")
        require_regular_file(work/"deferral.json")
        if any((root/"metadata"/f"{prefix}_{work.name}.json").exists()
               for prefix in ("calibration","selftrigger_calibration")):
            raise RuntimeError("Deferred acquisition has calibration metadata")
        for _,target in task_lake_products(root,work.name,(1,2)):
            if target.exists() or target.is_symlink():
                raise RuntimeError("Deferred acquisition has published product")
        names.append(work.name)
    stamps=[acquisition_timestamp(name,station) for name in names]
    if len(set(stamps))!=len(stamps):
        raise RuntimeError("Duplicate deferred acquisition identity")
    return names


def defer_timing_failure(root,work,station):
    """Archive one known Task 2 support failure, retaining every private byte.

    The guard is durable before moving work, so an interrupted deferral
    blocks new claims rather than silently abandoning an acquisition.
    """
    if station=="0" or work.parent!=root/"working":
        raise RuntimeError("Invalid physical deferral")
    existing=deferred_names(root,station)
    stamp=acquisition_timestamp(work.name,station)
    if any(acquisition_timestamp(name,station)==stamp for name in existing):
        raise FileExistsError("Deferred identity already present")
    if any((work/directory).exists() or (work/directory).is_symlink()
           for directory in ("task2","selftrigger_task2")):
        raise RuntimeError("Unexpected Task 2 output on insufficient support")
    calibration=root/"metadata"/f"calibration_{work.name}.json"
    alternate=root/"metadata"/f"selftrigger_calibration_{work.name}.json"
    if any(path.exists() or path.is_symlink() for path in (calibration,alternate)):
        raise RuntimeError("Unexpected calibration on insufficient support")
    for _,target in task_lake_products(root,work.name,(1,2)):
        if target.exists() or target.is_symlink():
            raise FileExistsError(target)
    directory=root/"deferred"
    if not directory.exists():
        directory.mkdir()
        sync_directory(directory)
        sync_directory(root)
    target=directory/work.name
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    # Verify and synchronize the actual private tree, with no symlink traversal.
    for current,dirs,files in os.walk(work,topdown=False,followlinks=False):
        current=Path(current)
        for name in dirs:
            child=current/name
            if child.is_symlink() or not child.is_dir():
                raise RuntimeError("Invalid private deferral directory")
        for name in files:
            sync_file(current/name)
        sync_directory(current)
    require_regular_file(work/f"{work.name}.dat")
    if not any((work/directory/f"{prefix}_{work.name}.parquet").is_file()
               for directory,prefix in (("task1","cleaned"),("selftrigger_task1","selftrigger_cleaned"))):
        raise RuntimeError("No cleaned Task 1 population for timing deferral")
    receipt=work/"deferral.json"
    with receipt.open("x",encoding="utf-8") as handle:
        json.dump({"version":1,"station":station,"acquisition":work.name,
                   "reason":"disconnected_timing_graph","task":2,
                   "exit_code":INSUFFICIENT_TIMING_EXIT,
                   "utc":datetime.now(timezone.utc).isoformat()},handle)
        handle.write("\n")
    sync_file(receipt)
    sync_directory(work)
    sync_file(root/"metadata"/"task_2.csv")
    sync_directory(root/"metadata")
    guard=root/"working"/".deferring"
    guard.mkdir()
    sync_directory(guard)
    sync_directory(guard.parent)
    work.rename(target)
    sync_directory(directory)
    sync_directory(guard.parent)
    guard.rmdir()
    sync_directory(guard.parent)
    print(f"Deferred {work.name}: insufficient Task 2 timing support; no calibrated products published",flush=True)


def validate_completed_lake(root,station):
    """Detect orphaned or altered links using names and inode identity only.

    Run once per invocation under the existing station lock, not per group.
    No Parquet, original acquisition or metadata contents are read.
    """
    if any((root/"working").iterdir()):
        raise RuntimeError("Interrupted processing present; explicit review required")
    deferred_stamps={acquisition_timestamp(name,station) for name in deferred_names(root,station)}
    expected=set()
    for archive in (root/"completed").iterdir():
        if archive.is_symlink() or not archive.is_dir() or not station_matches_file(archive.name+".dat",station):
            raise RuntimeError(f"Invalid completed acquisition: {archive}")
        if acquisition_timestamp(archive.name,station) in deferred_stamps:
            raise RuntimeError("Completed and deferred acquisition identities overlap")
        require_regular_file(archive/f"{archive.name}.dat")
        for relative,target in task_lake_products(root,archive.name,available_populations(archive,archive.name)):
            source=archive/relative
            if source.parent.is_symlink():
                raise RuntimeError(f"Invalid completed task directory: {source.parent}")
            require_regular_file(source)
            require_regular_file(target)
            if not source.samefile(target):
                raise RuntimeError(f"Completed product and lake link differ: {target}")
            expected.add(target)
    science=root/TASK_LAKE/"TASK_4"/"SCIENCE"
    if not science.is_dir() or science.is_symlink():
        raise RuntimeError("Invalid fitted science directory")
    actual={entry for task in range(5)
            for entry in (root/TASK_LAKE/f"TASK_{task}").iterdir() if entry!=science}
    actual.update(science.iterdir())
    if actual!=expected:
        raise RuntimeError("Orphan task lake product; explicit review required")


def publish_completed_group(root,works):
    """Preflight every file, archive all members, then link their exact bytes.

    The empty working-directory guard survives a crash between archive
    renames and links. Its removal is the final successful operation. This
    is fail-closed restart detection, not a multi-file atomic transaction.
    Synchronize only the new group, not historical data. A failure at any
    barrier before guard removal leaves interrupted state for explicit review.
    """
    archives=[]
    links=[]
    populations_by_name={work.name:available_populations(work,work.name) for work in works}
    for work in works:
        completed=root/"completed"/work.name
        if completed.exists() or completed.is_symlink():
            raise FileExistsError(completed)
        if work.stat().st_dev!=completed.parent.stat().st_dev:
            raise OSError("Working and completed directories must share a filesystem")
        require_regular_file(work/f"{work.name}.dat")
        archives.append((work,completed))
        for relative,target in task_lake_products(root,work.name,available_populations(work,work.name)):
            source=work/relative
            if source.parent.is_symlink():
                raise RuntimeError(f"Invalid working task directory: {source.parent}")
            require_regular_file(source)
            if target.exists() or target.is_symlink():
                raise FileExistsError(target)
            if source.stat().st_dev!=target.parent.stat().st_dev:
                raise OSError("Completed products and task lake must share a filesystem")
            links.append((completed/relative,target))
    # The group must include its actual calibration records and status files.
    # Check before publication, and never reconstruct or read their contents here.
    metadata=root/"metadata"
    records=[metadata/f"{prefix}_{work.name}.json" for work in works
             for population,prefix in ((1,"calibration"),(2,"selftrigger_calibration"))
             if population in available_populations(work,work.name)]
    reports=[metadata/"task_0.csv"]
    for population in {pop for work in works for pop in available_populations(work,work.name)}:
        reports.extend(metadata/f"{'selftrigger_' if population==2 else ''}task_{task}.csv"
                       for task in range(1,5))
    for path in (*records,*reports):
        require_regular_file(path)
    guard=root/"working"/PUBLISHING
    guard.mkdir()
    sync_directory(guard)
    sync_directory(guard.parent)

    # Every newly archived regular product must be durable before its
    # directory is renamed. The source DAT is also pinned by the claim barrier.
    for work,_ in archives:
        sync_file(work/f"{work.name}.dat")
        directories=set()
        for relative,_ in task_lake_products(root,work.name,available_populations(work,work.name)):
            path=work/relative
            sync_file(path)
            directories.add(path.parent)
        for directory in sorted(directories):
            sync_directory(directory)
        sync_directory(work)
    for path in (*records,*reports):
        sync_file(path)
    sync_directory(metadata)

    for work,completed in archives:
        work.rename(completed)
    sync_directory(root/"completed")
    sync_directory(root/"working")

    for source,target in links:
        os.link(source,target)
    # All archive names and all eight links per acquisition are durable
    # before the completion guard is removed. No multi-file reader atomicity.
    for directory in sorted({target.parent for _,target in links}):
        sync_directory(directory)
    guard.rmdir()
    sync_directory(guard.parent)
    # Preserve one returned fitted path per acquisition; use the available stream.
    return [root/TASK_LAKE/"TASK_4"/f"{product_prefix(4,1 if 1 in populations_by_name[work.name] else 2)}_{work.name}.parquet"
            for work in works]


def ensure_status_schema(root, task):
    """Upgrade only the old three-column report under the station writer lock.

    No historical values are inferred. Ordinary processing reads only the
    header; historical rows are streamed only during this one-time upgrade.
    Selection and reconstruction never consume these observations.
    """
    path = root/"metadata"/f"task_{task}.csv"
    if path.is_symlink():
        raise ValueError("Symlink execution report")
    if not path.exists() or path.stat().st_size == 0:
        return
    temp = None
    try:
        with path.open("r", newline="", encoding="utf-8") as source:
            reader = csv.reader(source, strict=True)
            fields = tuple(next(reader, ()))
            if fields == STATUS_FIELDS:
                return
            if fields != LEGACY_STATUS_FIELDS:
                raise ValueError(f"Unknown execution report schema: {path}")
            mode = stat.S_IMODE(path.stat().st_mode)
            with tempfile.NamedTemporaryFile(
                mode="w", newline="", encoding="utf-8", dir=path.parent,
                prefix=f".{path.name}.", suffix=".schema-tmp", delete=False
            ) as output:
                temp = Path(output.name)
                writer = csv.writer(output)
                writer.writerow(STATUS_FIELDS)
                for row in reader:
                    if len(row) != len(LEGACY_STATUS_FIELDS):
                        raise ValueError(f"Malformed historical execution report: {path}")
                    writer.writerow((*row, ""))
                output.flush()
                os.fchmod(output.fileno(), mode)
                os.fsync(output.fileno())
        os.replace(temp, path)
        sync_directory(path.parent)
    finally:
        if temp is not None and temp.exists():
            temp.unlink()


def choose_group(root,station,count,hours,limit,run_table=None):
    """No acquisition contents, mtimes or metadata are accessed here."""
    if any((root/"working").iterdir()):
        raise RuntimeError("Interrupted processing present; explicit review required")
    ready=[p for p in (root/"inbox").iterdir()
           if p.is_file() and not p.is_symlink() and station_matches_file(p.name,station)]
    ready.sort(key=lambda p:acquisition_timestamp(p.stem,station))
    stamps=[acquisition_timestamp(p.stem,station) for p in ready]
    if set(stamps)&{acquisition_timestamp(name,station) for name in deferred_names(root,station)}:
        raise FileExistsError("Inbox contains a deferred acquisition identity")
    if len(set(stamps))!=len(stamps):
        raise ValueError("Duplicate encoded acquisition timestamp in inbox")
    group=[]
    for source,stamp in zip(ready,stamps):
        if len(group)>=min(count,limit):
            break
        if group and (stamp-stamps[0]).total_seconds()>hours*3600:
            break
        names=[p.stem for p in group]+[source.stem]
        if len(names)>1 and not compatible_run_group(run_table,names,station):
            break
        group.append(source)
    for source in group:
        name=source.stem
        targets=(root/"completed"/name,root/"metadata"/f"calibration_{name}.json",
                 root/"metadata"/f"selftrigger_calibration_{name}.json",
                 *(target for _,target in task_lake_products(root,name,(1,2))))
        if any(path.exists() or path.is_symlink() for path in targets):
            raise FileExistsError(f"Acquisition already published or interrupted: {name}")
    return group


def run_task(argv):
    subprocess.run(argv,check=True)


def has_events(path):
    """Use only the Parquet footer to decide whether a stream needs fitting."""
    return pq.read_metadata(path).num_rows>0


def process_group(root,station,group,run_config,registry,step1_config,physics_config,
                  task2_config_dir,execute,keep_previous=False,keep_ancillary=False,
                  defer_insufficient=False,selftrigger_calibration_file=None,
                  reference_max_age_hours=None):
    # Prepare the reporting schema before claiming any source.
    for task in range(5):
        ensure_status_schema(root, task)
    works=[]
    for source in group:
        work=root/"working"/source.stem
        # A durable work directory is an interruption marker even if the
        # subsequent cross-directory rename does not finish before power loss.
        work.mkdir()
        sync_directory(work)
        sync_directory(work.parent)
        sync_file(source)
        source.rename(work/source.name)
        sync_directory(work)
        sync_directory(source.parent)
        works.append(work)
    inputs={(work.name,0):work/f"{work.name}.dat" for work in works}
    active={}
    for task in range(5):
        # Each population uses the same scripts, with separate immutable products.
        # Task 2 joins only acquisitions from the same population.
        for population in ((0,) if task==0 else (1,2)):
            selected=works if task==0 else [work for work in works if active[work.name,population]]
            if not selected:
                continue
            batches=[selected] if task==2 and population==1 else [[work] for work in selected]
            for batch in batches:
                script=Path(__file__).parent/"COIN_TRIGGER"/f"TASK_{task}"/f"{NAMES[task]}.py"
                argv=[sys.executable,str(script),station]
                for work in batch:
                    argv+=["--input-file",str(inputs[work.name,population]),"--output-dir",str(work/f"task{task}" if population!=2 else work/f"selftrigger_task{task}")]
                if task in (0,2):
                    if run_config is not None:
                        argv+=["--run-config",str(run_config)]
                    if registry is not None:
                        argv+=["--simulation-registry",str(registry)]
                if task in (2,3,4):
                    argv+=["--physics-config",str(physics_config)]
                if task==2:
                    argv+=["--step1-config",str(step1_config),"--config-dir",str(task2_config_dir),
                           "--calibration-dir",str(root/"metadata")]
                    if reference_max_age_hours is not None:
                        argv+=["--reference-calibration-dir",str(root/"metadata"),
                               "--reference-max-age-hours",str(reference_max_age_hours)]
                    if population==2:
                        current=root/"metadata"/f"calibration_{batch[0].name}.json"
                        calibration=current if current.is_file() else selftrigger_calibration_file
                        if calibration is None and reference_max_age_hours is None:
                            raise ValueError("Selftrigger calibration requires a same-acquisition or explicit compatible record")
                        if calibration is not None:
                            argv+=["--calibration-file",str(calibration)]
                if task>=2 and keep_previous:
                    argv+=["--keep-previous"]
                if task==4 and keep_ancillary:
                    argv+=["--keep-ancillary"]
                progress_file=root/"metadata"/f"{'selftrigger_' if population==2 else ''}task_{task}.csv"
                argv+=["--progress-file",str(progress_file)]
                append_observation(progress_file,[work.name for work in batch],0.)
                try:
                    execute(argv)
                    retention={}
                    for work in batch:
                        output=work/(f"task{task}" if population!=2 else f"selftrigger_task{task}")
                        expected=output/f"{product_prefix(task,1 if population==0 else population)}_{work.name}.parquet"
                        products=[expected]
                        if task==0:
                            products += [output/f"{prefix}_{work.name}.parquet" for prefix in ("selftrigger_raw","auxiliary")]
                        if task==2:
                            products.append(root/"metadata"/f"{'selftrigger_' if population==2 else ''}calibration_{work.name}.json")
                        if task==4:
                            products.append(output/f"{'selftrigger_' if population==2 else ''}fitted_science_{work.name}.parquet")
                        if any(not path.is_file() or path.is_symlink() for path in products):
                            raise RuntimeError(f"Missing Task {task} product: {work.name}")
                        retention[work.name]=read_active_retention(expected,task)
                        inputs[work.name,population]=expected
                        if task==0:
                            for item,prefix in ((1,"raw"),(2,"selftrigger_raw")):
                                path=output/f"{prefix}_{work.name}.parquet"
                                active[work.name,item]=has_events(path)
                                inputs[work.name,item]=path
                except Exception as exc:
                    if (defer_insufficient and station!="0" and task==2 and len(works)==1
                            and isinstance(exc,subprocess.CalledProcessError)
                            and exc.returncode==INSUFFICIENT_TIMING_EXIT):
                        defer_timing_failure(root,works[0],station)
                        return []
                    raise
                for work in batch:
                    append_observation(progress_file,[work.name],1.,retention[work.name])
    return publish_completed_group(root,works)


def process_ready(root,station,run_config,registry,max_files=None,*,step1_config=STEP1_CONFIG,
                  physics_config=PHYSICS_CONFIG,task2_config_dir=CONFIG/"TASK_2",execute=run_task,
                  minimum_free_bytes=None,selftrigger_calibration_file=None,
                  reference_max_age_hours=None):
    count,hours,keep_previous,keep_ancillary=load_step1_settings(step1_config)
    defer_insufficient=load_calibration_deferral(step1_config)
    remaining=count if max_files is None else max_files
    if remaining<1:
        raise ValueError("--max-files must be positive")
    if station=="0" and count>1:
        raise ValueError("Joined simulation calibration not yet validated")
    require_single_filesystem(root)
    if minimum_free_bytes is not None:
        require_free_space(root,minimum_free_bytes)
    validate_completed_lake(root,station)
    table=pd.read_csv(run_config,skiprows=1) if count>1 else None
    while remaining:
        group=choose_group(root,station,count,hours,remaining,table)
        if not group:
            return
        if minimum_free_bytes is not None:
            require_free_space(root,minimum_free_bytes)
        yield from process_group(root,station,group,run_config,registry,step1_config,
                                 physics_config,task2_config_dir,execute,keep_previous,keep_ancillary,
                                 defer_insufficient,selftrigger_calibration_file,reference_max_age_hours)
        remaining-=len(group)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-s","--station",choices=("0","1","2","3","4"),required=True)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--initialize",action="store_true")
    parser.add_argument("--run-config",type=Path)
    parser.add_argument("--simulation-registry",type=Path)
    parser.add_argument("--step1-config",type=Path,default=STEP1_CONFIG)
    parser.add_argument("--physics-config",type=Path,default=PHYSICS_CONFIG)
    parser.add_argument("--task2-config-dir",type=Path,default=CONFIG/"TASK_2")
    parser.add_argument("--selftrigger-calibration-file",type=Path,
                        help="Compatible calibration record for groups without coincidence calibration")
    parser.add_argument("--reference-max-age-hours",type=float,
                        help="Opt in to a nearby original calibration fit, within 168 hours")
    parser.add_argument("--max-files",type=int,help="Total queue limit; defaults to configured group size")
    parser.add_argument("--minimum-free-bytes",type=int,
                        help="Refuse claims below an explicit filesystem reserve")
    args=parser.parse_args()
    if args.minimum_free_bytes is not None and args.minimum_free_bytes<1:
        parser.error("--minimum-free-bytes must be positive")
    if args.max_files is not None and args.max_files<1:
        parser.error("--max-files must be positive")
    if args.reference_max_age_hours is not None and not 0<args.reference_max_age_hours<=168:
        parser.error("Reference age must be in (0,168] hours")
    if args.initialize and args.minimum_free_bytes is not None:
        require_free_space(args.root.parent.resolve(strict=True),args.minimum_free_bytes)
    root=prepare_root(args.root,args.station,args.initialize)
    if args.initialize:
        return
    run=args.run_config.resolve(strict=True) if args.run_config else None
    registry=args.simulation_registry.resolve(strict=True) if args.simulation_registry else None
    selftrigger_calibration=(args.selftrigger_calibration_file.resolve(strict=True)
                             if args.selftrigger_calibration_file else None)
    if (args.station=="0" and registry is None) or (args.station!="0" and run is None):
        parser.error("Require explicit physical run configuration or simulation registry")
    with station_lock(root) as acquired:
        if not acquired:
            return
        for target in process_ready(root,args.station,run,registry,args.max_files,
                step1_config=args.step1_config,physics_config=args.physics_config,
                task2_config_dir=args.task2_config_dir,minimum_free_bytes=args.minimum_free_bytes,
                selftrigger_calibration_file=selftrigger_calibration,
                reference_max_age_hours=args.reference_max_age_hours):
            print(target,flush=True)


if __name__=="__main__":
    main()
