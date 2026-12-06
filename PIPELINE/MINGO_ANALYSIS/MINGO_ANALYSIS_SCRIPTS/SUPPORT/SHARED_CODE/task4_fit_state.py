"""Task 4 fit lifecycle flags, independent of detector acceptance."""

import numpy as np


def track_fit_state(eligible, detached_attempted, timtrack_iterations, fit_values):
    attempted = detached_attempted | (timtrack_iterations > 0)
    if np.any(attempted & ~eligible):
        raise ValueError("A track fit was attempted without eligible plane measurements")
    successful = attempted & np.isfinite(fit_values).all(axis=1)
    return attempted, successful
