"""Channel co-occurrence and conditional activation from exact activity bits.

Matrix row i is the reference channel and column j the target channel.
Persist integer sufficient statistics; conditional probabilities are derived
only for nonzero denominators. No numerical measurement defines occupancy.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .reconstruction_activity import CHANNEL_KEYS, channel_activity
from .essential_reconstruction import CONTRACT

ORDER = tuple((p, side, s) for p in range(1, 5) for s in range(1, 5) for side in ("F", "B"))
CHANNEL_LABELS = [f"P{p}S{s}{side}" for p, side, s in ORDER]
BIT_INDICES = np.array([CHANNEL_KEYS.index(key) for key in ORDER], dtype=np.uint32)


def channel_cooccurrence(activity):
    """Integer joint counts; compress duplicate 32-bit patterns before multiplication."""
    activity = np.asarray(activity)
    if activity.ndim != 1 or activity.dtype != np.uint32:
        raise ValueError("Channel activity must be a uint32 vector")
    patterns, multiplicities = np.unique(activity, return_counts=True)
    active = ((patterns[:, None] >> BIT_INDICES) & 1).astype(np.int64)
    return active.T @ (active * multiplicities[:, None])


def conditional_from_counts(counts):
    counts = np.asarray(counts)
    denom = np.diag(counts)
    return np.divide(counts, denom[:, None],
                     out=np.full(counts.shape, np.nan, dtype=float),
                     where=denom[:, None] > 0)


def _summaries(counts):
    cond = conditional_from_counts(counts)
    offdiag = ~np.eye(len(CHANNEL_LABELS), dtype=bool)
    interplane = np.arange(32) // 8
    cross = interplane[:, None] != interplane[None, :]
    valid = cond[offdiag & np.isfinite(cond)]
    inter = cond[cross & np.isfinite(cond)]
    return {
        "mean_off_diagonal": float(valid.mean()) if valid.size else np.nan,
        "max_off_diagonal": float(valid.max()) if valid.size else np.nan,
        "mean_off_diagonal_interplane": float(inter.mean()) if inter.size else np.nan,
    }


def _variant(activity, labels):
    counts = channel_cooccurrence(activity)
    result = {"joint_counts": counts.tolist(), "summary": _summaries(counts)}
    if labels is None:
        return result
    # Match the existing Task 1 selection: six most populous multi-plane
    # trigger combinations with at least 30 events. No occupancy fallback.
    frequencies = pd.Series(labels).value_counts()
    selected = [int(tt) for tt, n in frequencies.items() if int(tt) >= 10 and n >= 30][:6]
    result["selected_tts"] = selected
    result["by_tt"] = {
        str(tt): {"event_count": int(np.count_nonzero(labels == tt)),
                  "joint_counts": channel_cooccurrence(activity[labels == tt]).tolist()}
        for tt in selected
    }
    # Preserve the old diagnostic panel selection (124 and 134 when present),
    # independently of the six metadata groups. Reuse shared joint counts.
    required = [tt for tt in (124, 134) if int(frequencies.get(tt, 0)) > 0]
    plot_tts = (required + [tt for tt in selected if tt not in required])[:6]
    result["plot_tts"] = plot_tts
    result["additional_plot_by_tt"] = {
        str(tt): {"event_count": int(np.count_nonzero(labels == tt)),
                  "joint_counts": channel_cooccurrence(activity[labels == tt]).tolist()}
        for tt in plot_tts if tt not in selected
    }
    # The historical global/by-1234 scalar metadata needs 1234 independently
    # of whether it is one of the six displayed panels.
    full = activity[labels == 1234]
    result["four_plane_summary"] = _summaries(channel_cooccurrence(full))
    return result


def summarize_channel_activation(frame, topologies):
    result = {"labels": CHANNEL_LABELS}
    essential = frame.attrs.get("essential_reconstruction_contract") == CONTRACT
    for variant, name, tt_name in (
        ("raw", "pre_channel_activity", "tt_task0_raw"),
        ("clean", "pos_channel_activity", "tt_task1_clean"),
    ):
        if variant == "raw" and essential:
            # Essential Task 1 PRE is Q AND T, not the historical raw OR
            # occupancy. Characterization retains the latter population.
            if "pos_column_activity" not in frame or frame["pos_column_activity"].dtype != np.uint64:
                raise ValueError("Essential raw activation requires uint64 pos_column_activity")
            activity = channel_activity(frame["pos_column_activity"].to_numpy(), require_both=False)
        elif name in frame:
            activity = frame[name].to_numpy()
        elif variant == "raw" and "pos_column_activity" in frame:
            activity = channel_activity(frame["pos_column_activity"].to_numpy(), require_both=False)
        else:
            continue
        result[variant] = _variant(activity, topologies.get(tt_name))
        if essential:
            result[variant]["activity_basis"] = (
                "pos_column_activity_q_or_t" if variant == "raw" else "pos_channel_activity"
            )
    return result
