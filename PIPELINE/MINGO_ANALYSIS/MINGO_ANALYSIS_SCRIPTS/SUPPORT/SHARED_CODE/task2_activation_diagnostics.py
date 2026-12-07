"""Task 2 activation and streamer summaries for explicit pre/post populations."""

import numpy as np
import pandas as pd

from .reconstruction_activity import reconstructible_strip_activity
from .step1_activation import (
    ACTIVATION_METADATA_DECIMALS,
    compute_conditional_matrices_by_tt,
    compute_conditional_matrix_from_boolean_arrays,
    detect_streamer_threshold,
    store_activation_matrices_by_tt_metadata,
    store_activation_matrix_metadata,
)

TASK2_STRIP_GROUP_IDS = [plane for plane in range(4) for _ in range(4)]


def strip_activation_population(df: pd.DataFrame, snapshot_label: str):
    """Project the strip mask and matching calibrated charges without modifying df."""
    if snapshot_label not in ("initial", "filtered"):
        raise ValueError(f"Unknown Task 2 snapshot: {snapshot_label}")
    filtered = snapshot_label == "filtered"
    mask_column = "pos_strip_activity" if filtered else "pre_strip_activity"
    if mask_column not in df or df[mask_column].dtype != np.uint16:
        raise ValueError(f"Task 2 requires {mask_column} as uint16")
    activity = df[mask_column].to_numpy() if filtered else reconstructible_strip_activity(df)
    suffix = "task2" if filtered else "cal"
    labels, charges, signals = [], [], []
    for bit in range(16):
        plane, strip = divmod(bit, 4)
        active = (activity & (1 << bit)) != 0
        values = df[f"p{plane + 1}_s{strip + 1}_qsum_{suffix}"].to_numpy(dtype=float)
        labels.append(f"P{plane + 1}S{strip + 1}")
        charges.append(np.where(active, values, np.nan))
        signals.append(active)
    return labels, charges, signals


def _format_activation_scalar(value: float | None) -> float | str:
    if value is None:
        return ""
    value_float = float(value)
    if not np.isfinite(value_float):
        return ""
    return round(value_float, ACTIVATION_METADATA_DECIMALS)

def _store_activation_scalar(
    activation_meta: dict[str, object],
    scalar_meta: dict[str, object],
    key: str,
    value: object,
) -> None:
    activation_meta[key] = value
    scalar_meta.pop(key, None)

def store_task2_strip_activation_snapshot(
    *,
    activation_meta: dict[str, object],
    scalar_meta: dict[str, object],
    df: pd.DataFrame,
    snapshot_label: str,
    tt_series: pd.Series,
    streamer_high_charge_factor_value: float,
) -> dict[str, object]:
    labels, charge_arrays, signal_arrays = strip_activation_population(df, snapshot_label)
    signal_matrix, signal_given_counts = compute_conditional_matrix_from_boolean_arrays(
        labels,
        signal_arrays,
    )
    store_activation_matrix_metadata(
        activation_meta,
        f"activation_strip_signal_to_signal_{snapshot_label}",
        labels,
        signal_matrix,
        signal_given_counts,
        group_ids=TASK2_STRIP_GROUP_IDS,
    )
    selected_tts, matrices_by_tt, given_counts_by_tt, event_counts_by_tt = (
        compute_conditional_matrices_by_tt(
            tt_series,
            labels,
            signal_arrays,
        )
    )
    store_activation_matrices_by_tt_metadata(
        activation_meta,
        f"activation_strip_signal_to_signal_{snapshot_label}_by_tt",
        labels,
        labels,
        selected_tts,
        matrices_by_tt,
        given_counts_by_tt,
        event_counts_by_tt,
    )

    charge_frame = pd.DataFrame(dict(zip(labels, charge_arrays)), index=df.index)
    streamer_threshold = detect_streamer_threshold(charge_frame, labels)
    threshold_key = f"streamer_threshold_selected_{snapshot_label}"
    _store_activation_scalar(
        activation_meta,
        scalar_meta,
        threshold_key,
        _format_activation_scalar(streamer_threshold),
    )

    high_charge_threshold = None
    if streamer_threshold is not None:
        high_charge_threshold = float(streamer_threshold) * float(streamer_high_charge_factor_value)
        _store_activation_scalar(
            activation_meta,
            scalar_meta,
            f"streamer_high_charge_threshold_selected_{snapshot_label}",
            _format_activation_scalar(high_charge_threshold),
        )
    else:
        _store_activation_scalar(
            activation_meta,
            scalar_meta,
            f"streamer_high_charge_threshold_selected_{snapshot_label}",
            "",
        )

    if snapshot_label == "filtered":
        _store_activation_scalar(
            activation_meta,
            scalar_meta,
            "streamer_high_charge_factor",
            _format_activation_scalar(streamer_high_charge_factor_value),
        )
        _store_activation_scalar(
            activation_meta,
            scalar_meta,
            "streamer_threshold_selected",
            activation_meta.get(threshold_key, ""),
        )
        _store_activation_scalar(
            activation_meta,
            scalar_meta,
            "streamer_high_charge_threshold_selected",
            activation_meta.get(f"streamer_high_charge_threshold_selected_{snapshot_label}", ""),
        )

    if streamer_threshold is None or high_charge_threshold is None:
        for label in labels:
            _store_activation_scalar(
                activation_meta,
                scalar_meta,
                f"streamer_rate_strip_{snapshot_label}_{label}",
                "",
            )
            if snapshot_label == "filtered":
                _store_activation_scalar(
                    activation_meta,
                    scalar_meta,
                    f"streamer_rate_strip_{label}",
                    "",
                )
        return {
            "labels": labels,
            "signal_matrix": signal_matrix,
            "streamer_matrix": np.empty((0, 0), dtype=float),
        }

    streamer_arrays = [np.isfinite(arr) & (arr > float(streamer_threshold)) for arr in charge_arrays]
    high_charge_arrays = [np.isfinite(arr) & (arr > float(high_charge_threshold)) for arr in charge_arrays]

    for label, signal_mask, streamer_mask in zip(labels, signal_arrays, streamer_arrays):
        n_signal = int(np.sum(signal_mask))
        n_streamer = int(np.sum(streamer_mask))
        rate_key = f"streamer_rate_strip_{snapshot_label}_{label}"
        _store_activation_scalar(
            activation_meta,
            scalar_meta,
            rate_key,
            _format_activation_scalar(float(n_streamer) / float(n_signal)) if n_signal > 0 else "",
        )
        if snapshot_label == "filtered":
            _store_activation_scalar(
                activation_meta,
                scalar_meta,
                f"streamer_rate_strip_{label}",
                activation_meta.get(rate_key, ""),
            )

    variant_specs = [
        ("streamer_to_streamer", streamer_arrays, streamer_arrays),
        ("streamer_to_signal", streamer_arrays, signal_arrays),
        ("streamer_to_highcharge", streamer_arrays, high_charge_arrays),
    ]
    streamer_matrix = np.empty((0, 0), dtype=float)
    for variant_name, source_arrays, target_arrays in variant_specs:
        variant_matrix, variant_given_counts = compute_conditional_matrix_from_boolean_arrays(
            labels,
            source_arrays,
            target_labels=labels,
            target_arrays=target_arrays,
        )
        if variant_name == "streamer_to_streamer":
            streamer_matrix = variant_matrix
        store_activation_matrix_metadata(
            activation_meta,
            f"activation_strip_{variant_name}_{snapshot_label}",
            labels,
            variant_matrix,
            variant_given_counts,
            target_labels=labels,
            group_ids=TASK2_STRIP_GROUP_IDS,
        )
        selected_tts, matrices_by_tt, given_counts_by_tt, event_counts_by_tt = (
            compute_conditional_matrices_by_tt(
                tt_series,
                labels,
                source_arrays,
                target_labels=labels,
                target_arrays=target_arrays,
            )
        )
        store_activation_matrices_by_tt_metadata(
            activation_meta,
            f"activation_strip_{variant_name}_{snapshot_label}_by_tt",
            labels,
            labels,
            selected_tts,
            matrices_by_tt,
            given_counts_by_tt,
            event_counts_by_tt,
        )

    return {
        "labels": labels,
        "signal_matrix": signal_matrix,
        "streamer_matrix": streamer_matrix,
    }
