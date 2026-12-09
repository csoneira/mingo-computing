"""Central bounded acquisition grouping policy, independent of file scheduling."""
from datetime import datetime, timedelta
import re
import math
from pathlib import Path

import yaml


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
