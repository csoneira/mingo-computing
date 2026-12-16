from copy import deepcopy
from pathlib import Path
import pytest
from ..runtime_sources import resolve_dashboard, configured_roots, scope_identity, load_config


def profile(tmp_path):
    p=lambda name:str(tmp_path/name)
    empty=dict(repository_root=None,python=None,writer_data_root=None,dashboard_sources=None)
    return dict(version=1,selected_environment="develop",activation_enabled=False,
        environments=dict(main=deepcopy(empty),test=deepcopy(empty),
            develop=dict(repository_root=p("repo"),python=p("python"),writer_data_root=None,
                dashboard_sources=dict(label="Explicit preview",canonical_origin="Unverified",
                    simulation_origin="Existing history",station_base=p("canonical"),
                    simulation_times=p("times.csv"),registry=p("registry.csv"),mesh=None))))


def test_select_existing_data_without_writer(tmp_path):
    cfg=profile(tmp_path)
    base,inputs,provenance=resolve_dashboard(cfg)
    assert base==tmp_path/"canonical"
    assert inputs["registry"]==tmp_path/"registry.csv"
    assert provenance["selected_environment"]=="develop"
    assert provenance["writer_activation"] is False
    assert provenance["simulation_origin"]=="Existing history"
    root=base/"MINGO00"
    root.mkdir(parents=True)
    (root/".essential-step1-v3-station-0").touch()
    (base/"MINGO01").mkdir()
    assert configured_roots(base)==[f"0={root}"]
    first=scope_identity(base,inputs,provenance)
    cfg["environments"]["develop"]["dashboard_sources"]["registry"]=str(tmp_path/"other.csv")
    assert scope_identity(*resolve_dashboard(cfg))!=first


@pytest.mark.parametrize("kind",["activate","unprovisioned","relative","overlap","bad_role"])
def test_fail_closed(tmp_path,kind):
    cfg=profile(tmp_path)
    if kind=="activate":
        cfg["activation_enabled"]=True
    elif kind=="unprovisioned":
        cfg["selected_environment"]="test"
    elif kind=="relative":
        cfg["environments"]["develop"]["dashboard_sources"]["registry"]="registry.csv"
    elif kind=="overlap":
        cfg["environments"]["develop"]["dashboard_sources"]["station_base"]=str(tmp_path/"repo"/"data")
    else:
        cfg["selected_environment"]="other"
    with pytest.raises(ValueError):
        resolve_dashboard(cfg)


def test_legacy_config_and_yaml(tmp_path):
    cfg=dict(simulation_times=None,registry=str(tmp_path/"r.csv"),mesh=None)
    base,inputs,p=resolve_dashboard(cfg)
    assert p["selected_environment"]=="legacy configuration"
    assert inputs["registry"]==tmp_path/"r.csv"
    import yaml
    path=tmp_path/"profile.yaml"
    path.write_text(yaml.safe_dump(profile(tmp_path)))
    assert load_config(path)[2]["selected_environment"]=="develop"
