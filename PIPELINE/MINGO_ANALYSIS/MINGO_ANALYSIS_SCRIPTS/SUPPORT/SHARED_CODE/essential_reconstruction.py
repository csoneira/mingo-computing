"""Essential reconstruction masks; distinct from pure-OR occupancy projections."""
from collections.abc import Mapping
import numpy as np

from .reconstruction_activity import (
    MEASUREMENT_COLUMNS, channel_activity, measurement_activity,
    project_activity, strip_activity,
)

CONTRACT = "essential-step1-v1"


def reconstruction_input_activity(previous, task):
    """Reduce accepted components using the physical reconstruction rule."""
    if task not in (1, 2, 3, 4):
        raise ValueError("A previous-level pattern is defined for Tasks 1–4")
    previous = project_activity(previous, task - 1, task - 1)
    if task == 1:
        return channel_activity(previous, require_both=True)
    if task == 2:
        return strip_activity(previous)
    return project_activity(previous, task - 1, task)


def validate_measurement_bounds(bounds):
    """Require explicit finite inclusive limits for each raw measurement family."""
    if not isinstance(bounds, Mapping) or set(bounds) != {"q", "t"}:
        raise ValueError("measurement_bounds must contain exactly q and t")
    result = {}
    for quantity, pair in bounds.items():
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ValueError(f"{quantity}: expected [lower, upper]")
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in pair):
            raise ValueError(f"{quantity}: limits must be numeric")
        low, high = map(float, pair)
        if not np.isfinite([low, high]).all() or low > high:
            raise ValueError(f"{quantity}: invalid limits")
        result[quantity] = [low, high]
    return result


def measurement_filter_mask(frame, bounds):
    """Pack independent range conditions in the established physical bit order."""
    limits = validate_measurement_bounds(bounds)
    values = frame.loc[:, MEASUREMENT_COLUMNS].to_numpy(dtype=float)
    lo = np.array([limits[col.rsplit("_", 1)[1]][0] for col in MEASUREMENT_COLUMNS])
    hi = np.array([limits[col.rsplit("_", 1)[1]][1] for col in MEASUREMENT_COLUMNS])
    passes = np.isfinite(values) & (values >= lo) & (values <= hi)
    weights = np.left_shift(np.uint64(1), np.arange(64, dtype=np.uint64))
    return np.sum(passes * weights, axis=1, dtype=np.uint64)


def validate_task0(frame, bounds):
    """Validate the new contract independently of the legacy identity policy."""
    names = ("pre_column_activity", "passes_task_0", "pos_column_activity")
    if any(n not in frame or frame[n].dtype != np.dtype("uint64") for n in names):
        raise ValueError("Task 0 requires three uint64 masks")
    pre, passes, pos = (frame[n].to_numpy() for n in names)
    if not np.array_equal(pre, measurement_activity(frame)):
        raise ValueError("Task 0 pre-mask disagrees with raw measurements")
    if not np.array_equal(passes, measurement_filter_mask(frame, bounds)):
        raise ValueError("Task 0 filter mask disagrees with configured limits")
    if not np.array_equal(pos, pre & passes):
        raise ValueError("Task 0 accepted mask is not pre AND filter")
