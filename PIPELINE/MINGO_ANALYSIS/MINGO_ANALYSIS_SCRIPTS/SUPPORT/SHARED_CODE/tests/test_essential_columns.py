"""Explicit publication schema and role/lifetime regression tests."""
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_columns import (
    ACTIVITY_MAP,GENERATED,INTERNAL_ACTIVITY,MEASUREMENT_COLUMNS,STRIPS,PLANES,
    TRACK_INPUT,TRACK,TRACK_QUALITY,RESIDUALS,DIAGNOSTICS,column_roles,output_columns,schema_matches,science_columns,ACTIVITY_OWNED,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_io import (
    publication_frame,read_coincidence,science_frame,validate_mask,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.raw_activation import activity_patterns

@pytest.mark.parametrize("task,normal,full",[(0,71,71),(1,71,71),(2,75,139),(3,27,155),(4,36,164)])
def test_roles_and_widths(task,normal,full):
    roles=column_roles(task)
    all_names=[name for group in roles.values() for name in group]
    assert len(all_names)==len(set(all_names))
    names=[name for key,group in roles.items() if key not in ("science","ancillary") for name in group]
    assert len(names)==len(set(names))==full
    assert len(output_columns(task))==normal
    assert len(output_columns(task,True,True))==full
    assert set(names)==set(output_columns(task,True,True))
    assert set(output_columns(task))==set(roles["core"])|set(roles["non-core"])
    assert schema_matches(output_columns(task),task)
    assert not schema_matches((*output_columns(task),"unapproved"),task)
    assert not any(key.endswith("_or") or key.startswith("tt_task") for key in names)


def test_lifetimes_and_retention():
    assert set(MEASUREMENT_COLUMNS)<=set(output_columns(1))
    assert set(MEASUREMENT_COLUMNS).isdisjoint(output_columns(2))
    assert set(STRIPS)<=set(output_columns(2))
    assert set(STRIPS).isdisjoint(output_columns(3))
    assert set(TRACK_INPUT)<=set(output_columns(4))
    assert (set(PLANES)-set(TRACK_INPUT)).isdisjoint(output_columns(3,True,True))
    assert (set(PLANES)-set(TRACK_INPUT)).isdisjoint(output_columns(4,True,True))
    assert len(ACTIVITY_MAP)==15
    for task in range(5):
        for previous in (False,True):
            for ancillary in (False,True):
                assert set(name for name in output_columns(task,previous,ancillary) if name.startswith("activity_"))==set(ACTIVITY_OWNED[task])
    assert set(TRACK)|set(TRACK_QUALITY)<=set(output_columns(4))
    assert set(RESIDUALS+DIAGNOSTICS).isdisjoint(output_columns(4,True,True))
    assert len(output_columns(4,False,True))==36
    assert len(output_columns(4,True,False))==164
    assert len(science_columns())==25 and len(science_columns(True))==28
    assert all(f"p{p}_zpos" in output_columns(2) for p in range(1,5))
    assert not any(f"z{p}" in output_columns(2) for p in range(1,5))
    assert tuple(name for name in output_columns(4) if name.startswith("track_fit_"))==("track_fit_accepted",)
    internal=[INTERNAL_ACTIVITY.get(key,key) for key in output_columns(4,True,True)]
    frame=pd.DataFrame({key:[i] for i,key in enumerate(internal)})
    for previous in (False,True):
        for ancillary in (False,True):
            result=publication_frame(frame,4,keep_previous=previous,keep_ancillary=ancillary)
            assert tuple(result.columns)==output_columns(4,previous,ancillary)
            for key in result:
                assert result[key].equals(frame[INTERNAL_ACTIVITY.get(key,key)])
    with pytest.raises(ValueError,match="Missing retained"):
        publication_frame(frame.drop(columns=list(MEASUREMENT_COLUMNS)),4,keep_previous=True)


@pytest.mark.parametrize("task,dtype,width",[(0,np.uint64,64),(1,np.uint32,32),(2,np.uint16,16),(3,np.uint8,4),(4,np.uint8,1)])
def test_single_forward_matrix_is_exact_old_mixed_rule(task,dtype,width):
    rng=np.random.default_rng(42)
    pre=rng.integers(0,1<<width,size=257,dtype=dtype)
    old=activity_patterns(pre,task)
    new=activity_patterns(pre,task,include_occupancy=False)
    assert len(new)==4-task
    for key,value in new.items():
        np.testing.assert_array_equal(value,old[key])
        assert value.dtype==old[key].dtype
        assert key not in ACTIVITY_MAP
        assert key not in output_columns(task,True,True)


def test_physical_hierarchy():
    raw=np.array([1,3,3|(3<<8),3|(3<<8)|(3<<16)|(3<<24)],dtype=np.uint64)
    matrix=activity_patterns(raw,0,include_occupancy=False)
    np.testing.assert_array_equal(matrix["activity_64bit_32bit"],[0,1,17,4369])
    np.testing.assert_array_equal(matrix["activity_64bit_16bit"],[0,0,1,17])
    np.testing.assert_array_equal(matrix["activity_64bit_4bit"],[0,0,1,3])
    np.testing.assert_array_equal(matrix["activity_64bit_1bit"],[0,0,1,1])


def test_cartesian_residual_schema_has_no_strip_specific_aliases():
    expected = tuple(f"tim_{kind}_{axis}_{plane}"
                     for kind in ("res","ext_res")
                     for axis in ("x","y","t") for plane in range(1,5))
    assert RESIDUALS == expected
    for previous in (False,True):
        for ancillary in (False,True):
            names=science_columns(ancillary)
            assert set(expected)<=set(names)
            assert set(expected).isdisjoint(output_columns(4,previous,ancillary))
            assert not any(key.startswith(("tim_res_","tim_ext_res_")) and key not in expected for key in names)


def test_local_mask_validation_and_explicit_predecessor():
    frame=pd.DataFrame({"pre_plane_activity":np.array([3],dtype=np.uint8),
                        "passes_task_3":np.array([1],dtype=np.uint8),
                        "pos_plane_activity":np.array([1],dtype=np.uint8)})
    validate_mask(frame,3)
    with pytest.raises(ValueError,match="predecessor"):
        validate_mask(frame,3,require_predecessor=True)
    frame["pos_strip_activity"]=np.array([17],dtype=np.uint16)
    validate_mask(frame,3,require_predecessor=True)
    frame["pos_strip_activity"]=np.array([1],dtype=np.uint16)
    with pytest.raises(ValueError,match="transition"):
        validate_mask(frame,3,require_predecessor=True)


def test_science_sidecar_preserves_rows_and_missing_residuals():
    frame=pd.DataFrame({"event_id":[7,12],"pos_plane_activity":np.array([3,0],dtype=np.uint8),
                        **{key:[np.nan,np.nan] for key in (*RESIDUALS,*DIAGNOSTICS)}})
    frame.loc[0,"tim_res_x_1"]=2.
    for ancillary in (False,True):
        science=science_frame(frame,keep_ancillary=ancillary)
        assert tuple(science.columns)==science_columns(ancillary)
        assert science.event_id.tolist()==[7,12]
        assert science["tim_res_x_1"].iloc[0]==2.
        assert science[list(RESIDUALS)].iloc[1].isna().all()
    frame.loc[0,"tim_res_y_4"]=0.
    with pytest.raises(ValueError,match="outside accepted"):
        science_frame(frame)
