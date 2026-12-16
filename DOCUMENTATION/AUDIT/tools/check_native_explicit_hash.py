"""Read-only native/explicit physical hash diagnostic for one archived DAT.

Run from repository root with PYTHONPATH set to that root.
No simulation, publication, mesh or historical record modification.
"""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re

from PIPELINE.MINGO_DIGITAL_TWIN.MASTER_STEPS.STEP_SHARED import (
    simulation_plan as planner,
    simulation_plan_from_mesh as bridge,
    simulation_reference_publication as pub,
)
from PIPELINE.MINGO_DIGITAL_TWIN.MASTER_STEPS.STEP_FINAL import step_final_daq_to_station_dat as final

REGISTRY_SHA = "11467ccd687e3b5d6488e346b72325d33f74b7999a926c7f59750639d5c6a74d"
DAT_SHA = "ae31551539c8dc15ba24a233a80ac1ee0be4383f5090d4e8ef0fdf12599cbe0b"
EXPECTED_HASH = "9c32406180f1841390b2b4c07925a88a87c1baf37f30c6944c2163b9f3114596"


def compare_fields(left, right):
    """Report differences in the actual v2 hash-normalized field values."""
    changes = []
    left, right = map(final._normalize_hash_value, (left, right))
    for stage in sorted(left.keys() | right.keys()):
        a, b = left.get(stage, {}), right.get(stage, {})
        for key in sorted(a.keys() | b.keys()):
            if key not in a:
                changes.append({"step": stage, "field": key, "kind": "explicit_only", "explicit": b[key]})
            elif key not in b:
                changes.append({"step": stage, "field": key, "kind": "native_only", "native": a[key]})
            elif a[key] != b[key]:
                changes.append({"step": stage, "field": key, "kind": "different", "native": a[key], "explicit": b[key]})
    return changes


def native_params(physics, z):
    return {"cos_n": physics["STEP_1"]["cos_n"], "flux_cm2_min": physics["STEP_1"]["flux_cm2_min"],
            **{f"z_plane_{i}": value for i, value in enumerate(z, 1)},
            "efficiencies": physics["STEP_3"]["efficiencies"],
            "trigger_combinations": physics["STEP_9"]["trigger_combinations"]}


def run(study, dat, output, implementation):
    study, dat, output = map(Path, (study, dat, output))
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.completed import fresh_output

    meta = json.loads(study.read_text(encoding="utf-8"))
    spec = meta["input_spec"]["simulation"]
    registry = Path(spec["registry"]).resolve(strict=True)
    output = fresh_output(output, study, dat, registry, spec["root"], "/home/mingo/mingo-computing")
    if dat.name != "mi0000001000000.dat":
        raise ValueError("Unexpected archival DAT")
    with dat.open("rb") as stream:
        dat_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    with dat.open("rb") as stream:
        first_line = stream.readline(256).decode("ascii").strip()
    registry_bytes = registry.read_bytes()
    if dat_hash != DAT_SHA or hashlib.sha256(registry_bytes).hexdigest() != REGISTRY_SHA:
        raise ValueError("Historical DAT or registry digest mismatch")
    rows = [r for r in csv.DictReader(io.StringIO(registry_bytes.decode("utf-8-sig"))) if r["file_name"] == dat.name]
    if len(rows) != 1:
        raise ValueError("Expected one native registry row")
    row = rows[0]
    if row["param_hash"] != EXPECTED_HASH or first_line != "# param_hash="+EXPECTED_HASH:
        raise ValueError("DAT/registry physical hash mismatch")
    result = {"native_dat_sha256": dat_hash, "registry_sha256": REGISTRY_SHA,
              "native_hash": EXPECTED_HASH, "implementation": implementation,
              "native_hash_version": row.get("param_hash_version"),
              "status": "BLOCKED"}
    # A historical format that cannot be represented is evidence, not permission
    # to fill physical defaults or reinterpret the old hash.
    try:
        if row.get("param_hash_version") != "2":
            raise ValueError("Historical registry is not explicitly version 2")
        physics = json.loads(row["effective_upstream_physics_json"])
        if set(physics) != {f"STEP_{i}" for i in range(1,11)}:
            raise ValueError("Incomplete native physical lineage")
        z = [float(row[f"z_plane_{i}"]) for i in range(1,5)]
        params = native_params(physics, z)
        result["native_physics"] = physics
        result["native_parameters"] = params
        result["native_recomputed"] = final.compute_physical_param_hash(params, physics)
        if result["native_recomputed"] != EXPECTED_HASH:
            raise ValueError("Native recorded v2 hash does not reproduce from recorded lineage")
        defaults = bridge.stage_settings()
        cfgs = {}
        missing = []
        for i in range(1,11):
            native = physics[f"STEP_{i}"]
            keys = pub.PHYSICAL_FIELDS[i].copy()
            if i == 8:
                model = native.get("charge_conversion_model")
                if model == "linear_q_to_time_factor":
                    keys -= {"tot_to_charge_calibration_path", "tot_calibration_sha256"}
                elif model == "tot_curve_inverse":
                    # The native hash excludes the asset path. Only use the
                    # current path if the actual asset content digest matches.
                    keys.discard("tot_to_charge_calibration_path")
                else:
                    raise ValueError("Native STEP8 conversion model not explicit")
            missing.extend(f"STEP_{i}.{key}" for key in sorted(keys - native.keys()))
            cfg = {key: native[key] for key in keys & native.keys()}
            cfg["chunk_rows"] = defaults[str(i)]["chunk_rows"]
            cfg["seed"] = None
            if i == 1:
                cfg["n_tracks"] = 100  # runtime only; no computation
            elif i == 2:
                cfg["normalize_to_first_plane"] = defaults["2"]["normalize_to_first_plane"]
            elif i == 8 and model == "tot_curve_inverse":
                if native.get("tot_calibration_sha256") != defaults["8"].get("tot_calibration_sha256"):
                    raise ValueError("Historical inverse calibration digest unavailable at current asset")
                cfg["tot_to_charge_calibration_path"] = defaults["8"]["tot_to_charge_calibration_path"]
            cfgs[str(i)] = cfg
        result["missing_required_native_fields"] = missing
        if missing:
            raise ValueError("Native lineage lacks required explicit physical settings")
        if len(params["trigger_combinations"]) != 4 or len(params["efficiencies"]) != 4:
            raise ValueError("Native mesh inputs not representable by current four-entry planner")
        row_spec = {"cos_n": params["cos_n"], "flux_cm2_min": params["flux_cm2_min"], "n_tracks": 100}
        for i in range(1,5):
            row_spec.update({f"z_p{i}": z[i-1], f"eff_p{i}": params["efficiencies"][i-1],
                             f"trigger_c{i}": params["trigger_combinations"][i-1]})
        plan = json.loads(planner.build_plan(batch_id="P031-native-lineage", implementation_id=implementation,
                          master_seed=42, requests=[{"request_id": "native", "row": row_spec}],
                          stage_configs=cfgs))
        chain = pub._chain(plan["nodes"], plan["targets"]["native"])
        explicit = pub.resolved_physics(chain)
        explicit_params = native_params(explicit, explicit["STEP_2"]["z_positions"])
        result.update(explicit_physics=explicit, explicit_parameters=explicit_params,
                      explicit_hash=final.compute_physical_param_hash(explicit_params, explicit),
                      field_differences=compare_fields(physics, explicit))
        result["parameters_equal"] = final._normalize_hash_value(params) == final._normalize_hash_value(explicit_params)
        result["status"] = ("MATCH" if result["explicit_hash"] == EXPECTED_HASH and
                            result["parameters_equal"] and not result["field_differences"] else "MISMATCH")
    except (ValueError, KeyError, TypeError) as exc:
        result["blocker"] = f"{type(exc).__name__}: {exc}"
    if registry.read_bytes() != registry_bytes:
        raise RuntimeError("Registry changed during diagnostic")
    with dat.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != dat_hash:
            raise RuntimeError("DAT changed during diagnostic")
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    (output/"hash_comparison.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in
                      ("native_physics","explicit_physics")}, indent=2, allow_nan=False))
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--study", required=True, type=Path)
    p.add_argument("--dat", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--implementation", required=True)
    args = p.parse_args()
    run(args.study, args.dat, args.output, args.implementation)
