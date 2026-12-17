"""Dashboard exposure from the same immutable archived DAT and Task0 population."""
import numpy as np
import pandas as pd
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_raw_parser import build_step1_raw_input_dataframe
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_artifact import (
    stamp_acquisition_exposure, acquisition_exposure_intervals,
)

MAX_DAT_BYTES = 128*1024**2


def unavailable(reason):
    return dict(exposure_seconds=None, exposure_basis=None,
                exposure_is_measured_live_time=False, exposure_source=None,
                intervals_utc=[], unavailable_reason=reason)


def parse_recorded_exposure(path, station):
    """Use the exact Task0 parser before selecting any trigger population."""
    if path.stat().st_size > MAX_DAT_BYTES:
        raise ValueError("Archived DAT exceeds dashboard exposure read budget")
    raw, read, valid = build_step1_raw_input_dataframe(path,None,71)
    if raw.empty or valid != len(raw):
        raise ValueError("No complete parsed acquisition exposure")
    data = raw.loc[:,["event_id","datetime","column_6"]].copy()
    basis = "simulated_recorded_timestamp_span" if str(station) == "0" else "task0_parsed_acquisition_span"
    intervals = acquisition_exposure_intervals(stamp_acquisition_exposure(data,basis=basis))
    if not intervals:
        raise ValueError("No valid recorded exposure intervals")
    seconds = sum(int((end-start).total_seconds())+1 for start,end in intervals)
    if seconds <= 0:
        raise ValueError("Nonpositive recorded exposure")
    evidence = dict(exposure_seconds=seconds, exposure_basis=basis,
                    exposure_is_measured_live_time=False,
                    exposure_source="matching_archived_dat_task0_parser",
                    intervals_utc=[[a.isoformat(),b.isoformat()] for a,b in intervals],
                    parsed_rows=valid, rejected_rows=read-valid, unavailable_reason=None)
    return data,evidence


def verified_population_exposure(parsed, frame, product):
    """Require the original exact trigger IDs/timestamps; later masks never change exposure."""
    data,evidence = parsed
    trigger = 2 if product == "selftrigger_raw" else 1
    expected = data.loc[data.column_6.eq(trigger)].sort_values("event_id")
    actual = frame.sort_values("event_id")
    if not np.array_equal(expected.event_id.to_numpy(),actual.event_id.to_numpy()):
        return unavailable("Archived DAT and product event population mismatch")
    if not actual.acquisition_type.eq(trigger).all():
        return unavailable("Archived DAT and product trigger population mismatch")
    a = pd.to_datetime(actual.datetime,errors="coerce",utc=True)
    b = pd.to_datetime(expected.datetime,errors="coerce",utc=True)
    if a.isna().any() or b.isna().any() or not np.array_equal(
            a.to_numpy(dtype="datetime64[ns]"),b.to_numpy(dtype="datetime64[ns]")):
        return unavailable("Archived DAT and product timestamps mismatch")
    return dict(evidence, trigger_population="selftrigger" if trigger==2 else "coincidence")
