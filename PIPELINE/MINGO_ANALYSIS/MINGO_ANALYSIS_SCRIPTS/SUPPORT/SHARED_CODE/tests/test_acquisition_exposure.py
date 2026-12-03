"""Preserve recorded acquisition exposure through trigger and quality cuts."""

import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_shared import (
    acquisition_exposure_intervals,
    build_events_per_second_metadata,
    stamp_acquisition_exposure,
)


def test_event_selection_does_not_change_exposure():
    frame = pd.DataFrame({"datetime": pd.date_range("2026-01-01", periods=5, freq="s")})
    frame = stamp_acquisition_exposure(frame, basis="task0_parsed_acquisition_span")
    intervals = acquisition_exposure_intervals(frame)
    selected = build_events_per_second_metadata(frame.iloc[2:3], exposure_intervals=intervals)
    assert selected["events_per_second_total_seconds"] == 5
    assert selected["events_per_second_global_rate"] == pytest.approx(0.2)
    assert selected["events_per_second_0_count"] == 4
    empty = build_events_per_second_metadata(frame.iloc[:0], exposure_intervals=intervals)
    assert empty["events_per_second_0_count"] == 5


def test_overlaps_count_once_and_gaps_are_excluded():
    frames = [
        stamp_acquisition_exposure(
            pd.DataFrame({"datetime": pd.date_range(start, periods=3, freq="s")}), basis="fixture"
        )
        for start in ["2026-01-01T00:00:00", "2026-01-01T00:00:02", "2026-01-01T01:00:00"]
    ]
    merged = pd.concat(frames, ignore_index=True)
    metadata = build_events_per_second_metadata(merged)
    assert metadata["events_per_second_total_seconds"] == 8
    assert metadata["events_per_second_global_rate"] == pytest.approx(9 / 8)


def test_rate_histogram_overflow_conserves_exposure_and_counts():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_shared import (
        extract_rate_histogram_metadata, add_normalized_count_metadata,
    )
    seconds = pd.date_range("2026-01-01", periods=5, freq="s", tz="UTC")
    counts = [0,20,40,41,60]
    frame = pd.DataFrame({"datetime": seconds.repeat(counts)})
    m = build_events_per_second_metadata(frame, exposure_intervals=[(seconds[0], seconds[-1])])
    assert m["events_per_second_overflow_seconds"] == 2
    assert m["events_per_second_overflow_events"] == 101
    assert sum(m[f"events_per_second_{i}_count"] for i in range(41)) + m["events_per_second_overflow_seconds"] == 5
    assert sum(i*m[f"events_per_second_{i}_count"] for i in range(41)) + m["events_per_second_overflow_events"] == 161
    add_normalized_count_metadata(m, 5)
    extracted = extract_rate_histogram_metadata(m)
    assert extracted["events_per_second_overflow_events"] == 101
    assert extracted["events_per_second_overflow_seconds"] == 2
