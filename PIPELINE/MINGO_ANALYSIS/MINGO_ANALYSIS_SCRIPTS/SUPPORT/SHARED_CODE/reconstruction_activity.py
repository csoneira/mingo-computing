"""Binary activity patterns shared by consecutive reconstruction tasks."""

import numpy as np
import pandas as pd


# Least significant bit first. Channels follow the existing Task 1 filter
# mask order. Measurement bits are interleaved as charge then time per channel.
CHANNEL_KEYS = tuple(
    (plane, side, strip)
    for plane in range(1, 5)
    for side in ("F", "B")
    for strip in range(1, 5)
)
MEASUREMENT_COLUMNS = tuple(
    f"p{plane}_s{strip}_e{side.lower()}_{quantity}"
    for plane, side, strip in CHANNEL_KEYS
    for quantity in ("q", "t")
)


def measurement_activity(frame):
    """Encode finite, nonzero measurements without changing the source values."""
    values = frame.loc[:, MEASUREMENT_COLUMNS].to_numpy(dtype=float)
    present = np.isfinite(values) & (values != 0)
    weights = np.left_shift(np.uint64(1), np.arange(len(MEASUREMENT_COLUMNS), dtype=np.uint64))
    return np.sum(present * weights, axis=1, dtype=np.uint64)


def four_bit_pattern_code(label):
    """Parse physical-order P1..P4 (or S1..S4), not MSB-first notation."""
    if not isinstance(label,str) or len(label)!=4 or set(label)-{"0","1"}:
        raise ValueError(f"Expected quoted four-bit pattern, got {label!r}")
    return sum((c=="1") << bit for bit,c in enumerate(label))


def four_bit_pattern_label(code):
    """Format packed bit 0 first; preserve leading zeroes."""
    if isinstance(code,(bool,np.bool_)) or not isinstance(code,(int,np.integer)) or not 0<=code<=15:
        raise ValueError(f"Invalid four-bit packed pattern {code!r}")
    return "".join("1" if int(code)&(1<<bit) else "0" for bit in range(4))


def plane_topology(activity, bits_per_plane):
    """Convert plane blocks in an activity mask to the conventional plane digits."""
    topology = np.zeros(len(activity), dtype=np.int16)
    block = (1 << bits_per_plane) - 1
    for plane in range(1, 5):
        active = ((activity >> ((plane - 1) * bits_per_plane)) & block) != 0
        topology[active] = 10 * topology[active] + plane
    return topology


def accepted_measurements(frame):
    """Legacy Task 0 files retain the measurements needed to recover occupancy."""
    if "pos_column_activity" not in frame:
        return measurement_activity(frame)
    column = frame["pos_column_activity"]
    if column.dtype != np.uint64:
        raise ValueError("pos_column_activity must be stored as uint64")
    return column.to_numpy()


def channel_activity(measurements, *, require_both):
    """Reduce charge/time pairs to channels, optionally requiring both bits."""
    channels = np.zeros(len(measurements), dtype=np.uint32)
    for bit in range(len(CHANNEL_KEYS)):
        pair = (measurements >> (2 * bit)) & 3
        present = pair == 3 if require_both else pair != 0
        channels[present] |= np.uint32(1 << bit)
    return channels


def channel_pattern_strings(activity):
    """Keep the legacy diagnostic string order of plane, strip, then endpoint."""
    index = {key: bit for bit, key in enumerate(CHANNEL_KEYS)}
    bits = [
        index[plane, side, strip]
        for plane in range(1, 5)
        for strip in range(1, 5)
        for side in ("F", "B")
    ]
    return ["".join("1" if value & (1 << bit) else "0" for bit in bits) for value in activity.tolist()]


def accepted_channels(frame):
    if "pos_channel_activity" in frame:
        column = frame["pos_channel_activity"]
        if column.dtype != np.uint32:
            raise ValueError("pos_channel_activity must be stored as uint32")
        return column.to_numpy()
    if "passes_task_1" not in frame:
        raise ValueError("Task 1 acceptance is unavailable; rebuild the cleaned acquisition")
    # Legacy coincidence files retain both their measurements and filter bits.
    matched = channel_activity(accepted_measurements(frame), require_both=True)
    return matched & frame["passes_task_1"].to_numpy(dtype=np.uint32)


def strip_activity(channels):
    """Double-ended strip reconstruction prerequisite (AND), not OR projection."""
    strips = np.zeros(len(channels), dtype=np.uint16)
    for plane in range(4):
        front = channels >> (8 * plane)
        back = channels >> (8 * plane + 4)
        strips |= ((front & back & 15) << (4 * plane)).astype(np.uint16)
    return strips


def planes_from_strips(strips):
    planes = np.zeros(len(strips), dtype=np.uint8)
    for plane in range(4):
        planes[((strips >> (4 * plane)) & 15) != 0] |= np.uint8(1 << plane)
    return planes


def strips_in_accepted_planes(strips, planes):
    mask = np.zeros(len(strips), dtype=np.uint16)
    for plane in range(4):
        mask[(planes & (1 << plane)) != 0] |= np.uint16(15 << (4 * plane))
    return strips & mask


def positive_calibrated_strip(observables):
    """Task 2 validity gate in Qsum, Qdif, Tsum, Tdif order."""
    return np.isfinite(observables).all(axis=1) & (observables[:, 0] > 0)


def validate_task5_activity(frame):
    """Require the mutually consistent Task 2–4 masks and measured topology."""
    required = {
        "pos_strip_activity": np.uint16,
        "pos_strip_activity_in_accepted_planes": np.uint16,
        "pos_plane_activity": np.uint8,
        "pos_event_activity": np.uint8,
    }
    missing = (set(required) | {"tt_task4_fit"}) - set(frame.columns)
    if missing:
        raise ValueError(f"Task 5 requires upstream activity; missing {sorted(missing)}; rebuild the upstream acquisition")
    for name, dtype in required.items():
        if frame[name].dtype != dtype:
            raise ValueError(f"Task 5 {name} must be stored as {np.dtype(dtype)}")
    strips = frame["pos_strip_activity"].to_numpy()
    effective = frame["pos_strip_activity_in_accepted_planes"].to_numpy()
    planes = frame["pos_plane_activity"].to_numpy()
    events = frame["pos_event_activity"].to_numpy()
    if np.any(planes > 15) or np.any(events > 1):
        raise ValueError("Task 5 plane or event activity has invalid bits")
    if not np.array_equal(effective, strips_in_accepted_planes(strips, planes)):
        raise ValueError("Task 5 effective strip activity disagrees with accepted strips and planes")
    if not np.array_equal(planes_from_strips(effective), planes):
        raise ValueError("Task 5 accepted plane lacks an accepted strip")
    if np.any((events != 0) & (planes == 0)):
        raise ValueError("Task 5 accepted event lacks an accepted plane")
    if not np.array_equal(frame["tt_task4_fit"].to_numpy(), plane_topology(planes, 1)):
        raise ValueError("Task 5 measured topology disagrees with accepted planes")


def ensure_activity_topology(frame, activity_column, topology_column, bits_per_plane):
    """Recover a missing topology from its authoritative activity; reject conflicts."""
    dtype = {1: np.uint8, 4: np.uint16, 8: np.uint32, 16: np.uint64}[bits_per_plane]
    if activity_column not in frame or frame[activity_column].dtype != dtype:
        raise ValueError(f"{activity_column} must be present as {np.dtype(dtype)}; rebuild the upstream acquisition")
    activity = frame[activity_column].to_numpy()
    if bits_per_plane == 1 and np.any(activity > 15):
        raise ValueError(f"{activity_column} contains invalid plane bits")
    expected = plane_topology(activity, bits_per_plane)
    if topology_column in frame and not np.array_equal(frame[topology_column].to_numpy(), expected):
        raise ValueError(f"{topology_column} disagrees with {activity_column}; rebuild the upstream acquisition")
    frame[topology_column] = expected


def materialize_task4_observables(frame):
    """Use only the accepted Task 2/3 observables for the Task 4 handoff.

    Preserve incoming diagnostic values when present; never require a raw alias
    in order to materialize an accepted value. Inactive measurements become
    zero without interpreting legitimate zero-valued coordinates as inactive.
    """
    ensure_activity_topology(frame, "pos_plane_activity", "tt_task3_list", 1)
    if "pos_strip_activity" not in frame or frame["pos_strip_activity"].dtype != np.uint16:
        raise ValueError("Task 4 requires pos_strip_activity as uint16")
    planes = frame["pos_plane_activity"].to_numpy()
    strips = frame["pos_strip_activity"].to_numpy()
    effective = frame.get("pos_strip_activity_in_accepted_planes")
    if (effective is None or effective.dtype != np.uint16
            or not np.array_equal(effective.to_numpy(), strips_in_accepted_planes(strips, planes))
            or not np.array_equal(planes_from_strips(effective.to_numpy()), planes)):
        raise ValueError("Task 4 inconsistent effective strip/plane activity; rebuild Task 3")
    specs = []
    for plane in range(1, 5):
        active_plane = (planes & (1 << (plane - 1))) != 0
        for variable in ("qsum", "qdif", "tsum", "tdif", "xpos", "ypos"):
            specs.append((f"p{plane}_{variable}", "task3", active_plane))
        for strip in range(1, 5):
            active_strip = (strips & (1 << (4 * (plane - 1) + strip - 1))) != 0
            for variable in ("qsum", "qdif", "tsum", "tdif"):
                specs.append((f"p{plane}_s{strip}_{variable}", "task2", active_strip))
    missing = [f"{name}_{stage}" for name, stage, _ in specs if f"{name}_{stage}" not in frame]
    if missing:
        raise ValueError(f"Task 4 missing accepted observables: {missing}; rebuild upstream")
    updates = {}
    for name, stage, active in specs:
        accepted = frame[f"{name}_{stage}"].to_numpy(dtype=float)
        if stage == "task3" and not np.isfinite(accepted[active]).all():
            raise ValueError(f"Task 4 nonfinite accepted plane observable: {name}_{stage}")
        diagnostic = f"{name}_task4_input"
        if name in frame and diagnostic not in frame:
            updates[diagnostic] = frame[name]
        updates[name] = np.where(active, accepted, 0.0)

    column_order = list(dict.fromkeys([*frame.columns, *updates]))
    updated = pd.concat(
        [frame.drop(columns=list(updates), errors="ignore"), pd.DataFrame(updates, index=frame.index)],
        axis=1,
    ).loc[:, column_order]
    updated.attrs = dict(frame.attrs)
    return updated


def task4_compact_columns(frame, requested, source_columns=()):
    """Preserve scientific outputs and routing keys even in compact mode."""
    required = ["event_charge", *source_columns]
    missing = [name for name in required if name not in frame]
    if missing:
        raise ValueError(f"Task 4 compact output missing required columns: {missing}")
    physical_charge = [name for name in frame.columns if name.endswith("_qsum_fc")]
    accepted_strip_charge = [
        f"p{plane}_s{strip}_qsum_task2" for plane in range(1, 5) for strip in range(1, 5)
    ]
    columns = list(dict.fromkeys([
        *requested, *required, "acquisition_type", "task3_charge_weighted_timing",
        *physical_charge, *accepted_strip_charge,
        "topology_task1_channel", "topology_task2_strip", "topology_task3_plane",
        "topology_task3_charge",
    ]))
    return frame.filter(items=columns)


def accepted_plane_event_charge(frame):
    """Sum native-unit plane charge using only Task 3 accepted planes."""
    if "pos_plane_activity" not in frame or frame["pos_plane_activity"].dtype != np.uint8:
        raise ValueError("Event charge requires pos_plane_activity as uint8")
    planes = frame["pos_plane_activity"].to_numpy()
    if np.any(planes > 15):
        raise ValueError("Event charge has invalid plane activity")
    active = ((planes[:, None] >> np.arange(4, dtype=np.uint8)) & 1) != 0
    columns = [f"p{plane}_qsum" for plane in range(1, 5)]
    if not all(name in frame for name in columns):
        raise ValueError("Event charge requires all four accepted plane charge columns")
    charges = frame[columns].to_numpy(dtype=float)
    return np.where(active, np.where(np.isfinite(charges), charges, np.nan), 0.0).sum(axis=1)


def channel_activity_flags(channels):
    """Distinguish accepted detector activity from a multi-plane coincidence."""
    topology = plane_topology(channels, 8)
    return channels != 0, topology >= 10


def validate_activity_transition(frame, task):
    """Validate the new local mask pair and its derivation from upstream activity."""
    levels = {0: ("column", np.uint64), 1: ("channel", np.uint32),
              2: ("strip", np.uint16), 3: ("plane", np.uint8),
              4: ("event", np.uint8)}
    if task == 5:
        validate_task5_activity(frame)
        return
    level, dtype = levels[task]
    names = [f"pre_{level}_activity", f"pos_{level}_activity"]
    for name in names:
        if name not in frame or frame[name].dtype != dtype:
            raise ValueError(f"Task {task} requires {name} as {np.dtype(dtype)}")
    pre, pos = (frame[name].to_numpy() for name in names)
    if np.any(pos & ~pre):
        raise ValueError(f"Task {task} activity reactivated a rejected component")
    filter_column = f"passes_task_{task}"
    if task in (1, 2, 3, 4) and filter_column not in frame:
        raise ValueError(f"Task {task} requires local filter mask {filter_column}")
    if filter_column in frame:
        passed = frame[filter_column]
        if passed.dtype != dtype or not np.array_equal(pre & passed.to_numpy(), pos):
            raise ValueError(f"Task {task} post-activity disagrees with local filter mask")
        if (task == 3 and np.any(passed.to_numpy() > 15)) or (
            task == 4 and np.any(passed.to_numpy() > 1)
        ):
            raise ValueError(f"Task {task} local filter mask contains invalid bits")
    if task == 0:
        if not np.array_equal(pre, pos):
            raise ValueError("Task 0 has no local measurement filter; pre/post activity must agree")
        expected = measurement_activity(frame)
    elif task == 1:
        expected = project_activity(accepted_measurements(frame), 0, 1)
    elif task == 2:
        channels = accepted_channels(frame)
        expected = project_activity(channels, 1, 2)
        if np.any(pos & ~strip_activity(channels)):
            raise ValueError("Task 2 accepted strip lacks both accepted endpoints")
    elif task == 3:
        expected = project_activity(frame["pos_strip_activity"].to_numpy(), 2, 3)
    else:
        expected = project_activity(frame["pos_plane_activity"].to_numpy(), 3, 4)
    if not np.array_equal(pre, expected):
        raise ValueError(f"Task {task} pre-activity disagrees with accepted upstream activity")
    if task == 3:
        effective = frame.get("pos_strip_activity_in_accepted_planes")
        if (effective is None or effective.dtype != np.uint16
                or not np.array_equal(effective.to_numpy(), strips_in_accepted_planes(
                    frame["pos_strip_activity"].to_numpy(), pos))):
            raise ValueError("Task 3 effective strip activity is inconsistent")
    if task == 4:
        validate_task5_activity(frame)


def measurement_safety_activity(frame, config):
    """Apply endpoint-range criteria to the existing measurement mask, without
    editing acquisition values. Return the surviving mask and counts of newly
    flagged active measurements by quantity.
    """
    surviving = accepted_measurements(frame).copy()
    counts = {"charge_values_flagged": 0, "time_values_flagged": 0,
              "charge_values_zeroed": 0, "time_values_zeroed": 0}
    if not bool(config.get("enabled", True)):
        return surviving, counts
    for bit, name in enumerate(MEASUREMENT_COLUMNS):
        quantity = "charge" if name.endswith("_q") else "time"
        lower, upper = config[quantity]
        values = frame[name].to_numpy(dtype=float)
        flag = np.uint64(1) << np.uint64(bit)
        failed = ((surviving & flag) != 0) & (
            ~np.isfinite(values) | (values < lower) | (values > upper)
        )
        counts[f"{quantity}_values_flagged"] += int(failed.sum())
        surviving[failed] &= ~flag
    return surviving, counts


def accepted_strip_plane_mean(frame, variable):
    """Mean of the accepted Task 2 strip quantities, retaining physical zeros."""
    strips = frame["pos_strip_activity"].to_numpy()
    results = []
    for plane in range(1, 5):
        bits = np.arange(4, dtype=np.uint16) + 4 * (plane - 1)
        active = ((strips[:, None] >> bits) & 1) != 0
        values = frame[[f"p{plane}_s{s}_{variable}_task2" for s in range(1, 5)]].to_numpy(dtype=float)
        count = active.sum(axis=1)
        mean = np.divide(np.where(active, values, 0.).sum(axis=1), count,
                         out=np.full(len(frame), np.nan), where=count > 0)
        results.append(mean)
    return np.column_stack(results)


def event_retention_metrics(frame, input_rows, activity_column):
    """Distinguish retained rows from events with surviving detector activity."""
    n = len(frame)
    if n != input_rows:
        raise ValueError(f"Non-destructive reconstruction changed row count: {input_rows} -> {n}")
    active = int(np.count_nonzero(frame[activity_column].to_numpy()))
    return {
        "row_retention_percentage": 100.0 if n else np.nan,
        "active_event_percentage": 100.0 * active / n if n else np.nan,
        "inactive_event_percentage": 100.0 * (n - active) / n if n else np.nan,
        "retained_event_count": n,
        "active_event_count": active,
        "inactive_event_count": n - active,
    }


def finalize_component_activity(frame, task, pass_bits):
    """Commit a local acceptance decision and its derived topology together."""
    level, dtype, width, topology, pattern = {
        1: ("channel", np.uint32, 8, "tt_task1_clean", "topology_task1_channel"),
        2: ("strip", np.uint16, 4, "tt_task2_cal", "topology_task2_strip"),
        3: ("plane", np.uint8, 1, "tt_task3_list", "topology_task3_plane"),
    }[task]
    pre = frame[f"pre_{level}_activity"].to_numpy()
    passed = np.asarray(pass_bits)
    if pre.dtype != dtype or passed.dtype != dtype or passed.shape != pre.shape:
        raise ValueError(f"Task {task} incompatible local activity mask")
    if task == 3 and np.any((pre | passed) > 15):
        raise ValueError("Task 3 invalid plane mask bits")
    pos = pre & passed
    frame[f"passes_task_{task}"] = passed
    frame[f"pos_{level}_activity"] = pos
    frame[topology] = plane_topology(pos, width)
    frame[pattern] = (channel_pattern_strings(pos) if task == 1
                      else [format(mask, f"0{4 * width}b")[::-1] for mask in pos])
    if task == 3:
        frame["pos_strip_activity_in_accepted_planes"] = strips_in_accepted_planes(
            frame["pos_strip_activity"].to_numpy(), pos)
    return pos


def validate_component_topology(frame, task):
    """Check that published topology aliases are projections of the mask."""
    level, width, topology, pattern = {
        1: ("channel", 8, "tt_task1_clean", "topology_task1_channel"),
        2: ("strip", 4, "tt_task2_cal", "topology_task2_strip"),
        3: ("plane", 1, "tt_task3_list", "topology_task3_plane"),
    }[task]
    pos = frame[f"pos_{level}_activity"].to_numpy()
    expected = (channel_pattern_strings(pos) if task == 1
                else [format(mask, f"0{4 * width}b")[::-1] for mask in pos])
    if topology not in frame or not np.array_equal(frame[topology].to_numpy(), plane_topology(pos, width)):
        raise ValueError(f"Task {task} topology disagrees with authoritative activity")
    if pattern not in frame or not np.array_equal(frame[pattern].to_numpy(), np.asarray(expected)):
        raise ValueError(f"Task {task} pattern label disagrees with authoritative activity")


def eligible_component_pair(activity, first_bit, second_bit):
    """Comparison membership is defined by the candidate mask."""
    required = (1 << first_bit) | (1 << second_bit)
    return (activity & required) == required


def raw_charge_activity(measurements):
    """Charge-only projection of the raw measurement pattern, not a new gate."""
    return measurements & np.uint64(0x5555555555555555)


def any_endpoint_strip_activity(channels):
    """Hierarchical channel-to-strip OR projection in physical strip order."""
    strips = np.zeros(len(channels), dtype=np.uint16)
    for plane in range(4):
        front = channels >> (8 * plane)
        back = channels >> (8 * plane + 4)
        strips |= ((front | back) & 15).astype(np.uint16) << (4 * plane)
    return strips


def project_activity(activity, source_task, target_task):
    """Project an authoritative pattern upward using only hierarchical OR.

    The same-task projection is the identity. No calibration or future
    reconstruction validity is applied, and no new persistent column is needed.
    """
    if not 0 <= source_task <= target_task <= 4:
        raise ValueError("Activity projection requires 0 <= source <= target <= 4")
    dtypes = (np.uint64, np.uint32, np.uint16, np.uint8, np.uint8)
    widths = (64, 32, 16, 4, 1)
    result = np.asarray(activity)
    if result.ndim != 1 or result.dtype != dtypes[source_task]:
        raise ValueError("Activity projection requires a one-dimensional source mask of the declared dtype")
    if source_task >= 3 and np.any(result >= (1 << widths[source_task])):
        raise ValueError("Activity projection contains reserved bits")
    for level in range(source_task, target_task):
        if level == 0:
            result = channel_activity(result, require_both=False)
        elif level == 1:
            result = any_endpoint_strip_activity(result)
        elif level == 2:
            result = planes_from_strips(result)
        else:
            result = (result != 0).astype(np.uint8)
    return result


def reconstructible_strip_activity(frame):
    """Double-ended input to calibrated-observable diagnostics, not occupancy.

    Historical standalone diagnostic tables without channel masks retain the
    former paired pre-strip population. Current reconstruction has channels.
    """
    pre = frame["pre_strip_activity"]
    if pre.dtype != np.uint16:
        raise ValueError("pre_strip_activity must be stored as uint16")
    if "pos_channel_activity" not in frame:
        return pre.to_numpy()
    return pre.to_numpy() & strip_activity(accepted_channels(frame))


def component_condition_mask(index, keys, offender_masks, pre, valid):
    """Build the local AND condition mask from validity and relational failures.

    The input pattern remains immutable; bits absent from pre are not rejected
    merely because they are absent. Preserve the existing all-pass convention
    for untested components and the existing index-aligned offender semantics.
    """
    pre, valid = np.asarray(pre), np.asarray(valid)
    width = len(keys)
    dtype = {32: np.uint32, 4: np.uint8}[width]
    full = (1 << width) - 1
    if (pre.dtype != dtype or valid.dtype != dtype or
            pre.shape != (len(index),) or valid.shape != pre.shape):
        raise ValueError("Incompatible component condition inputs")
    if np.any((pre | valid) > full):
        raise ValueError("Invalid component condition bits")
    passed = np.full(len(index), full, dtype=dtype)
    if isinstance(offender_masks, dict):
        for bit, key in enumerate(keys):
            series = offender_masks.get(key)
            if series is None:
                continue
            failed = series.reindex(index, fill_value=False).to_numpy(dtype=bool)
            passed[failed] &= dtype(full ^ (1 << bit))
    return passed & ~(pre & ~valid)
