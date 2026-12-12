"""Read-only Step 1 calibration inventory; no quality threshold or reprocessing authority.

Only Task 2 calibration JSON records are read. A pooled calibration is one fit
observation even when its record is associated with several acquisitions.
File-mode application records are not new independent fit observations.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.completed import CompletedAcquisition, acquisition_identity


STAGES = {
    "pedestal": ("pedestal_fit", "ADC"),
    "tdif": ("tdif_fit", "ns"),
    "qfb": ("qfb_fit", "calibrated charge"),
    "qtdif": ("qtdif_fit", "ns"),
    "tsum": ("tsum_fit", "ns"),
    "slewing": ("slewing_fit", "ns"),
}
PARAMETERS = {
    "pedestal": ("qf_pedestal", "qb_pedestal"),
    "tdif": ("tdif_offset_ns",),
    "qfb": ("qfb_coefficients",),
    "qtdif": ("qtdif_coefficients",),
    "tsum": ("tsum_offset_ns",),
    "slewing": ("slewing_model",),
}


def _signature(path: Path) -> tuple[int, int, int, int, int]:
    stat = path.stat()
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def _status(value):
    if not isinstance(value, str) or not value:
        return "missing"
    return value


def _value(value):
    if value is None:
        return {"status": "missing", "value": None}
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return {"status": "invalid", "value": None}
    if not math.isfinite(value):
        return {"status": "nonfinite", "value": None}
    return {"status": "present", "value": value}


def _annotate(value):
    if isinstance(value, dict):
        return {key: _annotate(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_annotate(item) for item in value]
    if isinstance(value, str):
        return value
    return _value(value)


def read_record(path: Path, station: str) -> dict:
    """Validate one immutable record and expose associations separately from fits."""
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.suffix != ".json":
        raise ValueError(f"Invalid calibration record: {path}")
    before = _signature(path)
    raw = path.read_bytes()
    if _signature(path) != before:
        raise RuntimeError("Calibration record changed while reading")
    record = json.loads(raw)
    if not isinstance(record, dict) or record.get("station") != station:
        raise ValueError("Calibration station mismatch")
    acquisitions = record.get("acquisitions")
    if (not isinstance(acquisitions, list) or not acquisitions
            or any(not isinstance(name, str) for name in acquisitions)):
        raise ValueError("Invalid acquisition association")
    identities = [acquisition_identity(name) for name in acquisitions]
    if any(label != station for label, _ in identities):
        raise ValueError("Calibration acquisition mismatch")
    if len(set(identities)) != len(identities):
        raise ValueError("Duplicate acquisition association")
    if path.name not in {f"calibration_{name}.json" for name in acquisitions}:
        raise ValueError("Calibration filename is not an associated acquisition")
    if record.get("mode") not in ("make", "file") or not isinstance(record.get("configuration"), str):
        raise ValueError("Missing calibration mode or configuration")
    calibration = record.get("calibration")
    if not isinstance(calibration, dict) or any(key not in calibration for key, _ in STAGES.values()) or any(
        key not in calibration for names in PARAMETERS.values() for key in names
    ):
        raise ValueError("Incomplete six-stage calibration provenance")
    canonical = json.dumps({"station": station, "acquisitions": sorted(acquisitions),
                            "configuration": record["configuration"], "mode": record["mode"],
                            "geometry": record.get("geometry"),
                            "outside_domain_mode": record.get("outside_domain_mode"),
                            "calibration": calibration}, sort_keys=True, allow_nan=True)
    group_id = hashlib.sha256(canonical.encode()).hexdigest()
    stages = {}
    for stage, (key, unit) in STAGES.items():
        fit = calibration[key]
        if not isinstance(fit, dict):
            raise ValueError(f"Invalid {stage} fit provenance")
        entries = fit.get("pairs", {}) if stage == "tsum" else fit
        if not isinstance(entries, dict):
            raise ValueError(f"Invalid {stage} fit entries")
        observations = []
        if stage == "slewing":
            entries = {"global": fit}
        for element, info in entries.items():
            if not isinstance(info, dict):
                raise ValueError(f"Invalid {stage} element provenance")
            status = _status(info.get("fit_status", info.get("status")))
            value = info.get("offset", info.get("offset_ns"))
            observations.append({"element": element, "fit_status": status,
                                 "fit_n": _value(info.get("fit_n", info.get("fit_n_selected"))),
                                 "offset": _value(value)})
        stages[stage] = {"unit": unit, "observations": observations,
                         "parameters": {name: _annotate(calibration[name]) for name in PARAMETERS[stage]},
                         "assessment": "not_assessed"}
    # In file mode Task 2 records the application acquisition identities, not
    # the original fit acquisition identities. Never count them as new fits.
    made = record["mode"] == "make"
    return {"calibration_group_id": group_id,
            "fit_group_id": group_id if made else None,
            "fit_origin": "new_fit" if made else "reused_fit_origin_unresolved",
            "station": station, "acquisitions": acquisitions,
            "configuration": record["configuration"], "mode": record["mode"],
            "record_sha256": hashlib.sha256(raw).hexdigest(), "stages": stages,
            "assessment": "not_assessed"}


def collect(root: Path, station: str) -> dict:
    """Read metadata only; require stable publication state and no duplicate fits."""
    root = Path(root).resolve(strict=True)
    if station not in {str(n) for n in range(5)}:
        raise ValueError("Invalid station")
    marker = root / f".essential-step1-v3-station-{station}"
    if marker.is_symlink() or not marker.is_file():
        raise ValueError("Invalid station root")
    guard = root / "working/.publishing"
    if guard.exists() or guard.is_symlink():
        raise RuntimeError("Publication in progress or interrupted")
    metadata = root / "metadata"
    if metadata.is_symlink() or not metadata.is_dir():
        raise ValueError("Invalid metadata directory")
    paths = sorted(metadata.glob("calibration_*.json"))
    signatures = {path: _signature(path) for path in paths}
    associations = []
    unique = {}
    views = {}
    record_groups = {}
    identities = {}
    for path in paths:
        item = read_record(path, station)
        group_id = item["calibration_group_id"]
        for name in item["acquisitions"]:
            identity = acquisition_identity(name)
            if identities.setdefault(identity, name) != name:
                raise ValueError("Ambiguous acquisition alias in calibration inventory")
            if name not in views:
                try:
                    # Metadata-only checks of all eight archive/lake links,
                    # including the calibrated product and all parent paths.
                    # Never call read() or decode an event Parquet here.
                    views[name] = CompletedAcquisition(root, name, task=2)
                except (OSError, ValueError) as exc:
                    raise ValueError(f"Associated acquisition is not completely published: {name}") from exc
        record_groups[path.name] = group_id
        unique.setdefault(group_id, item)
        associations.append({"record": path.name,
                             "acquisition": path.stem.removeprefix("calibration_"),
                             "calibration_group_id": group_id,
                             "fit_group_id": item["fit_group_id"],
                             "acquisitions": item["acquisitions"]})
    # The publisher writes one copy per member of a pooled acquisition.
    # A missing or disagreeing record must not become another observation.
    for group_id, item in unique.items():
        for name in item["acquisitions"]:
            if record_groups.get(f"calibration_{name}.json") != group_id:
                raise ValueError("Missing or conflicting pooled calibration record")
    for view in views.values():
        view.verify_unchanged()
    if (guard.exists() or guard.is_symlink() or sorted(metadata.glob("calibration_*.json")) != paths
            or any(path.is_symlink() or _signature(path) != sig for path, sig in signatures.items())):
        raise RuntimeError("Calibration inventory changed while reading")
    return {"station": station,
            "fit_groups": [item for item in unique.values() if item["mode"] == "make"],
            "application_groups": [item for item in unique.values() if item["mode"] == "file"],
            "associations": associations, "assessment": "not_assessed"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--station", choices=tuple(str(n) for n in range(5)), required=True)
    args = parser.parse_args()
    print(json.dumps(collect(args.root, args.station), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
