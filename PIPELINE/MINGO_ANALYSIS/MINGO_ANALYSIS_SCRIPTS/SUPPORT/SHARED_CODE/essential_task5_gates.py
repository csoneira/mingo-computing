"""Default Task 5 gate bits for compact, task-partitioned Step 1 products.

Gates are independent selections, not a reconstruction filter. No charge-
based occupancy inference, track acceptance substitution, or legacy fallback.
"""
import numpy as np
import pandas as pd

from .essential_columns import IDENTITY, ACTIVITY_OWNED, INTERNAL_ACTIVITY, Z
from .essential_io import validate_mask
from .essential_reconstruction import reconstruction_input_activity
from .reconstruction_activity import planes_from_strips, strips_in_accepted_planes
from .reconstruction_artifact import require_event_ids


GATE_NAMES=("all_events","at_most_1_strip_per_plane","at_most_2_adjacent_strips_per_plane",
            "at_most_3_adjacent_strips_per_plane","at_most_4_adjacent_strips_per_plane",
            "any_plane_has_nonadjacent_strips")


def topology_inputs(strips,planes,events):
    """Derive temporary legacy-expression inputs from exact detector POS."""
    strips,planes,events=map(np.asarray,(strips,planes,events))
    if (strips.ndim!=1 or strips.shape!=planes.shape or strips.shape!=events.shape
            or strips.dtype!=np.uint16 or planes.dtype!=np.uint8 or events.dtype!=np.uint8
            or np.any(planes>15) or np.any(events>1)):
        raise ValueError("Invalid Task 5 activity arrays")
    effective=strips_in_accepted_planes(strips,planes)
    if not np.array_equal(planes_from_strips(effective),planes):
        raise ValueError("Accepted plane without accepted strip")
    if np.any((events!=0)&(planes==0)):
        raise ValueError("Accepted detector event without accepted plane")
    active=((effective[:,None]>>np.arange(16,dtype=np.uint16))&1).astype(bool).reshape(-1,4,4)
    counts=active.sum(axis=2)
    index=np.arange(4)[None,None,:]
    first=np.where(active,index,4).min(axis=2)
    last=np.where(active,index,-1).max(axis=2)
    adjacent=(counts<=1)|((last-first+1)==counts)
    return pd.DataFrame({"pos_event_activity":events,
                         "task5_gate_max_strips_per_plane":counts.max(axis=1),
                         "task5_gate_all_planes_adjacent":adjacent.all(axis=1),
                         "task5_gate_any_plane_nonadjacent":((counts>=2)&~adjacent).any(axis=1)})


def default_gate_mask(strips,planes,events):
    """Exactly the six independent gates in config_gates_task_5.yaml, v1."""
    inputs=topology_inputs(strips,planes,events)
    maximum=inputs.task5_gate_max_strips_per_plane.to_numpy()
    adjacent=inputs.task5_gate_all_planes_adjacent.to_numpy()
    valid=(inputs.pos_event_activity.to_numpy()==1)&(maximum>0)
    mask=np.ones(len(inputs),dtype=np.uint64)
    for bit,condition in enumerate((valid&(maximum<=1),
            valid&adjacent&(maximum<=2),valid&adjacent&(maximum<=3),
            valid&adjacent,valid&inputs.task5_gate_any_plane_nonadjacent.to_numpy()),1):
        mask[condition]|=np.uint64(1<<bit)
    return mask


def _align(reference,other):
    ids=require_event_ids(reference,source="Task 5 fitted")
    other_ids=require_event_ids(other,source="Task 5 companion")
    if len(ids)!=len(other_ids) or not pd.Index(ids).isin(other_ids).all():
        raise ValueError("Task 5 event population mismatch")
    aligned=other.set_index("event_id",drop=False).loc[ids].reset_index(drop=True)
    for name in (*IDENTITY,*Z):
        if not reference[name].reset_index(drop=True).equals(aligned[name]):
            raise ValueError(f"Task 5 companion identity/geometry mismatch: {name}")
    return aligned


def gate_product(calibrated,listed,fitted):
    """Return only acquisition identity and six-bit membership; preserve all rows."""
    for task,frame in ((2,calibrated),(3,listed),(4,fitted)):
        if not frame.columns.is_unique or not set((*IDENTITY,*Z,*ACTIVITY_OWNED[task])).issubset(frame.columns):
            raise ValueError(f"Missing Task {task} gate inputs")
        if not frame.acquisition_type.eq(1).all():
            raise ValueError("Require coincidence population")
        require_event_ids(frame,source=f"Task {task}")
        validate_mask(frame.rename(columns=INTERNAL_ACTIVITY),task)
    a=_align(fitted,calibrated)
    b=_align(fitted,listed)
    strips=a.activity_16bit_pos.to_numpy()
    planes=b.activity_4bit_pos.to_numpy()
    events=fitted.activity_1bit_pos.to_numpy()
    if not np.array_equal(reconstruction_input_activity(strips,3),b.activity_4bit_pre.to_numpy()):
        raise ValueError("Task 2 POS to Task 3 PRE mismatch")
    if not np.array_equal(reconstruction_input_activity(planes,4),fitted.activity_1bit_pre.to_numpy()):
        raise ValueError("Task 3 POS to Task 4 PRE mismatch")
    result=fitted.loc[:,list(IDENTITY)].copy()
    result["gate_mask"]=default_gate_mask(strips,planes,events)
    result.attrs={}
    return result
