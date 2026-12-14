"""Producer handoff refuses ambiguous ownership before touching ingress."""
from pathlib import Path
import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE import step1_producer_handoff as handoff


@pytest.fixture
def route(monkeypatch, tmp_path):
    calls = []
    def profile(_path, station):
        return ["--station", station, "--root", str(tmp_path / "root"),
                "--run-config", str(tmp_path / "run.csv"),
                "--step1-config", str(tmp_path / "step1.yaml"),
                "--minimum-free-bytes", "100", "--max-files", "1"]
    def deliver(*args, **kwargs):
        calls.append((args, kwargs))
        return tmp_path / "root/inbox/mi01_20250101000000.dat"
    monkeypatch.setattr(handoff, "station_arguments", profile)
    monkeypatch.setattr(handoff, "station_enabled", lambda *_: True)
    monkeypatch.setattr(handoff, "deliver_sealed_dat", deliver)
    return calls, tmp_path


def test_closed_exclusive_delivery_and_duplicate(route):
    calls, tmp = route
    source = tmp / "mi01_20250101000000.dat"
    destination = tmp / "legacy" / source.name
    result = handoff.deliver_closed_output(tmp / "profile", "1", source,
        producer="hld", closed=True, exclusive=True, legacy_reconciled=True, legacy_destination=destination)
    assert result.name == source.name
    assert calls == [((source, str(tmp / "root"), "1", 100),
                      {"run_config": str(tmp / "run.csv")})]
    destination.parent.mkdir()
    destination.touch()
    with pytest.raises(FileExistsError, match="legacy"):
        handoff.deliver_closed_output(tmp / "profile", "1", source,
            producer="hld", closed=True, exclusive=True, legacy_reconciled=True, legacy_destination=destination)
    assert len(calls) == 1


@pytest.mark.parametrize("override, error", [
    ({"closed": False}, "closed exclusive"),
    ({"exclusive": False}, "closed exclusive"),
    ({"legacy_reconciled": False}, "Historical acquisition"),
    ({"reprocessing": "false"}, "Reprocessing"),
    ({"reprocessing": True}, "Reprocessing"),
    ({"producer": "simulation"}, "station 0"),
    ({"producer": "unknown"}, "Unknown"),
])
def test_exclusions_precede_ingress(route, override, error):
    calls, tmp = route
    kwargs = {"producer": "hld", "closed": True, "exclusive": True, "legacy_reconciled": True,
              "legacy_destination": tmp / "legacy/file.dat", **override}
    with pytest.raises(ValueError, match=error):
        handoff.deliver_closed_output(tmp / "profile", "1", tmp / "file.dat", **kwargs)
    assert calls == []


def test_disabled_and_busy_are_not_success(route, monkeypatch):
    calls, tmp = route
    monkeypatch.setattr(handoff, "station_arguments", lambda *_: None)
    with pytest.raises(BlockingIOError, match="paused"):
        handoff.deliver_closed_output(tmp / "profile", "1", tmp / "file.dat",
            producer="physical", closed=True, exclusive=True, legacy_reconciled=True,
            legacy_destination=tmp / "legacy/file.dat")
    assert calls == []
    monkeypatch.setattr(handoff, "station_arguments", lambda *_: [
        "--station", "1", "--root", str(tmp / "root"),
        "--run-config", str(tmp / "run.csv"),
        "--step1-config", str(tmp / "step1.yaml"),
        "--minimum-free-bytes", "100"])
    def busy(*_args, **_kwargs):
        raise BlockingIOError("writer busy")
    monkeypatch.setattr(handoff, "deliver_sealed_dat", busy)
    with pytest.raises(BlockingIOError, match="busy"):
        handoff.deliver_closed_output(tmp / "profile", "1", tmp / "file.dat",
            producer="physical", closed=True, exclusive=True, legacy_reconciled=True,
            legacy_destination=tmp / "legacy/file.dat")


def test_filtered_canonical_route_never_falls_back(route, monkeypatch):
    calls, tmp = route
    monkeypatch.setattr(handoff, "station_enabled", lambda *_: False)
    source = tmp / "mi0126317171353.dat"
    source.write_bytes(b"closed fixture")
    destination = tmp / "legacy" / source.name
    with pytest.raises(BlockingIOError, match="excluded by run matrix"):
        handoff.deliver_closed_output(tmp / "profile", "1", source,
            producer="physical", closed=True, exclusive=True,
            legacy_reconciled=True, legacy_destination=destination)
    assert source.read_bytes() == b"closed fixture"
    assert not destination.exists()
    assert calls == []


def test_real_handoff_and_pause_preserve_single_owner(tmp_path):
    import yaml
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA import guide_step1 as guide

    root = guide.prepare_root(tmp_path / "station", "0", True)
    source_dir = tmp_path / "sealed"
    source_dir.mkdir()
    source = source_dir / "mi0000001000000.dat"
    source.write_text("# param_hash=fixture\n")
    registry = tmp_path / "registry.csv"
    registry.write_text("file_name,param_hash,z_plane_1,z_plane_2,z_plane_3,z_plane_4\n"
                        + source.name + ",fixture,0,90,190,420\n")
    step1 = tmp_path / "step1.yaml"
    step1.write_text("event_data_step1_run_matrix: {enabled: false}\n")
    profile = tmp_path / "operations.yaml"
    data = {"activation_enabled": False, "stations": {"0": {
        "enabled": True, "root": str(root), "simulation_registry": str(registry),
        "step1_config": str(step1), "minimum_free_bytes": 1}}}
    profile.write_text(yaml.safe_dump(data))
    legacy = tmp_path / "legacy" / source.name
    kwargs = dict(producer="simulation", closed=True, exclusive=True,
                  legacy_reconciled=True, legacy_destination=legacy)
    with pytest.raises(BlockingIOError, match="paused"):
        handoff.deliver_closed_output(profile, "0", source, **kwargs)
    assert source.is_file() and not legacy.exists()
    data["activation_enabled"] = True
    profile.write_text(yaml.safe_dump(data))
    target = handoff.deliver_closed_output(profile, "0", source, **kwargs)
    assert target == root / "inbox" / source.name
    assert target.read_text() == "# param_hash=fixture\n"
    assert not source.exists() and not legacy.exists()
    assert not list((root / "working").iterdir())
