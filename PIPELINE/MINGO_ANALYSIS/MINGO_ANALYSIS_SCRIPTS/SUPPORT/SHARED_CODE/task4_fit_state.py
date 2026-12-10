"""Task 4 fit lifecycle flags, independent of detector acceptance."""

import numpy as np


def track_fit_state(eligible, detached_attempted, timtrack_iterations, fit_values):
    attempted = detached_attempted | (timtrack_iterations > 0)
    if np.any(attempted & ~eligible):
        raise ValueError("A track fit was attempted without eligible plane measurements")
    successful = attempted & np.isfinite(fit_values).all(axis=1)
    return attempted, successful


def valid_fit_methods(detached_values, timtrack_values, detached_attempted,
                      timtrack_iterations, timtrack_converged):
    """Select complete solutions produced by actual current-run solver attempts.

    Values are event-by-parameter arrays. A configured method alone, stale
    finite values, or a finite unconverged iterate cannot define a solution.
    """
    detached_valid = detached_attempted & np.isfinite(detached_values).all(axis=1)
    timtrack_valid = (
        (timtrack_iterations > 0) & (timtrack_converged == 1)
        & np.isfinite(timtrack_values).all(axis=1)
    )
    return detached_valid, timtrack_valid
