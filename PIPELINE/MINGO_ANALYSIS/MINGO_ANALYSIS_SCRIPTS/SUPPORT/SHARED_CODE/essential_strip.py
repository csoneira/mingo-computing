"""Essential Task 2 scientific kernels on authoritative 16-bit strip support.

No I/O, estimation, diagnostic counts, mutation of inherited measurements,
or publication of incomplete calibration products.
"""
from collections import defaultdict
import numpy as np

from .reconstruction_activity import MEASUREMENT_COLUMNS
from .reconstruction_vertex_cover import select_exact_minimum_vertex_cover

STRIP_COMPONENTS = ("qsum", "qdif", "tsum", "tdif")
STRIP_KEYS = tuple((p, s) for p in range(1, 5) for s in range(1, 5))
STRIP_RELATIONS = ("same_strip", "same_plane", "any")


def strip_support(pre, rows):
    """Expand a packed mask only at its own reconstruction level."""
    if not isinstance(pre, np.ndarray) or pre.dtype != np.uint16 or pre.shape != (rows,):
        raise ValueError("Expected one uint16 strip PRE mask per event")
    return (pre[:, None] & (np.uint16(1) << np.arange(16, dtype=np.uint16))) != 0


def strip_magnitudes(frame, pre):
    """Raw semisums and back-minus-front semidifferences, on PRE only.

    Shape (events, 16 strips, 4 components), order Qsum,Qdif,Tsum,Tdif.
    Preserve floating input precision for the semisums; absent strips are NaN.
    """
    active = strip_support(pre, len(frame))
    measurements = frame.loc[:, list(MEASUREMENT_COLUMNS)].to_numpy(copy=False)
    if measurements.dtype.kind != "f":
        raise ValueError("Raw measurements must have floating-point dtype")
    values = measurements.reshape(len(frame), 4, 2, 4, 2)
    front = values[:, :, 0, :, :].reshape(len(frame), 16, 2)
    back = values[:, :, 1, :, :].reshape(len(frame), 16, 2)
    if not np.isfinite(front[active]).all() or not np.isfinite(back[active]).all():
        raise ValueError("Nonfinite endpoint on active strip: corrupt upstream input")
    # Only active endpoint pairs enter numerical arithmetic.
    result = np.full((len(frame), 16, 4), np.nan, dtype=measurements.dtype)
    f, b = front[active], back[active]
    result[active] = np.column_stack((
        (f[:, 0] + b[:, 0]) / 2.0, (b[:, 0] - f[:, 0]) / 2.0,
        (b[:, 1] + f[:, 1]) / 2.0, (b[:, 1] - f[:, 1]) / 2.0,
    ))
    return result


def _validate_values(values, pre):
    if (not isinstance(values, np.ndarray) or values.ndim != 3
            or values.shape[1:] != (16, 4) or values.dtype.kind != "f"):
        raise ValueError("Expected floating strip values with shape (events,16,4)")
    return strip_support(pre, len(values))


def _offset_vector(values, name):
    vector = np.asarray(values, dtype=float)
    if vector.shape != (4, 4) or not np.isfinite(vector).all():
        raise ValueError(f"{name}: require a finite 4x4 calibration matrix")
    return vector.reshape(16)


def apply_strip_offsets(raw, pre, *, qf_pedestal, qb_pedestal, tdif_offset, tsum_offset):
    """Apply already validated/selected affine calibration constants.

    This is application only. No estimator, default constants, or implicit
    fallback is provided. Inactive strips remain NaN. A reconstructed zero
    is eligible for calibration on exactly the same support as other values.
    """
    active = _validate_values(raw, pre)
    qf = _offset_vector(qf_pedestal, "front pedestal")
    qb = _offset_vector(qb_pedestal, "back pedestal")
    tdif = _offset_vector(tdif_offset, "time-difference offset")
    tsum = _offset_vector(tsum_offset, "time-sum offset")
    shifts = np.column_stack((-(qf + qb) / 2, -(qb - qf) / 2, tsum, -tdif))
    result = np.full_like(raw, np.nan)
    # Preserve the legacy affine materialization dtype and sign conventions.
    result[active] = raw[active].astype(float) + np.broadcast_to(shifts, raw.shape)[active]
    return result


def _range(value, name):
    pair = np.asarray(value, dtype=float)
    if pair.shape != (2,) or not np.isfinite(pair).all() or pair[0] > pair[1]:
        raise ValueError(f"{name}: expected finite ordered limits")
    return pair


def _relation_bounds(limits):
    """Resolve explicit numerical bounds; no hidden relation defaults."""
    if set(limits) != set(STRIP_RELATIONS):
        raise ValueError("Require same_strip, same_plane and any relation limits")
    result = {}
    required = {
        "q_sum_sum_left", "q_sum_sum_right", "q_sum_dif_threshold",
        "q_dif_sum_threshold", "q_dif_dif_threshold",
        "t_sum_sum_left", "t_sum_sum_right", "t_sum_dif_threshold",
        "t_dif_sum_threshold", "t_dif_dif_threshold",
    }
    for relation, bounds in limits.items():
        if set(bounds) != required:
            raise ValueError(f"{relation}: incomplete or unknown relation limits")
        q = _range([bounds["q_sum_sum_left"], bounds["q_sum_sum_right"]], relation+" Qsum")
        t = [bounds["t_sum_sum_left"], bounds["t_sum_sum_right"]]
        if all(v is None for v in t):
            t = None
        else:
            t = _range(t, relation+" Tsum")
        thresholds = np.array([bounds[key] for key in (
            "q_sum_dif_threshold", "q_dif_sum_threshold", "q_dif_dif_threshold",
            "t_sum_dif_threshold", "t_dif_sum_threshold", "t_dif_dif_threshold",
        )], dtype=float)
        if not np.isfinite(thresholds).all():
            raise ValueError(f"{relation}: nonfinite difference threshold")
        # Historical CSVs encode some absolute thresholds with negative sign.
        result[relation] = q, t, np.abs(thresholds)
    return result


def _interval_excess(values, bounds):
    if bounds is None:
        return np.zeros_like(values), 1.0
    low, high = bounds
    return np.maximum.reduce((np.zeros_like(values), low-values, values-high)), max(high-low, 1e-9)


def strip_filter_mask(values, pre, *, gate_limits, relation_limits,
                      interplane_charge_compatibility=True):
    """One local uint16 condition mask: numerical validity, bounds, relations.

    gate_limits: resolved {component: [min,max]} or explicit None to skip
    configurable absolute bounds. Positive finite Qsum and finite remaining
    components are always required. The temporary relation support is not
    a published validity mask. Unobserved bits retain condition=1.
    Explicitly setting interplane_charge_compatibility=False removes charge
    comparisons between distinct RPC planes only. The default retains the
    historical policy. Individual strip and within-plane charge constraints,
    all timing constraints and the cover decision remain in force.
    """
    if type(interplane_charge_compatibility) is not bool:
        raise ValueError("interplane_charge_compatibility must be Boolean")
    active = _validate_values(values, pre)
    relation_bounds = _relation_bounds(relation_limits)
    eligible = active & np.isfinite(values).all(axis=2) & (values[:, :, 0] > 0)
    if gate_limits is not None:
        if set(gate_limits) != set(STRIP_COMPONENTS):
            raise ValueError("Require limits for all four calibrated strip components")
        limits = np.array([_range(gate_limits[k], k) for k in STRIP_COMPONENTS])
        eligible &= ((values >= limits[:, 0]) & (values <= limits[:, 1])).all(axis=2)

    weights = np.uint16(1) << np.arange(16, dtype=np.uint16)
    rejected = np.sum((active & ~eligible) * weights, axis=1, dtype=np.uint16)
    forced, edges = defaultdict(set), defaultdict(list)
    for a in range(16):
        for b in range(a, 16):
            rows = np.flatnonzero(eligible[:, a] & eligible[:, b])
            if not rows.size:
                continue
            relation = "same_strip" if a == b else "same_plane" if a//4 == b//4 else "any"
            q, t, limits = relation_bounds[relation]
            va, vb = values[rows, a].astype(float), values[rows, b].astype(float)
            means, difs = (va+vb)/2, (va-vb)/2
            qex, qs = _interval_excess(means[:, 0], q)
            tex, ts = _interval_excess(means[:, 2], t)
            dif_terms = np.column_stack((difs[:, 0], means[:, 1], difs[:, 1],
                                         difs[:, 2], means[:, 3], difs[:, 3]))
            excess = np.maximum(np.abs(dif_terms)-limits, 0)
            if relation == "any" and not interplane_charge_compatibility:
                # Independent avalanches do not imply equal strip charges.
                # Remove both the charge interval and three charge terms
                # from failure and severity, not just the Boolean decision.
                qex.fill(0.)
                excess[:, :3] = 0.
            failed = (qex > 0) | (tex > 0) | (excess > 0).any(axis=1)
            norm = excess/np.maximum(limits, 1e-9)
            # Same addition order as the reference weighted cover.
            severity = (qex/qs + norm[:, 0] + norm[:, 1] + norm[:, 2]
                        + tex/ts + norm[:, 3] + norm[:, 4] + norm[:, 5])
            for j in np.flatnonzero(failed):
                row = int(rows[j])
                if a == b:
                    forced[row].add(a)
                else:
                    edges[row].append((a, b, float(severity[j]) or 1.0))
    for row in sorted(set(forced) | set(edges)):
        mandatory = forced[row]
        remaining = [(a,b,w) for a,b,w in edges[row] if a not in mandatory and b not in mandatory]
        selected = mandatory | set(select_exact_minimum_vertex_cover(remaining, lambda bit: (bit,)))
        if any(a not in selected and b not in selected for a,b,_ in edges[row]):
            raise RuntimeError("Unresolved failed strip relation")
        rejected[row] |= np.uint16(sum(1 << bit for bit in selected))
    return ~rejected
