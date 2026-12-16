"""Append-only task checkpoint reporting; no reconstruction or status inference."""
import csv
from datetime import datetime, timezone
import math
import os
from pathlib import Path

FIELDS=("acquisition","execution_date","completion_fraction","active_retention_fraction")


def append_observation(path,names,fraction,retention=None):
    """Persist completed work before returning; one writer under the guide lock."""
    if not 0<=fraction<=1:
        raise ValueError("Completion fraction must be in [0,1]")
    if retention is not None and math.isnan(retention):
        retention=None
    if retention is not None and (fraction!=1 or not 0<=retention<=1):
        raise ValueError("Retention requires a completed task and a valid fraction")
    path=Path(path)
    if path.is_symlink():
        raise ValueError("Symlink execution report")
    header=not path.exists() or path.stat().st_size==0
    date=datetime.now(timezone.utc).isoformat()
    with path.open("a",newline="",encoding="utf-8") as stream:
        writer=csv.writer(stream)
        if header:
            writer.writerow(FIELDS)
        for name in names:
            writer.writerow((name,date,float(fraction),"" if retention is None else retention))
        stream.flush()
        os.fsync(stream.fileno())
    if header:
        fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def no_progress(_fraction):
    """Standalone scientific calls do not write execution metadata."""


def task_progress(path,station,sources,task):
    """Create a monotonic intermediate-checkpoint callback, or a no-op."""
    if path is None:
        return no_progress
    from .essential_io import acquisition_name
    names=[acquisition_name(source,station,None if task==0 else task-1) for source in sources]
    if not names or len(set(names))!=len(names):
        raise ValueError("Require unique progress acquisition identities")
    previous=0.
    def report(fraction):
        nonlocal previous
        if not previous<fraction<1:
            raise ValueError("Intermediate progress must increase and remain below one")
        append_observation(path,names,fraction)
        previous=fraction
    return report
