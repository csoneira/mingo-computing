"""Essential ungated fitted artifact validation and receiver-only projections.

The lake preserves the original 276-column Task 4 artifact byte for byte.
Task 5 may derive its legacy working topology labels, never infer occupancy
from charge or replace inactive PRE magnitudes with zero.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

import numpy as np
import pandas as pd

from .essential_reconstruction import CONTRACT, reconstruction_input_activity, validate_task0
from .essential_task4_boundary import EVENT_SCHEMA, PLANE_COLUMNS
from .essential_task3_boundary import validate_geometry
from .essential_event import CORE
from .reconstruction_artifact import (
    ENVELOPE,
    acquisition_envelope,
    require_event_ids,
)
from .raw_activation import ACTIVITY_SCHEMA, validate_activity_patterns
from .reconstruction_activity import (
    accepted_plane_event_charge, plane_topology, strips_in_accepted_planes,
    validate_task5_activity,
)
from .essential_artifact_identity import sha256_file
from .essential_geometry import Z_COLUMNS,normalized_z
from .essential_io import validate_mask
from .essential_columns import INTERNAL_ACTIVITY,TRACK,TRACK_INPUT,TRACK_QUALITY,IDENTITY,RESIDUALS,schema_matches,science_columns
from .essential_join_policy import acquisition_timestamp


def is_row_fitted(frame):
    """The new scientific schema is recognized by its ordinary geometry columns."""
    # Detect superseded and malformed compact products before legacy fallback.
    return (any(key in frame for key in ("activity_1bit_pre","activity_1bit_filter","activity_1bit_pos"))
            or ("pos_event_activity" in frame and
                (any(key in frame for key in Z_COLUMNS)
                 or all(key in frame for key in ("z1","z2","z3","z4")))))


def is_essential_fitted(frame):
    if is_row_fitted(frame):
        return True
    attrs = frame.attrs
    contract = attrs.get("essential_reconstruction_contract")
    schema = attrs.get("essential_task4_magnitude_schema")
    if contract is None and schema is None:
        return False
    if contract != CONTRACT or schema != EVENT_SCHEMA:
        raise ValueError("Unknown or incomplete essential fitted contract")
    return True


def expected_task5_event_charge(frame):
    """Empty PRE charge is NaN for essential inputs, zero for legacy inputs."""
    if is_row_fitted(frame):
        raise ValueError("Compact fitted schema requires Task5 consumer migration")
    charge = accepted_plane_event_charge(frame)
    if is_essential_fitted(frame):
        charge = np.where(frame["pos_plane_activity"].to_numpy() != 0, charge, np.nan)
    return charge


def validate_fitted_frame(frame, basename):
    """Strict single-acquisition essential Task 4 input, before any aliases."""
    if not is_essential_fitted(frame):
        raise ValueError("Require essential fitted contract")
    attrs = frame.attrs
    if not frame.columns.is_unique or frame.shape[1] != 276:
        raise ValueError("Expected unmodified 276-column essential fitted product")
    if attrs.get("activity_schema") != ACTIVITY_SCHEMA or attrs.get("slowness_units") != "ns/mm":
        raise ValueError("Invalid fitted activity schema or slowness units")
    stages = attrs.get("reconstruction_provenance", {})
    if set(stages) != set(map(str, range(5))) or any(not v.get("generation_id") for v in stages.values()):
        raise ValueError("Require ungated Task 4 generation")
    if "gate_mask" in frame:
        raise ValueError("Gated product cannot enter FITTED_LAKE")
    require_event_ids(frame, source=basename)
    config, geometry = attrs["essential_task4_config"], attrs["task4_geometry"]
    if not basename.startswith(f"mi0{config['station']}") or attrs["task0_mapping"]["station"] != config["station"]:
        raise ValueError("Fitted acquisition station mismatch")
    if attrs.get(ENVELOPE) != acquisition_envelope(basename, "coincidence", frame) or not attrs.get("acquisition_intervals_utc") or not frame.acquisition_type.eq(1).all():
        raise ValueError("Fitted acquisition envelope or exposure mismatch")
    upstream = attrs["task2_geometry"]
    expected = validate_geometry({"geometry":upstream, "config":{"geometry_constants":{
        k:upstream[k] for k in ("y_mm","c_mm_ns","tdiff_to_x")}}})
    if geometry != expected or attrs["task3_geometry"] != expected:
        raise ValueError("Inconsistent fitted geometry")
    if config["station"] == "0" and (upstream.get("source") != "simulation_param_hash" or not frame.param_hash.eq(upstream["param_hash"]).all()):
        raise ValueError("Simulation parameter identity mismatch")
    digest = hashlib.sha256(json.dumps({**config, "geometry":geometry}, sort_keys=True, default=str).encode()).hexdigest()
    if digest != stages["4"].get("effective_config_sha256"):
        raise ValueError("Fitted effective configuration hash mismatch")
    validate_task0(frame, attrs["task0_measurement_bounds"])
    for task, level, previous, dtype in ((1,"channel","column",np.uint32),
            (2,"strip","channel",np.uint16),(3,"plane","strip",np.uint8),(4,"event","plane",np.uint8)):
        names = (f"pre_{level}_activity", f"passes_task_{task}", f"pos_{level}_activity")
        if any(n not in frame or frame[n].dtype != dtype for n in names):
            raise ValueError(f"Invalid Task {task} masks")
        pre, conditions, pos = (frame[n].to_numpy() for n in names)
        if task >= 3 and any(np.any(a > (15 if task == 3 else 1)) for a in (pre, conditions, pos)):
            raise ValueError(f"Invalid Task {task} mask bits")
        if not np.array_equal(pre, reconstruction_input_activity(frame[f"pos_{previous}_activity"].to_numpy(), task)):
            raise ValueError(f"Task {task} PRE projection mismatch")
        if not np.array_equal(pos, pre & conditions):
            raise ValueError(f"Task {task} acceptance mismatch")
    validate_activity_patterns(frame, 4)
    planes = frame.pos_plane_activity.to_numpy()
    active = ((planes[:,None] >> np.arange(4,dtype=np.uint8)) & 1) != 0
    pre_plane = ((frame.pre_plane_activity.to_numpy()[:,None] >> np.arange(4,dtype=np.uint8)) & 1) != 0
    values = frame[list(PLANE_COLUMNS)].to_numpy(dtype=float).reshape(len(frame),4,6)
    if not np.isnan(values[~pre_plane]).all() or not np.isfinite(values[active]).all() or np.any(values[...,0][active] <= 0):
        raise ValueError("Invalid fitted plane magnitude support")
    charge = expected_task5_event_charge(frame)
    if frame["event_charge"].dtype != np.float64 or not np.array_equal(frame.event_charge.to_numpy(), charge, equal_nan=True):
        raise ValueError("Essential event_charge disagrees with accepted plane support")
    charge_ok = np.isfinite(charge) & (charge > 0)
    bounds = config["bounds"]
    if "event_charge" in bounds:
        lo,hi = bounds["event_charge"]
        charge_ok &= (charge >= lo) & (charge <= hi)
    if not np.array_equal(frame.passes_task_4.to_numpy(), (charge_ok | (planes == 0)).astype(np.uint8)):
        raise ValueError("Event charge condition mismatch")
    names = ("track_fit_eligible","track_fit_attempted","track_fit_successful","track_fit_accepted")
    if any(n not in frame or frame[n].dtype != bool for n in names):
        raise ValueError("Invalid track lifecycle schema")
    eligible,attempted,success,accepted = (frame[n].to_numpy() for n in names)
    finite = np.isfinite(frame[list(CORE)].to_numpy(dtype=float)).all(axis=1)
    if not np.array_equal(eligible, active.sum(axis=1) >= 2) or np.any(attempted & ~eligible) or not np.array_equal(success, attempted & finite):
        raise ValueError("Invalid track lifecycle")
    expected_fit = success & (frame.pos_event_activity.to_numpy()!=0) & (frame.s.to_numpy()!=0)
    for k in ("x","y","theta","phi","s"):
        if k in bounds:
            lo,hi = bounds[k]
            v = frame[k].to_numpy(dtype=float)
            expected_fit &= (v>=lo)&(v<=hi)
    if not np.array_equal(accepted, expected_fit):
        raise ValueError("Track acceptance mismatch")
    return geometry


def _align_acquisition(reference,other,basename):
    """Align exact acquisition-local IDs, refusing incomplete/duplicate joins."""
    ids=require_event_ids(reference,source=basename)
    others=require_event_ids(other,source=basename)
    if len(ids)!=len(others) or not pd.Index(ids).isin(others).all():
        raise ValueError("Cross-product event population mismatch")
    return other.set_index("event_id",drop=False).loc[ids].reset_index(drop=True)


def validate_row_fitted(frame,basename,*,listed=None,science=None):
    """Validate primary science; explicit companion products enable support audit.

    Caller selects the same station/acquisition basename. Never infer accepted
    plane activity or read other files implicitly.
    """
    if not frame.columns.is_unique or not schema_matches(frame.columns,4):
        raise ValueError("Invalid compact fitted column schema")
    station=basename[3:4].upper()
    acquisition_timestamp(basename,"1" if station=="I" else station)
    require_event_ids(frame,source=basename)
    if frame.empty or not frame.acquisition_type.eq(1).all():
        raise ValueError("Require nonempty coincidence acquisition")
    if any(frame[key].dtype!=np.float64 for key in (*Z_COLUMNS,*TRACK,*TRACK_INPUT,*TRACK_QUALITY)):
        raise ValueError("Require float64 acquisition geometry, fit inputs, parameters and quality")
    positions=frame[list(Z_COLUMNS)].to_numpy()
    z=normalized_z(positions[0])
    if not np.all(positions==z):
        raise ValueError("Mixed acquisition geometry")
    data=frame.rename(columns=INTERNAL_ACTIVITY)
    validate_mask(data,4)
    accepted=data["track_fit_accepted"].to_numpy()
    if accepted.dtype!=bool:
        raise ValueError("Invalid track acceptance dtype")
    finite=np.isfinite(data[list(TRACK)].to_numpy(dtype=float)).all(axis=1)
    chi,ndf=(data[key].to_numpy() for key in TRACK_QUALITY)
    quality=np.isfinite(chi)
    if (np.isinf(chi).any() or np.isinf(ndf).any()
            or not np.array_equal(quality,np.isfinite(ndf))
            or np.any(quality & (~finite|(chi<0)|(ndf<0)|(ndf>7)|(ndf!=np.floor(ndf))))
            or np.any(accepted & (~quality|(data.pos_event_activity.to_numpy()==0)|(data.s.to_numpy()==0)))):
        raise ValueError("Invalid track acceptance or quality")
    active=None
    if listed is not None:
        if not listed.columns.is_unique or not schema_matches(listed.columns,3):
            raise ValueError("Invalid listed schema")
        upstream=_align_acquisition(frame,listed,basename)
        for key in (*IDENTITY,*Z_COLUMNS,*TRACK_INPUT):
            if not frame[key].reset_index(drop=True).equals(upstream[key]):
                raise ValueError(f"Cross-product value mismatch: {key}")
        upstream=upstream.rename(columns=INTERNAL_ACTIVITY)
        validate_mask(upstream,3)
        planes=upstream.pos_plane_activity.to_numpy()
        if not np.array_equal(data.pre_event_activity.to_numpy(),reconstruction_input_activity(planes,4)):
            raise ValueError("Task4 predecessor PRE mismatch")
        active=((planes[:,None]>>np.arange(4,dtype=np.uint8))&1)!=0
        pre=((upstream.pre_plane_activity.to_numpy()[:,None]>>np.arange(4,dtype=np.uint8))&1)!=0
        values=data[list(TRACK_INPUT)].to_numpy(dtype=float).reshape(len(data),4,4)
        if not np.isnan(values[~pre]).all() or not np.isfinite(values[active]).all() or np.any(values[...,0][active]<=0):
            raise ValueError("Invalid fitted plane magnitude support")
        if np.any(quality & ((active.sum(axis=1)<2)|~np.isin(3*active.sum(axis=1)-ndf,[5,6]))):
            raise ValueError("Track NDF disagrees with accepted plane support")
    if science is not None:
        if not science.columns.is_unique or tuple(science.columns) not in (science_columns(),science_columns(True)):
            raise ValueError("Invalid fitted science schema")
        aligned=_align_acquisition(frame,science,basename)
        if any(aligned[key].dtype!=np.float64 for key in RESIDUALS):
            raise ValueError("Invalid residual dtype")
        residuals=aligned[list(RESIDUALS)].to_numpy(dtype=float).reshape(len(data),6,4)
        if np.isinf(residuals).any() or (active is not None and np.any(np.isfinite(residuals)&~active[:,None,:])):
            raise ValueError("TimTrack residual outside accepted plane support")
    return z


def prepare_task5_fitted_input(frame, basename, *, source_path=None):
    """Materialize only receiver-local topology columns on essential input."""
    if not is_essential_fitted(frame):
        return frame  # existing legacy validation still applies in Task 5
    if is_row_fitted(frame):
        if source_path is not None and Path(source_path).name!=f"fitted_{basename}.parquet":
            raise ValueError("Fitted source filename mismatch")
        validate_row_fitted(frame,basename)
        # Existing Task5 gates use removed fit-disagreement/measurement fields.
        # Do not invent those fields or silently apply incompatible cuts.
        raise ValueError("Compact fitted schema requires Task5 consumer migration")
    elif source_path is None:
        validate_fitted_frame(frame, basename)
    else:
        source = Path(source_path)
        if source.name != f"fitted_{basename}.parquet":
            raise ValueError("Fitted source filename mismatch")
        validate_fitted_manifest(frame, source)
    out = frame.copy()
    strips = out.pos_strip_activity.to_numpy()
    planes = out.pos_plane_activity.to_numpy()
    out["pos_strip_activity_in_accepted_planes"] = strips_in_accepted_planes(strips, planes)
    out["tt_task4_fit"] = plane_topology(planes, 1)
    validate_task5_activity(out)
    return out


def fitted_manifest_path(source):
    source = Path(source)
    if source.parent.name == "FITTED_LAKE":
        return source.with_suffix(".complete.json")
    return source.parent/"complete.json"


def validate_fitted_manifest(data, source):
    source = Path(source)
    if source.suffix != ".parquet" or not source.stem.startswith("fitted_"):
        raise ValueError("Require fitted_<acquisition>.parquet")
    basename = source.stem.removeprefix("fitted_")
    manifest = json.loads(fitted_manifest_path(source).read_text(encoding="utf-8"))
    geometry = validate_fitted_frame(data, basename)
    stamps = data.attrs["reconstruction_provenance"]
    if (manifest.get("task") != 4 or manifest.get("output") != source.name
        or manifest.get("contract") != CONTRACT or manifest.get("activity_schema") != ACTIVITY_SCHEMA
        or manifest.get("magnitude_schema") != EVENT_SCHEMA
        or manifest.get("rows",{}).get("coincidence") != len(data)
        or manifest.get("generation_id") != stamps["4"]["generation_id"]
        or manifest.get("upstream_generation_id") != stamps["3"]["generation_id"]
        or manifest.get("geometry") != geometry
        or manifest.get("config") != data.attrs["essential_task4_config"]):
        raise ValueError("Fitted completion manifest mismatch")
    return manifest


def validate_fitted_product(source):
    data = pd.read_parquet(source)
    return data, validate_fitted_manifest(data, source)


SCRATCH_MARKER = ".essential-fitted-scratch.json"
SCRATCH_LOCK = ".essential-fitted-scratch.lock"
CHECKOUT = Path(__file__).resolve().parents[5]


def _external_root(root):
    root = Path(root)
    if root.is_symlink():
        raise ValueError("Scratch root must not be a symlink")
    root = root.resolve()
    if root == CHECKOUT or CHECKOUT in root.parents or root in CHECKOUT.parents:
        raise ValueError("Scratch lake must be separate from repository")
    return root


def _scratch_identity(station, root):
    if station not in ("0", "1", "2", "3", "4"):
        raise ValueError("Invalid scratch station")
    return {"contract": "essential-fitted-scratch-v1",
            "station": station, "checkout": str(CHECKOUT), "root": str(root)}


def require_scratch_lake(root, station):
    """Only explicitly initialized experimental lakes may receive appends."""
    root = _external_root(root)
    lake, marker, lock = root/"FITTED_LAKE", root/SCRATCH_MARKER, root/SCRATCH_LOCK
    if not root.is_dir() or not lake.is_dir() or not marker.is_file() or not lock.is_file():
        raise ValueError("Require an initialized experimental scratch lake")
    if any(p.is_symlink() for p in (lake, marker, lock)):
        raise ValueError("Scratch lake paths must not be symlinks")
    if json.loads(marker.read_text(encoding="utf-8")) != _scratch_identity(station, root):
        raise ValueError("Scratch lake station or checkout mismatch")
    return root, lake, lock


def _check_lake_entries(lake, station):
    """Fail closed on an incomplete or foreign acquisition; never repair it."""
    parquet = {p.stem for p in lake.glob("fitted_*.parquet")}
    manifests = {p.name.removesuffix(".complete.json") for p in lake.glob("fitted_*.complete.json")}
    if parquet != manifests:
        raise ValueError("Incomplete scratch publication; explicit review required")
    if any(not p.is_file() or p.is_symlink() for p in lake.iterdir()):
        raise ValueError("Invalid scratch lake entry")
    if any(not name.startswith(f"fitted_mi0{station}") for name in parquet):
        raise ValueError("Foreign station in scratch lake")


def _validated_source(source):
    source = Path(source).resolve(strict=True)
    manifest_path = fitted_manifest_path(source)
    hashes = (sha256_file(source),sha256_file(manifest_path))
    _, manifest = validate_fitted_product(source)
    if hashes != (sha256_file(source),sha256_file(manifest_path)):
        raise ValueError("Fitted input changed during validation")
    return source, manifest_path, hashes, manifest["config"]["station"]


def _publish_validated_source(source, manifest_path, hashes, root, station):
    root,lake,lock = require_scratch_lake(root,station)
    # Serialize writers using this scratch protocol; no overwrite even if
    # another process ignores the lock. A crash may leave an orphan manifest.
    with os.fdopen(os.open(lock,os.O_RDWR|os.O_NOFOLLOW),"r+") as stream:
        fcntl.flock(stream,fcntl.LOCK_EX)
        require_scratch_lake(root,station)
        _check_lake_entries(lake,station)
        target = lake/source.name
        target_manifest = lake/f"{source.stem}.complete.json"
        if target.exists() or target_manifest.exists():
            raise FileExistsError(target)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            staged = Path(tmp)/source.name
            staged_manifest = Path(tmp)/"complete.json"
            shutil.copyfile(source,staged)
            shutil.copyfile(manifest_path,staged_manifest)
            if hashes != (sha256_file(staged),sha256_file(staged_manifest)) or hashes != (sha256_file(source),sha256_file(manifest_path)):
                raise ValueError("Fitted source changed during copy")
            # Publish the manifest first. Readers never see a newly exposed
            # parquet without its manifest. Interrupted pairs are rejected,
            # not overwritten or repaired automatically.
            os.link(staged_manifest,target_manifest)
            os.link(staged,target)
        return target


def publish_scratch_fitted_lake(source, scratch_root):
    """Initialize a fresh experimental station lake and publish its first acquisition."""
    root = _external_root(scratch_root)
    if root.exists():
        raise FileExistsError(root)
    source,manifest_path,hashes,station = _validated_source(source)
    root.mkdir(parents=False,exist_ok=False)
    (root/"FITTED_LAKE").mkdir()
    with (root/SCRATCH_MARKER).open("x",encoding="utf-8") as stream:
        json.dump(_scratch_identity(station, root),stream,sort_keys=True)
        stream.write("\n")
    (root/SCRATCH_LOCK).touch(exist_ok=False)
    return _publish_validated_source(source,manifest_path,hashes,root,station)


def append_scratch_fitted_lake(source,scratch_root):
    """Append a different acquisition to an initialized scratch lake.

    Names are immutable acquisition keys; even identical duplicates fail.
    No production directories, old unmarked lakes, or cross-station appends.
    """
    source,manifest_path,hashes,station = _validated_source(source)
    return _publish_validated_source(source,manifest_path,hashes,scratch_root,station)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--scratch-root",type=Path,required=True)
    parser.add_argument("--append",action="store_true",help="Append to an initialized experimental lake")
    args = parser.parse_args()
    publisher = append_scratch_fitted_lake if args.append else publish_scratch_fitted_lake
    print(publisher(args.source,args.scratch_root))


if __name__ == "__main__":
    main()
