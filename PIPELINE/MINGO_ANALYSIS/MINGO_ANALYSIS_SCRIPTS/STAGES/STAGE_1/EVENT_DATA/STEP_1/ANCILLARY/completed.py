"""Read-only view of completed v3 acquisition products.

No guide imports, station lock, file creation or metadata discovery in the
reconstruction path. Explicit selection only. Reject interrupted publication.
"""
from pathlib import Path
import json
import re
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

WIDTHS=(64,32,16,4,1)
DTYPES=(np.uint64,np.uint32,np.uint16,np.uint8,np.uint8)
PREFIXES=("raw","cleaned","calibrated","listed","fitted")
IDENTITY=("event_id","datetime","acquisition_type","param_hash")


def acquisition_identity(name):
    m=re.fullmatch(r"mi0([0-4I])(\d{2})(\d{3})(\d{2})(\d{2})(\d{2})",name,re.I)
    if not m:
        raise ValueError(f"Invalid acquisition name: {name}")
    station,year,day,hour,minute,second=m.groups()
    stamp=datetime(2000+int(year),1,1,int(hour),int(minute),int(second))+timedelta(days=int(day)-1)
    if stamp.year!=2000+int(year):
        raise ValueError("Invalid acquisition day")
    return ("1" if station.upper()=="I" else station),stamp


def acquisition_station(name):
    return acquisition_identity(name)[0]


def _regular(path,root):
    if not path.is_file() or any(p.is_symlink() for p in (path,*path.parents) if p==root or root in p.parents):
        raise ValueError(f"Invalid or missing regular product: {path}")
    return path


def _signature(path):
    stat=path.stat()
    return stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns


def fresh_output(output,*inputs):
    output=Path(output)
    if output.is_symlink():
        raise ValueError("Output must not be a symlink")
    output=output.resolve()
    checkout=next(p.parent for p in Path(__file__).resolve().parents if p.name=="PIPELINE")
    for source in (*inputs,checkout):
        source=Path(source).resolve()
        if output==source or output in source.parents or source in output.parents:
            raise ValueError("Output must be disjoint from all input roots")
    if output.exists():
        raise FileExistsError(output)
    return output


def require_ids(frame):
    ids=frame.event_id
    if not pd.api.types.is_integer_dtype(ids.dtype) or ids.isna().any() or ids.duplicated().any() or (ids<0).any():
        raise ValueError("Invalid acquisition-local event IDs")
    return ids


def align(reference,other):
    """Exact one-to-one ID population, independent of stored row order."""
    a,b=require_ids(reference),require_ids(other)
    if len(a)!=len(b) or not pd.Index(a).isin(b).all():
        raise ValueError("Event population mismatch")
    result=other.set_index("event_id",drop=False).loc[a].reset_index(drop=True)
    for key in set(IDENTITY)-{"event_id"}:
        if key in reference and key in result and not reference[key].reset_index(drop=True).equals(result[key]):
            raise ValueError(f"Event identity mismatch: {key}")
    return result


def masks(frame,task):
    width=WIDTHS[task]
    result=tuple(frame[f"activity_{width}bit_{key}"].to_numpy() for key in ("pre","filter","pos"))
    if any(v.dtype!=DTYPES[task] or (width<8 and np.any(v>=(1<<width))) for v in result):
        raise ValueError("Invalid packed activity dtype or bits")
    if not np.array_equal(result[0]&result[1],result[2]):
        raise ValueError("Local activity relation mismatch")
    return result


def bit_support(values,width):
    return ((values[:,None]>>np.arange(width,dtype=values.dtype))&1).astype(bool)


class CompletedAcquisition:
    def __init__(self,root,name,*,task=None):
        if task is not None and task not in range(5):
            raise ValueError("Invalid diagnostic task")
        self.task=task
        self.root=Path(root).resolve(strict=True)
        self.name=name
        station=acquisition_station(name)
        _regular(self.root/f".essential-step1-v3-station-{station}",self.root)
        self.station=station
        self.paths={}
        self.signatures={}
        self._guard()
        lake=self.root/"lake/PARQUET_LAKE"
        for task_index,prefix in enumerate(PREFIXES):
            populations=(prefix,"selftrigger_raw","auxiliary") if task_index==0 else (prefix,)
            for product in populations:
                self._register(product,lake/f"TASK_{task_index}"/f"{product}_{name}.parquet",
                               self.root/"completed"/name/f"task{task_index}"/f"{product}_{name}.parquet")
        self._register("fitted_science",lake/"TASK_4/SCIENCE"/f"fitted_science_{name}.parquet",
                       self.root/"completed"/name/"task4"/f"fitted_science_{name}.parquet")
        # Full group publication is checked via filesystem metadata only.
        # Scope the actual Parquet reads to the selected task.
        self.allowed_products=(set(self.paths) if task is None else
            {"raw","selftrigger_raw","auxiliary"} if task==0 else
            {"fitted","fitted_science"} if task==4 else {PREFIXES[task]})
        self._guard()

    def _guard(self):
        # Do not acquire the writer lock or wait for reconstruction. The
        # producer publishes fitted last; require the full acquisition links.
        guard=self.root/"working/.publishing"
        if guard.exists() or guard.is_symlink():
            raise RuntimeError("Publication in progress or interrupted; retry independently")

    def _register(self,key,lake,archive):
        _regular(lake,self.root)
        _regular(archive,self.root)
        if not lake.samefile(archive):
            raise ValueError(f"Archive/lake inode mismatch: {lake}")
        self.paths[key]=lake
        self.signatures[lake]=_signature(lake)
        self.signatures[archive]=_signature(archive)

    def verify_unchanged(self):
        self._guard()
        for path,expected in self.signatures.items():
            _regular(path,self.root)
            if _signature(path)!=expected:
                raise RuntimeError(f"Input changed during analysis: {path}")

    def read(self,product,columns):
        if product not in self.allowed_products:
            raise ValueError("Product outside diagnostic task scope")
        return self._read_registered(product,columns)

    def _read_registered(self,product,columns):
        columns=list(dict.fromkeys(("event_id",*columns)))
        self.verify_unchanged()
        frame=pd.read_parquet(self.paths[product],columns=columns)
        require_ids(frame)
        self.verify_unchanged()
        return frame

    def track_plane_topology(self,fitted):
        """Narrow opt-in Task4 diagnostic join: identity plus Task3 masks only.

        Never grant general Task3 product access to a Task4-scoped reader.
        Verify authoritative Task3 POS -> Task4 PRE before using topology.
        """
        if self.task!=4:
            raise ValueError("Plane topology join requires Task4 diagnostic scope")
        from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import reconstruction_input_activity
        listed=align(fitted,self._read_registered("listed",(*IDENTITY,
                      "activity_4bit_pre","activity_4bit_filter","activity_4bit_pos")))
        _,_,planes=masks(listed,3)
        pre,_,pos=masks(fitted,4)
        if not np.array_equal(reconstruction_input_activity(planes,4),pre):
            raise ValueError("Task3 POS to Task4 PRE mismatch")
        accepted=fitted.track_fit_accepted.to_numpy()
        if accepted.dtype!=bool or np.any(accepted&((pos==0)|(bit_support(planes,4).sum(axis=1)<2))):
            raise ValueError("Accepted track outside detector plane support")
        return planes

    def calibration(self):
        if self.task is not None:
            raise ValueError("Calibration records belong to the separate comparison study")
        path=_regular(self.root/"metadata"/f"calibration_{self.name}.json",self.root)
        before=_signature(path)
        record=json.loads(path.read_text(encoding="utf-8"))
        if record["station"]!=self.station or self.name not in record["acquisitions"]:
            raise ValueError("Calibration acquisition mismatch")
        if _signature(path)!=before:
            raise RuntimeError("Calibration record changed during analysis")
        self.signatures[path]=before
        self.verify_unchanged()
        return record
