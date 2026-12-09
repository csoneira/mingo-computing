"""Central bounded acquisition grouping policy, independent of file scheduling."""
from datetime import datetime, timedelta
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



def ordered_join_members(members,count,hours):
    """Validate identities and UTC span; return deterministic member ordering.

    A shared boundary second is provisional: the numerical caller must check
    cross-file measured-record identity at that second before pooling.
    """
    if not 2 <= len(members) <= count:
        raise ValueError("Joint group must contain 2..joined_analysis_files acquisitions")
    for key in ("acquisition","source_sha256","cleaned_sha256","task0_generation_id","task1_generation_id"):
        values=[member[key] for member in members]
        if any(not isinstance(value,str) or not value for value in values) or len(set(values))!=len(values):
            raise ValueError(f"Missing or duplicate joint member {key}")
    def instant(member,key):
        value=datetime.fromisoformat(member[key])
        if value.utcoffset()!=timedelta(0):
            raise ValueError("Joint acquisition times must be explicit UTC")
        return value
    intervals=[(instant(member,"start_utc"),instant(member,"end_utc")) for member in members]
    if any(end<start for start,end in intervals):
        raise ValueError("Invalid acquisition interval")
    order=sorted(range(len(members)),key=lambda i:(intervals[i][0],members[i]["acquisition"]))
    if (intervals[order[-1]][0]-intervals[order[0]][0]).total_seconds()>hours*3600:
        raise ValueError("Joint acquisition start-time span exceeds configured tolerance")
    for i,j in zip(order,order[1:]):
        if intervals[i][0]==intervals[j][0]:
            raise ValueError("Ambiguous equal acquisition start times")
        if intervals[i][1]>intervals[j][0]:
            raise ValueError("Overlapping acquisition intervals")
    return order
