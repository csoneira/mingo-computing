"""Derive detector topology statistics from authoritative activity masks.

Never use nonzero charge, time, fitted positions or a stored topology label
to reconstruct activity. Stored labels, when present, are consistency checks.
"""
from __future__ import annotations

import numpy as np

from .reconstruction_activity import (
    plane_topology, raw_charge_activity, strips_in_accepted_planes, planes_from_strips,
)

# All 16 combinations in mask order (including the empty combination).
PLANE_LABELS = plane_topology(np.arange(16, dtype=np.uint8), 1).tolist()
MASK_LEVELS = (
    ("tt_task0_raw", "pos_column_activity", np.uint64, 16),
    ("tt_task1_clean", "pos_channel_activity", np.uint32, 8),
    ("tt_task2_cal", "pos_strip_activity", np.uint16, 4),
    ("tt_task3_list", "pos_plane_activity", np.uint8, 1),
    ("tt_task4_fit", "pos_plane_activity", np.uint8, 1),
)
STAGE_LABELS = tuple(item[0] for item in MASK_LEVELS) + ("tt_task5_gated",)


def _mask(frame, name, dtype, maximum=None):
    if name not in frame:
        return None
    if frame[name].dtype != np.dtype(dtype):
        raise ValueError(f"{name} must be {np.dtype(dtype)}")
    values = frame[name].to_numpy()
    if maximum is not None and np.any(values > maximum):
        raise ValueError(f"{name} has reserved bits")
    return values


def _check_label(frame, name, expected):
    if name in frame and not np.array_equal(frame[name].to_numpy(), expected):
        raise ValueError(f"{name} disagrees with authoritative activity")


def derive_plane_topologies(frame):
    """Return only projections supported by masks present in this acquisition."""
    labels = {}
    for name, mask_name, dtype, width in MASK_LEVELS:
        values = _mask(frame, mask_name, dtype, 15 if width == 1 else None)
        if values is None:
            continue
        if name == "tt_task0_raw":
            # The established raw TT convention is charge-only.
            values = raw_charge_activity(values)
        expected = plane_topology(values, width)
        _check_label(frame, name, expected)
        labels[name] = expected
    event = _mask(frame, "pos_event_activity", np.uint8, 1)
    if event is not None and "tt_task4_fit" in labels:
        measured = labels["tt_task4_fit"]
        if np.any((event != 0) & (measured == 0)):
            raise ValueError("Accepted event has no accepted plane")
        gated = np.where(event != 0, measured, 0).astype(np.int16)
        _check_label(frame, "tt_task5_gated", gated)
        _check_label(frame, "tt_task5_post", gated)
        labels["tt_task5_gated"] = gated
    return labels


def _counts(values):
    keys, counts = np.unique(values, return_counts=True)
    return {str(int(key)): int(count) for key, count in zip(keys, counts)}


def plane_migration(before, after):
    """Dense 16x16 counts in PLANE_LABELS order; include rejected/empty rows."""
    if len(before) != len(after):
        raise ValueError("Migration populations differ")
    # Map decimal plane labels (e.g. 134) back to their four-bit index.
    lookup = np.full(1235, -1, dtype=np.int16)
    lookup[PLANE_LABELS] = np.arange(16, dtype=np.int16)
    before, after = np.asarray(before), np.asarray(after)
    if (np.any(before < 0) or np.any(before >= len(lookup))
            or np.any(after < 0) or np.any(after >= len(lookup))):
        raise ValueError("Invalid plane topology")
    i, j = lookup[before], lookup[after]
    if np.any(i < 0) or np.any(j < 0):
        raise ValueError("Invalid plane topology")
    return np.bincount(i.astype(np.int64) * 16 + j, minlength=256).reshape(16, 16)


def summarize_topology(frame, labels, *, fitted_only=False):
    """Counts, migration matrices and exact strip-pattern distributions."""
    if fitted_only:
        labels = dict(labels)
        if "tt_task5_gated" in labels:
            labels["tt_task4_accepted"] = labels.pop("tt_task5_gated")
        stages = (*STAGE_LABELS[:-1], "tt_task4_accepted")
    else:
        stages = STAGE_LABELS
    migrations = {}
    for before, after in zip(stages, stages[1:]):
        if before in labels and after in labels:
            migrations[f"{before}__{after}"] = plane_migration(
                labels[before], labels[after]).tolist()
    # Pre/post local plane combinations show which task changed occupancy,
    # even when the candidate pattern differs from the preceding stage.
    for level, dtype, width in (
        ("column", np.uint64, 16), ("channel", np.uint32, 8),
        ("strip", np.uint16, 4), ("plane", np.uint8, 1),
    ):
        pre = _mask(frame, f"pre_{level}_activity", dtype, 15 if width == 1 else None)
        post = _mask(frame, f"pos_{level}_activity", dtype, 15 if width == 1 else None)
        if pre is not None and post is not None:
            if np.any(post & ~pre):
                raise ValueError(f"{level} activity reactivated a rejected bit")
            if level == "column":
                pre, post = raw_charge_activity(pre), raw_charge_activity(post)
            migrations[f"pre_{level}__pos_{level}"] = plane_migration(
                plane_topology(pre, width), plane_topology(post, width)).tolist()
    strip_patterns = {}
    strips = _mask(frame, "pos_strip_activity", np.uint16)
    planes = _mask(frame, "pos_plane_activity", np.uint8, 15)
    effective = _mask(frame, "pos_strip_activity_in_accepted_planes", np.uint16)
    if strips is not None and planes is not None:
        expected = strips_in_accepted_planes(strips, planes)
        if not np.array_equal(planes_from_strips(expected), planes):
            raise ValueError("Accepted plane has no accepted strip")
        if effective is not None and not np.array_equal(effective, expected):
            raise ValueError("Effective strip activity disagrees with authoritative masks")
        effective = expected
    for name, values in (
        ("pre_strip_activity", _mask(frame, "pre_strip_activity", np.uint16)),
        ("pos_strip_activity", strips),
        ("pos_strip_activity_in_accepted_planes", effective),
    ):
        if values is not None:
            strip_patterns[name] = {
                "mask_counts": _counts(values),
                "per_plane_mask_counts": {
                    str(plane): _counts((values >> (4 * (plane - 1))) & 15)
                    for plane in range(1, 5)
                },
            }
    return {
        "plane_labels": PLANE_LABELS,
        "plane_counts": {name: _counts(values) for name, values in labels.items()},
        "unavailable_stages": [name for name in stages if name not in labels],
        "migration_counts": migrations,
        "strip_patterns": strip_patterns,
    }
