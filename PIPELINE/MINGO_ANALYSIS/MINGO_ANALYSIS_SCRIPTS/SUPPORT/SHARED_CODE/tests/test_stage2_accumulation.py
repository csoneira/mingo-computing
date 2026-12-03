"""Small Stage 2 schema, time-boundary and accumulation transport regressions."""


import numpy as np
import pandas as pd
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_2.EVENT_DATA.STEP_2_DAILY_EVENT_DATA.TASK_2.distributed_joiner import (
    merge_day_files, resolve_time_group,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage2_accumulation import (
    COUNT, LIVE, TRANSPORT, accepted_topology, accumulate, geographic_phi, prepare_task5_input,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_shared import (
    reconstruction_input_metadata, stamp_reconstruction_artifact,
)

EPOCH = pd.Timestamp("2026-01-01")
KEY = "rate"


def at(second):
    return EPOCH + pd.Timedelta(seconds=second)


def source(name, times, start, end):
    return prepare_task5_input(pd.DataFrame({
        "datetime": [at(t) for t in times],
        "event_theta": np.zeros(len(times)), "event_phi": np.zeros(len(times)),
        "event_charge": np.ones(len(times)),
        "tt_task5_post": [123] * len(times), "Q_P4s1": [100.] * len(times),
        "acquisition_start_utc": [at(start)] * len(times),
        "acquisition_end_utc": [at(end)] * len(times),
    }), name)


def accumulate_sources(inputs, exclusions=()):
    frame = pd.concat([frame for _, (frame, _) in inputs]).assign(
        _output_group="g", region="R"
    )
    return accumulate(frame, {name: intervals for name, (_, intervals) in inputs},
                      time_column="Time", width=pd.Timedelta(minutes=1),
                      output_columns=[KEY], group_columns={("g", "R"): KEY},
                      excluded_intervals=exclusions)


def test_task5_canonical_schema_and_invalid_charges():
    frame, _ = source("A", [59], 59, 60)
    assert frame.definitive_tt.tolist() == [123]
    assert frame.Time.tolist() == [at(59)]
    assert frame.charge_event.tolist() == [1.]
    legacy = pd.DataFrame({"Q_P1s1": [np.nan, np.inf, -1.0, 1.0],
                           "Q_P2s1": [1., 1., 1., 1.]})
    assert accepted_topology(legacy).tolist() == [2, 2, 2, 12]
    with pytest.raises(ValueError, match="Invalid accepted"):
        accepted_topology(pd.DataFrame({"tt_task5_post": [1123]}))


def test_inclusive_second_boundaries_zero_bins_and_legitimate_counts():
    result = accumulate_sources([("A", source("A", [59] * 100 + [60], 59, 120))])
    assert result.Time.tolist() == [at(0), at(60), at(120)]
    assert result[LIVE].tolist() == [1, 60, 1]
    assert result[COUNT + KEY].tolist() == [100, 1, 0]
    assert result[KEY].tolist() == [100., 1/60, 0.]


def test_explicit_interval_exclusion_reduces_both_counts_and_exposure():
    inputs = [("A", source("A", [59] * 100 + [60], 59, 61))]
    result = accumulate_sources(inputs, [(at(59), at(60))])
    assert result.Time.tolist() == [at(60)]
    assert result[LIVE].tolist() == [1]
    assert result[COUNT + KEY].tolist() == [0]


def test_partial_file_overlap_round_trips_through_daily_join(tmp_path):
    a = ("A", source("A", [0] * 2, 0, 9))
    b = ("B", source("B", [5] * 2, 5, 14))
    revised_b = ("B", source("B", [5] * 3, 5, 14))
    c = ("C", source("C", [25] * 5, 25, 29))
    for number, (letter, group) in enumerate((("ab", [a,b]), ("bc", [revised_b,c])), 1):
        output = tmp_path / (letter + ".csv")
        with output.open("w") as handle:
            handle.write(f"# source_basenames={';'.join(n for n, _ in group)}\n")
            handle.write(f"# execution_date=2026-01-0{number}\n")
            accumulate_sources(group).to_csv(handle, index=False)
    joined = merge_day_files(list(tmp_path.glob("*.csv"))).iloc[0]
    assert joined.source_basenames == ("A", "B", "C")
    assert joined[COUNT + KEY] == 10
    assert joined[LIVE] == 20
    assert joined[KEY] == .5
    with pytest.raises(ValueError, match="Cannot resolve legacy"):
        resolve_time_group(pd.DataFrame({
            "source_basenames": [("A","B"), ("B","C")],
            "execution_date": [at(0), at(60)],
        }), [KEY])


def test_live_time_never_exceeds_bin_width():
    result = accumulate_sources([("A", source("A",[0],0,59)),
                                 ("B", source("B",[10],0,59))])
    assert result[LIVE].tolist() == [60]
    assert result[COUNT + KEY].tolist() == [2]


def test_empty_task5_artifact_keeps_full_exposure_and_stage_provenance(tmp_path):
    frame, _ = source("A", [59], 59, 61)
    original = reconstruction_input_metadata(frame)
    empty = frame.iloc[:0].copy()
    stamp_reconstruction_artifact(empty, original, task=4, source_path=__file__, config={"unit":"rad"})
    task4 = dict(empty.attrs["reconstruction_provenance"]["4"])
    stamp_reconstruction_artifact(empty, reconstruction_input_metadata(empty), task=5,
                                  source_path=__file__, config={"unit":"rad","cut":1})
    path = tmp_path / "postprocessed_A.parquet"
    empty.to_parquet(path, index=False)
    read = pd.read_parquet(path)
    assert read.attrs["reconstruction_provenance"]["4"] == task4
    assert read.attrs["reconstruction_provenance"]["5"]["effective_config_sha256"] != task4["effective_config_sha256"]
    assert read.attrs["angular_units"] == "rad"
    result = accumulate_sources([("A", prepare_task5_input(read, "A"))])
    assert result[LIVE].tolist() == [1, 2]
    assert result[COUNT + KEY].tolist() == [0, 0]


def test_geographic_rotation_adds_station_offset_and_wraps_once():
    assert np.rad2deg(geographic_phi(np.deg2rad([0., 170., -90.]), 30.)).tolist() == pytest.approx(
        [30., -160., -60.]
    )
    frame, _ = source("A",[1],1,1)
    frame["event_phi"] = 30.
    frame.attrs.update(angular_units="deg", azimuth_frame="geographic")
    adapted, _ = prepare_task5_input(frame, "A")
    assert adapted["_geographic_azimuth"].iat[0]
    assert adapted.phi.iat[0] == pytest.approx(np.pi/6)


def test_latest_acquisition_does_not_restore_deliberately_excluded_minute(tmp_path):
    a = ("A", source("A", [59, 60], 59, 60))
    for name, day, excluded in (("original", 1, []), ("replacement", 2, [(at(59), at(59))])):
        with (tmp_path / f"{name}.csv").open("w") as handle:
            handle.write(f"# source_basenames=A\n# execution_date=2026-01-0{day}\n")
            accumulate_sources([a], excluded).to_csv(handle, index=False)
    result = merge_day_files(list(tmp_path.glob("*.csv")))
    assert result.Time.tolist() == [at(60)]
    assert result[COUNT + KEY].tolist() == [1]
    assert result[LIVE].tolist() == [1]


def test_r47_fully_excluded_acquisition_reaches_daily_join(tmp_path):
    import json
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_2.EVENT_DATA.STEP_2_DAILY_EVENT_DATA.TASK_1.accumulated_distributor import split_and_place_file
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage2_accumulation import acquisition_coverage_days, write_stage2_csv
    inputs = [("A", source("A", [59,60], 59,60))]
    coverage = acquisition_coverage_days({n: intervals for n, (_, intervals) in inputs})
    assert coverage == {"2026-01-01":["A"]}
    destination = tmp_path / "daily"
    archive = tmp_path / "archive"
    for name, day, excluded in (("original",1,[]), ("replacement",2,[(at(59),at(60))])):
        path = tmp_path / f"accumulated_{name}.csv"
        result = accumulate_sources(inputs, excluded)
        write_stage2_csv(result,path,("# source_basenames=A",f"# execution_date=2026-01-0{day}",
                                     "# acquisition_coverage_days=" + json.dumps(coverage)))
        created,_ = split_and_place_file(path,destination,archive)
        assert len(created) == 1
    merged = merge_day_files(list(destination.rglob("*.csv")))
    assert merged.empty
    assert merged.attrs["authoritative_empty"]


def test_r47_coverage_includes_fully_excluded_calendar_day():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage2_accumulation import acquisition_coverage_days
    assert acquisition_coverage_days({"A":[(at(86399),at(86400))]}) == {
        "2026-01-01":["A"],"2026-01-02":["A"]}
