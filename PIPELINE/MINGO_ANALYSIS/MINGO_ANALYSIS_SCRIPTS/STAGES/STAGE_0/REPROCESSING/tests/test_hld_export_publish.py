"""Isolated opt-in HLD close and durable publication fixtures."""
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_0.REPROCESSING import hld_export_publish as publisher

NAME = "mi0126317171353"


def test_closed_stage_publication_and_no_clobber(tmp_path):
    stage = tmp_path / f".{NAME}.dat.hld-stage"
    final = tmp_path / f"{NAME}.dat"
    stage.write_bytes(b"unchanged DAT payload\n")
    receipt = publisher.publish(stage, final, f"{NAME}.hld", f"{NAME}.mat")
    assert final.read_bytes() == b"unchanged DAT payload\n"
    assert not stage.exists()
    data = json.loads(receipt.read_text())
    assert data["file_name"] == final.name and data["selected_hld"] == f"{NAME}.hld"
    with pytest.raises(FileExistsError):
        publisher.publish(stage, final, f"{NAME}.hld", f"{NAME}.mat")


def test_wrong_association_and_interrupted_receipt(tmp_path, monkeypatch):
    stage = tmp_path / f".{NAME}.dat.hld-stage"
    final = tmp_path / f"{NAME}.dat"
    stage.write_bytes(b"payload")
    with pytest.raises(ValueError, match="identity"):
        publisher.publish(stage, final, f"{NAME}.hld", "other.mat")
    original = publisher._write_receipt
    def fail(_path, _payload):
        raise OSError("receipt interrupted")
    monkeypatch.setattr(publisher, "_write_receipt", fail)
    with pytest.raises(OSError, match="receipt interrupted"):
        publisher.publish(stage, final, f"{NAME}.hld", f"{NAME}.mat")
    assert stage.is_file() and final.is_file()
    monkeypatch.setattr(publisher, "_write_receipt", original)
    with pytest.raises(FileExistsError):
        publisher.publish(stage, final, f"{NAME}.hld", f"{NAME}.mat")


@pytest.mark.skipif(shutil.which("octave") is None, reason="Octave unavailable")
def test_octave_opt_in_stages_exact_legacy_bytes(tmp_path):
    software = Path(__file__).resolve().parents[1] / "UNPACKER_ZERO_STAGE_FILES/software"
    source = tmp_path / "mat"
    source.mkdir()
    lookup = tmp_path / "lookup"
    lookup.mkdir()
    legacy = tmp_path / "legacy"
    legacy.mkdir()
    staged = tmp_path / "staged"
    staged.mkdir()
    (lookup / "TESTexport2asic.m").write_text("fprintf(fp, '1 2 3\\n');\n")
    script = tmp_path / "fixture.m"
    script.write_text(
        f"addpath('{software / 'daq'}'); addpath('{software / 'utils/IO'}');\n"
        f"dummy=1; save('-mat', '{source / (NAME + '.mat')}', 'dummy');\n"
        f"exportASCIData({{'{source}/', '{legacy}/', 0, '{lookup}/', 'TEST'}});\n"
        f"setenv('MINGO_HLD_STAGED_EXPORT', '1');\n"
        f"setenv('MINGO_HLD_SOURCE_MAT', '{NAME}.mat');\n"
        f"exportASCIData({{'{source}/', '{staged}/', 0, '{lookup}/', 'TEST'}});\n"
    )
    result = subprocess.run(["octave", "--quiet", "--no-gui", str(script)],
                            capture_output=True, text=True, timeout=30,
                            env={**os.environ, "HOME": str(tmp_path)})
    assert result.returncode == 0, result.stderr
    final = staged / f"{NAME}.dat"
    stage = staged / f".{NAME}.dat.hld-stage"
    assert not final.exists() and stage.read_bytes() == (legacy / final.name).read_bytes()
    publisher.publish(stage, final, f"{NAME}.hld", f"{NAME}.mat")
    assert final.read_bytes() == (legacy / final.name).read_bytes()


def test_same_station_different_acquisition_is_not_a_valid_receipt(tmp_path):
    stage = tmp_path / f".{NAME}.dat.hld-stage"
    final = tmp_path / f"{NAME}.dat"
    stage.write_bytes(b"payload")
    with pytest.raises(ValueError, match="selected HLD identity"):
        publisher.publish(stage, final, "mi0126317171354.hld", f"{NAME}.mat")
    assert stage.is_file() and not final.exists()


@pytest.mark.skipif(shutil.which("octave") is None, reason="Octave unavailable")
def test_staged_export_refuses_station_lookup_fallback(tmp_path):
    software = Path(__file__).resolve().parents[1] / "UNPACKER_ZERO_STAGE_FILES/software"
    source = tmp_path / "mat"
    source.mkdir()
    lookup = tmp_path / "lookup"
    lookup.mkdir()
    output = tmp_path / "out"
    output.mkdir()
    (lookup / "mingo01export2asic.m").write_text("fprintf(fp, 'wrong station\\n');\n")
    script = tmp_path / "fixture.m"
    script.write_text(
        f"addpath('{software / 'daq'}'); addpath('{software / 'utils/IO'}');\n"
        f"dummy=1; save('-mat', '{source / (NAME + '.mat')}', 'dummy');\n"
        "setenv('MINGO_HLD_STAGED_EXPORT', '1');\n"
        f"setenv('MINGO_HLD_SOURCE_MAT', '{NAME}.mat');\n"
        f"exportASCIData({{'{source}/', '{output}/', 0, '{lookup}/', 'MISSING'}});\n"
    )
    result = subprocess.run(["octave", "--quiet", "--no-gui", str(script)],
                            capture_output=True, text=True, timeout=30,
                            env={**os.environ, "HOME": str(tmp_path)})
    assert result.returncode != 0
    assert "exact station script" in result.stderr
    assert not list(output.iterdir())
