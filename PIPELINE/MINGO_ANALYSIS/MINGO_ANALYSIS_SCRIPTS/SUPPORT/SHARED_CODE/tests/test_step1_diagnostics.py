"""One station's plot and QA jobs run in order under an external profile."""
import subprocess
import pytest
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE import step1_diagnostics as diag


def test_sequential_jobs_and_disabled_route(monkeypatch, tmp_path):
    root = tmp_path / "station"
    root.mkdir()
    output = tmp_path / "plots"
    output.mkdir()
    calls = []
    monkeypatch.setattr(diag, "station_arguments", lambda *_: [
        "--station", "1", "--root", str(root), "--run-config", str(tmp_path / "run"),
        "--step1-config", str(tmp_path / "cfg"), "--minimum-free-bytes", "100"])
    monkeypatch.setattr(subprocess, "run", lambda argv, **kwargs: calls.append((argv, kwargs)))
    assert diag.run(tmp_path / "profile", "1", output, executable="python")
    assert len(calls) == 6
    assert [entry[0][4] for entry in calls[:5]] == ["--task"] * 5
    assert [entry[0][5] for entry in calls[:5]] == [str(i) for i in range(5)]
    assert all(entry[1] == {"check": True} for entry in calls)
    assert calls[-1][0][3] == diag.QA
    monkeypatch.setattr(diag, "station_arguments", lambda *_: None)
    assert diag.run(tmp_path / "profile", "1", output) is False
    assert len(calls) == 6


def test_overlap_and_failure_propagate(monkeypatch, tmp_path):
    root = tmp_path / "station"
    root.mkdir()
    monkeypatch.setattr(diag, "station_arguments", lambda *_: [
        "--station", "1", "--root", str(root), "--run-config", str(tmp_path / "run"),
        "--step1-config", str(tmp_path / "cfg"), "--minimum-free-bytes", "100"])
    with pytest.raises(ValueError, match="overlaps"):
        diag.run(tmp_path / "profile", "1", root)
    output = tmp_path / "plots"
    output.mkdir()
    monkeypatch.setattr(subprocess, "run", lambda *a, **k:
                        (_ for _ in ()).throw(subprocess.CalledProcessError(7, a[0])))
    with pytest.raises(subprocess.CalledProcessError) as err:
        diag.run(tmp_path / "profile", "1", output)
    assert err.value.returncode == 7


def test_plot_failure_does_not_suppress_other_tasks_or_qa(monkeypatch, tmp_path, capsys):
    root = tmp_path / "station"
    root.mkdir()
    output = tmp_path / "plots"
    output.mkdir()
    monkeypatch.setattr(diag, "station_arguments", lambda *_: [
        "--station", "1", "--root", str(root), "--run-config", str(tmp_path / "run"),
        "--step1-config", str(tmp_path / "cfg"), "--minimum-free-bytes", "100"])
    calls = []
    def invoke(argv, **kwargs):
        calls.append(argv)
        if argv[3] == diag.PLOT and argv[5] == "1":
            raise subprocess.CalledProcessError(7, argv)
    monkeypatch.setattr(subprocess, "run", invoke)
    with pytest.raises(subprocess.CalledProcessError) as err:
        diag.run(tmp_path / "profile", "1", output)
    assert err.value.returncode == 7
    assert len(calls) == 6
    assert [entry[5] for entry in calls[:5]] == [str(i) for i in range(5)]
    assert calls[-1][3] == diag.QA
    assert "plot Task 1 failed" in capsys.readouterr().err


@pytest.mark.parametrize("selection, expected_tasks, qar", [
    ("plots", list(range(5)), False),
    ("qar", [], True),
    *[(f"task-{n}", [n], False) for n in range(5)],
])
def test_independent_consumer_selection(monkeypatch, tmp_path, selection, expected_tasks, qar):
    root = tmp_path / "station"
    root.mkdir()
    output = tmp_path / "plots"
    output.mkdir()
    calls = []
    monkeypatch.setattr(diag, "station_arguments", lambda *_: [
        "--station", "1", "--root", str(root)])
    monkeypatch.setattr(subprocess, "run", lambda argv, **kwargs: calls.append(argv))
    assert diag.run(tmp_path / "profile", "1", output, only=selection)
    assert [int(cmd[5]) for cmd in calls if cmd[3] == diag.PLOT] == expected_tasks
    assert sum(cmd[3] == diag.QA for cmd in calls) == int(qar)
    assert len(calls) == len(expected_tasks) + int(qar)


def test_invalid_selection_before_any_io(monkeypatch, tmp_path):
    def unexpected(*args):
        pytest.fail("Invalid selector must not access the profile")
    monkeypatch.setattr(diag, "station_arguments", unexpected)
    with pytest.raises(ValueError, match="Unknown diagnostic selection"):
        diag.run(tmp_path / "profile", "1", tmp_path, only="task-5")
