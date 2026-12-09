"""Transverse strip geometry shared by essential reconstruction stages.

Plane and strip indices follow Task 3 and the digital twin, not the
historical Task 2 three-wide layout. Dimensions are millimetres.
"""
from pathlib import Path

import numpy as np
import yaml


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


PHYSICS_CONFIG=Path(__file__).resolve().parents[2]/"SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/config_physics.yaml"
Z_COLUMNS=tuple(f"p{p}_zpos" for p in range(1,5))


def load_physics(path=PHYSICS_CONFIG):
    """Common configured physical constants; no acquisition or report lookup."""
    cfg=yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    keys=("speed_of_light_mm_per_ns","strip_signal_velocity_fraction_of_c",
          "strip_length_mm","narrow_strip_width_mm","wide_strip_width_mm","interstrip_gap_mm")
    if not isinstance(cfg,dict) or set(cfg)!=set(keys):
        raise ValueError("Require the six common physical parameters")
    if any(type(cfg[key]) not in (int,float) or not np.isfinite(cfg[key]) for key in keys):
        raise ValueError("Non-numeric or nonfinite physical parameter")
    c=float(cfg["speed_of_light_mm_per_ns"])
    beta=float(cfg["strip_signal_velocity_fraction_of_c"])
    length=float(cfg["strip_length_mm"])
    if c<=0 or not 0<beta<=1 or length<=0:
        raise ValueError("Invalid propagation or strip-length constants")
    centers,widths=transverse_strip_geometry(narrow_mm=cfg["narrow_strip_width_mm"],
        wide_mm=cfg["wide_strip_width_mm"],gap_mm=cfg["interstrip_gap_mm"])
    return {"y_mm":centers.tolist(),"widths_mm":widths.tolist(),"c_mm_ns":c,
            "tdiff_to_x":beta*c,"strip_length_mm":length}


def normalized_z(values):
    z=np.asarray(values,dtype=float)
    if z.shape!=(4,) or not np.isfinite(z).all() or z[0]!=0 or not np.all(np.diff(z)>0):
        raise ValueError("Require four finite increasing z coordinates, p1_zpos=0 mm")
    return z


def geometry_from_rows(frame,physics):
    """Read ordinary z columns; require one homogeneous acquisition geometry."""
    if len(frame)==0 or any(k not in frame or frame[k].dtype!=np.float64 for k in Z_COLUMNS):
        raise ValueError("Require nonempty float64 p1_zpos,p2_zpos,p3_zpos,p4_zpos columns")
    positions=frame[list(Z_COLUMNS)].to_numpy()
    z=normalized_z(positions[0])
    if not np.all(positions==z):
        raise ValueError("Mixed or invalid acquisition geometry in z columns")
    return {**physics,"z_mm":z.tolist()}
