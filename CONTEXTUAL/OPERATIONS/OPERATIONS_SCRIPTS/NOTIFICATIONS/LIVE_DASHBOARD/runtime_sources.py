"""Read-only operational source selection, independent of Git branches."""
from pathlib import Path
import yaml
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import resolve_products_root

INPUTS=("simulation_times","registry","mesh")
LEGACY_BASE=Path("/home/data/mingo/ESSENTIAL_STEP1_V3")


def absolute(value, *, optional=False):
    if optional and value is None:
        return None
    if not isinstance(value,str) or not Path(value).is_absolute():
        raise ValueError("Require explicit absolute path")
    return Path(value)


def resolve_dashboard(config):
    if not isinstance(config,dict):
        raise ValueError("Expected configuration mapping")
    if set(config)==set(INPUTS):
        # Installed legacy JSON is supported until the guarded cutover.
        return LEGACY_BASE,{k:absolute(config[k],optional=True) for k in INPUTS},dict(
            source_layout="legacy installation",label="Existing operational inputs",
            canonical_origin="Producer revision unverified",simulation_origin="Producer revision unverified",
            writer_activation=False)
    required={"home_path","operational_repository","products_root","products_layout","dashboard_sources"}
    if set(config)!=required:
        raise ValueError("Require single operational path configuration")
    root=resolve_products_root(config)
    layout=config["products_layout"]
    if layout=="existing":
        src=config["dashboard_sources"]
        if not isinstance(src,dict) or set(src)!={"station_base",*INPUTS}:
            raise ValueError("Require explicit existing source paths")
        station_base=absolute(src["station_base"])
        sources={k:absolute(src[k],optional=True) for k in INPUTS}
        label="Existing operational inputs; products relocation pending"
    elif layout=="products":
        if config["dashboard_sources"] is not None:
            raise ValueError("Products layout derives sources; no overrides allowed")
        station_base=root/"ESSENTIAL_STEP1_V3"
        sources={"simulation_times":root/"SIMULATION_TIME"/"simulation_execution_times.csv",
                 "registry":root/"SIMULATED_DATA"/"step_final_simulation_params.csv",
                 "mesh":root/"SIMULATION_INTERSTEPS"/"STEP_0_TO_1"/"param_mesh.csv"}
        label="Configured products storage"
    else:
        raise ValueError("Invalid products_layout")
    repo=absolute(config["operational_repository"])
    target=station_base.resolve()
    if repo.resolve()==target or repo.resolve() in target.parents or target in repo.resolve().parents:
        raise ValueError("Canonical storage must be external to source checkout")
    if layout=="products":
        for path in (station_base,*sources.values()):
            if root not in path.resolve().parents:
                raise ValueError("Products source escapes configured root")
    return station_base,sources,dict(source_layout=layout,label=label,
        canonical_origin="Producer revision unverified",simulation_origin="Producer revision unverified",
        products_root=str(root),writer_activation=False)


def load_config(path):
    path=Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size>128*1024:
        raise ValueError("Invalid or oversized dashboard configuration")
    with path.open("rb") as stream:
        raw=stream.read(128*1024+1)
    if len(raw)>128*1024:
        raise ValueError("Oversized dashboard configuration")
    config=yaml.safe_load(raw)
    return resolve_dashboard(config)


def configured_roots(base):
    base=Path(base)
    if base.is_symlink():
        raise ValueError("Canonical station base must not be a symlink")
    roots=[]
    for station in range(5):
        root=base/f"MINGO0{station}"
        marker=root/f".essential-step1-v3-station-{station}"
        if marker.is_file() and not marker.is_symlink() and not root.is_symlink():
            roots.append(f"{station}={root.resolve(strict=True)}")
    return roots


def scope_identity(base,sources,provenance):
    # Include even currently unavailable configured files, to prohibit stale
    # fallback across a source selection change.
    return dict(station_base=str(base),inputs={k:str(v) if v is not None else None
        for k,v in sources.items()},provenance=provenance)
