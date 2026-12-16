"""Experimental, pure Digital Twin computation planner.

No mesh mutation, cache discovery, execution or publication. Node IDs describe
planned computations, not existing products. The final physical hash is a
separate, unchanged contract.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

from .sim_config_schema import (
    validate_angular_exponent,
    validate_plane_efficiencies,
    validate_plane_positions,
    validate_simulation_config,
    validate_trigger_combinations,
)

STAGES = tuple(str(i) for i in range(1, 11))


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _digest(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _label(value, name):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"{name} must be a nonempty string without surrounding whitespace")
    return value


def _number(row, name):
    value = row[name]
    if isinstance(value, bool):
        raise ValueError(f"{name} must be numeric")
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be numeric") from exc
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


def _overrides(row):
    # Take the physical values, never the transient row number, step IDs,
    # publication ID, date or scheduling status.
    flux = _number(row, "flux_cm2_min")
    if flux <= 0:
        raise ValueError("flux_cm2_min must be positive")
    tracks = _number(row, "n_tracks")
    if tracks <= 0 or not tracks.is_integer() or tracks > 2**53 - 1:
        raise ValueError("n_tracks must be a positive exact integer")
    z = validate_plane_positions([_number(row, f"z_p{i}") for i in range(1, 5)])
    eff = validate_plane_efficiencies([_number(row, f"eff_p{i}") for i in range(1, 5)])
    trigger = validate_trigger_combinations(
        [row[f"trigger_c{i}"] for i in range(1, 5)], "mesh triggers"
    )
    return {
        "1": {"flux_cm2_min": flux, "cos_n": validate_angular_exponent(_number(row, "cos_n")),
              "n_tracks": int(tracks)},
        "2": {"z_positions": list(z)},
        "3": {"efficiencies": list(eff)},
        "9": {"trigger_combinations": trigger},
    }


def _check_resolved(value):
    if isinstance(value, dict):
        for key, child in value.items():
            if re.fullmatch(r"step_\d+_id", key):
                raise ValueError("Legacy step IDs do not belong in computation settings")
            _check_resolved(child)
    elif isinstance(value, list):
        for child in value:
            _check_resolved(child)
    elif isinstance(value, str) and value.lower() == "random":
        raise ValueError("Unresolved random selection in computation settings")


def _seed(value, name):
    if type(value) is not int or not 0 <= value < 2**32:
        raise ValueError(f"{name} must be an unsigned 32-bit integer")
    return value


def build_plan(*, batch_id, implementation_id, master_seed, requests, stage_configs):
    """Return a canonical JSON snapshot for ten stages and explicit requests.

    Each request is {"request_id": str, "row": mesh values, optional
    "share_group": str}. Missing share_group means a private request.
    stage_configs is a mapping with string keys 1..10; caller supplies all
    effective computation settings (including runtime settings and digests of
    external dependencies). Known mesh fields override stage settings.
    The planner does not resolve implicit defaults or inspect any files.

    A batch ID must be unique for a new independent execution campaign.
    Reuse it and the same specification to reproduce a plan. Sharing is
    explicitly scoped to a batch and share group, and is not a statistical
    independence guarantee. Fixed seeds are preserved; null/missing seeds
    are resolved deterministically. No final DAT hash is calculated here.
    """
    batch_id = _label(batch_id, "batch_id")
    implementation_id = _label(implementation_id, "implementation_id")
    master_seed = _seed(master_seed, "master_seed")
    if not isinstance(stage_configs, dict) or set(stage_configs) != set(STAGES):
        raise ValueError("stage_configs must specify exactly stages 1 through 10")
    if any(not isinstance(cfg, dict) for cfg in stage_configs.values()):
        raise ValueError("Each stage configuration must be a mapping")
    configs = json.loads(_canonical(stage_configs))
    if not isinstance(requests, (list, tuple)) or not requests:
        raise ValueError("At least one explicit request is required")
    nodes = {}
    targets = {}
    for request in requests:
        request_id = _label(request["request_id"], "request_id")
        if request_id in targets:
            raise ValueError(f"Duplicate request_id: {request_id}")
        # Private requests cannot collide with explicitly shared groups.
        scope = (["shared", _label(request["share_group"], "share_group")]
                 if "share_group" in request else ["private", request_id])
        changes = _overrides(request["row"])
        parent = None
        for stage in STAGES:
            cfg = {**configs[stage], **changes.get(stage, {})}
            _check_resolved(cfg)
            if stage == "8" and (
                cfg.get("charge_conversion_model") == "tot_curve_inverse"
                or cfg.get("tot_to_charge_calibration_path")
            ):
                digest = cfg.get("tot_calibration_sha256")
                if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
                    raise ValueError("STEP 8 requires the resolved calibration SHA-256")
            configured_seed = cfg.pop("seed", None)
            descriptor = {
                "step": int(stage), "parent_node_id": parent, "scope": scope,
                "batch_id": batch_id, "implementation_id": implementation_id,
                "configuration": cfg,
            }
            # The seed is explicit even where an existing stage only uses it
            # for selection/plots. This is intentionally conservative.
            seed = (int(_digest({"master_seed": master_seed, "node": descriptor})[:8], 16)
                    if configured_seed is None else _seed(configured_seed, "stage seed"))
            cfg["seed"] = seed
            validate_simulation_config(cfg, step=int(stage))
            node_id = _digest(descriptor)
            nodes.setdefault(node_id, descriptor)
            parent = node_id
        targets[request_id] = parent
    payload = {
        "schema_version": 1, "batch_id": batch_id, "implementation_id": implementation_id,
        "master_seed": master_seed, "nodes": nodes, "targets": targets,
    }
    return _canonical({"plan_id": _digest(payload), **payload})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", required=True, type=Path, help="Explicit JSON plan specification")
    args = parser.parse_args()
    try:
        print(build_plan(**json.loads(args.spec.read_text(encoding="utf-8"))))
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
