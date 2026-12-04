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
