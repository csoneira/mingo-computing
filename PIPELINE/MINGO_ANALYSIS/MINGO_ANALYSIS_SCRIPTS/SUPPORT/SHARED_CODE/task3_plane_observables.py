"""Task 3 aggregation of accepted strip charge and timing measurements."""

import numpy as np

from .reconstruction_numerics import aggregate_strip_times


def aggregate_plane_observables(t_sums, t_difs, q_sums, q_difs, active_mask, *, weighted):
    """Return Tsum, Tdif, Qsum and Qdif per event for one plane."""
    n_active = active_mask.sum(axis=1)
    bad_strip = active_mask.astype(bool) & (
        ~np.isfinite(t_sums) | ~np.isfinite(t_difs)
        | ~np.isfinite(q_sums) | ~np.isfinite(q_difs)
    )
    invalid_plane = bad_strip.any(axis=1)
    t_sum_final = aggregate_strip_times(t_sums, q_sums, active_mask,
                                        weighted=weighted)
    t_dif_final = aggregate_strip_times(t_difs, q_sums, active_mask,
                                        weighted=weighted)
    q_sum_final = np.where(active_mask, q_sums, 0.0).sum(axis=1)
    q_dif_final = np.where(active_mask, q_difs, 0.0).sum(axis=1)

    t_sum_final[n_active == 0] = 0
    t_dif_final[n_active == 0] = 0
    q_sum_final[n_active == 0] = 0
    q_dif_final[n_active == 0] = 0
    t_sum_final[invalid_plane] = np.nan
    t_dif_final[invalid_plane] = np.nan
    return t_sum_final, t_dif_final, q_sum_final, q_dif_final


def reconstruct_plane_y(q_sums, active_mask, centers, widths, uniform, *, charge_weighted):
    """Reconstruct transverse Y from accepted strip charges and geometry.

    The weighted method uses a charge centroid for multi-strip hits and the
    supplied deterministic uniform variate for single-strip hits. The legacy
    method uses the highest-charge strip (first index on ties). Inputs are
    event-by-strip arrays and one uniform variate per event; no RNG is used.
    """
    q_active = np.where(active_mask, q_sums, 0.0)
    total_charge = q_active.sum(axis=1)
    if charge_weighted:
        active_counts = active_mask.sum(axis=1)
        total_charge_safe = np.where(total_charge == 0, 1, total_charge)
        y_position = (q_active * centers).sum(axis=1) / total_charge_safe
        y_position[active_counts == 0] = 0
        selected = active_counts == 1
        if np.any(selected):
            rows = np.where(selected)[0]
            cols = active_mask[selected].argmax(axis=1)
            y_position[rows] = centers[cols] + widths[cols] * (uniform[rows] - .5)
    else:
        max_strip_idx = q_active.argmax(axis=1)
        y_position = np.zeros(len(q_sums), dtype=float)
        selected = total_charge > 0
        if np.any(selected):
            rows = np.where(selected)[0]
            cols = max_strip_idx[selected]
            y_position[rows] = centers[cols] + widths[cols] * (uniform[rows] - .5)
    return y_position
