"""Explicit publication schema and role/lifetime regression tests."""
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_columns import (
    ACTIVITY_MAP,GENERATED,INTERNAL_ACTIVITY,MEASUREMENT_COLUMNS,STRIPS,PLANES,
    TRACK_INPUT,TRACK,RESIDUALS,DIAGNOSTICS,column_roles,output_columns,schema_matches,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_io import (
    publication_frame,read_coincidence,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.raw_activation import activity_patterns

@pytest.mark.parametrize("task,normal,full",[(0,75,75),(1,81,81),(2,90,154),(3,46,174),(4,80,211)])
def test_roles_and_widths(task,normal,full):
    roles=column_roles(task)
    names=[name for group in roles.values() for name in group]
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
    assert len(ACTIVITY_MAP)==25
    assert set(ACTIVITY_MAP.values())<=set(output_columns(4))
    assert set(TRACK)|set(RESIDUALS)<=set(output_columns(4))
    assert set(DIAGNOSTICS).isdisjoint(output_columns(4))
    assert len(output_columns(4,False,True))==83
    assert len(output_columns(4,True,False))==208
    assert set(column_roles(4))=={"core","non-core","pre-core","ancillary"}
    assert tuple(name for name in output_columns(4) if name.startswith("track_fit_"))==("track_fit_accepted",)
    assert all(f"p{p}_zpos" in output_columns(2) for p in range(1,5))
    assert not any(f"z{p}" in output_columns(2) for p in range(1,5))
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
        assert "_pre_to_" in ACTIVITY_MAP[key]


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
            names=output_columns(4,previous,ancillary)
            assert set(expected)<=set(names)
            assert not any(key.startswith(("tim_res_","tim_ext_res_")) and key not in expected for key in names)
