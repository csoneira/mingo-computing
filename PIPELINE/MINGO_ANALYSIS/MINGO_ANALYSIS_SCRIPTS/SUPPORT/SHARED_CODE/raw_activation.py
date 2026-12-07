"""Forward activity projections with no subsequent numerical filters."""
from .essential_reconstruction import reconstruction_input_activity
from .reconstruction_activity import project_activity
import numpy as np

ACTIVITY_SCHEMA = "activity-projections-v1"
WIDTHS = (64, 32, 16, 4, 1)
LEVELS = ("column", "channel", "strip", "plane", "event")


def activity_columns(task):
    """Names of the off-diagonal fields owned by a task."""
    if task not in range(5):
        raise ValueError("Activity task must be 0–4")
    names = []
    for target in range(task + 1, 5):
        name = f"activity_{WIDTHS[task]}bit_{WIDTHS[target]}bit"
        names.append(name)
        if task < 2:
            names.append(name + "_or")
    return tuple(names)


def activity_patterns(pattern, task):
    """Forward reconstruction with all subsequent condition masks equal to 1.

    Unsuffixed: Q/T AND, F/B AND, strip OR, plane OR.
    _or: inclusive occupancy, all transitions OR (only distinct for Tasks 0/1).
    The caller owns the source population; Task 0 uses raw pre, Tasks 1–4 use pos.
    """
    current = project_activity(pattern, task, task)
    results = {}
    for target in range(task + 1, 5):
        current = reconstruction_input_activity(current, target)
        name = f"activity_{WIDTHS[task]}bit_{WIDTHS[target]}bit"
        results[name] = current
        if task < 2:
            results[name + "_or"] = project_activity(pattern, task, target)
    return results


def validate_activity_patterns(frame, through_task):
    """Verify every available row without reconstructing backwards."""
    if through_task not in range(5):
        raise ValueError("Activity task must be 0–4")
    for task in range(through_task + 1):
        source = f"{'pre' if task == 0 else 'pos'}_{LEVELS[task]}_activity"
        for name, expected in activity_patterns(frame[source].to_numpy(), task).items():
            if (name not in frame or frame[name].dtype != expected.dtype
                    or not np.array_equal(frame[name].to_numpy(), expected)):
                raise ValueError(f"Missing or inconsistent activity projection: {name}")
