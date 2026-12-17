"""Exposure-normalized scientific histogram rates, without selecting populations."""
import math
import numpy as np

NORMALIZATION = "rate_density_v1"


def normalize_histogram(histogram, exposure_seconds, unit):
    """Preserve exact counts; normalize by exposure and physical bin width.

    None exposure means unavailable, never a shape-only probability fallback.
    """
    h = dict(histogram)
    counts = np.asarray(h["counts"], dtype=float)
    if counts.ndim != 1 or not np.isfinite(counts).all() or np.any(counts < 0):
        raise ValueError("Invalid histogram counts")
    if np.any(counts != np.floor(counts)) or counts.sum() != h["n_valid"]:
        raise ValueError("Histogram count conservation failed")
    discrete = h["kind"] == "discrete"
    if discrete:
        if len(h["categories"]) != len(counts):
            raise ValueError("Invalid histogram categories")
        widths = np.array([], dtype=float)
    else:
        edges = np.asarray(h["edges"], dtype=float)
        if edges.ndim != 1 or not np.isfinite(edges).all():
            raise ValueError("Invalid histogram edges")
        widths = np.diff(edges)
        if len(widths) != len(counts) or np.any(~np.isfinite(widths)) or np.any(widths <= 0):
            raise ValueError("Invalid histogram bin widths")
    h.update(normalization=NORMALIZATION, bin_widths=widths.tolist(),
             ordinate_unit="Hz/category" if discrete else "Hz/"+unit,
             rate_density=None, category_rate_hz=None, selected_rate_hz=None)
    if exposure_seconds is None:
        return h
    if isinstance(exposure_seconds, bool) or not math.isfinite(exposure_seconds) or exposure_seconds <= 0:
        raise ValueError("Require finite positive exposure")
    rates = counts/exposure_seconds
    h["selected_rate_hz"] = float(counts.sum()/exposure_seconds)
    if discrete:
        h["category_rate_hz"] = rates.tolist()
    else:
        density = rates/widths
        if not np.isfinite(density).all():
            raise ValueError("Nonfinite rate density")
        h["rate_density"] = density.tolist()
    return h
