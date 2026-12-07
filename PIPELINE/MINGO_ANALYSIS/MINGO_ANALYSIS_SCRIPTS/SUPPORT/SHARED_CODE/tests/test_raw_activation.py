"""Independent truth tables for unfiltered raw activity."""
import numpy as np
import pandas as pd
import pytest
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.raw_activation import (
    RAW_ACTIVATION_COLUMNS, raw_activation_patterns, raw_activation_summary,
    validate_raw_activation, local_filter_impact,
)


def test_every_strip_all_sixteen_measurement_combinations():
    # Physical bit order is Q/T interleaved, all four F channels then B.
    raw, expected = [], []
    for plane in range(4):
        for strip in range(4):
            f = plane * 8 + strip
            b = f + 4
            for code in range(16):
                value = ((code & 3) << (2*f)) | (((code >> 2) & 3) << (2*b))
                raw.append(value)
                ca = (int((code & 3) == 3) << f) | (int((code >> 2) == 3) << b)
                co = (int(bool(code & 3)) << f) | (int(bool(code & 12)) << b)
                sa = int(code == 15) << (plane*4+strip)
                so = int(code != 0) << (plane*4+strip)
                expected.append((ca, co, sa, so, int(code == 15) << plane, int(code != 0) << plane, 0))
    result = raw_activation_patterns(np.array(raw, dtype=np.uint64))
    for j, (name, dtype) in enumerate(zip(RAW_ACTIVATION_COLUMNS, (np.uint32, np.uint32, np.uint16, np.uint16, np.uint8, np.uint8, np.uint8))):
        np.testing.assert_array_equal(result[name], np.array(expected, dtype=np.uint64)[:, j])
        assert result[name].dtype == dtype
    summary = raw_activation_summary(pd.DataFrame({"pre_column_activity": np.array(raw, dtype=np.uint64), **result}))
    assert summary["raw_strip_measurement_combination_counts"] == [[241] + [1]*15]*16


def test_all_plane_combinations_and_full_plane_readout():
    raw = np.array([sum(0xFFFF << (16*p) for p in range(4) if code & (1 << p))
                    for code in range(16)], dtype=np.uint64)
    patterns = raw_activation_patterns(raw)
    for name in RAW_ACTIVATION_COLUMNS[-3:]:
        assert patterns[name].tolist() == list(range(16))
    frame = pd.DataFrame({"pre_column_activity": raw, **patterns})
    validate_raw_activation(frame)
    summary = raw_activation_summary(frame)
    for name in RAW_ACTIVATION_COLUMNS[-3:]:
        assert summary[name]["plane_combination_counts"] == [1]*16
    # Remove one measurement from the full first plane: plane still has complete strips.
    partial = raw_activation_patterns(np.array([0xFFFE], dtype=np.uint64))
    assert partial["raw_plane_activity_and_and_or"].tolist() == [1]
    assert partial["raw_plane_activity_and_and_and"].tolist() == [0]
    frame.loc[1, "raw_strip_activity_and_and"] = np.uint16(0)
    with pytest.raises(ValueError, match="inconsistent raw activation"):
        validate_raw_activation(frame)


def test_empty_and_filter_independence():
    raw = np.array([0x303, 1 << 63], dtype=np.uint64)
    pos = np.array([0x301, 0], dtype=np.uint64)
    patterns = raw_activation_patterns(raw)
    frame = pd.DataFrame({"pre_column_activity": raw, "pos_column_activity": pos, **patterns})
    validate_raw_activation(frame)
    assert frame["raw_strip_activity_and_and"].tolist() == [1, 0]
    assert frame["raw_plane_activity_or_or_or"].tolist() == [1, 8]
    impact = local_filter_impact(raw, pos, 64)
    assert impact["input_bits"] == 5
    assert impact["accepted_bits"] == 3
    assert impact["rejected_bits"] == 2
    assert impact["events_with_rejection"] == 2
    assert impact["rejected_bits_by_component"][1] == 1
    assert impact["rejected_bits_by_component"][63] == 1
    empty = frame.iloc[:0]
    validate_raw_activation(empty)
    summary = raw_activation_summary(empty)
    assert summary["raw_plane_activity_and_and_or"]["plane_combination_counts"] == [0]*16
    assert summary["raw_strip_measurement_combination_counts"] == [[0]*16]*16
