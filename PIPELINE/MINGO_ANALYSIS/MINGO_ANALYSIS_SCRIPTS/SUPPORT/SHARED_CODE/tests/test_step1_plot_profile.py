"""Configuration, disabled-work and immutable output contracts for Step 1 plots."""
from pathlib import Path
import yaml
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.plot_profile import GROUPS, load_profile
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY import plot_latest


@pytest.mark.parametrize("task", range(5))
def test_default_profile_is_complete_and_expensive_groups_disabled(task):
    profile = load_profile(task)
    assert profile.mode == "latest_completed"
    assert profile.formats == ("png",)
    assert profile.groups <= set(GROUPS[task])
    assert not profile.groups & {"element_correlations", "pattern_correlations",
                                 "element_pattern_correlations", "track_correlations",
                                 "by_plane_combination"}


def test_profile_rejects_unknown_switch_and_missing_format(tmp_path):
    config = {"plot_mode": "latest_completed", "save_png": True, "save_pdf": False,
              "plots": {key: False for key in GROUPS[4]}}
    path = tmp_path / "config.yaml"
    config["plots"]["invented"] = True
    path.write_text(yaml.safe_dump(config))
    with pytest.raises(ValueError, match="group"):
        load_profile(4, path)
    del config["plots"]["invented"]
    config["plots"]["track_quality"] = True
    config["save_png"] = False
    path.write_text(yaml.safe_dump(config))
    with pytest.raises(ValueError, match="PNG or PDF"):
        load_profile(4, path)


def test_disabled_dispatch_never_inspects_station_payload(tmp_path):
    root = tmp_path / "station"
    root.mkdir()
    output = tmp_path / "plots"
    output.mkdir()
    config = {"plot_mode": "none", "save_png": False, "save_pdf": False,
              "plots": {key: False for key in GROUPS[2]}}
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(config))
    assert plot_latest.run(2, {"1": root}, output, config=path) == [
        {"station": "1", "status": "disabled"}]
    assert list(output.iterdir()) == []


def test_pdf_artifact_signature(tmp_path):
    path = tmp_path / "figure.pdf"
    path.write_bytes(b"not pdf")
    with pytest.raises(ValueError, match="PDF"):
        plot_latest._artifact(path)
    path.write_bytes(b"%PDF-1.4\n")
    plot_latest._artifact(path)


def test_interrupted_publication_never_starts_renderer(tmp_path):
    root = tmp_path / "station"
    (root / "working").mkdir(parents=True)
    (root / "lake/PARQUET_LAKE/TASK_4").mkdir(parents=True)
    (root / ".essential-step1-v3-station-1").touch()
    (root / "working/.publishing").touch()
    output = tmp_path / "plots"
    output.mkdir()
    calls = []
    result = plot_latest.run(4, {"1": root}, output,
                             execute=lambda *args, **kwargs: calls.append(args))
    assert result[0]["status"] == "error"
    assert "Publication" in result[0]["error"]
    assert calls == []


def test_task4_activity_only_does_not_read_science_or_topology(tmp_path):
    import numpy as np
    import pandas as pd
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.COIN_TRIGGER.TASK_4.final_plots_task_4 import render

    class View:
        name = "mi0126317171353"

        def read(self, product, columns):
            assert product == "fitted"
            assert not any("res" in column or "track" in column for column in columns)
            return pd.DataFrame({"event_id": [0], "datetime": ["2026-11-13"],
                                 "acquisition_type": [1], "param_hash": ["a"],
                                 "activity_1bit_pre": np.array([1], dtype=np.uint8),
                                 "activity_1bit_filter": np.array([1], dtype=np.uint8),
                                 "activity_1bit_pos": np.array([1], dtype=np.uint8)})

        def verify_unchanged(self):
            pass

        def track_plane_topology(self, frame):
            raise AssertionError("Disabled topology was read")

    render(View(), tmp_path, groups={"activity_before_after"})
    assert {p.name for p in tmp_path.iterdir()} == {"activity_before_after.png", "activity_counts.csv"}
