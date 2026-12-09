"""Scientific support, pattern grouping and isolated matrix rendering."""
import numpy as np
import pandas as pd
import pytest

from . import plot_common as common
from .completed import CompletedAcquisition,IDENTITY
from .test_ancillary import _root,_fixture,_hashes,A


def test_zero_is_valid_and_pairwise_finite():
    x,y,r=common.pair_summary([0.,1.,2.,np.nan,4.],[0.,2.,4.,5.,np.nan])
    np.testing.assert_array_equal(x,[0.,1.,2.])
    np.testing.assert_array_equal(y,[0.,2.,4.])
    assert r==pytest.approx(1.)
    assert np.isnan(common.pair_summary([0.,0.,0.],[1.,2.,3.])[2])
    assert np.isnan(common.pair_summary([0.,1.],[0.,1.])[2])


def test_actual_matrix_zero_missing_and_constant(tmp_path):
    data=np.array([[0.,0.,3.],[1.,2.,3.],[2.,4.,3.],[np.nan,5.,3.]])
    limits=common.matrix_limits(data)
    assert limits[0][0]<0 and limits[0][1]>2
    assert limits[2][0]<3<limits[2][1]
    stats=common.hexbin_matrix(data,("X","Y","Z"),limits,"Synthetic matrix",tmp_path,"matrix.png")
    assert len(stats)==6
    row=next(row for row in stats if row["x"]=="X" and row["y"]=="Y")
    assert row["n"]==3 and row["pearson_r"]==pytest.approx(1.)
    assert (tmp_path/"matrix.png").read_bytes()[:8]==b"\x89PNG\r\n\x1a\n"
    with pytest.raises(ValueError,match="Infinite"):
        common.matrix_limits([[np.inf,0.]])


def test_pattern_order_support_and_no_cross_element_pairs(tmp_path,monkeypatch):
    # P1 and P2 hits in first event; P2 alone in second.
    frame=pd.DataFrame({"p1_q":[0.,999.],"p1_t":[1.,999.],
                        "p2_q":[2.,3.],"p2_t":[4.,5.]})
    support=np.array([[True,True],[False,True]])
    topology=np.array([3,2],dtype=np.uint8)
    calls={}
    def capture(values,labels,limits,title,output,name):
        calls[name]=(values.copy(),limits)
        return [{"x":labels[0],"y":labels[1],"n":len(values),"pearson_r":np.nan}]
    monkeypatch.setattr(common,"hexbin_matrix",capture)
    common.element_correlations(frame,("p1","p2"),("q","t"),("Q","T"),
                                support,topology,tmp_path,"fixture",element_patterns=True)
    np.testing.assert_array_equal(calls["pattern_1100.png"][0],[[0.,1.],[2.,4.]])
    np.testing.assert_array_equal(calls["pattern_0100.png"][0],[[3.,5.]])
    np.testing.assert_array_equal(calls["pattern_1100_p1.png"][0],[[0.,1.]])
    assert "pattern_0100_p1.png" not in calls
    assert all(limits==calls["element_p1.png"][1] for _,limits in calls.values())
    counts=pd.read_csv(tmp_path/"correlations/pattern_counts.csv",dtype={"pattern":str})
    assert len(counts)==16 and counts.accepted_hits.sum()==3
    assert counts.events.sum()==2


def test_track_topology_join_is_narrow_and_checks_transition(tmp_path,monkeypatch):
    root=_root(tmp_path)
    paths=_fixture(root)
    before=_hashes(paths)
    view=CompletedAcquisition(root,A,task=4)
    cols=(*IDENTITY,"activity_1bit_pre","activity_1bit_filter","activity_1bit_pos","track_fit_accepted")
    fitted=view.read("fitted",cols)
    original=pd.read_parquet
    def traced(path,**kwargs):
        assert path==view.paths["listed"]
        assert set(kwargs["columns"])==set(IDENTITY)|{"activity_4bit_pre","activity_4bit_filter","activity_4bit_pos"}
        return original(path,**kwargs).iloc[::-1]
    monkeypatch.setattr(pd,"read_parquet",traced)
    np.testing.assert_array_equal(view.track_plane_topology(fitted),[15,0])
    with pytest.raises(ValueError,match="outside diagnostic task scope"):
        view.read("listed",("p1_xpos",))
    with pytest.raises(ValueError,match="Task4 diagnostic scope"):
        CompletedAcquisition(root,A,task=3).track_plane_topology(fitted)
    bad=fitted.copy()
    bad.loc[0,"activity_1bit_pre"]=0
    bad.loc[0,"activity_1bit_pos"]=0
    with pytest.raises(ValueError,match="POS to Task4 PRE"):
        view.track_plane_topology(bad)
    assert _hashes(paths)==before


def test_track_pattern_matrix_uses_accepted_events_only(tmp_path,monkeypatch):
    frame=pd.DataFrame({"x":[0.,1.,100.,-1.],"y":[0.,2.,100.,-2.]})
    accepted=np.array([True,True,False,True])
    topology=np.array([3,3,3,15],dtype=np.uint8)
    samples={}
    def capture(values,labels,limits,title,output,name):
        samples[name]=values.copy()
        return []
    monkeypatch.setattr(common,"hexbin_matrix",capture)
    common.track_correlations(frame,accepted,("X","Y"),("x","y"),tmp_path,"fixture",topology)
    np.testing.assert_array_equal(samples["tracks_all.png"],[[0.,0.],[1.,2.],[-1.,-2.]])
    np.testing.assert_array_equal(samples["pattern_1100.png"],[[0.,0.],[1.,2.]])
    np.testing.assert_array_equal(samples["pattern_1111.png"],[[-1.,-2.]])
