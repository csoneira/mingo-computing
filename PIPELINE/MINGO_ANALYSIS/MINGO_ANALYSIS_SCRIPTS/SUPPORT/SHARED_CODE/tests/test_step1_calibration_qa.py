"""QAR reads only new metadata; criteria and reference independence are explicit."""
import json
from pathlib import Path
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.QUALITY_ASSURANCE.step1_calibration import collect, read_record, tables, write_tables


NAMES = ("mi0126317171353", "mi0126317171453")


def fixture(tmp_path):
    root = tmp_path / "station"
    (root / "metadata").mkdir(parents=True)
    (root / "lake").symlink_to(root / "not_an_input")
    record = {"station": "1", "acquisitions": list(NAMES), "configuration": "17", "mode": "make",
              "calibration": {
                  "qf_pedestal": [[0]], "qb_pedestal": [[0]],
                  "pedestal_fit": {"P1_s1_F": {"fit_status": "fit_succeeded", "offset": 0, "fit_n": 4}},
                  "tdif_offset_ns": [[0]],
                  "tdif_fit": {"P1_s1": {"status": "missing", "fit_n": None}},
                  "qfb_coefficients": {"P1s1": [0]},
                  "qfb_fit": {"P1_s1": {"status": "invalid", "fit_n_selected": float("nan")}},
                  "qtdif_coefficients": {"P1s1": [0]},
                  "qtdif_fit": {"P1_s1": {"status": "fit_succeeded", "fit_n_selected": 3}},
                  "tsum_offset_ns": [[0]],
                  "tsum_fit": {"pairs": {"P1s1:P3s1": {"offset_ns": 0, "fit_n": 2}}},
                  "slewing_model": {"degree": 1, "coefficients": {"P1s1": [0]}},
                  "slewing_fit": {"status": "fit_succeeded", "fit_n": 7},
              }}
    for name in NAMES:
        (root / "metadata" / f"calibration_{name}.json").write_text(json.dumps(record))
    completed_task2(root, *NAMES)
    return root


def completed_task2(root, *names):
    path = root / "metadata/task_2.csv"
    if not path.exists():
        path.write_text("acquisition,execution_date,completion_fraction\n")
    with path.open("a") as stream:
        for name in names:
            stream.write(f"{name},2026-11-14T00:00:00+00:00,1\n")


def test_pooled_fit_is_one_observation_and_zero_is_present(tmp_path):
    root = fixture(tmp_path)
    result = collect(root, "1")
    assert len(result["associations"]) == 2
    assert len(result["fit_groups"]) == 1
    stages = result["fit_groups"][0]["stages"]
    assert set(stages) == {"pedestal", "tdif", "qfb", "qtdif", "tsum", "slewing"}
    assert stages["pedestal"]["observations"][0]["offset"] == {"status": "present", "value": 0}
    assert stages["qfb"]["observations"][0]["fit_n"]["status"] == "nonfinite"
    assert result["assessment"] == "not_assessed"


def test_station_mismatch(tmp_path):
    root = fixture(tmp_path)
    path = root / "metadata" / f"calibration_{NAMES[0]}.json"
    with pytest.raises(ValueError, match="station"):
        read_record(path, "2")


def test_incomplete_group_visible_and_conflict_rejected(tmp_path):
    root = fixture(tmp_path)
    path = root / "metadata" / f"calibration_{NAMES[1]}.json"
    original = path.read_text()
    path.unlink()
    inventory = collect(root, "1")
    assert len(inventory["incomplete_groups"]) == 1
    execution, rows = tables(root, "1")
    assert any(r["acquisition"] == NAMES[0] and r["record_status"] == "incomplete_group" for r in rows)
    assert any(r["acquisition"] == NAMES[1] and r["value_status"] == "missing_calibration" for r in rows)
    record = json.loads(original)
    record["configuration"] = "different"
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="Conflicting pooled"):
        collect(root, "1")


def test_file_mode_is_an_application_not_an_independent_fit(tmp_path):
    root = fixture(tmp_path)
    for name in NAMES:
        path = root / "metadata" / f"calibration_{name}.json"
        record = json.loads(path.read_text())
        record["mode"] = "file"
        # Separate applications of saved calibration with identical coefficients.
        record["acquisitions"] = [name]
        path.write_text(json.dumps(record))
    result = collect(root, "1")
    assert result["fit_groups"] == []
    assert len(result["application_groups"]) == 2
    assert all(item["fit_origin"] == "reused_fit_origin_unresolved"
               for item in result["application_groups"])
    assert all(item["fit_group_id"] is None for item in result["associations"])


def test_calibration_inventory_never_decodes_parquets(tmp_path, monkeypatch):
    root = fixture(tmp_path)
    import pandas as pd
    def forbidden(*args, **kwargs):
        raise AssertionError("QA must never decode event Parquets")
    monkeypatch.setattr(pd, "read_parquet", forbidden)
    assert len(collect(root, "1")["fit_groups"]) == 1


def test_tables_use_prior_independent_fits_and_report_execution(tmp_path, monkeypatch):
    root = fixture(tmp_path)
    # Split the pooled fixture into one earlier fit and one later application.
    for i, name in enumerate(NAMES):
        path = root / "metadata" / f"calibration_{name}.json"
        record = json.loads(path.read_text())
        record["acquisitions"] = [name]
        record["calibration"]["qf_pedestal"] = [[0 if i == 0 else 4]]
        record["mode"] = "make" if i == 0 else "file"
        path.write_text(json.dumps(record))
    (root / "metadata/task_0.csv").write_text(
        "acquisition,execution_date,completion_fraction\n"
        f"{NAMES[0]},2026-01-01T00:00:00+00:00,0\n"
        f"{NAMES[0]},2026-01-01T00:01:00+00:00,1\n"
        f"{NAMES[1]},2026-01-01T00:02:00+00:00,-1\n")
    import pandas as pd
    monkeypatch.setattr(pd, "read_parquet", lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("payload read")))
    execution, comparison = tables(root, "1")
    assert [r["execution_status"] for r in execution if r["task"] == 0] == ["completed", "failed"]
    assert all(r["execution_status"] == "missing" for r in execution if r["task"] == 1)
    row = next(r for r in comparison if r["acquisition"] == NAMES[1] and
               r["family"] == "qf_pedestal")
    assert (row["current_value"], row["history_median"], row["difference"], row["history_n"]) == (4, 0, 4, 1)
    assert row["fit_origin"] == "reused_fit_origin_unresolved"
    first = next(r for r in comparison if r["acquisition"] == NAMES[0] and r["family"] == "qf_pedestal")
    assert first["history_status"] == "unavailable"
    output = tmp_path / "qa"
    output.mkdir()
    write_tables(root, "1", output)
    assert (output / "station_1_execution.csv").is_file()
    assert (output / "station_1_calibration.csv").is_file()
    with pytest.raises(ValueError, match="overlaps"):
        write_tables(root, "1", root / "metadata")


def test_incompatible_history_and_missing_calibration_are_explicit(tmp_path):
    root = fixture(tmp_path)
    later = root / "metadata" / f"calibration_{NAMES[1]}.json"
    record = json.loads(later.read_text())
    record["acquisitions"] = [NAMES[1]]
    record["configuration"] = "other"
    record["calibration"]["qf_pedestal"] = [[float("nan")]]
    later.write_text(json.dumps(record))
    earlier = root / "metadata" / f"calibration_{NAMES[0]}.json"
    old = json.loads(earlier.read_text())
    old["acquisitions"] = [NAMES[0]]
    earlier.write_text(json.dumps(old))
    _, rows = tables(root, "1")
    row = next(r for r in rows if r["acquisition"] == NAMES[1] and r["family"] == "qf_pedestal")
    assert row["value_status"] == "nonfinite"
    assert row["history_status"] == "unavailable"
    later.unlink()
    (root / "metadata/task_0.csv").write_text(
        "acquisition,execution_date,completion_fraction\n"
        f"{NAMES[1]},2026-01-01T00:00:00+00:00,0\n")
    execution, rows = tables(root, "1")
    assert any(r["acquisition"] == NAMES[1] and r["calibration_status"] == "missing" for r in execution)
    assert any(r["acquisition"] == NAMES[1] and r["value_status"] == "missing_calibration" for r in rows)


def test_execution_uses_latest_timestamp_and_rejects_bad_state(tmp_path):
    root = fixture(tmp_path)
    (root / "metadata/task_0.csv").write_text(
        "acquisition,execution_date,completion_fraction\n"
        f"{NAMES[0]},2026-01-02T00:00:00+00:00,1\n"
        f"{NAMES[0]},2026-01-01T00:00:00+00:00,0\n")
    (root / "metadata/task_1.csv").write_text(
        "acquisition,execution_date,completion_fraction,active_retention_fraction\n"
        f"{NAMES[0]},2026-01-02T00:00:00+00:00,0.5,\n"
        f"{NAMES[1]},2026-01-02T00:00:00+00:00,1.5,\n")
    execution, _ = tables(root, "1")
    assert next(r for r in execution if r["acquisition"] == NAMES[0] and r["task"] == 0)["execution_status"] == "completed"
    assert next(r for r in execution if r["acquisition"] == NAMES[0] and r["task"] == 1)["execution_status"] == "incomplete"
    assert next(r for r in execution if r["acquisition"] == NAMES[1] and r["task"] == 1)["execution_status"] == "invalid"


def test_plot_dispatch_is_explicit_and_does_not_render_in_test(tmp_path, monkeypatch):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.QUALITY_ASSURANCE import step1_calibration as qa
    import sys
    root = fixture(tmp_path)
    output = tmp_path / "qa"
    output.mkdir()
    calls = []
    monkeypatch.setattr(qa, "plot_history", lambda *args: calls.append(args))
    monkeypatch.setattr(sys, "argv", ["qa", "--station", "1", "--root", str(root), "--output-root", str(output)])
    qa.main()
    assert calls == []
    monkeypatch.setattr(sys, "argv", ["qa", "--station", "1", "--root", str(root),
                                  "--output-root", str(output), "--plot-family", "qf_pedestal"])
    qa.main()
    assert calls[0][-1] == "qf_pedestal"


def test_pooled_history_counts_one_fit_and_polynomial_degree_must_match(tmp_path):
    root = fixture(tmp_path)
    name = "mi0126317171553"
    completed_task2(root, name)
    record = json.loads((root / "metadata" / f"calibration_{NAMES[0]}.json").read_text())
    record["acquisitions"] = [name]
    record["calibration"]["qf_pedestal"] = [[8]]
    record["calibration"]["qfb_coefficients"] = {"P1s1": [1, 2]}
    (root / "metadata" / f"calibration_{name}.json").write_text(json.dumps(record))
    _, rows = tables(root, "1")
    pedestal = next(r for r in rows if r["acquisition"] == name and r["family"] == "qf_pedestal"
                    and r["element"] == "P1s1")
    assert (pedestal["history_n"], pedestal["history_median"], pedestal["difference"]) == (1, 0, 8)
    polynomial = next(r for r in rows if r["acquisition"] == name and r["family"] == "qfb_coefficients"
                      and r["element"] == "P1s1")
    assert polynomial["history_n"] == 0


def test_pooled_history_cannot_include_a_later_member(tmp_path):
    root = fixture(tmp_path)
    name = "mi0126317171400"  # between the two acquisitions in the pooled fit
    completed_task2(root, name)
    record = json.loads((root / "metadata" / f"calibration_{NAMES[0]}.json").read_text())
    record["acquisitions"] = [name]
    record["calibration"]["qf_pedestal"] = [[8]]
    (root / "metadata" / f"calibration_{name}.json").write_text(json.dumps(record))
    _, rows = tables(root, "1")
    row = next(r for r in rows if r["acquisition"] == name and r["family"] == "qf_pedestal"
               and r["element"] == "P1s1")
    assert row["history_n"] == 0
    assert row["history_status"] == "unavailable"


def test_failed_task_after_calibration_remains_visible_to_qar(tmp_path):
    root = fixture(tmp_path)
    for name in NAMES:
        path = root / "metadata" / f"calibration_{name}.json"
        record = json.loads(path.read_text())
        record["acquisitions"] = [name]
        path.write_text(json.dumps(record))
    failed = NAMES[0]
    (root / "metadata/task_3.csv").write_text(
        "acquisition,execution_date,completion_fraction\n"
        f"{failed},2026-11-14T00:01:00+00:00,-1\n")
    execution, rows = tables(root, "1")
    row = next(r for r in execution if r["acquisition"] == failed and r["task"] == 3)
    assert row["execution_status"] == "failed"
    assert row["calibration_status"] == "task2_completed"
    # Task 3 failure does not invalidate the recorded successful Task 2 fit.
    later = next(r for r in rows if r["acquisition"] == NAMES[1] and r["family"] == "qf_pedestal"
                 and r["element"] == "P1s1")
    assert later["history_n"] == 1
    with (root / "metadata/task_2.csv").open("a") as stream:
        stream.write(f"{failed},2026-11-14T00:02:00+00:00,-1\n")
    _, rows = tables(root, "1")
    later = next(r for r in rows if r["acquisition"] == NAMES[1] and r["family"] == "qf_pedestal"
                 and r["element"] == "P1s1")
    assert later["history_n"] == 0


def test_explicit_quality_criteria_and_default_not_assessed(tmp_path):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.QUALITY_ASSURANCE import step1_calibration as qa
    import yaml
    root = fixture(tmp_path)
    for i, name in enumerate(NAMES):
        path = root / "metadata" / f"calibration_{name}.json"
        record = json.loads(path.read_text())
        record["acquisitions"] = [name]
        record["mode"] = "make" if i == 0 else "file"
        record["calibration"]["qf_pedestal"] = [[10 if i == 0 else 15] * 4 for _ in range(4)]
        path.write_text(json.dumps(record))
    _, default = tables(root, "1")
    assert all(r["acquisition_quality_status"] == "not_assessed" for r in default)
    config = qa.load_criteria()
    config["min_samples"] = 1
    config["parameters"] = {family: {"mode": "ignore"} for family in qa.FAMILIES}
    config["parameters"]["qf_pedestal"] = {"mode": "quality", "tolerance_absolute": 5}
    path = tmp_path / "criteria.yaml"
    path.write_text(yaml.safe_dump(config))
    _, rows = tables(root, "1", config_path=path)
    assert {r["family"] for r in rows} == {"qf_pedestal"}
    current = [r for r in rows if r["acquisition"] == NAMES[1]]
    assert len(current) == 16
    assert all((r["lower_bound"], r["upper_bound"], r["quality_status"],
                r["acquisition_quality_status"]) == (5, 15, "pass", "pass") for r in current)
    assert all(r["quality_status"] == "insufficient_reference" for r in rows if r["acquisition"] == NAMES[0])
    config["parameters"]["qf_pedestal"]["tolerance_absolute"] = 4
    path.write_text(yaml.safe_dump(config))
    _, rows = tables(root, "1", config_path=path)
    assert all(r["acquisition_quality_status"] == "fail" for r in rows if r["acquisition"] == NAMES[1])


def test_relative_limits_and_invalid_config(tmp_path):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.QUALITY_ASSURANCE import step1_calibration as qa
    import yaml
    cfg = qa.load_criteria()
    cfg["min_samples"] = 1
    cfg["parameters"]["qf_pedestal"] = {"mode": "quality", "tolerance_percent": 20}
    row = {"family": "qf_pedestal", "record_status": "task2_completed", "value_status": "present",
           "history_n": 1, "history_median": -10, "current_value": -12}
    qa._judge(row, cfg)
    assert (row["lower_bound"], row["upper_bound"], row["quality_status"]) == (-12, -8, "pass")
    row["history_median"] = 0
    qa._judge(row, cfg)
    assert row["quality_status"] == "zero_reference"
    assert row["lower_bound"] == ""
    cfg["parameters"]["qf_pedestal"]["tolerance_percent"] = -1
    path = tmp_path / "criteria.yaml"
    path.write_text(yaml.safe_dump(cfg))
    with pytest.raises(ValueError, match="Invalid tolerance"):
        qa.load_criteria(path)


def test_missing_selected_slewing_family_cannot_pass(tmp_path):
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.QUALITY_ASSURANCE import step1_calibration as qa
    import yaml
    root = fixture(tmp_path)
    for i, name in enumerate(NAMES):
        path = root / "metadata" / f"calibration_{name}.json"
        record = json.loads(path.read_text())
        record["acquisitions"] = [name]
        record["calibration"]["qf_pedestal"] = [[10] * 4 for _ in range(4)]
        if i:
            record["calibration"]["slewing_model"] = None
        path.write_text(json.dumps(record))
    cfg = qa.load_criteria()
    cfg["min_samples"] = 1
    cfg["parameters"] = {family: {"mode": "ignore"} for family in qa.FAMILIES}
    for family in ("qf_pedestal", "slewing_model"):
        cfg["parameters"][family] = {"mode": "quality", "tolerance_absolute": 1}
    config = tmp_path / "criteria.yaml"
    config.write_text(yaml.safe_dump(cfg))
    _, rows = tables(root, "1", config_path=config)
    current = [r for r in rows if r["acquisition"] == NAMES[1]]
    assert len([r for r in current if r["family"] == "slewing_model"]) == 16
    assert all(r["quality_status"] == "missing_or_invalid_value" for r in current if r["family"] == "slewing_model")
    assert all(r["acquisition_quality_status"] == "not_assessed" for r in current)


def test_no_event_filesystem_inspection(tmp_path, monkeypatch):
    root = fixture(tmp_path)
    original = Path.stat
    def guarded_stat(path, *args, **kwargs):
        if root in path.parents and root / "metadata" not in path.parents and path != root / "metadata":
            raise AssertionError(f"Forbidden non-metadata input: {path}")
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, "stat", guarded_stat)
    execution, comparisons = tables(root, "1")
    assert execution and comparisons
