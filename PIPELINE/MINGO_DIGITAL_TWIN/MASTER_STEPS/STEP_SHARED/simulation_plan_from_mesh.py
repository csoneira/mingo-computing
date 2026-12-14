"""Read-only adapter from existing STEP 0 mesh and YAML to explicit plans."""
from __future__ import annotations

import argparse
import csv
import io
import re
from pathlib import Path

from .simulation_plan import build_plan
from .sim_utils_config import load_step_configs
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.tot_charge_calibration import (
    TotChargeCalibration, default_tot_charge_calibration_path,
)

MASTERS = Path(__file__).resolve().parents[1]
REPO = MASTERS.parents[2]
# Only routing and diagnostic controls are discarded. Keep chunk size,
# normalization and other numerical settings even when not physics fields.
ROUTING_KEYS = frozenset({
    "input_dir", "input_glob", "input_sim_run", "input_basename", "input_muon_sample",
    "output_dir", "output_format", "output_basename", "param_mesh_dir",
    "param_mesh_sim_run", "station_config_root", "plot_sample_rows", "force",
})


def stage_settings(masters=MASTERS, *, repo=REPO):
    """Snapshot the checked-in YAML values, not implicit kernel defaults."""
    masters, repo = Path(masters), Path(repo)
    result = {}
    for step in range(1, 11):
        directory = masters / f"STEP_{step}"
        _, _, merged, _ = load_step_configs(
            directory / f"config_step_{step}_physics.yaml", step=step
        )
        cfg = {
            key: value for key, value in merged.items()
            if key not in ROUTING_KEYS and not re.fullmatch(r"step_\d+_id", key)
        }
        if step == 8:
            model = str(cfg.get("charge_conversion_model", "linear_q_to_time_factor")).strip().lower()
            cfg["charge_conversion_model"] = model
            if model == "tot_curve_inverse":
                asset = cfg.get("tot_to_charge_calibration_path")
                asset = Path(asset) if asset else default_tot_charge_calibration_path(repo)
                if not asset.is_absolute():
                    asset = repo / asset
                calibration = TotChargeCalibration.from_csv(asset)
                cfg["tot_to_charge_calibration_path"] = str(asset)
                cfg["tot_calibration_sha256"] = calibration.sha256
            elif model == "linear_q_to_time_factor":
                # Inactive calibration path does not affect this model.
                cfg.pop("tot_to_charge_calibration_path", None)
                cfg.pop("tot_calibration_sha256", None)
            else:
                raise ValueError(f"Unknown charge conversion model: {model}")
        result[str(step)] = cfg
    return result


def mesh_requests(mesh, selections, *, share_group=None):
    """Read one CSV snapshot and select explicit zero-based data-row positions.

    selections maps caller-owned stable request names to positions. Positions
    only locate inputs in this snapshot; they never become computation keys.
    Reject published/nonpending rows. No implicit selection or source writes.
    """
    raw = Path(mesh).read_text(encoding="utf-8-sig")
    reader = csv.DictReader(io.StringIO(raw))
    if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise ValueError("Missing or duplicate mesh columns")
    required = {"done", "param_set_id", "param_date"}
    if not required <= set(reader.fieldnames):
        raise ValueError("Mesh lacks publication status columns")
    rows = list(reader)
    if not selections:
        raise ValueError("Select at least one request")
    requests = []
    for request_id, position in selections.items():
        if type(position) is not int or not 0 <= position < len(rows):
            raise ValueError(f"Invalid mesh row position: {position}")
        row = dict(rows[position])  # Independent snapshot for each request
        if None in row or any(value is None for value in row.values()):
            raise ValueError("Malformed mesh row")
        if row["done"].strip() != "0" or row["param_set_id"].strip() or row["param_date"].strip():
            raise ValueError(f"Mesh row {position} is not unassigned and pending")
        request = {"request_id": request_id, "row": row}
        if share_group is not None:
            request["share_group"] = share_group
        requests.append(request)
    return requests


def plan_from_mesh(*, mesh, selections, batch_id, implementation_id, master_seed,
                   share_group=None, masters=MASTERS, repo=REPO):
    return build_plan(
        batch_id=batch_id, implementation_id=implementation_id, master_seed=master_seed,
        requests=mesh_requests(mesh, selections, share_group=share_group),
        stage_configs=stage_settings(masters, repo=repo),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mesh", type=Path, required=True)
    parser.add_argument("--request", action="append", required=True, metavar="NAME=ROW")
    parser.add_argument("--batch-id", required=True)
    parser.add_argument("--implementation-id", required=True)
    parser.add_argument("--master-seed", type=int, required=True)
    parser.add_argument("--share-group")
    args = parser.parse_args()
    try:
        selections = {}
        for entry in args.request:
            name, position = entry.rsplit("=", 1)
            if name in selections:
                raise ValueError(f"Duplicate request name: {name}")
            selections[name] = int(position)
        print(plan_from_mesh(mesh=args.mesh, selections=selections, batch_id=args.batch_id,
                             implementation_id=args.implementation_id,
                             master_seed=args.master_seed, share_group=args.share_group))
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
