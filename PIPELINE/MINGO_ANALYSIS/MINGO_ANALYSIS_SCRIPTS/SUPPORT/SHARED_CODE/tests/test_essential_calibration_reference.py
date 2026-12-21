"""Bounded historical calibration selection for sparse task populations."""
import json

import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_calibration_reference import (
    CalibrationReferenceUnavailable,nearest_make_record)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.COIN_TRIGGER.TASK_2.script_2_clean_to_cal import known_support_failure


TARGET="mi0425063060048"
NEXT="mi0425064034008"
LATER="mi0425065000147"
GEOMETRY={"z_mm":[0.0,51.0,215.0,405.0]}


def record(directory,name,*,configuration="1",mode="make"):
    path=directory/f"calibration_{name}.json"
    path.write_text(json.dumps({"station":"4","configuration":configuration,"geometry":GEOMETRY,
                                "outside_domain_mode":"clip","mode":mode,"acquisitions":[name]}))
    return path


def test_nearest_compatible_original_fit_is_bounded(tmp_path):
    near=record(tmp_path,NEXT)
    record(tmp_path,LATER)
    assert nearest_make_record(tmp_path,TARGET,"4","1",GEOMETRY,"clip",48)==near
    with pytest.raises(CalibrationReferenceUnavailable):
        nearest_make_record(tmp_path,TARGET,"4","1",GEOMETRY,"clip",12)
    near.write_text(near.read_text().replace('"make"','"file"'))
    with pytest.raises(CalibrationReferenceUnavailable):
        nearest_make_record(tmp_path,TARGET,"4","1",GEOMETRY,"clip",24)
    with pytest.raises(CalibrationReferenceUnavailable):
        nearest_make_record(tmp_path,TARGET,"4","3",GEOMETRY,"clip",48)


def test_fallback_is_limited_to_known_fit_support_failures():
    assert known_support_failure(ValueError("Empty main Task 2 calibration support; no fallback authorized"))=="empty_calibration_support"
    assert known_support_failure(RuntimeError("No successful three-strip crosstalk centers or configured historical median for (1, 1, 'F'); cannot calibrate the charge pedestal coherently."))=="insufficient_pedestal_support"
    assert known_support_failure(RuntimeError("unrelated numerical failure")) is None
