"""Essential Task 1: channel-pair conditions and exact offender selection."""
from collections import defaultdict
import numpy as np
from .reconstruction_activity import CHANNEL_KEYS, MEASUREMENT_COLUMNS
from .reconstruction_vertex_cover import select_exact_minimum_vertex_cover

RELATIONS = ("self", "same_strip", "same_plane", "any")
LIMITS = ("q_sum_left", "q_sum_right", "q_dif_threshold",
          "t_sum_left", "t_sum_right", "t_dif_threshold")


def channel_relation(a, b):
    if a == b:
        return "self"
    if CHANNEL_KEYS[a][0] != CHANNEL_KEYS[b][0]:
        return "any"
    return "same_strip" if CHANNEL_KEYS[a][2] == CHANNEL_KEYS[b][2] else "same_plane"


def validate_relation_limits(limits):
    if set(limits) != set(RELATIONS):
        raise ValueError("Require explicit limits for all four channel relations")
    for relation, bounds in limits.items():
        if set(bounds) != set(LIMITS) or not np.isfinite(list(bounds.values())).all():
            raise ValueError(f"{relation}: missing or nonfinite channel bounds")
        for quantity in ("q", "t"):
            if (bounds[f"{quantity}_sum_left"] > bounds[f"{quantity}_sum_right"]
                    or bounds[f"{quantity}_dif_threshold"] < 0):
                raise ValueError(f"{relation}: invalid {quantity} bounds")


def channel_magnitudes(frame, pre):
    """Q and T already exist in Task 0. No second stored copy is necessary.

    Return float64 working arrays on authoritative support; absent values are NaN.
    """
    if pre.dtype != np.uint32 or pre.shape != (len(frame),):
        raise ValueError("Expected one uint32 channel mask per row")
    values = frame.loc[:, MEASUREMENT_COLUMNS].to_numpy(dtype=float).reshape(len(frame), 32, 2)
    active = (pre[:, None] & (np.uint32(1) << np.arange(32, dtype=np.uint32))) != 0
    if not np.isfinite(values[active]).all():
        raise ValueError("Active raw channel has a nonfinite measurement")
    values = np.where(active[:, :, None], values, np.nan)
    return values, active


def channel_filter_mask(values, active, limits):
    """Evaluate configured pair constraints once; select minimal offending set.

    Self-failures are mandatory. For remaining failed edges use the existing
    exact minimum vertex cover and deterministic severity tie-break.
    Untested channels retain pass=1; only pre AND pass establishes acceptance.
    """
    validate_relation_limits(limits)
    if values.shape != (len(active), 32, 2) or active.shape[1:] != (32,):
        raise ValueError("Invalid channel array dimensions")
    forced = defaultdict(set)
    edges = defaultdict(list)

    for a in range(32):
        for b in range(a, 32):
            rows = np.flatnonzero(active[:, a] & active[:, b])
            if not rows.size:
                continue
            bounds = limits[channel_relation(a, b)]
            pair_a, pair_b = values[rows, a], values[rows, b]
            sums = 0.5 * (pair_a + pair_b)
            difs = 0.5 * (pair_a - pair_b)
            excess_terms = []
            failed = np.zeros(len(rows), dtype=bool)
            for i, quantity in enumerate(("q", "t")):
                low, high = bounds[f"{quantity}_sum_left"], bounds[f"{quantity}_sum_right"]
                delta = bounds[f"{quantity}_dif_threshold"]
                sum_excess = np.maximum.reduce([np.zeros(len(rows)), low - sums[:, i], sums[:, i] - high])
                dif_excess = np.maximum(np.abs(difs[:, i]) - delta, 0)
                failed |= (sum_excess > 0) | (dif_excess > 0)
                excess_terms.extend((sum_excess / max(high - low, 1e-9), dif_excess / max(delta, 1e-9)))
            severity = excess_terms[0] + excess_terms[1] + excess_terms[2] + excess_terms[3]
            # A calculated zero is a value: apply its configured range normally.
            for j in np.flatnonzero(failed):
                row = int(rows[j])
                if a == b:
                    forced[row].add(a)
                else:
                    edges[row].append((a, b, float(severity[j]) or 1.0))

    passes = np.full(len(active), np.iinfo(np.uint32).max, dtype=np.uint32)
    for row in sorted(set(forced) | set(edges)):
        mandatory = forced[row]
        remaining = [(a, b, w) for a, b, w in edges[row] if a not in mandatory and b not in mandatory]
        selected = mandatory | set(select_exact_minimum_vertex_cover(remaining, lambda bit: (bit,)))
        if any(a not in selected and b not in selected for a, b, _ in edges[row]):
            raise RuntimeError("Unresolved failed channel relation")
        rejected = sum(1 << bit for bit in selected)
        passes[row] &= np.uint32(0xFFFFFFFF ^ rejected)
    return passes
