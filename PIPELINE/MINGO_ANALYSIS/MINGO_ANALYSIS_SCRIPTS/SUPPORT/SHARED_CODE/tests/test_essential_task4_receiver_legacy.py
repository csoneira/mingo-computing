"""Historical Task 5 receiver rejection checks; not part of Step 1 release."""
import pytest
from test_essential_task4 import _check_metadata_free_task3_task4


def test_metadata_free_task3_task4_and_receiver(tmp_path,monkeypatch):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_fitted_lake import prepare_task5_fitted_input
    fitted,basename,fitted_path = _check_metadata_free_task3_task4(tmp_path,monkeypatch)
    # A superseded or malformed public compact product must never route to legacy.
    with pytest.raises(ValueError,match="Invalid compact fitted column schema"):
        prepare_task5_fitted_input(fitted.drop(columns=["p1_zpos"]),basename)
    with pytest.raises(ValueError,match="Task5 consumer migration"):
        prepare_task5_fitted_input(fitted,basename,source_path=fitted_path)
