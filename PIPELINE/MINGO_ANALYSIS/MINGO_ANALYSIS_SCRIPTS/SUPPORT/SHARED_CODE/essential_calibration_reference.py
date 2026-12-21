"""Select an explicitly enabled, time-bounded historical Task 2 fit."""
import json
import math
from pathlib import Path

from .essential_join_policy import acquisition_timestamp


class CalibrationReferenceUnavailable(ValueError):
    """No saved fit meets the stated identity and age contract."""


def nearest_make_record(directory,name,station,configuration,geometry,
                        outside_domain_mode,max_age_hours):
    directory=Path(directory)
    if (directory.is_symlink() or not directory.is_dir()
            or not math.isfinite(max_age_hours) or not 0<max_age_hours<=168):
        raise ValueError("Invalid bounded calibration reference policy")
    target=acquisition_timestamp(name,station)
    candidates=[]
    for path in directory.glob(f"calibration_mi0{station}*.json"):
        if path.is_symlink() or not path.is_file():
            continue
        candidate=path.stem.removeprefix("calibration_")
        if candidate==name:
            continue
        try:
            stamp=acquisition_timestamp(candidate,station)
        except ValueError:
            continue
        delta=(stamp-target).total_seconds()
        if abs(delta)>max_age_hours*3600:
            continue
        try:
            record=json.loads(path.read_text(encoding="utf-8"))
        except (OSError,ValueError,UnicodeError):
            continue
        if (record.get("mode")!="make" or record.get("station")!=station
                or record.get("configuration")!=configuration
                or record.get("geometry")!=geometry
                or record.get("outside_domain_mode")!=outside_domain_mode
                or candidate not in record.get("acquisitions",())):
            continue
        candidates.append((abs(delta),delta>0,path.name,path))
    if not candidates:
        raise CalibrationReferenceUnavailable(
            f"No compatible original Task 2 calibration within {max_age_hours:g} hours for {name}")
    _,_,_,path=min(candidates)
    return path
