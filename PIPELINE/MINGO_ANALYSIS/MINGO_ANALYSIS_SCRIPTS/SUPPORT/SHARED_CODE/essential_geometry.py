"""Transverse strip geometry shared by essential reconstruction stages.

Plane and strip indices follow Task 3 and the digital twin, not the
historical Task 2 three-wide layout. Dimensions are millimetres.
"""
import numpy as np


DIGITAL_TWIN_INTERSTRIP_GAP_MM = 1.0


def transverse_strip_geometry(*, narrow_mm, wide_mm, gap_mm):
    """Return (centers, conductor widths), each indexed [plane, strip].

    Center the full readout span, including the three interstrip gaps.
    P1/P3 have the wide strip last, P2/P4 have it first.
    The gap is explicit: zero reproduces the legacy Task 3 convention.
    """
    narrow, wide, gap = map(float, (narrow_mm, wide_mm, gap_mm))
    if not np.isfinite([narrow, wide, gap]).all() or not 0 < narrow < wide or gap < 0:
        raise ValueError("Invalid transverse strip geometry")
    odd = np.array([narrow, narrow, narrow, wide])
    widths = np.stack((odd, odd[::-1], odd, odd[::-1]))
    span = widths.sum(axis=1, keepdims=True) + 3 * gap
    centers = np.cumsum(widths, axis=1) - widths / 2
    centers += np.arange(4) * gap - span / 2
    return centers, widths
