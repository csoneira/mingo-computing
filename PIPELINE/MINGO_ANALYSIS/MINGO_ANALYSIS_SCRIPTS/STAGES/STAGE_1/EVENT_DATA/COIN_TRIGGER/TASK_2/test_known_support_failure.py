"""Known sparse T-dif fit failures may use an explicit original reference."""

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.COIN_TRIGGER.TASK_2.script_2_clean_to_cal import known_support_failure


def test_missing_make_tdif_offsets_are_known_support_failure():
    message=("T_dif calibration (mode=make) has unavailable offsets for P1s1, P4s4; "
             "refusing to apply or publish unmeasured zero offsets.")
    assert known_support_failure(ValueError(message))=="insufficient_tdif_support"
    assert known_support_failure(ValueError(message.replace("mode=make","mode=file"))) is None
    assert known_support_failure(ValueError(message+" unrelated")) is None
