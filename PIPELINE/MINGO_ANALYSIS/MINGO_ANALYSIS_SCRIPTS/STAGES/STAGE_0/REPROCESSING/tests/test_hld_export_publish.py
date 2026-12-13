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


@pytest.mark.skipif(shutil.which("octave") is None, reason="Octave unavailable")
@pytest.mark.parametrize("extra_hld,decoder_result,expected_success", [
    (False, "none", True), (True, "none", False), (False, "No events", False),
])
def test_actual_octave_single_hld_control_flow_with_stub_decoder(
    tmp_path, extra_hld, decoder_result, expected_success
):
    """Exercise the real selection function; decoder is deliberately stubbed."""
    software = Path(__file__).resolve().parents[1] / "UNPACKER_ZERO_STAGE_FILES/software"
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    (stubs / "initFileHandler.m").write_text(
        "function files=initFileHandler(~, listing, ~)\n"
        "names=strsplit(strtrim(listing), sprintf('\\n'));\n"
        "files=struct('fileName', {}, 'fileNameExt', {});\n"
        "for k=1:numel(names)\n"
        " if isempty(names{k}); continue; end\n"
        " [~,stem,ext]=fileparts(names{k});\n"
        " files(k,1).fileName=stem; files(k,1).fileNameExt=[stem ext];\n"
        "end\nend\n"
    )
    (stubs / "getBarOS.m").write_text("function b=getBarOS(~); b='/'; end\n")
    (stubs / "write2log.m").write_text("function write2log(varargin); end\n")
    (stubs / "setSemaphore.m").write_text("function [s,r]=setSemaphore(varargin); s=0; r=''; end\n")
    (stubs / "remSemaphore.m").write_text("function [s,r]=remSemaphore(varargin); s=0; r=''; end\n")
    (stubs / "mkdirOS.m").write_text("function mkdirOS(p,varargin); mkdir(p); end\n")
    (stubs / "mvOS.m").write_text(
        "function mvOS(src,dst,name,varargin); movefile([src name],[dst name]); end\n"
    )
    (stubs / "unpackTRB3.m").write_text(
        f"function result=unpackTRB3(varargin); result='{decoder_result}'; end\n"
    )
    source = tmp_path / "in"
    output = tmp_path / "out"
    source.mkdir()
    output.mkdir()
    (source / f"{NAME}.hld").write_bytes(b"stub only")
    if extra_hld:
        (source / "mi0126317171354.hld").write_bytes(b"other")
    script = tmp_path / "control.m"
    script.write_text(
        f"addpath('{software / 'daq'}'); addpath('{stubs}');\n"
        "setenv('MINGO_HLD_STAGED_EXPORT','1');\n"
        f"setenv('MINGO_HLD_SELECTED','{NAME}.hld');\n"
        "conf=struct('OS','linux','logs',struct(),'alarms',[],"
        "'Versioning',[],'INTERPRETER','octave');\n"
        f"unpackerTRB3LunchContinuous({{conf,'{source}/','{output}/',"
        "'*.hld',struct(),100,0,1,0,1});\n"
    )
    result = subprocess.run(["octave", "--quiet", "--no-gui", str(script)],
                            capture_output=True, text=True, timeout=15,
                            env={**os.environ, "HOME": str(tmp_path)})
    assert (result.returncode == 0) is expected_success, result.stderr
    if extra_hld:
        assert "exactly one selected HLD" in result.stderr
    if decoder_result != "none" and not extra_hld:
        assert "staged unpack failed" in result.stderr


@pytest.mark.skipif(shutil.which("octave") is None, reason="Octave unavailable")
def test_actual_decoder_rejects_empty_hld_without_interactive_stop(tmp_path):
    software = Path(__file__).resolve().parents[1] / "UNPACKER_ZERO_STAGE_FILES/software"
    (tmp_path / f"{NAME}.hld").write_bytes(b"")
    script = tmp_path / "empty_decoder.m"
    script.write_text(
        f"addpath('{software / 'daq'}');\n"
        "setenv('MINGO_HLD_STAGED_EXPORT','1');\n"
        f"result=unpackTRB3({{'{tmp_path}/'}},{{'{tmp_path}/'}},{{'{NAME}'}},"
        "struct(),100,0,'octave','linux');\n"
        "assert(strcmp(result,'No events'));\n"
    )
    result = subprocess.run(["octave", "--quiet", "--no-gui", str(script)],
                            capture_output=True, text=True, timeout=15,
                            env={**os.environ, "HOME": str(tmp_path)})
    assert result.returncode == 0, result.stderr
