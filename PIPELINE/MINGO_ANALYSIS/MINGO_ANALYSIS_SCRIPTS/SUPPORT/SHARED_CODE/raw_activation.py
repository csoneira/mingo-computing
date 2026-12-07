"""Unfiltered acquisition activation, not a reconstruction decision."""
import numpy as np

from .reconstruction_activity import channel_activity, project_activity, strip_activity

RAW_ACTIVATION_COLUMNS = (
    "raw_channel_activity_and",
    "raw_channel_activity_or",
    "raw_strip_activity_and_and",
    "raw_strip_activity_or_or",
    "raw_plane_activity_and_and_or",
    "raw_plane_activity_or_or_or",
    "raw_plane_activity_and_and_and",
)
RAW_ACTIVATION_SCHEMA = "raw-activation-v1"


def raw_activation_patterns(raw):
    """Project the original 64-bit measurement pattern, never a filtered pattern.

    Each strip is represented separately. The complete-strip plane pattern
    requires any complete strip; full-plane readout requires all four.
    """
    raw = project_activity(raw, 0, 0)
    channel_and = channel_activity(raw, require_both=True)
    channel_or = channel_activity(raw, require_both=False)
    strip_and = strip_activity(channel_and)
    strip_or = project_activity(channel_or, 1, 2)
    plane_complete = project_activity(strip_and, 2, 3)
    plane_any = project_activity(strip_or, 2, 3)
    plane_full = np.zeros(len(raw), dtype=np.uint8)
    for p in range(4):
        plane_full[((strip_and >> (4 * p)) & 15) == 15] |= np.uint8(1 << p)
    return dict(zip(RAW_ACTIVATION_COLUMNS, (
        channel_and, channel_or, strip_and, strip_or,
        plane_complete, plane_any, plane_full,
    )))


def validate_raw_activation(frame):
    """Require each stored baseline to agree with the immutable raw pre-mask."""
    expected = raw_activation_patterns(frame["pre_column_activity"].to_numpy())
    for name, values in expected.items():
        if (name not in frame or frame[name].dtype != values.dtype
                or not np.array_equal(frame[name].to_numpy(), values)):
            raise ValueError(f"Missing or inconsistent raw activation: {name}")


def bit_counts(mask, width):
    """Counts in physical LSB-first order, including zero-count components."""
    return [int(np.count_nonzero(mask & (1 << bit))) for bit in range(width)]


def local_filter_impact(pre, pos, width):
    """Count only local pre-to-post losses, not interlevel prerequisite losses."""
    if pre.shape != pos.shape or pre.dtype != pos.dtype or np.any(pos & ~pre):
        raise ValueError("Invalid local activity transition")
    removed = pre & ~pos
    before, after = bit_counts(pre, width), bit_counts(pos, width)
    lost = bit_counts(removed, width)
    return {
        "input_bits": sum(before), "accepted_bits": sum(after),
        "rejected_bits": sum(lost),
        "events_with_rejection": int(np.count_nonzero(removed)),
        "input_bits_by_component": before, "accepted_bits_by_component": after,
        "rejected_bits_by_component": lost,
    }


def raw_activation_summary(frame):
    """Fixed-size acquisition summaries; no new per-event aliases."""
    summary = {}
    for name, width in zip(RAW_ACTIVATION_COLUMNS, (32, 32, 16, 16, 4, 4, 4)):
        mask = frame[name].to_numpy()
        entry = {"active_bits_by_component": bit_counts(mask, width)}
        if width == 4:
            # Codes 0..15, physical plane 1 is the least significant bit.
            entry["plane_combination_counts"] = np.bincount(
                mask.astype(np.int64), minlength=16,
            ).tolist()
        summary[name] = entry
    # Each strip has 16 raw states: bits 0/1 = QF/TF, 2/3 = QB/TB.
    raw = frame["pre_column_activity"].to_numpy()
    strip_counts = []
    for p in range(4):
        for s in range(4):
            front = 16*p + 2*s
            back = front + 8
            code = ((raw >> front) & 3) | (((raw >> back) & 3) << 2)
            strip_counts.append(np.bincount(code.astype(np.int64), minlength=16).tolist())
    summary["raw_strip_measurement_combination_counts"] = strip_counts
    return summary
