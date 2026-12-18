"""Recognize only bounded scientific support failures for safe deferral."""
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from database_delivery import support_reason


def test_task2_support_reasons_are_specific():
    pedestal=("RuntimeError: No successful three-strip crosstalk centers or configured "
              "historical median for (1, 1, 'F'); cannot calibrate the charge pedestal coherently.")
    timing=("Insufficient timing support: Tsum calibration has 10 disconnected strip groups; "
            "accepted_edges=6")
    no_route=("Insufficient timing support: Tsum calibration has no complete measured itinerary; "
              "accepted_edges=34")
    assert support_reason([pedestal],1)=="insufficient_pedestal_support"
    assert support_reason([timing],76)=="disconnected_timing_graph"
    assert support_reason([no_route],76)=="disconnected_timing_graph"
    assert support_reason([timing],1) is None
    assert support_reason([pedestal,timing],76) is None
    assert support_reason(["RuntimeError: unknown pedestal error"],1) is None
