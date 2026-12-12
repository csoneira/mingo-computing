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
    monkeypatch.setattr(handoff, "deliver_sealed_dat", deliver)
    return calls, tmp_path


def test_closed_exclusive_delivery_and_duplicate(route):
    calls, tmp = route
    source = tmp / "mi01_20250101000000.dat"
    destination = tmp / "legacy" / source.name
    result = handoff.deliver_closed_output(tmp / "profile", "1", source,
        producer="hld", closed=True, exclusive=True, legacy_destination=destination)
    assert result.name == source.name
    assert calls == [((source, str(tmp / "root"), "1", 100),
                      {"run_config": str(tmp / "run.csv")})]
    destination.parent.mkdir()
    destination.touch()
    with pytest.raises(FileExistsError, match="legacy"):
        handoff.deliver_closed_output(tmp / "profile", "1", source,
            producer="hld", closed=True, exclusive=True, legacy_destination=destination)
    assert len(calls) == 1


@pytest.mark.parametrize("override, error", [
    ({"closed": False}, "closed exclusive"),
    ({"exclusive": False}, "closed exclusive"),
    ({"reprocessing": True}, "Reprocessing"),
    ({"producer": "simulation"}, "station 0"),
    ({"producer": "unknown"}, "Unknown"),
])
def test_exclusions_precede_ingress(route, override, error):
    calls, tmp = route
    kwargs = {"producer": "hld", "closed": True, "exclusive": True,
              "legacy_destination": tmp / "legacy/file.dat", **override}
    with pytest.raises(ValueError, match=error):
        handoff.deliver_closed_output(tmp / "profile", "1", tmp / "file.dat", **kwargs)
    assert calls == []


def test_disabled_and_busy_are_not_success(route, monkeypatch):
    calls, tmp = route
    monkeypatch.setattr(handoff, "station_arguments", lambda *_: None)
    assert handoff.deliver_closed_output(tmp / "profile", "1", tmp / "file.dat",
        producer="physical", closed=True, exclusive=True,
        legacy_destination=tmp / "legacy/file.dat") is None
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
            producer="physical", closed=True, exclusive=True,
            legacy_destination=tmp / "legacy/file.dat")
