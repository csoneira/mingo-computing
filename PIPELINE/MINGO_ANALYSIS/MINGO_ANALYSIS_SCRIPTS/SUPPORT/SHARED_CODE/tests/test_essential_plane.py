"""Plane estimator and filter contract tests using explicit synthetic geometry."""
import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_plane import (
    accepted_strip_inputs,aggregate_planes,plane_positions,reference_times,plane_filter_mask,FILTER_COMPONENTS,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip import STRIP_KEYS,STRIP_COMPONENTS
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import reconstruction_input_activity
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_numerics import acquisition_event_uniform

NAMES=[f"p{p}_s{s}_{k}_cal" for p,s in STRIP_KEYS for k in STRIP_COMPONENTS]


def fixture():
    raw=np.full((3,16,4),1e12)
    raw[0,0]=[10,-2,-110,0]
    raw[0,1]=[30,2,-106,2]
    raw[0,8]=[20,0,-103,0]
    raw[1,15]=[25,0,-100,0]
    pos=np.array([0x0103,0x8000,0],dtype=np.uint16)
    frame=pd.DataFrame(raw.reshape(3,64),columns=NAMES)
    return frame,pos,reconstruction_input_activity(pos,3)


def test_aggregation_uses_accepted_strips_only():
    frame,pos,pre=fixture()
    old=frame.copy(deep=True)
    values,members=accepted_strip_inputs(frame,pos)
    assert pre.tolist()==[5,8,0]
    assert np.isnan(values[~members]).all()
    agg=aggregate_planes(values,members,pre,weighted=True)
    np.testing.assert_array_equal(agg[0,0],[40,0,-107,1.5])
    np.testing.assert_array_equal(agg[0,2],[20,0,-103,0])
    np.testing.assert_array_equal(agg[1,3],[25,0,-100,0])
    assert np.isnan(agg[2]).all()
    assert aggregate_planes(values,members,pre,weighted=False)[0,0,2]==-108
    pd.testing.assert_frame_equal(frame,old)
    with pytest.raises(ValueError,match="disagrees"):
        aggregate_planes(values,members,np.array([1,8,0],dtype=np.uint8),weighted=True)


def test_positions_and_reference_time_are_explicit_and_deterministic():
    frame,pos,pre=fixture()
    values,members=accepted_strip_inputs(frame,pos)
    agg=aggregate_planes(values,members,pre,weighted=True)
    centers=np.tile([-45.,-15.,15.,45.],(4,1))
    widths=np.full((4,4),30.)
    ids=np.array([42,100,999])
    config=dict(centers_mm=centers,widths_mm=widths,tdiff_to_x=200.,
                acquisition="mi0126317171353",event_ids=ids)
    xy=plane_positions(agg,values,members,pre,charge_weighted=True,**config)
    assert xy[0,0,0]==300 and xy[0,0,1]==-22.5
    assert xy[0,2,0]==0
    u=acquisition_event_uniform(config["acquisition"],ids)
    assert xy[0,2,1]==-45+30*(u[0,2]-.5)
    legacy=plane_positions(agg,values,members,pre,charge_weighted=False,**config)
    assert legacy[0,0,1]==-15+30*(u[0,0]-.5)
    out=reference_times(np.concatenate((agg,xy),axis=2),pre)
    assert out[0,0,2]==1 and out[0,2,2]==5 and out[1,3,2]==1
    assert np.isnan(out[2]).all()
    order=[2,0,1]
    sub=plane_positions(agg[order],values[order],members[order],pre[order],
        charge_weighted=False,**{**config,"event_ids":ids[order]})
    np.testing.assert_array_equal(sub,legacy[order])
    with pytest.raises(ValueError,match="Overlapping"):
        plane_positions(agg,values,members,pre,charge_weighted=False,
            **{**config,"widths_mm":widths*2})


def limits():
    own={"qsum":[0,100],"qdif":[-2,2],"tsum":[-15,10],"tdif":[-2,2],"ypos":[-200,200]}
    diff=dict(zip(FILTER_COMPONENTS,[100,2,1,2,200]))
    return dict(self_bounds=own,pair_mean_bounds=own,pair_abs_differences=diff)


def test_local_mask_preserves_zeros_and_minimum_cover():
    values=np.full((4,4,6),np.nan)
    # Plane 1 is the center of the failing timing star.
    values[0,:3]=[[20,0,1,0,0,0],[20,0,5,0,0,0],[20,0,5,0,0,0]]
    # Plane 1 is a mandatory self offender, not a row-level rejection.
    values[1,:2]=[[20,3,1,0,0,0],[20,0,1,0,0,0]]
    values[2,:2]=[[20,0,1,0,np.inf,0],[20,0,1,0,0,0]]
    pre=np.array([7,3,3,0],dtype=np.uint8)
    old=values.copy()
    cond=plane_filter_mask(values,pre,**limits())
    assert cond.dtype==np.uint8
    assert cond.tolist()==[14,14,14,15]
    assert (pre&cond).tolist()==[6,2,2,0]
    np.testing.assert_array_equal(values,old)


def test_empty_and_invalid_support():
    frame,pos,pre=fixture()
    values,members=accepted_strip_inputs(frame.iloc[:0],pos[:0])
    assert aggregate_planes(values,members,pre[:0],weighted=True).shape==(0,4,4)
    assert plane_filter_mask(np.empty((0,4,6)),pre[:0],**limits()).shape==(0,)
    with pytest.raises(ValueError,match="outside"):
        plane_filter_mask(np.zeros((1,4,6)),np.array([16],dtype=np.uint8),**limits())
    frame.loc[0,NAMES[0]]=np.nan
    with pytest.raises(ValueError,match="Invalid accepted"):
        accepted_strip_inputs(frame,pos)
