"""Forward activity projections with no subsequent numerical filters."""
from .essential_reconstruction import reconstruction_input_activity
from .reconstruction_activity import project_activity
import numpy as np

ACTIVITY_SCHEMA = "activity-projections-v2"
WIDTHS = (64, 32, 16, 4, 1)
LEVELS = ("column", "channel", "strip", "plane", "event")


def activity_columns(task, *, include_occupancy=True):
    """Names of the off-diagonal fields owned by a task."""
    if task not in range(5):
        raise ValueError("Activity task must be 0–4")
    names = []
    for target in range(task + 1, 5):
        name = f"activity_{WIDTHS[task]}bit_{WIDTHS[target]}bit"
        names.append(name)
        if task < 2 and include_occupancy:
            names.append(name + "_or")
    return tuple(names)


def activity_patterns(pattern, task, *, include_occupancy=True):
    """Forward reconstruction with all subsequent condition masks equal to 1.

    Unsuffixed: Q/T AND, F/B AND, strip OR, plane OR.
    _or: inclusive occupancy, all transitions OR (only distinct for Tasks 0/1).
    Every row starts from its own task PRE pattern, before its local filter.
    """
    current = project_activity(pattern, task, task)
    results = {}
    for target in range(task + 1, 5):
        current = reconstruction_input_activity(current, target)
        name = f"activity_{WIDTHS[task]}bit_{WIDTHS[target]}bit"
        results[name] = current
        if task < 2 and include_occupancy:
            results[name + "_or"] = project_activity(pattern, task, target)
    return results


def validate_activity_patterns(frame, through_task, *, include_occupancy=True, start_task=0):
    """Verify every available row without reconstructing backwards."""
    if through_task not in range(5) or start_task not in range(through_task+1):
        raise ValueError("Activity task must be 0–4")
    for task in range(start_task,through_task + 1):
        source = f"pre_{LEVELS[task]}_activity"
        for name, expected in activity_patterns(frame[source].to_numpy(), task, include_occupancy=include_occupancy).items():
            if (name not in frame or frame[name].dtype != expected.dtype
                    or not np.array_equal(frame[name].to_numpy(), expected)):
                raise ValueError(f"Missing or inconsistent activity projection: {name}")
