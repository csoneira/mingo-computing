"""Explicit station routing for the canonical Step 1 shell front door.

No default deployment paths, no production discovery, no implicit activation.
The operational profile is distinct from the numerical/run-matrix settings.
"""
from __future__ import annotations

import argparse
import math
import os
from pathlib import Path
import yaml

CHECKOUT = next(p.parent for p in Path(__file__).resolve().parents if p.name == "PIPELINE")
LAUNCHER = CHECKOUT / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/guide_raw_to_corrected.sh"
STATIONS = frozenset(str(n) for n in range(5))


def _path(value, *, directory=False):
    if not isinstance(value, str) or not Path(value).is_absolute():
        raise ValueError("Operational paths must be explicit absolute paths")
    path = Path(value)
    if path.is_symlink():
        raise ValueError("Operational path must not be a symlink")
    path = path.resolve(strict=True)
    if directory and not path.is_dir() or not directory and not path.is_file():
        raise ValueError("Invalid operational path type")
    return path


def _positive(value, label):
    if type(value) is not int or value <= 0:
        raise ValueError(f"{label} must be a positive integer")
    return value


def station_arguments(profile_path, station):
    """Return explicit launcher argv, or None for an explicitly disabled route."""
    if station not in STATIONS:
        raise ValueError("Invalid station")
    profile_path = _path(str(profile_path))
    if profile_path == CHECKOUT or CHECKOUT in profile_path.parents:
        raise ValueError("Require an external operational profile")
    data = yaml.safe_load(profile_path.read_bytes())
    if (not isinstance(data, dict) or set(data) != {"activation_enabled", "stations"}
            or type(data["activation_enabled"]) is not bool
            or not isinstance(data["stations"], dict)
            or set(data["stations"]) - STATIONS):
        raise ValueError("Invalid operational profile")
    if not data["activation_enabled"]:
        return None
    if station not in data["stations"]:
        raise ValueError(f"Station {station} has no explicit operational route")
    routes = {}
    roots = []
    for label, item in data["stations"].items():
        if not isinstance(item, dict) or type(item.get("enabled")) is not bool:
            raise ValueError("Invalid station activation")
        if not item["enabled"]:
            if set(item) != {"enabled"}:
                raise ValueError("Disabled route must contain only enabled: false")
            continue
        config_key = "simulation_registry" if label == "0" else "run_config"
        required = {"enabled", "root", config_key, "step1_config", "minimum_free_bytes"}
        if not required <= set(item) or set(item) - required - {"max_files","selftrigger_calibration_file","reference_max_age_hours"}:
            raise ValueError("Invalid station routing keys")
        root = _path(item["root"], directory=True)
        if root == CHECKOUT or root in CHECKOUT.parents or CHECKOUT in root.parents:
            raise ValueError("Require external station root")
        if any(root == other or root in other.parents or other in root.parents for other in roots):
            raise ValueError("Station roots must be distinct and disjoint")
        roots.append(root)
        config = _path(item[config_key])
        step1 = _path(item["step1_config"])
        reserve = _positive(item["minimum_free_bytes"], "minimum_free_bytes")
        args = ["--station", label, "--root", str(root),
                "--" + config_key.replace("_", "-"), str(config),
                "--step1-config", str(step1), "--minimum-free-bytes", str(reserve)]
        if "max_files" in item:
            args.extend(["--max-files", str(_positive(item["max_files"], "max_files"))])
        if "selftrigger_calibration_file" in item:
            args.extend(["--selftrigger-calibration-file",
                         str(_path(item["selftrigger_calibration_file"]))])
        if "reference_max_age_hours" in item:
            hours=item["reference_max_age_hours"]
            if type(hours) not in (int,float) or not math.isfinite(hours) or not 0<hours<=168:
                raise ValueError("Invalid bounded calibration reference age")
            args.extend(["--reference-max-age-hours",str(hours)])
        routes[label] = args
    return routes.get(station)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--station", choices=sorted(STATIONS), required=True)
    args = parser.parse_args()
    try:
        command = station_arguments(args.profile, args.station)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        parser.error(str(exc))
    if command is None:
        print(f"Step 1 station {args.station} explicitly disabled by operational profile", flush=True)
        return
    os.execv("/bin/bash", ["bash", str(LAUNCHER), *command])


if __name__ == "__main__":
    main()
