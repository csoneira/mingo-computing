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
