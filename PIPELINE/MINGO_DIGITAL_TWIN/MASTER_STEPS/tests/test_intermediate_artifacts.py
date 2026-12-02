"""Reject incomplete inputs and preserve the last committed output."""

import json
from pathlib import Path
import sys

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from STEP_SHARED import sim_utils_io as io  # noqa: E402
from STEP_SHARED import publication  # noqa: E402
from STEP_FINAL import step_final_daq_to_station_dat as final  # noqa: E402


@pytest.mark.parametrize("missing", [False, True])
def test_bad_chunk_manifest_cannot_publish_downstream(tmp_path, missing):
    chunk = tmp_path / "input.pkl"
    pd.DataFrame({"a": [1]}).to_pickle(chunk)
    manifest = tmp_path / "input.chunks.json"
    manifest.write_text(json.dumps({
        "version": 1,
        "chunks": [str(chunk), str(tmp_path / "missing.pkl")] if missing else [str(chunk)],
        "row_count": 2,
    }))
    frames, _, _ = io.iter_input_frames(manifest, 1)
    output = tmp_path / "output"
    with pytest.raises(io.IncompleteArtifactError, match="declared chunk" if missing else "expected 2 rows"):
        io.write_chunked_output(frames, output, "output", "pkl", 1, {})
    assert not io.sim_run_has_data(output)


def test_failed_republication_preserves_existing_manifest_and_chunks(tmp_path):
    path, _, _ = io.write_chunked_output([pd.DataFrame({"a": [1]})], tmp_path, "out", "pkl", 1, {})

    def interrupted():
        yield pd.DataFrame({"a": [2]})
        raise RuntimeError("interruption")

    with pytest.raises(RuntimeError, match="interruption"):
        io.write_chunked_output(interrupted(), tmp_path, "out", "pkl", 1, {})
    frames, _, _ = io.iter_input_frames(path, 1)
    assert [frame["a"].tolist() for frame in frames] == [[1]]


def test_single_file_interruption_hides_mixed_data_and_metadata(tmp_path, monkeypatch):
    path = tmp_path / "out.csv"
    io.save_with_metadata(pd.DataFrame({"a": [1]}), path, {"version": 1}, "csv")
    replace = publication.os.replace

    def interrupt_data(src, dst):
        if dst == path:
            raise OSError("interruption")
        return replace(src, dst)

    with monkeypatch.context() as patch:
        patch.setattr(publication.os, "replace", interrupt_data)
        with pytest.raises(OSError, match="interruption"):
            io.save_with_metadata(pd.DataFrame({"a": [2]}), path, {"version": 2}, "csv")
    with pytest.raises(io.IncompleteArtifactError, match="Unfinished publication"):
        io.load_with_metadata(path)
    publication.recover_publication(io._publication_journal(path))
    frame, metadata = io.load_with_metadata(path)
    assert frame["a"].tolist() == [2]
    assert metadata == {"version": 2}


def test_final_requires_all_channels_and_preserves_zero_values():
    channels = dict.fromkeys(final.PAYLOAD_CHANNELS, 0)
    assert len(final.build_payload(channels).split()) == 64
    missing = final.PAYLOAD_CHANNELS[-1]
    del channels[missing]
    with pytest.raises(ValueError, match=missing):
        final.require_payload_channels(channels)
    with pytest.raises(KeyError, match=missing):
        final.build_payload(channels)


def test_final_checks_later_chunks_after_filling_sampling_window(tmp_path):
    chunk = tmp_path / "input.pkl"
    pd.DataFrame([dict.fromkeys(final.PAYLOAD_CHANNELS, 0)]).to_pickle(chunk)
    manifest = tmp_path / "input.chunks.json"
    manifest.write_text(json.dumps({
        "version": 1,
        "chunks": [str(chunk), str(tmp_path / "missing.pkl")],
        "row_count": 1,
    }))

    class StartAtFirstRow:
        def integers(self, *args):
            return 0

    with pytest.raises(io.IncompleteArtifactError, match="missing.pkl"):
        final.sample_payloads_sequential([manifest], 1, 1, StartAtFirstRow(), total_rows=1)


def test_registry_selection_ignores_runs_with_unpublished_chunks(tmp_path):
    from STEP_SHARED.sim_utils_registry import latest_sim_run, random_sim_run, save_sim_run_registry

    complete = tmp_path / "SIM_RUN_001"
    incomplete = tmp_path / "SIM_RUN_002"
    io.write_chunked_output([pd.DataFrame({"a": [1]})], complete, "out", "pkl", 1, {})
    staging = io.new_chunk_directory(incomplete, "out")
    pd.DataFrame({"a": [2]}).to_pickle(staging / "part_0000.pkl")
    save_sim_run_registry(tmp_path, {"runs": [
        {"sim_run": complete.name, "created_at": "2026-01-01"},
        {"sim_run": incomplete.name, "created_at": "2026-01-02"},
    ]})
    assert latest_sim_run(tmp_path) == complete.name
    assert random_sim_run(tmp_path, seed=0) == complete.name
