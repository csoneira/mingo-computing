"""Explicit read-only dashboard environment selection.

The role selects declared code context, not a writer or a claim that the
selected observational data were produced by that branch.
"""
from pathlib import Path
import json
import yaml

ROLES={"develop","test","main"}
INPUTS=("simulation_times","registry","mesh")
LEGACY_BASE=Path("/home/data/mingo/ESSENTIAL_STEP1_V3")


def absolute(value, *, optional=False):
    if optional and value is None:
        return None
    if not isinstance(value,str) or not Path(value).is_absolute():
        raise ValueError("Require explicit absolute path")
    return Path(value)


def bounded_label(value):
    if not isinstance(value,str) or not value.strip() or len(value)>200:
        raise ValueError("Invalid source label")
    return value


def resolve_dashboard(config):
    if not isinstance(config,dict):
        raise ValueError("Expected configuration mapping")
    if set(config)==set(INPUTS):
        # Compatibility with existing installations; do not infer producer branch.
        return LEGACY_BASE,{k:absolute(config[k],optional=True) for k in INPUTS},dict(
            selected_environment="legacy configuration",label="Existing canonical and simulation inputs",
            canonical_origin="Producer branch unverified",simulation_origin="Producer branch unverified")
    if (set(config)!={"version","selected_environment","activation_enabled","environments"}
            or type(config["version"]) is not int or config["version"]!=1
            or config["activation_enabled"] is not False):
        raise ValueError("Require version 1 read-only environment configuration")
    environments=config["environments"]
    role=config["selected_environment"]
    if not isinstance(environments,dict) or set(environments)!=ROLES or role not in ROLES:
        raise ValueError("Invalid environment selection")
    for item in environments.values():
        if not isinstance(item,dict) or set(item)!={"repository_root","python","writer_data_root","dashboard_sources"}:
            raise ValueError("Invalid environment keys")
        for key in ("repository_root","python","writer_data_root"):
            absolute(item[key],optional=True)
    item=environments[role]
    repo=absolute(item["repository_root"])
    interpreter=absolute(item["python"])
    src=item["dashboard_sources"]
    if not isinstance(src,dict) or set(src)!={"label","canonical_origin","simulation_origin","station_base",*INPUTS}:
        raise ValueError("Selected environment has no explicit dashboard source profile")
    station_base=absolute(src["station_base"])
    for other in (x["repository_root"] for x in environments.values() if x["repository_root"]):
        root=Path(other).resolve()
        target=station_base.resolve()
        if root==target or root in target.parents or target in root.parents:
            raise ValueError("Canonical station storage must be external to source checkouts")
    sources={k:absolute(src[k],optional=True) for k in INPUTS}
    provenance=dict(selected_environment=role, label=bounded_label(src["label"]),
        canonical_origin=bounded_label(src["canonical_origin"]),simulation_origin=bounded_label(src["simulation_origin"]),
        declared_repository=str(repo),declared_interpreter=str(interpreter),
        writer_activation=False)
    return station_base,sources,provenance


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
