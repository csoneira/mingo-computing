#!/usr/bin/env python3
"""Move ONE explicitly sealed DAT into the essential station inbox.

Run only from an authorized, exclusive producer/queue owner. This command
does not determine whether an active unpacker has closed a DAT and must not
be used to scan or take over a live historical queue. No reconstruction.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile

import pandas as pd

CHECKOUT=next(p.parent for p in Path(__file__).resolve().parents if p.name=="PIPELINE")
if str(CHECKOUT) not in sys.path:
    sys.path.insert(0,str(CHECKOUT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA import guide_step1 as guide
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_simulation_config import simulation_geometry


def _signature(info,*,ctime=True):
    # Hard linking changes ctime, but not data size, mtime or inode.
    base=(info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns)
    return (*base,info.st_ctime_ns) if ctime else base


def _check_source(source,fd,initial,*,ctime=True):
    path_info=source.lstat()
    fd_info=os.fstat(fd)
    if not stat.S_ISREG(path_info.st_mode) or (
            _signature(path_info,ctime=ctime)!=_signature(initial,ctime=ctime) or
            _signature(fd_info,ctime=ctime)!=_signature(initial,ctime=ctime)):
        raise RuntimeError("Sealed acquisition changed during delivery")


def _same_device(source_info,inbox):
    return source_info.st_dev==inbox.stat().st_dev


def _preflight_name(root,source,station):
    if source.suffix!=".dat":
        raise ValueError("Require a canonical .dat filename")
    stamp=guide.acquisition_timestamp(source.stem,station)
    target=root/"inbox"/source.name
    # Compare acquisition timestamps, not only spellings (mi01 vs mi0I).
    # Complete archive/lake inventory already validated under station lock.
    names=[entry.name for entry in (root/"completed").iterdir()]
    names.extend(guide.deferred_names(root,station))
    names.extend(entry.stem for entry in (root/"inbox").iterdir()
                 if entry.suffix==".dat" and guide.station_matches_file(entry.name,station))
    if any(guide.acquisition_timestamp(name,station)==stamp for name in names):
        raise FileExistsError(f"Acquisition identity already present: {source.name}")
    targets=(target,root/"metadata"/f"calibration_{source.stem}.json",
             *(path for _,path in guide.task_lake_products(root,source.stem)))
    if any(path.exists() or path.is_symlink() for path in targets):
        raise FileExistsError(f"Acquisition destination already present: {source.name}")
    return target


def _copy_sealed(stream,inbox,source,initial):
    """Cross-device transfer: private file; never expose a partial DAT."""
    with tempfile.NamedTemporaryFile(mode="wb",dir=inbox,prefix=".ingress-",
                                     suffix=".tmp",delete=False) as out:
        temporary=Path(out.name)
        shutil.copyfileobj(stream,out,length=1024*1024)
        out.flush()
        if os.fstat(out.fileno()).st_size!=initial.st_size:
            raise OSError("Sealed acquisition copy length mismatch")
        os.fchmod(out.fileno(),stat.S_IMODE(initial.st_mode)&0o666)
        os.fsync(out.fileno())
    _check_source(source,stream.fileno(),initial)
    return temporary


def validate_delivery_configuration(source,station,run_config,simulation_registry):
    """Check acquisition identity/configuration before claiming any source."""
    if station=="0":
        if simulation_registry is None or run_config is not None:
            raise ValueError("Station 0 requires only --simulation-registry")
        simulation_geometry(Path(simulation_registry),source.stem,dat_path=source)
    else:
        if run_config is None or simulation_registry is not None:
            raise ValueError("Physical station requires only --run-config")
        table=pd.read_csv(run_config,skiprows=1)
        if not guide.compatible_run_group(table,[source.stem],station):
            raise ValueError("Incompatible acquisition run configuration")


def deliver_sealed_dat(source,root,station,minimum_free_bytes,*,run_config=None,simulation_registry=None,
                       before_transfer=None,after_transfer=None):
    """Return ready destination, or raise without overwriting existing bytes.

    A shared writer lock serializes delivery and guide claims. The source must
    be closed, stable, exclusively owned by the caller, and not a legacy
    acquisition already processed elsewhere. No stat test proves that
    ownership. If any mutation fails, retain an interruption guard and
    recover explicitly; never auto-delete ambiguous copies or retry blindly.
    Optional producer bookkeeping callbacks run under the station writer
    lock and durable ingress guard: before any data transfer, and after the
    destination and source removal are durable but before guard removal.
    They must not acquire the station lock or invoke reconstruction.
    """
    if station not in ("0","1","2","3","4"):
        raise ValueError("Invalid Step 1 station")
    source=Path(source)
    if source.is_symlink():
        raise ValueError("Symlink acquisition source")
    source=source.parent.resolve(strict=True)/source.name
    root=guide.prepare_root(root,station)
    if source==root or root in source.parents or source.parent in root.parents:
        raise ValueError("Sealed source must be in a separate directory tree")
    if not source.parent.is_dir():
        raise ValueError("Require source directory")
    # Never drain another essential station's inbox or archived DAT, even
    # when it is on a different device and has a distinct station root.
    if any((parent/f".essential-step1-v3-station-{s}").exists()
           or (parent/f".essential-step1-v3-station-{s}").is_symlink()
           for parent in source.parents for s in ("0","1","2","3","4")):
        raise ValueError("Source belongs to an existing essential station root")
    with guide.station_lock(root) as acquired:
        if not acquired:
            raise BlockingIOError("Station writer busy; no acquisition delivered")
        guide.require_single_filesystem(root)
        guide.validate_completed_lake(root,station)
        target=_preflight_name(root,source,station)
        fd=os.open(source,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,"rb") as stream:
            initial=os.fstat(stream.fileno())
            if not stat.S_ISREG(initial.st_mode) or initial.st_size<=0:
                raise ValueError("Require nonempty regular sealed DAT")
            if initial.st_nlink!=1:
                raise ValueError("Require exclusively owned source with one hard link")
            _check_source(source,stream.fileno(),initial)
            validate_delivery_configuration(source,station,run_config,simulation_registry)
            _check_source(source,stream.fileno(),initial)
            same=_same_device(initial,target.parent)
            guide.require_free_space(target.parent,minimum_free_bytes,0 if same else initial.st_size)
            # Guard is persisted before mutation; the guide refuses every
            # interrupted working entry, including this acquisition-specific one.
            guard=root/"working"/f".ingress-{source.stem}"
            guard.mkdir()
            guide.sync_directory(guard)
            guide.sync_directory(guard.parent)
            if before_transfer is not None:
                before_transfer(target)
            if same:
                os.fsync(stream.fileno())
                _check_source(source,stream.fileno(),initial)
                os.link(source,target,follow_symlinks=False)
                if not target.samefile(source):
                    raise RuntimeError("Sealed source link identity mismatch")
                _check_source(source,stream.fileno(),initial,ctime=False)
            else:
                temporary=_copy_sealed(stream,target.parent,source,initial)
                # Recheck reserve after the real copy; no claim that other
                # writers cannot consume it subsequently.
                guide.require_free_space(target.parent,minimum_free_bytes)
                os.link(temporary,target,follow_symlinks=False)
                guide.sync_directory(target.parent)
                temporary.unlink()
            guide.sync_directory(target.parent)
            _check_source(source,stream.fileno(),initial,ctime=not same)
            # Destination data and name durable before deleting the original.
            source.unlink()
            guide.sync_directory(source.parent)
            if after_transfer is not None:
                after_transfer(target)
            guard.rmdir()
            guide.sync_directory(guard.parent)
    return target


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sealed-dat",type=Path,required=True,
                        help="Closed DAT under exclusive producer ownership; moved on success")
    parser.add_argument("--station",choices=("0","1","2","3","4"),required=True)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--minimum-free-bytes",type=int,required=True)
    config=parser.add_mutually_exclusive_group(required=True)
    config.add_argument("--run-config",type=Path)
    config.add_argument("--simulation-registry",type=Path)
    parser.add_argument("--confirm-exclusive-source",action="store_true",required=True,
                        help="Confirm closed source, no competing owner and reconciled legacy identities")
    args=parser.parse_args()
    print(deliver_sealed_dat(args.sealed_dat,args.root,args.station,args.minimum_free_bytes,
                             run_config=args.run_config,simulation_registry=args.simulation_registry),flush=True)


if __name__=="__main__":
    main()
