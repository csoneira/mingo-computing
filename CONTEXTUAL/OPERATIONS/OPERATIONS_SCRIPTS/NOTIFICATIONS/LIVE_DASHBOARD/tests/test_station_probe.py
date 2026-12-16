import subprocess
from pathlib import Path
from types import SimpleNamespace
import pytest
from ..station_probe import parse_observation, probe, status_color


@pytest.mark.parametrize("ssh,running,age,color",[
    ("connected",True,10800,"green"),("connected",True,10801,"purple"),
    ("connected",True,None,"purple"),("connected",True,-1,"purple"),
    ("connected",False,1,"orange"),("connected",None,1,"gray"),
    ("failed",None,None,"red"),("unknown",None,None,"gray")])
def test_reference_colors(ssh,running,age,color):
    assert status_color(ssh,running,age)==color


def test_probe_parser_and_transport(tmp_path):
    cfg=tmp_path/"ssh-config"
    cfg.touch()
    def run(argv,**kwargs):
        assert "StrictHostKeyChecking=yes" in argv and "BatchMode=yes" in argv
        assert kwargs["timeout"]==12
        assert argv[-2]=="mingo01"
        assert "mi01*.dat*" in argv[-1]
        assert "pgrep" in argv[-1]
        return SimpleNamespace(stdout="MINGO_PROBE_V1\nprocess=0\nfile=present 20000 10000 mi0126350001757.dat\n",returncode=0)
    row=probe(1,cfg,run=run)
    assert row["color"]=="green" and row["age_seconds"]==10000
    assert parse_observation("",255)["ssh"]=="failed"
    assert parse_observation("MINGO_PROBE_V1\nprocess=2\nfile=missing\n",0)["running"] is None
    assert parse_observation("MINGO_PROBE_V1\nprocess=0\nfile=missing\n",0)["file_state"]=="missing"
    assert probe(1,tmp_path/"absent",run=run)["color"]=="gray"
    def timeout(*a,**kw):
        raise subprocess.TimeoutExpired(a,12)
    assert probe(1,cfg,run=timeout)["color"]=="gray"
    with pytest.raises(ValueError):
        probe(0,cfg,run=run)
