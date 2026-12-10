"""Exact default-gate expressions and compact product alignment."""
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
import yaml

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task5_gates import default_gate_mask,gate_product,topology_inputs,GATE_NAMES
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_columns import Z
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import planes_from_strips

CONFIG=next(p for p in Path(__file__).resolve().parents if p.name=="MINGO_ANALYSIS_SCRIPTS")/"SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_2/TASK_5/config_gates_task_5.yaml"


def test_exhaustive_strip_patterns_match_yaml():
    # Independent reference: explicitly enumerate each active strip and test
    # contiguous index lists, rather than reuse the production adjacency code.
    strips=np.arange(65536,dtype=np.uint16)
    planes=planes_from_strips(strips)
    events=(planes!=0).astype(np.uint8)
    counts=[]
    contiguous=[]
    for mask in strips:
        active=[[j for j in range(4) if int(mask)&(1<<(4*p+j))] for p in range(4)]
        counts.append(max(map(len,active)))
        contiguous.append(all(not a or a==list(range(a[0],a[-1]+1)) for a in active))
    reference=pd.DataFrame({"event_id":np.arange(len(strips)),"pos_event_activity":events,
        "task5_gate_max_strips_per_plane":counts,"task5_gate_all_planes_adjacent":contiguous,
        "task5_gate_any_plane_nonadjacent":np.logical_not(contiguous)})
    gates=yaml.safe_load(CONFIG.read_text())["gates"]
    assert tuple(gates)==GATE_NAMES
    expected=np.zeros(len(strips),dtype=np.uint64)
    for definition in gates.values():
        selected=reference.eval(definition["expression"],engine="python").to_numpy()
        expected[selected]|=np.uint64(1<<definition["bit"])
    np.testing.assert_array_equal(default_gate_mask(strips,planes,events),expected)
    np.testing.assert_array_equal(default_gate_mask(strips,planes,np.zeros_like(events)),1)


def fixture():
    # Two events, second plane rejected for first; second detector event rejected.
    identity=pd.DataFrame({"event_id":[8,2],"datetime":pd.to_datetime(["2026-01-01","2026-01-02"]),
        "acquisition_type":[1,1],"param_hash":["",""],**{z:[float(i*100)]*2 for i,z in enumerate(Z)}})
    frames=[]
    for width,dtype,pre,condition in ((16,np.uint16,[0x51,3],[0xffff,0xffff]),
                  (4,np.uint8,[3,1],[1,15]),(1,np.uint8,[1,1],[1,0])):
        frame=identity.copy()
        p,c=np.array(pre,dtype=dtype),np.array(condition,dtype=dtype)
        for key,value in (("pre",p),("filter",c),("pos",p&c)):
            frame[f"activity_{width}bit_{key}"]=value
        frames.append(frame)
    return frames


def test_gate_product_alignment_and_rejected_plane():
    a,b,c=fixture()
    out=gate_product(a.iloc[::-1],b.iloc[::-1],c)
    assert out.event_id.tolist()==[8,2]
    assert out.gate_mask.tolist()==[31,1]
    assert out.gate_mask.dtype==np.uint64
    assert len(out.columns)==5


@pytest.mark.parametrize("defect,message",[
    ("identity","identity/geometry mismatch: param_hash"),
    ("geometry","identity/geometry mismatch: p1_zpos"),
    ("population","event population mismatch"),
    ("duplicate","duplicate event_id"),
    ("local_mask","Task 3 activity transition mismatch"),
    ("strip_plane_transition","Task 2 POS to Task 3 PRE mismatch"),
    ("plane_detector_transition","Task 3 POS to Task 4 PRE mismatch"),
])
def test_bad_companion_refused(defect,message):
    a,b,c=fixture()
    if defect=="identity":
        a.loc[0,"param_hash"]="wrong"
    elif defect=="geometry":
        a.loc[0,Z[0]]=99.
    elif defect=="population":
        a.loc[0,"event_id"]=99
    elif defect=="duplicate":
        a.loc[0,"event_id"]=a.loc[1,"event_id"]
    elif defect=="local_mask":
        b.loc[0,"activity_4bit_pos"]=np.uint8(3)
    elif defect=="strip_plane_transition":
        # Local PRE & FILTER = POS remains valid, predecessor link fails.
        b.loc[0,"activity_4bit_pre"]=np.uint8(1)
    else:
        # Keep detector's local relation valid but violate plane POS -> PRE.
        c.loc[0,"activity_1bit_pre"]=np.uint8(0)
        c.loc[0,"activity_1bit_pos"]=np.uint8(0)
    with pytest.raises(ValueError,match=message):
        gate_product(a,b,c)


def test_nonadjacent_effective_support_and_detector_rejection():
    strips=np.array([5,5,0x51,0x51],dtype=np.uint16)
    planes=np.array([1,1,1,3],dtype=np.uint8)
    events=np.array([1,0,1,1],dtype=np.uint8)
    # A gap within an accepted plane sets only all_events and bit 5.
    # Rejecting that plane removes its gap; rejecting the detector leaves bit 0.
    np.testing.assert_array_equal(default_gate_mask(strips,planes,events),[33,1,31,33])


def test_empty_and_unsupported_plane():
    assert not len(default_gate_mask(np.array([],dtype=np.uint16),np.array([],dtype=np.uint8),np.array([],dtype=np.uint8)))
    with pytest.raises(ValueError,match="without accepted strip"):
        topology_inputs(np.array([1],dtype=np.uint16),np.array([2],dtype=np.uint8),np.array([1],dtype=np.uint8))
