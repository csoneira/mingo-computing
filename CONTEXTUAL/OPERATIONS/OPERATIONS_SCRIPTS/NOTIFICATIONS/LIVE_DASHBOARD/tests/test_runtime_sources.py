from pathlib import Path
import pytest
import yaml
from ..runtime_sources import resolve_dashboard, configured_roots, scope_identity, load_config
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import resolve_products_root


def profile(tmp_path):
    p=lambda name:str(tmp_path/name)
    return dict(home_path="~",operational_repository=p("repo"),
                products_root=p("mingo-computing-products"),products_layout="existing",
                dashboard_sources=dict(station_base=p("canonical"),simulation_times=p("times.csv"),
                                       registry=p("registry.csv"),mesh=None))


def test_existing_layout_preserves_sources(tmp_path):
    cfg=profile(tmp_path)
    base,inputs,provenance=resolve_dashboard(cfg)
    assert base==tmp_path/"canonical"
    assert inputs["registry"]==tmp_path/"registry.csv"
    assert provenance["source_layout"]=="existing"
    assert provenance["writer_activation"] is False
    assert not Path(cfg["products_root"]).exists()
    root=base/"MINGO00"
    root.mkdir(parents=True)
    (root/".essential-step1-v3-station-0").touch()
    (base/"MINGO01").mkdir()
    assert configured_roots(base)==[f"0={root}"]
    first=scope_identity(base,inputs,provenance)
    cfg["dashboard_sources"]["registry"]=str(tmp_path/"other.csv")
    assert scope_identity(*resolve_dashboard(cfg))!=first


def test_products_layout_derives_single_root(tmp_path):
    cfg=profile(tmp_path)
    old=scope_identity(*resolve_dashboard(cfg))
    cfg.update(products_layout="products",dashboard_sources=None)
    base,inputs,provenance=resolve_dashboard(cfg)
    root=tmp_path/"mingo-computing-products"
    assert base==root/"ESSENTIAL_STEP1_V3"
    assert inputs["registry"]==root/"SIMULATED_DATA"/"step_final_simulation_params.csv"
    assert inputs["mesh"]==root/"SIMULATION_INTERSTEPS"/"STEP_0_TO_1"/"param_mesh.csv"
    assert inputs["simulation_times"]==root/"SIMULATION_TIME"/"simulation_execution_times.csv"
    assert scope_identity(base,inputs,provenance)!=old
    assert not root.exists()


@pytest.mark.parametrize("kind",["relative","bad_name","overlap","branch_selector","overrides","invalid_layout","inside_repo"])
def test_fail_closed(tmp_path,kind):
    cfg=profile(tmp_path)
    if kind=="relative":
        cfg["products_root"]="mingo-computing-products"
    elif kind=="bad_name":
        cfg["products_root"]=str(tmp_path/"wrong")
    elif kind=="overlap":
        cfg["products_root"]=str(tmp_path/"repo"/"mingo-computing-products")
    elif kind=="branch_selector":
        cfg["selected_environment"]="develop"
    elif kind=="overrides":
        cfg["products_layout"]="products"
    elif kind=="invalid_layout":
        cfg["products_layout"]="unknown"
    elif kind=="inside_repo":
        cfg["dashboard_sources"]["station_base"]=str(tmp_path/"repo"/"data")
    with pytest.raises(ValueError):
        resolve_dashboard(cfg)


def test_escape_rejected(tmp_path):
    cfg=profile(tmp_path)
    cfg.update(products_layout="products",dashboard_sources=None)
    root=Path(cfg["products_root"])
    root.mkdir()
    (tmp_path/"elsewhere").mkdir()
    (root/"SIMULATED_DATA").symlink_to(tmp_path/"elsewhere",target_is_directory=True)
    with pytest.raises(ValueError):
        resolve_dashboard(cfg)


def test_legacy_config_and_yaml(tmp_path):
    cfg=dict(simulation_times=None,registry=str(tmp_path/"r.csv"),mesh=None)
    base,inputs,p=resolve_dashboard(cfg)
    assert p["source_layout"]=="legacy installation"
    assert inputs["registry"]==tmp_path/"r.csv"
    path=tmp_path/"profile.yaml"
    path.write_text(yaml.safe_dump(profile(tmp_path)))
    assert load_config(path)[2]["source_layout"]=="existing"
