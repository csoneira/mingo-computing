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
