"""Regression coverage for the extracted numerical and artifact contracts."""
from itertools import combinations

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE import (
    empty_acquisition, reconstruction_artifact, reconstruction_vertex_cover, step1_shared,
    reconstruction_raw_parser, reconstruction_config,
)


def test_legacy_reexports_are_the_same_implementations():
    for name in (
        "ACQUISITION_EXPOSURE_COLUMNS", "acquisition_exposure_intervals",
        "atomic_write_parquet", "capture_event_population", "require_event_ids",
        "reconstruction_input_metadata", "stamp_acquisition_exposure",
        "stamp_reconstruction_artifact", "validate_event_population",
    ):
        assert getattr(step1_shared, name) is getattr(reconstruction_artifact, name)
    assert empty_acquisition.acquisition_envelope is reconstruction_artifact.acquisition_envelope
    assert empty_acquisition.ENVELOPE == reconstruction_artifact.ENVELOPE
    assert step1_shared.select_exact_minimum_vertex_cover is reconstruction_vertex_cover.select_exact_minimum_vertex_cover


def test_minimum_vertex_cover_against_exhaustive_four_vertex_graphs():
    solver = reconstruction_vertex_cover.select_exact_minimum_vertex_cover
    vertices = tuple(range(4))
    all_pairs = tuple(combinations(vertices, 2))
    candidates = [c for size in range(5) for c in combinations(vertices, size)]
    for mask in range(1 << len(all_pairs)):
        edges = [(a, b, float(1 << i)) for i, (a, b) in enumerate(all_pairs) if mask & (1 << i)]
        def rank(candidate):
            degree = sum(int(a in candidate) + int(b in candidate) for a, b, _ in edges)
            severity = sum((int(a in candidate) + int(b in candidate)) * w for a, b, w in edges)
            return len(candidate), -degree, -severity, candidate
        covers = [c for c in candidates if all(a in c or b in c for a, b, _ in edges)]
        expected = list(min(covers, key=rank))
        assert solver(edges, lambda v: (v,)) == expected
        assert solver(list(reversed(edges)), lambda v: (v,)) == expected


def test_parser_and_config_reexports_are_the_same_implementations():
    for name in (
        "process_step1_raw_line", "step1_raw_line_contains_malformed_numbers",
        "step1_raw_values_have_valid_date", "step1_raw_values_have_valid_timestamp",
        "_normalize_step1_raw_line_for_numpy", "_parse_step1_raw_line_fast",
        "build_step1_raw_input_dataframe",
    ):
        assert getattr(step1_shared, name) is getattr(reconstruction_raw_parser, name)
    for name in (
        "apply_step1_task_parameter_overrides", "apply_step1_optional_parameter_overrides",
        "load_step1_filter_parameter_state", "resolve_step1_effective_task_config",
    ):
        assert getattr(step1_shared, name) is getattr(reconstruction_config, name)


def test_config_precedence_and_filter_ownership(tmp_path):
    task_dir = tmp_path / "TASK_3"
    task_dir.mkdir()
    parameters = task_dir / "config_parameters_task_3.csv"
    filters = task_dir / "filters.csv"
    plots = task_dir / "plots.csv"
    referenced = tmp_path / "TASK_2"
    referenced.mkdir()
    (referenced / "config_parameters_task_2.csv").write_text(
        "parameter,default,station_1\nreference,12,13\n", encoding="utf-8"
    )
    parameters.write_text(
        "parameter,default,station_1,source_task\n"
        "ordinary,2,3,\n"
        "owned,20,30,\n"
        "blank_filter,21,31,\n"
        "plot_wins,22,32,\n"
        "reference,,,task_2\n",
        encoding="utf-8",
    )
    filters.write_text(
        "parameter,default,station_1\nowned,4,5\nblank_filter,,\nplot_wins,6,7\n",
        encoding="utf-8",
    )
    plots.write_text("parameter,default,station_1\nplot_wins,8,9\n", encoding="utf-8")
    initial = {"ordinary": 1, "owned": 1, "blank_filter": 1, "plot_wins": 1}
    kwargs = dict(task_number=3, config_root=tmp_path,
                  parameter_config_file_path=parameters,
                  fallback_parameter_config_file_path=tmp_path / "unused.csv",
                  filter_parameter_config_file_path=filters,
                  plot_parameter_config_file_path=plots,
                  log_fn=lambda *_: None)
    resolve = reconstruction_config.resolve_step1_effective_task_config
    assert resolve(initial, station_id="1", **kwargs) == {
        "ordinary": 3, "owned": 5, "blank_filter": 1, "plot_wins": 9, "reference": 13,
    }
    assert resolve(initial, station_id="0", **kwargs) == {
        "ordinary": 2, "owned": 4, "blank_filter": 1, "plot_wins": 8, "reference": 12,
    }
    assert resolve(initial, station_id="1", use_filter_parameter_config=False, **kwargs) == {
        "ordinary": 3, "owned": 30, "blank_filter": 31, "plot_wins": 9, "reference": 13,
    }
    assert initial == {"ordinary": 1, "owned": 1, "blank_filter": 1, "plot_wins": 1}


def test_essential_entrypoints_do_not_import_legacy_shared_modules():
    """Use a fresh interpreter, not pytest's already-populated module cache."""
    from pathlib import Path
    import subprocess
    import sys

    scripts = Path(__file__).resolve().parents[3]
    step = scripts / "STAGES/STAGE_1/EVENT_DATA/STEP_1"
    names = ("script_0_acq_to_raw", "script_1_raw_to_clean",
             "script_2_clean_to_cal", "script_3_cal_to_list", "script_4_list_to_fit")
    paths = [step / "COIN_TRIGGER" / f"TASK_{i}" / (name + ".py")
             for i, name in enumerate(names)]
    paths.append(step / "guide_essential.py")
    probe = """
import runpy
import sys
for path in sys.argv[1:]:
    runpy.run_path(path, run_name="__essential_import_probe__")
    forbidden = [name for name in sys.modules
                 if name.rsplit(".", 1)[-1] in ("step1_shared", "empty_acquisition")]
    if forbidden:
        raise AssertionError(f"{path}: legacy modules imported: {forbidden}")
"""
    result = subprocess.run(
        [sys.executable, "-c", probe, *map(str, paths)],
        cwd=scripts.parents[2], capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_essential_task_numerical_configs_ignore_legacy_join_controls(monkeypatch):
    from pathlib import Path
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE import (
        essential_task2_config, essential_task3_config, essential_task4_config,
    )
    scripts=Path(__file__).resolve().parents[3]
    config_root=scripts/"SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1"
    c=299.792458
    geometry={"z_mm":[0.,90.,190.,420.],"c_mm_ns":c,"tdiff_to_x":.666666667*c,"strip_length_mm":300.}
    for task,module,extra in (
        (2,essential_task2_config,()),
        (3,essential_task3_config,()),
        (4,essential_task4_config,(geometry,)),
    ):
        directory=config_root/f"TASK_{task}"
        expected=module.load_config(directory,"1",*extra)
        resolve=module.resolve_step1_effective_task_config

        def overridden(*args,_resolve=resolve,**kwargs):
            result=_resolve(*args,**kwargs)
            result["joined_analysis_files"]=17
            result["joined_analysis_time_tolerance_hours"]=99
            return result

        with monkeypatch.context() as patch:
            patch.setattr(module,"resolve_step1_effective_task_config",overridden)
            assert module.load_config(directory,"1",*extra)==expected
