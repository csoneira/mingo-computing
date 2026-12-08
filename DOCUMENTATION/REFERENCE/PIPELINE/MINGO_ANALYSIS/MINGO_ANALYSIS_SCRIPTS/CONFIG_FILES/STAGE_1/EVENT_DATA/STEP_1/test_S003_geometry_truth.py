"""Paired signed slowness metrics must not conflate selection or method support."""
import numpy as np
import pandas as pd
import pytest
from S003_geometry_truth import compare_tracks,CORE,C


def frame(s,accepted,planes,tim_converged):
    f=pd.DataFrame({"event_id":[1,2,3,4],"s":np.array(s)/1000,
        "track_fit_accepted":accepted,"track_fit_attempted":[True]*4,
        "pos_plane_activity":planes,"pos_strip_activity":[0x1111]*4,
        "timtrack_iterations":[1]*4,"timtrack_converged":tim_converged})
    for method in ("det_","tim_"):
        for k in CORE:
            f[method+k]=f.s if k=="s" else 0.
    return f


def test_paired_errors_exclude_selection_and_changed_method_composition():
    old=frame([4.,5.,6.,-1.],[True]*4,[15]*4,[1]*4)
    new=frame([3.,4.,5.,-2.],[True,False,True,True],[15,15,7,15],[1,1,1,0])
    report=compare_tracks(old,new,[.1,.2,.3,.4],1/C)
    assert report["lost_track_acceptance"]==1
    assert report["changed_plane_mask_events"]==1
    assert report["changed_method_support_events"]==1
    combined=report["methods"]["combined"]["matched"]
    assert combined["old_ns_per_m"]["n"]==1
    assert combined["old_error_ns_per_m"]["rms"]==pytest.approx(abs(4.-1000/C))
    assert combined["new_error_ns_per_m"]["mean"]==pytest.approx(3.-1000/C)
    assert combined["paired_delta_ns_per_m"]["mean"]==pytest.approx(-1.)
    detached=report["methods"]["det_"]
    assert detached["matched"]["old_ns_per_m"]["n"]==2
    assert detached["matched_positive_both"]["old_ns_per_m"]["n"]==1


def test_invalid_identity_and_truth_are_rejected():
    old=frame([4.]*4,[True]*4,[15]*4,[1]*4)
    new=old.copy()
    new.loc[0,"event_id"]=99
    with pytest.raises(AssertionError):
        compare_tracks(old,new,[.1]*4,1/C)
    with pytest.raises(ValueError,match="positive-z"):
        compare_tracks(old,old,[.1,.2,.3,np.pi],1/C)
