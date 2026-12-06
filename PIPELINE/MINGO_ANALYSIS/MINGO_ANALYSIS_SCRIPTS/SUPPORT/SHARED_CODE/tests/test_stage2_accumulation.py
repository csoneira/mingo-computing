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


def test_stage2_validates_subsecond_exposure_before_rounding():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage2_accumulation import recorded_intervals
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_shared import acquisition_exposure_intervals
    start, end = "2026-01-01T00:00:00.900Z", "2026-01-01T00:00:00.100Z"
    frame = pd.DataFrame({"datetime": [EPOCH], "tt_task5_post": [123]})
    frame.attrs["acquisition_intervals_utc"] = [(start, end)]
    for validate in (lambda: acquisition_exposure_intervals(frame),
                     lambda: prepare_task5_input(frame, "A"),
                     lambda: recorded_intervals([(start, end)])):
        with pytest.raises(ValueError, match="Invalid acquisition exposure"):
            validate()
    frame.attrs["acquisition_intervals_utc"] = [(end, start)]
    _, intervals = prepare_task5_input(frame, "A")
    assert recorded_intervals(intervals) == [(EPOCH.value // 10**9, EPOCH.value // 10**9 + 1)]
    frame.attrs["acquisition_intervals_utc"] = []
    assert prepare_task5_input(frame, "A")[1] == []


def test_stage2_charge_recovery_is_applied_to_every_acquisition(tmp_path):
    import ast
    from pathlib import Path
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_numerics import resolve_complete_event_charge
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_shared import require_current_shared_selftrigger
    script = Path(__file__).resolve().parents[3] / "STAGES/STAGE_2/EVENT_DATA/STEP_1_ACCUMULATION/corrected_to_accumulated.py"
    tree = ast.parse(script.read_text())
    names = {"_derive_charge_event_from_dataframe", "resolve_charge_event_series", "prepare_accumulation_source"}
    namespace = {"pd": pd, "np": np, "Path": Path, "prepare_task5_input": prepare_task5_input,
                 "resolve_complete_event_charge": resolve_complete_event_charge,
                 "require_current_shared_selftrigger": require_current_shared_selftrigger}
    exec(compile(ast.Module(body=[node for node in tree.body if isinstance(node, ast.FunctionDef)
                                 and node.name in names], type_ignores=[]), str(script), "exec"), namespace)
    prepare = namespace["prepare_accumulation_source"]
    a = pd.DataFrame({"datetime": [at(0)], "tt_task5_post": [123], "event_charge": [10.]})
    b = pd.DataFrame({"datetime": [at(1)], "tt_task5_post": [123], "event_charge": [np.inf],
                      "p1_qsum": [1.], "p2_qsum": [2.], "p3_qsum": [3.], "p4_qsum": [4.]})
    inputs = []
    for name, frame in (("A", a), ("B", b)):
        prepared, intervals, charge_source = prepare(frame, station_root=tmp_path, basename_no_ext=name)
        assert prepared["charge_event"].tolist() == [10.]
        assert charge_source is not None
        inputs.append((name, (prepared, intervals)))
    result = accumulate_sources(inputs)
    assert result["Q_event_sum"].tolist() == [20.]
    assert result["Q_event_count"].tolist() == [2]
    import json
    reversed_result = accumulate_sources(inputs[::-1])
    pd.testing.assert_frame_equal(result.drop(columns=TRANSPORT), reversed_result.drop(columns=TRANSPORT))
    assert json.loads(result[TRANSPORT].iat[0]) == json.loads(reversed_result[TRANSPORT].iat[0])
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
             and isinstance(node.func, ast.Name) and node.func.id == "prepare_accumulation_source"]
    assert len(calls) == 2  # reference and multiple-file paths


def test_stage2_preserves_coincidence_selftrigger_and_unknown_counts():
    import json

    events, coverage = source("mixed", [0, 0, 0, 1], 0, 1)
    events["acquisition_type"] = [1, 2, np.nan, 2]
    frame = accumulate_sources([("mixed", (events, coverage))])
    contribution = json.loads(frame[TRANSPORT].iat[0])["mixed"]
    assert contribution["counts_by_acquisition_type"] == {
        "1": {KEY: 1}, "2": {KEY: 2}, "unknown": {KEY: 1},
    }
    assert frame[COUNT + KEY].iat[0] == 4
    assert frame[LIVE].iat[0] == 2


@pytest.mark.parametrize("column", ["Time", "__acquisition", "_output_group", "region"])
def test_accumulator_rejects_missing_accepted_event_keys(column):
    frame, intervals = source("A", [0], 0, 0)
    frame = frame.assign(_output_group="g", region="R")
    frame.loc[frame.index[0], column] = None
    with pytest.raises(ValueError, match="Accepted Stage 2 event has missing"):
        accumulate(frame, {"A": intervals}, time_column="Time",
                   width=pd.Timedelta(minutes=1), output_columns=[KEY],
                   group_columns={("g", "R"): KEY})


def test_same_execution_date_conflicting_exact_contributions(tmp_path):
    a = ("A", source("A", [0], 0, 1))
    b = ("A", source("A", [0, 1], 0, 1))
    for label, inputs in (("a", [a]), ("b", [b])):
        with (tmp_path / f"{label}.csv").open("w") as handle:
            handle.write("# source_basenames=A\n# execution_date=2026-01-01 01:00:00\n")
            accumulate_sources(inputs).to_csv(handle, index=False)
    with pytest.raises(ValueError, match="conflicting contributions with the same execution date"):
        merge_day_files(list(tmp_path.glob("*.csv")))


def test_same_execution_date_conflicting_authoritative_empty_replacement(tmp_path):
    import json
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage2_accumulation import write_stage2_csv
    inputs = [("A", source("A", [0], 0, 1))]
    header = ("# source_basenames=A", "# execution_date=2026-01-01 01:00:00",
              "# acquisition_coverage_days=" + json.dumps({"2026-01-01": ["A"]}))
    original = accumulate_sources(inputs)
    write_stage2_csv(original, tmp_path / "a.csv", header)
    write_stage2_csv(original, tmp_path / "copy.csv", header)
    joined = merge_day_files(list(tmp_path.glob("*.csv")))
    assert joined[COUNT + KEY].tolist() == [1]
    write_stage2_csv(original.iloc[:0], tmp_path / "empty.csv", header)
    with pytest.raises(ValueError, match="conflicting authoritative snapshots with the same execution date"):
        merge_day_files(list(tmp_path.glob("*.csv")))
    replacement_header = (header[0], "# execution_date=2026-01-01 01:00:00.000001", header[2])
    write_stage2_csv(original.iloc[:0], tmp_path / "empty.csv", replacement_header)
    joined = merge_day_files(list(tmp_path.glob("*.csv")))
    assert joined.empty and joined.attrs["authoritative_empty"]


def test_legacy_rate_transport_preserves_rate_with_partial_exposure():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_2.EVENT_DATA.STEP_2_DAILY_EVENT_DATA.TASK_2.distributed_joiner import (
        estimate_transport_columns,
    )
    frame = pd.DataFrame({"Time": [at(0), at(60)], KEY: [2., 3.]})
    result = estimate_transport_columns(frame, basenames=["mi0126001000030"],
                                        value_columns=[KEY])
    assert result[LIVE].tolist() == [30., 60.]
    assert result[COUNT + KEY].tolist() == [60., 180.]
    assert (result[COUNT + KEY] / result[LIVE]).tolist() == [2., 3.]
    frame[LIVE] = [10., 20.]
    result = estimate_transport_columns(frame, basenames=["A"], value_columns=[KEY])
    assert result[COUNT + KEY].tolist() == [20., 60.]


def test_daily_join_rejects_invalid_legacy_timestamps(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("# source_basenames=A\nTime,rate\n2026-01-01,2\ninvalid,3\n")
    with pytest.raises(ValueError, match="invalid timestamps in accumulation"):
        merge_day_files([path])


def test_distributor_prevalidates_all_coverage_days(tmp_path):
    import json
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_2.EVENT_DATA.STEP_2_DAILY_EVENT_DATA.TASK_1.accumulated_distributor import split_and_place_file
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage2_accumulation import write_stage2_csv
    inputs = [("A", source("A", [0], 0, 0))]
    path = tmp_path / "accumulated_A.csv"
    write_stage2_csv(accumulate_sources(inputs), path, (
        "# source_basenames=A", "# execution_date=2026-01-01",
        "# acquisition_coverage_days=" + json.dumps({"2026-01-01": ["A"], "2026-01-02": []}),
    ))
    with pytest.raises(ValueError, match="Invalid acquisition identities"):
        split_and_place_file(path, tmp_path / "daily", tmp_path / "archive")
    assert path.exists()
    assert not list((tmp_path / "daily").rglob("*.csv"))


def test_newer_authoritative_snapshot_resolves_older_conflict(tmp_path):
    import json
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage2_accumulation import write_stage2_csv
    original = accumulate_sources([("A", source("A", [0], 0, 1))])
    header = ("# source_basenames=A", "# execution_date=2026-01-01 01:00:00",
              "# acquisition_coverage_days=" + json.dumps({"2026-01-01": ["A"]}))
    write_stage2_csv(original, tmp_path / "a.csv", header)
    write_stage2_csv(original.iloc[:0], tmp_path / "b.csv", header)
    with pytest.raises(ValueError, match="conflicting authoritative snapshots"):
        merge_day_files(list(tmp_path.glob("*.csv")))
    newer = (header[0], "# execution_date=2026-01-01 01:00:01", header[2])
    write_stage2_csv(original, tmp_path / "new.csv", newer)
    joined = merge_day_files(list(tmp_path.glob("*.csv")))
    assert joined[COUNT + KEY].tolist() == [1]


@pytest.mark.parametrize("legacy_time", [at(0), at(1), pd.NaT])
def test_exact_transport_does_not_silently_supersede_newer_or_unordered_legacy(legacy_time):
    exact = accumulate_sources([("A", source("A", [0], 0, 1))]).iloc[0]
    group = pd.DataFrame([
        {"Time": at(0), "source_basenames": ("A",), "execution_date": at(0),
         TRANSPORT: exact[TRANSPORT]},
        {"Time": at(0), "source_basenames": ("A",), "execution_date": legacy_time,
         TRANSPORT: None},
    ])
    with pytest.raises(ValueError, match="Cannot establish that exact contributions supersede legacy"):
        resolve_time_group(group, [COUNT + KEY])
    group.loc[1, "execution_date"] = at(-1)
    result = resolve_time_group(group, [COUNT + KEY])
    assert result[0][COUNT + KEY] == 1


def test_gated_topology_is_preferred_and_legacy_name_remains_readable():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage2_accumulation import accepted_topology

    frame = pd.DataFrame({"tt_task5_gated": [1, 0, 1234], "tt_task5_post": [123, 123, 123]})
    assert accepted_topology(frame).tolist() == [1, 0, 1234]
    assert accepted_topology(frame.drop(columns="tt_task5_gated")).tolist() == [123, 123, 123]


def test_stage2_respects_track_fit_acceptance_without_discarding_detector_events():
    frame = pd.DataFrame({
        "datetime": [at(0), at(1), at(2)],
        "tt_task5_gated": [123, 123, 1],
        "event_theta": [0.2, 0.3, np.nan],
        "event_phi": [0.4, 0.5, np.nan],
        "event_x": [10., 20., np.nan],
        "event_y": [30., 40., np.nan],
        "event_charge": [1., 2., 3.],
        "track_fit_accepted": [True, False, False],
    })
    original = frame.copy(deep=True)
    prepared, intervals = prepare_task5_input(frame, "A")
    pd.testing.assert_frame_equal(frame, original)
    assert prepared.definitive_tt.tolist() == [123, 123, 1]
    assert prepared.charge_event.tolist() == [1., 2., 3.]
    assert prepared.loc[0, ["theta", "phi", "x", "y"]].tolist() == [0.2, 0.4, 10., 30.]
    assert prepared.loc[1:, ["theta", "phi", "x", "y"]].isna().all().all()
    assert intervals == [(at(0), at(2))]
    legacy, _ = prepare_task5_input(frame.drop(columns="track_fit_accepted"), "A")
    assert legacy.theta.iloc[1] == 0.3


@pytest.mark.parametrize("flag", [[True, None], [1, 0], ["True", "False"]])
def test_stage2_rejects_ambiguous_track_acceptance(flag):
    frame = pd.DataFrame({"datetime": [at(0), at(1)], "tt_task5_gated": [123, 123],
                          "track_fit_accepted": flag})
    with pytest.raises(ValueError, match="track_fit_accepted"):
        prepare_task5_input(frame, "A")


@pytest.mark.parametrize("population", ["coincidence", "selftrigger"])
def test_empty_population_publishes_all_stages_and_contributes_coverage_once(tmp_path, population):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.empty_acquisition import (
        ENVELOPE, acquisition_envelope, publish_empty_stage,
    )

    basename = "mi0126317171353"
    empty_name = f"selftrigger_{basename}" if population == "selftrigger" else basename
    frame = pd.DataFrame({
        "datetime": pd.Series(dtype="datetime64[ns]"),
        "event_id": pd.Series(dtype="int64"),
        "acquisition_type": pd.Series(dtype="int64"),
        "pre_column_activity": pd.Series(dtype="uint64"),
        "pos_column_activity": pd.Series(dtype="uint64"),
    })
    frame.attrs["acquisition_intervals_utc"] = [[at(59).isoformat(), at(61).isoformat()]]
    frame.attrs[ENVELOPE] = acquisition_envelope(basename, population, frame)
    frame.attrs["reconstruction_provenance"] = {"0": {"generation_id": "test-acquisition"}}

    for task in range(1, 6):
        path = tmp_path / f"task{task}.parquet"
        publish_empty_stage(frame, path, basename=empty_name, task=task,
                            source_path=__file__, config={})
        frame = pd.read_parquet(path)
        assert frame.empty
        assert list(frame.attrs["reconstruction_provenance"]) == list(map(str, range(task + 1)))

    prepared = prepare_task5_input(frame, empty_name)
    empty_result = accumulate_sources([(empty_name, prepared)])
    assert empty_result[LIVE].tolist() == [1, 2]
    assert empty_result[KEY].tolist() == [0., 0.]
    result = accumulate_sources([(empty_name, prepared), ("other", source("other", [60], 59, 61))])
    assert result[LIVE].tolist() == [1, 2]
    assert result[COUNT + KEY].tolist() == [0, 1]

    frame.attrs.pop("acquisition_intervals_utc")
    frame.attrs[ENVELOPE] = acquisition_envelope(basename, population, frame)
    with pytest.raises(ValueError, match="lacks recorded acquisition bounds"):
        publish_empty_stage(frame, tmp_path / "missing.parquet", basename=empty_name,
                            task=5, source_path=__file__, config={})


def _inactive_task1_fixture(population):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.empty_acquisition import (
        ENVELOPE, acquisition_envelope,
    )
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
        MEASUREMENT_COLUMNS, measurement_activity, channel_activity,
    )

    basename = "mi0126317171353"
    name = f"selftrigger_{basename}" if population == "selftrigger" else basename
    # Preserve a deliberately nonmonotone ID sequence, and include a real
    # measurement rejected upstream. The bypass must use masks, not values.
    frame = pd.DataFrame({
        "datetime": [at(59), at(60), at(61)],
        "event_id": np.array([13, 9, 21], dtype=np.int64),
        "acquisition_type": np.ones(3, dtype=np.int8),
        **{column: np.zeros(3, dtype=np.float32) for column in MEASUREMENT_COLUMNS},
    })
    if population == "coincidence":
        frame[MEASUREMENT_COLUMNS[0]] = [0., 12., 0.]
    frame["pre_column_activity"] = measurement_activity(frame)
    frame["pos_column_activity"] = frame["pre_column_activity"]
    frame["pre_channel_activity"] = channel_activity(
        frame["pos_column_activity"].to_numpy(), require_both=False,
    )
    frame["pos_channel_activity"] = np.zeros(3, dtype=np.uint32)
    frame["passes_task_1"] = np.zeros(3, dtype=np.uint32)
    frame["tt_task1_clean"] = np.zeros(3, dtype=np.int16)
    frame.attrs["acquisition_intervals_utc"] = [[at(59).isoformat(), at(61).isoformat()]]
    frame.attrs[ENVELOPE] = acquisition_envelope(basename, population, frame)
    frame.attrs["reconstruction_provenance"] = {
        str(task): {"generation_id": f"test-stage-{task}"} for task in range(2)
    }
    return name, frame


@pytest.mark.parametrize("population", ["coincidence", "selftrigger"])
def test_no_accepted_channels_preserve_events_through_publication(tmp_path, population):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.empty_acquisition import (
        ENVELOPE, NO_ACCEPTED_CHANNELS, no_accepted_channel_input,
        publish_no_accepted_channel_stage,
    )

    name, frame = _inactive_task1_fixture(population)
    original = frame.copy(deep=True)

    def evaluated_gates(candidate):
        # The production entry point supplies its configured gate evaluator.
        # Test that the publisher accepts the inclusive result and never
        # substitutes a hard-coded zero gate mask.
        assert candidate["tt_task5_gated"].eq(0).all()
        assert candidate["pos_event_activity"].eq(0).all()
        candidate["gate_mask"] = np.ones(len(candidate), dtype=np.uint64)
        candidate["gate"] = "all_events"
        return candidate

    for task in range(2, 6):
        assert no_accepted_channel_input(frame, task)
        path = tmp_path / f"task{task}.parquet"
        publish_no_accepted_channel_stage(
            frame, path, basename=name, task=task,
            source_path=__file__, config={},
            gate_transform=evaluated_gates if task == 5 else None,
        )
        frame = pd.read_parquet(path)
        pd.testing.assert_frame_equal(frame.loc[:, original.columns], original)
        assert frame.attrs[ENVELOPE] == original.attrs[ENVELOPE]
        assert frame.attrs["acquisition_intervals_utc"] == original.attrs["acquisition_intervals_utc"]
        assert frame.attrs["acquisition_state"] == NO_ACCEPTED_CHANNELS
        assert frame.attrs["task2_calibration_status"] == "not_attempted_no_accepted_channels"
        assert list(frame.attrs["reconstruction_provenance"]) == list(map(str, range(task + 1)))
        level = {2: "strip", 3: "plane", 4: "event"}.get(task)
        if level:
            dtype = {2: np.uint16, 3: np.uint8, 4: np.uint8}[task]
            for column in (f"pre_{level}_activity", f"pos_{level}_activity", f"passes_task_{task}"):
                assert frame[column].dtype == dtype
                assert frame[column].eq(0).all()

    assert frame["tt_task5_gated"].eq(0).all()
    assert frame["tt_task5_post"].eq(0).all()
    assert frame["gate_mask"].eq(1).all()
    assert frame["gate"].eq("all_events").all()
    assert frame["event_charge"].eq(0).all()
    for flag in ("eligible", "attempted", "successful", "accepted"):
        assert frame[f"track_fit_{flag}"].dtype == bool
        assert not frame[f"track_fit_{flag}"].any()
    assert frame[["event_x", "event_y", "event_theta", "event_phi", "event_s", "event_t0"]].isna().all().all()
    assert frame.attrs["task4_fit_status"] == "not_attempted_no_accepted_channels"
    prepared, intervals = prepare_task5_input(frame, name)
    assert prepared["definitive_tt"].eq(0).all()
    # The accumulation kernel receives the accepted population, not the
    # inclusive diagnostic gate; its coverage is independent of that selection.
    accepted = prepared.loc[prepared["definitive_tt"].ne(0)]
    result = accumulate_sources([(name, (accepted, intervals))])
    assert result[LIVE].tolist() == [1, 2]
    assert result[COUNT + KEY].tolist() == [0, 0]
    assert result[KEY].tolist() == [0., 0.]
    result = accumulate_sources([(name, (accepted, intervals)), ("other", source("other", [60], 59, 61))])
    assert result[LIVE].tolist() == [1, 2]
    assert result[COUNT + KEY].tolist() == [0, 1]


def test_no_accepted_channel_path_rejects_bad_envelope_and_active_measurements():
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.empty_acquisition import (
        ENVELOPE, no_accepted_channel_input, no_accepted_channel_stage,
    )

    name, frame = _inactive_task1_fixture("coincidence")
    active = frame.copy(deep=True)
    active.loc[1, "pos_channel_activity"] = np.uint32(1)
    assert not no_accepted_channel_input(active, 2)
    with pytest.raises(ValueError, match="not applicable"):
        no_accepted_channel_stage(active, basename=name, task=2)

    bad = frame.copy(deep=True)
    bad.attrs[ENVELOPE] = dict(bad.attrs[ENVELOPE], recorded_rows=0)
    with pytest.raises(ValueError, match="matching acquisition envelope"):
        no_accepted_channel_stage(bad, basename=name, task=2)

    bad = frame.copy(deep=True)
    bad.loc[1, "datetime"] = at(62)
    with pytest.raises(ValueError, match="outside recorded coverage"):
        no_accepted_channel_stage(bad, basename=name, task=2)

    bad = frame.copy(deep=True)
    bad.loc[1, "passes_task_1"] = bad.loc[1, "pre_channel_activity"]
    with pytest.raises(ValueError, match="local filter mask"):
        no_accepted_channel_stage(bad, basename=name, task=2)

    task2 = no_accepted_channel_stage(frame, basename=name, task=2)
    task2.loc[1, "pos_channel_activity"] = np.uint32(1)
    task2.attrs["reconstruction_provenance"]["2"] = {"generation_id": "test-stage-2"}
    with pytest.raises(ValueError, match="conflicts with accepted channels"):
        no_accepted_channel_stage(task2, basename=name, task=3)


@pytest.mark.parametrize("empty", [False, True])
def test_task2_observation_free_execution_metadata_links_published_generation(tmp_path, empty):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.empty_acquisition import (
        ENVELOPE, acquisition_envelope, publish_empty_stage, record_empty_stage,
        publish_no_accepted_channel_stage, record_no_accepted_channel_stage,
    )
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.task2_calibration_metadata import (
        GENERATION_FIELD, POLICY_FIELD, EMPTY_POPULATION, NO_ACCEPTED_CHANNELS,
        calibration_generation_fields,
    )

    name, frame = _inactive_task1_fixture("coincidence")
    destination = tmp_path / "calibrated.parquet"
    csv_path = tmp_path / "task_2_metadata_execution.csv"
    if empty:
        frame = frame.iloc[:0].copy()
        frame.attrs[ENVELOPE] = acquisition_envelope(name, "coincidence", frame)
        publish_empty_stage(frame, destination, basename=name, task=2,
                            source_path=__file__, config={})
        record_empty_stage(csv_path, name, "test-execution", destination, frame, task=2)
        expected_policy = EMPTY_POPULATION
    else:
        publish_no_accepted_channel_stage(frame, destination, basename=name, task=2,
                                          source_path=__file__, config={})
        record_no_accepted_channel_stage(csv_path, name, "test-execution", destination, frame, task=2)
        expected_policy = NO_ACCEPTED_CHANNELS
    identity = calibration_generation_fields(pd.read_parquet(destination).attrs)
    execution = pd.read_csv(csv_path).iloc[0]
    assert identity[POLICY_FIELD] == expected_policy
    assert execution[POLICY_FIELD] == expected_policy
    assert execution[GENERATION_FIELD] == identity[GENERATION_FIELD]
    assert int(execution["input_rows"]) == len(frame)
    assert not (tmp_path / "task_2_metadata_calibration.csv").exists()
