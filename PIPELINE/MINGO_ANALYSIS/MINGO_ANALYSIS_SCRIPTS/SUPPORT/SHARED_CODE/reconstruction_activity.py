"""Binary activity patterns shared by consecutive reconstruction tasks."""

import numpy as np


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
    """Require both endpoints of each strip, in plane then strip bit order."""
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
