"""Lossless candidate projection of reconstructible fitted-event aliases.

This module is deliberately not yet wired to publication. It removes only
explicitly defined aliases whose decoded values and dtype match the formula
on the entire acquisition. No inference from correlations or sample-level
duplicate detection. Do not apply to a gated product or to an in-place file.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .reconstruction_activity import (
    channel_pattern_strings, plane_topology, project_activity, raw_charge_activity,
    strips_in_accepted_planes, task4_observable_specs,
)

MANIFEST_KEY = "fitted_alias_projection"
VERSION = 1
LEVELS = ("column", "channel", "strip", "plane", "event")
MASK_NAMES = tuple(f"pos_{level}_activity" for level in LEVELS)


def _authoritative_masks(frame):
    if not frame.columns.is_unique:
        raise ValueError("Fitted alias projection requires unique column names")
    if "gate_mask" in frame or "tt_task5_gated" in frame or "tt_task5_post" in frame:
        raise ValueError("Fitted alias projection requires an ungated product")
    missing = [name for name in MASK_NAMES if name not in frame]
    if missing:
        raise ValueError(f"Missing authoritative masks: {missing}")
    masks = []
    for task, name in enumerate(MASK_NAMES):
        mask = project_activity(frame[name].to_numpy(), task, task)
        if task and np.any(mask & ~project_activity(masks[-1], task - 1, task)):
            raise ValueError(f"Activity reactivated at task {task}")
        masks.append(mask)
    return masks


def _derivations(frame, wanted):
    """Yield only requested, independently justified aliases with available inputs."""
    masks = _authoritative_masks(frame)
    for task, level in enumerate(LEVELS):
        name = f"pre_{level}_activity"
        if name in wanted:
            pre = masks[0] if task == 0 else project_activity(masks[task-1], task-1, task)
            yield name, pre

    if "pos_strip_activity_in_accepted_planes" in wanted:
        yield "pos_strip_activity_in_accepted_planes", strips_in_accepted_planes(masks[2], masks[3])
    if "tt_task0_raw" in wanted:
        yield "tt_task0_raw", plane_topology(raw_charge_activity(masks[0]), 16)
    if "tt_task1_clean" in wanted:
        yield "tt_task1_clean", plane_topology(masks[1], 8)
    if "tt_task2_cal" in wanted:
        yield "tt_task2_cal", plane_topology(masks[2], 4)
    for name in ("tt_task3_list", "tt_task4_fit"):
        if name in wanted:
            # Measured plane topology, not detector-event acceptance.
            yield name, plane_topology(masks[3], 1)
    if "topology_task1_channel" in wanted:
        yield "topology_task1_channel", channel_pattern_strings(masks[1])
    if "topology_task2_strip" in wanted:
        yield "topology_task2_strip", [format(mask, "016b")[::-1] for mask in masks[2]]
    if "topology_task3_plane" in wanted:
        yield "topology_task3_plane", [format(mask, "04b")[::-1] for mask in masks[3]]

    for alias, stage, active in task4_observable_specs(masks[2], masks[3]):
        source = f"{alias}_{stage}"
        if alias not in wanted or source not in frame:
            continue
        accepted = frame[source].to_numpy(dtype=float)
        if stage == "task3" and not np.isfinite(accepted[active]).all():
            raise ValueError(f"Nonfinite accepted plane observable: {source}")
        yield alias, np.where(active, accepted, 0.0)


def _exact_alias(actual, derived):
    """Strict decoded dtype, index and value equality; protect float64 bits."""
    if actual.dtype != derived.dtype:
        return False
    if actual.dtype == np.dtype(np.float64):
        if not np.array_equal(actual.to_numpy().view(np.uint64),
                              derived.to_numpy().view(np.uint64)):
            return False
    try:
        pd.testing.assert_series_equal(actual, derived, check_exact=True)
    except AssertionError:
        return False
    return True


def compact_fitted_aliases(frame):
    """Return a projected copy and a report. Retain every nonidentical alias.

    The small acquisition-level manifest records omitted names and original
    positions. It is not a per-event column. Historical pre-strip masks which
    reflect AND rather than OR are retained if their values differ. All five
    authoritative masks, condition masks, original accepted observables,
    provenance, raw/rejected snapshots and independent fits are untouched.
    """
    if MANIFEST_KEY in frame.attrs:
        raise ValueError("Fitted alias projection already has a manifest")
    removed = []
    retained = []
    for name, values in _derivations(frame, set(frame.columns)):
        derived = pd.Series(values, index=frame.index, name=name)
        if _exact_alias(frame[name], derived):
            removed.append([name, int(frame.columns.get_loc(name))])
        else:
            retained.append(name)
    removed.sort(key=lambda item: item[1])
    compact = frame.drop(columns=[name for name, _ in removed])
    compact.attrs = dict(frame.attrs)
    compact.attrs[MANIFEST_KEY] = {"version": VERSION, "removed": removed}
    return compact, {
        "input_columns": len(frame.columns),
        "output_columns": len(compact.columns),
        "removed": [name for name, _ in removed],
        "retained_nonidentical": retained,
    }


def _manifest_entries(frame):
    manifest = frame.attrs[MANIFEST_KEY]
    if (not isinstance(manifest, dict) or manifest.get("version") != VERSION
            or not isinstance(manifest.get("removed"), list)):
        raise ValueError("Invalid fitted alias projection manifest")
    entries = manifest["removed"]
    if any(not isinstance(item, list) or len(item) != 2
           or not isinstance(item[0], str) or type(item[1]) is not int
           for item in entries):
        raise ValueError("Invalid fitted alias manifest entry")
    names = [name for name, _ in entries]
    positions = [position for _, position in entries]
    if (len(set(names)) != len(names) or len(set(positions)) != len(positions)
            or set(names) & set(frame.columns)):
        raise ValueError("Duplicate fitted alias manifest entry")
    return entries


def _restore_updates(frame, wanted):
    updates = dict(_derivations(frame, wanted))
    if set(updates) != wanted:
        raise ValueError(f"Unavailable fitted alias dependencies: {sorted(wanted-set(updates))}")
    return updates


def restore_fitted_aliases(frame):
    """Reconstruct exactly the omitted fields and original order.

    Legacy files without a manifest pass through unchanged. A malformed
    manifest, missing dependency or ambiguous column fails explicitly.
    """
    if MANIFEST_KEY not in frame.attrs:
        return frame
    entries = _manifest_entries(frame)
    updates = _restore_updates(frame, {name for name, _ in entries})
    order = list(frame.columns)
    for name, position in sorted(entries, key=lambda item: item[1]):
        if not 0 <= position <= len(order):
            raise ValueError("Invalid fitted alias manifest position")
        order.insert(position, name)
    restored = pd.concat([frame, pd.DataFrame(updates, index=frame.index)], axis=1).loc[:, order]
    restored.attrs = {key: value for key, value in frame.attrs.items() if key != MANIFEST_KEY}
    return restored


def restore_requested_fitted_aliases(frame, requested):
    """Reconstruct only requested omitted aliases in a read-only analysis view.

    The caller must select the five masks and the canonical numerical sources
    for the requested aliases. Omitted unrelated fields need not be decoded.
    The partial view must not be published as a fitted acquisition.
    """
    if MANIFEST_KEY not in frame.attrs:
        return frame
    entries = _manifest_entries(frame)
    wanted = {name for name, _ in entries} & set(requested)
    updates = _restore_updates(frame, wanted)
    restored = pd.concat([frame, pd.DataFrame(updates, index=frame.index)], axis=1)
    # This is not a full restored acquisition; the original-order manifest
    # would be invalid on the projected view.
    restored.attrs = {key: value for key, value in frame.attrs.items() if key != MANIFEST_KEY}
    return restored
