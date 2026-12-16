"""Central bounded acquisition grouping policy, independent of file scheduling."""
from datetime import datetime, timedelta
import re
import math
from pathlib import Path

import yaml


def load_step1_settings(path):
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
    previous,ancillary=(config.get(key,False) for key in ("keep_previous","keep_ancillary"))
    if type(previous) is not bool or type(ancillary) is not bool:
        raise ValueError("Retention flags must be booleans")
    return count,float(hours),previous,ancillary


def load_calibration_deferral(path):
    """Opt-in operational disposition, independent of calibration numerics."""
    config=yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(config,dict):
        raise ValueError("Require Step 1 YAML mapping")
    value=config.get("defer_insufficient_calibration",False)
    if type(value) is not bool:
        raise ValueError("defer_insufficient_calibration must be Boolean")
    return value


def load_join_policy(path):
    return load_step1_settings(path)[:2]



def acquisition_timestamp(name,station):
    """Parse the canonical acquisition basename, with no file access."""
    match=re.fullmatch(r"mi0([0-4I])(\d{2})(\d{3})(\d{2})(\d{2})(\d{2})",str(name),re.IGNORECASE)
    if match is None:
        raise ValueError(f"Invalid acquisition filename: {name}")
    label,yy,day,hour,minute,second=match.groups()
    if ("1" if label.upper()=="I" else label)!=str(station):
        raise ValueError(f"Wrong station in acquisition filename: {name}")
    year=2000+int(yy)
    day=int(day)
    if day<1:
        raise ValueError(f"Invalid day of year in acquisition filename: {name}")
    start=datetime(year,1,1,int(hour),int(minute),int(second))
    stamp=start+timedelta(days=day-1)
    if stamp.year!=year:
        raise ValueError(f"Invalid day of year in acquisition filename: {name}")
    return stamp


def ordered_join_members(names,station,count,hours):
    """Bounded filename-start span, deterministic order; no metadata reads."""
    if not 1<=len(names)<=count:
        raise ValueError("Acquisition count exceeds centralized join limit")
    if len(set(names))!=len(names):
        raise ValueError("Duplicate acquisition filename")
    stamps=[acquisition_timestamp(name,station) for name in names]
    if len(set(stamps))!=len(stamps):
        raise ValueError("Ambiguous duplicate acquisition filename timestamp")
    order=sorted(range(len(names)),key=stamps.__getitem__)
    if (stamps[order[-1]]-stamps[order[0]]).total_seconds()>hours*3600:
        raise ValueError("Filename start-time span exceeds configured tolerance")
    return order


def configured_run_row(table,name,station):
    """The run dictionary is configuration, not acquisition metadata."""
    from .input_file_config import select_input_file_configuration
    stamp=acquisition_timestamp(name,station)
    selection=select_input_file_configuration(table,start_time=stamp,end_time=stamp)
    row=selection.selected_conf
    if row is None or selection.reason not in ("exact","exact_overlap_latest_start"):
        raise ValueError(f"No exact configured run regime for {name}")
    return row


def compatible_run_group(table,names,station):
    """Require one selected run regime across all filename dates in a group."""
    import pandas as pd
    from .input_file_config import select_input_file_configuration,validate_detector_z
    row=configured_run_row(table,names[0],station)
    if any(configured_run_row(table,name,station).name!=row.name for name in names[1:]):
        return False
    validate_detector_z([row[f"P{i}"] for i in range(1,5)],source=names[0])
    days=[pd.Timestamp(acquisition_timestamp(name,station)).normalize() for name in names]
    lo,hi=min(days),max(days)
    # Check configured transitions, not every event or actual acquisition span.
    for col,delta in (("start",0),("end",1)):
        boundaries=pd.to_datetime(table[col],format="%Y-%m-%d",errors="coerce")
        for day in boundaries.dropna()+pd.Timedelta(days=delta):
            if lo<=day<=hi:
                selection=select_input_file_configuration(table,start_time=day,end_time=day)
                if (selection.selected_conf is None or selection.selected_conf.name!=row.name
                        or selection.reason not in ("exact","exact_overlap_latest_start")):
                    return False
    return True
