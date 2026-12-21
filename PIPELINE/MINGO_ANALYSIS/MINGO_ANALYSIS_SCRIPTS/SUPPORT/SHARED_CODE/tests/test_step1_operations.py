"""Station-only compatibility without implicit activation or path inference."""
import os
import subprocess
import sys
import yaml
import pytest
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_operations import LAUNCHER, station_arguments


def fixture(tmp_path):
    root=tmp_path/"station 1"
    root.mkdir()
    run=tmp_path/"run config.csv"
    run.touch()
    step1=tmp_path/"step1.yaml"
    step1.write_text(yaml.safe_dump({"event_data_step1_run_matrix":{
        "enabled":True,"mode":"whitelist","default_tasks":[],"stations":{"1":[]}}}))
    profile=tmp_path/"operations.yaml"
    data={"activation_enabled":True,"stations":{"1":{
        "enabled":True,"root":str(root),"run_config":str(run),
        "step1_config":str(step1),"minimum_free_bytes":100,"max_files":1},
        "2":{"enabled":False}}}
    profile.write_text(yaml.safe_dump(data))
    return profile,data


def test_explicit_arguments_and_station_exclusion(tmp_path):
    profile,data=fixture(tmp_path)
    argv=station_arguments(profile,"1")
    assert argv[:2]==["--station","1"]
    assert argv[argv.index("--root")+1]==data["stations"]["1"]["root"]
    assert argv[argv.index("--run-config")+1]==data["stations"]["1"]["run_config"]
    assert argv[argv.index("--minimum-free-bytes")+1]=="100"
    assert station_arguments(profile,"2") is None
    with pytest.raises(ValueError,match="no explicit"):
        station_arguments(profile,"3")


def test_bounded_reference_policy_is_explicit(tmp_path):
    profile,data=fixture(tmp_path)
    data["stations"]["1"]["reference_max_age_hours"]=48
    profile.write_text(yaml.safe_dump(data))
    argv=station_arguments(profile,"1")
    assert argv[argv.index("--reference-max-age-hours")+1]=="48"
    data["stations"]["1"]["reference_max_age_hours"]=169
    profile.write_text(yaml.safe_dump(data))
    with pytest.raises(ValueError,match="reference age"):
        station_arguments(profile,"1")


@pytest.mark.parametrize("change",["overlap","wrong_registry","relative_root","boolean_reserve"])
def test_invalid_profile_fails_closed(tmp_path,change):
    profile,data=fixture(tmp_path)
    route=data["stations"]["1"]
    if change=="overlap":
        data["stations"]["2"]=dict(route)
    elif change=="wrong_registry":
        route["simulation_registry"]=route.pop("run_config")
    elif change=="relative_root":
        route["root"]="relative"
    else:
        route["minimum_free_bytes"]=True
    profile.write_text(yaml.safe_dump(data))
    with pytest.raises((OSError,ValueError)):
        station_arguments(profile,"1")


def test_station0_requires_registry(tmp_path):
    profile,data=fixture(tmp_path)
    route=data["stations"].pop("1")
    data["stations"]["0"]=route
    profile.write_text(yaml.safe_dump(data))
    with pytest.raises(ValueError,match="routing keys"):
        station_arguments(profile,"0")
    route["simulation_registry"]=route.pop("run_config")
    profile.write_text(yaml.safe_dump(data))
    argv=station_arguments(profile,"0")
    assert "--simulation-registry" in argv and "--run-config" not in argv


def invoke(*args,profile=None):
    env={**os.environ,"PYTHON_BIN":sys.executable}
    env.pop("MINGO_STEP1_OPERATIONS_CONFIG",None)
    if profile is not None:
        env["MINGO_STEP1_OPERATIONS_CONFIG"]=str(profile)
    return subprocess.run(["bash",str(LAUNCHER),*args],env=env,capture_output=True,text=True,timeout=15)


def test_station_only_needs_profile_and_no_implicit_activation(tmp_path):
    profile,data=fixture(tmp_path)
    result=invoke("-s","1")
    assert result.returncode==2 and "explicit operational profile" in result.stderr
    data["activation_enabled"]=False
    profile.write_text(yaml.safe_dump(data))
    result=invoke("-s","1",profile=profile)
    assert result.returncode==0 and "explicitly disabled" in result.stdout
    assert list((tmp_path/"station 1").iterdir())==[]


def test_original_cron_invocation_resolves_explicit_profile(tmp_path):
    profile,data=fixture(tmp_path)
    # Enabled operational route, but deliberately excluded by numerical run matrix.
    # This proves argument transport including spaces without touching station data.
    for argv in [("-s","1"),("1",)]:
        result=invoke(*argv,profile=profile)
        assert result.returncode==0, result.stderr
        assert "disabled by run matrix" in result.stdout
    assert list((tmp_path/"station 1").iterdir())==[]


def test_profile_and_direct_arguments_cannot_mix(tmp_path):
    profile,data=fixture(tmp_path)
    result=invoke("-s","1","--operations-config",str(profile),"--root",str(tmp_path))
    assert result.returncode==2 and "Do not mix" in result.stderr


def test_invalid_limit_rejected_before_delivery(tmp_path):
    profile,data=fixture(tmp_path)
    result=invoke("-s","1","--root",str(tmp_path),"--run-config",str(tmp_path/"absent"),
                  "--minimum-free-bytes","1","--max-files","0",
                  "--sealed-dat",str(tmp_path/"not-a-file.dat"),"--confirm-exclusive-source")
    assert result.returncode==2 and "positive --max-files" in result.stderr
