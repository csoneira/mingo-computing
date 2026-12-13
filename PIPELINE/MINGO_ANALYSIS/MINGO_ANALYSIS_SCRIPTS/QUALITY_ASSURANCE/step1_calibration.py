"""Metadata-only Step 1 QAR (Quality Assurance Reanalysis).

Read task execution CSVs and Task 2 calibration JSON, never event payloads.
A pooled calibration is one fit observation, not one fit per member.
File-mode applications are not new independent fits. No automatic reanalysis.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import tempfile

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


def collect(root: Path, station: str, *, allow_pending=False) -> dict:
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
    pending = set()
    for path in paths:
        item = read_record(path, station)
        group_id = item["calibration_group_id"]
        for name in item["acquisitions"]:
            identity = acquisition_identity(name)
            if identities.setdefault(identity, name) != name:
                raise ValueError("Ambiguous acquisition alias in calibration inventory")
        # Task 2 writes calibration before Tasks 3–4. A genuinely claimed
        # but unfinished group must not suppress execution reporting, or
        # enter the historical calibration reference.
        members = item["acquisitions"]
        working = [root / "working" / name for name in members]
        completed = [root / "completed" / name for name in members]
        if allow_pending and all(path.is_dir() and not path.is_symlink() for path in working) and all(
                not path.exists() and not path.is_symlink() for path in completed):
            pending.add(path.stem.removeprefix("calibration_"))
            continue
        for name in members:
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
    result = {"station": station,
              "fit_groups": [item for item in unique.values() if item["mode"] == "make"],
              "application_groups": [item for item in unique.values() if item["mode"] == "file"],
              "associations": associations, "assessment": "not_assessed"}
    if allow_pending:
        result["pending_acquisitions"] = sorted(pending)
    return result


EXECUTION_FIELDS = ("acquisition", "task", "execution_date", "completion_fraction",
                    "execution_status", "publication_status", "calibration_status")
COMPARISON_FIELDS = ("acquisition", "mode", "fit_origin", "calibration_group_id",
                     "family", "element", "coefficient", "unit", "value_status",
                     "current_value", "history_status", "history_n", "history_median",
                     "difference", "baseline_method")
BASELINE = "median of earlier comparable independent make-mode fit groups"


def _number(value):
    return _value(value)


def _parameters(record):
    """Yield parameter identity, value and a strict definition fingerprint."""
    c = record["calibration"]
    common = {key: c.get(key) for key in ("charge_difference_convention", "arithmetic",
              "fit_support_policy", "missing_polynomial_policy")}
    scope = {"station": record["station"], "configuration": record["configuration"],
             "geometry": record.get("geometry"), "outside_domain_mode": record.get("outside_domain_mode"),
             "conventions": common}
    scalar_units = {"qf_pedestal": "ADC", "qb_pedestal": "ADC", "tdif_offset_ns": "ns",
                    "tsum_offset_ns": "ns"}
    for family, unit in scalar_units.items():
        matrix = c[family]
        for plane in range(1, 5):
            row = matrix[plane - 1] if isinstance(matrix, list) and len(matrix) >= plane else None
            for strip in range(1, 5):
                value = row[strip - 1] if isinstance(row, list) and len(row) >= strip else None
                element = f"P{plane}s{strip}"
                definition = {**scope, "family": family,
                              "tsum_gauge": c.get("tsum_fit", {}).get("gauge") if family == "tsum_offset_ns" else None}
                yield family, element, "", unit, value, definition
    for family in ("qfb_coefficients", "qtdif_coefficients"):
        coefficients = c[family]
        for element in (f"P{plane}s{strip}" for plane in range(1, 5) for strip in range(1, 5)):
            values = coefficients.get(element) if isinstance(coefficients, dict) else None
            if not isinstance(values, list) or not values:
                values = [None]
            for power, value in enumerate(values):
                definition = {**scope, "family": family, "degree": len(values) - 1,
                              "coordinate": c.get(family.replace("_coefficients", "_fit"), {}).get("coordinate")}
                yield family, element, str(power), "", value, definition
    model = c["slewing_model"]
    if isinstance(model, dict):
        for element in (f"P{plane}s{strip}" for plane in range(1, 5) for strip in range(1, 5)):
            coefficients = model.get("coefficients", {})
            values = coefficients.get(element) if isinstance(coefficients, dict) else None
            if not isinstance(values, list) or not values:
                values = [None]
            for power, value in enumerate(values, 1):
                # Centered polynomial coefficients are comparable only on the
                # same recorded basis and domain, not merely the same degree.
                definition = {**scope, "family": "slewing_model", "degree": model.get("degree"),
                              "coordinate": model.get("charge_coordinate"),
                              "basis_means": model.get("basis_means", {}).get(element),
                              "domain": model.get("domains", {}).get(element)}
                yield "slewing_model", element, str(power), "", value, definition


def _records(root, inventory):
    records = {}
    for association in inventory["associations"]:
        path = root / "metadata" / association["record"]
        before = _signature(path)
        raw = path.read_bytes()
        if path.is_symlink() or _signature(path) != before:
            raise RuntimeError("Calibration record changed while reading")
        digest = hashlib.sha256(raw).hexdigest()
        group = association["calibration_group_id"]
        expected = next(item["record_sha256"] for item in
                        (*inventory["fit_groups"], *inventory["application_groups"])
                        if item["calibration_group_id"] == group)
        # Pooled copies can differ in serialization but have the same canonical group.
        if digest != expected and read_record(path, inventory["station"])["calibration_group_id"] != group:
            raise RuntimeError("Calibration record changed after inventory")
        records.setdefault(group, json.loads(raw))
    return records


def _execution(root, station):
    metadata = root / "metadata"
    paths = [metadata / f"task_{task}.csv" for task in range(5)]
    signatures = {}
    latest = {}
    names = set()
    for task, path in enumerate(paths):
        if not path.exists() and not path.is_symlink():
            continue
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Invalid execution metadata: {path}")
        signatures[path] = _signature(path)
        with path.open(newline="", encoding="utf-8") as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != ["acquisition", "execution_date", "completion_fraction"]:
                raise ValueError(f"Invalid execution metadata columns: {path}")
            for row in reader:
                name = row["acquisition"]
                try:
                    label, _ = acquisition_identity(name)
                    if label != station:
                        raise ValueError("station mismatch")
                except ValueError:
                    raise ValueError(f"Invalid execution acquisition: {name}") from None
                names.add(name)
                try:
                    when = datetime.fromisoformat(row["execution_date"])
                    if when.tzinfo is None:
                        raise ValueError("missing time zone")
                except (TypeError, ValueError):
                    when = None
                previous = latest.get((name, task))
                if previous is None or when is None or previous[1] is None or when >= previous[1]:
                    latest[name, task] = row, when
        if _signature(path) != signatures[path]:
            raise RuntimeError("Execution metadata changed while reading")
    return latest, names, signatures


def tables(root: Path, station: str):
    """Return two observational tables from a stable, metadata-only snapshot."""
    root = Path(root).resolve(strict=True)
    calibration_paths = sorted((root / "metadata").glob("calibration_*.json"))
    calibration_signatures = {path: _signature(path) for path in calibration_paths}
    inventory = collect(root, station, allow_pending=True)
    pending = set(inventory["pending_acquisitions"])
    records = _records(root, inventory)
    latest, execution_names, signatures = _execution(root, station)
    group_for = {a["acquisition"]: a["calibration_group_id"] for a in inventory["associations"]}
    names = sorted(execution_names | set(group_for) | pending, key=lambda n: acquisition_identity(n)[1])
    execution = []
    for name in names:
        try:
            CompletedAcquisition(root, name, task=4).verify_unchanged()
            publication = "complete"
        except (OSError, ValueError):
            publication = "unpublished_or_incomplete"
        for task in range(5):
            observation = latest.get((name, task))
            if observation is None:
                status, fraction, date = "missing", "", ""
            else:
                observation, when = observation
                date, fraction = observation["execution_date"], observation["completion_fraction"]
                try:
                    numeric = float(fraction)
                except (TypeError, ValueError):
                    numeric = float("nan")
                status = {0.0: "started", 1.0: "completed", -1.0: "failed"}.get(numeric, "invalid")
                if when is None:
                    status = "invalid"
            execution.append(dict(zip(EXECUTION_FIELDS, (name, task, date, fraction, status,
                             publication, "present" if name in group_for else
                             "present_unpublished" if name in pending else "missing"))))
    fit_groups = [item for item in inventory["fit_groups"]]
    parameter_cache = {
        group: {(family, element, coefficient): (unit, value, definition)
                for family, element, coefficient, unit, value, definition in _parameters(record)}
        for group, record in records.items()}
    fit_stamps = {item["calibration_group_id"]:
                  max(acquisition_identity(n)[1] for n in item["acquisitions"])
                  for item in fit_groups}
    comparisons = []
    for name in names:
        group = group_for.get(name)
        if group is None:
            comparisons.append({**dict.fromkeys(COMPARISON_FIELDS, ""), "acquisition": name,
                                "value_status": "unpublished_calibration" if name in pending else "missing_calibration",
                                "history_status": "unavailable",
                                "baseline_method": BASELINE})
            continue
        record = records[group]
        stamp = acquisition_identity(name)[1]
        for (family, element, coefficient), (unit, value, definition) in parameter_cache[group].items():
            current = _number(value)
            history = []
            for candidate in fit_groups:
                prior_group = candidate["calibration_group_id"]
                if prior_group == group or fit_stamps[prior_group] >= stamp:
                    continue
                prior = parameter_cache[prior_group].get((family, element, coefficient))
                if prior is not None and prior[2] == definition:
                    numeric = _number(prior[1])
                    if numeric["status"] == "present":
                        history.append(numeric["value"])
            median = statistics.median(history) if history else ""
            comparisons.append(dict(zip(COMPARISON_FIELDS, (name, record["mode"],
                "new_fit" if record["mode"] == "make" else "reused_fit_origin_unresolved",
                group, family, element, coefficient, unit, current["status"],
                current["value"] if current["status"] == "present" else "",
                "available" if history else "unavailable", len(history), median,
                current["value"] - median if history and current["status"] == "present" else "",
                BASELINE))))
    if ((root / "working/.publishing").exists() or (root / "working/.publishing").is_symlink()
            or sorted((root / "metadata").glob("calibration_*.json")) != calibration_paths
            or any(path.is_symlink() or _signature(path) != sig for path, sig in calibration_signatures.items())
            or any(path.is_symlink() or _signature(path) != sig for path, sig in signatures.items())
            or any((root / "metadata" / f"task_{task}.csv").exists() or
                   (root / "metadata" / f"task_{task}.csv").is_symlink()
                   for task in range(5) if root / "metadata" / f"task_{task}.csv" not in signatures)
            or any(not (root / "working" / name).is_dir() or (root / "working" / name).is_symlink()
                   or (root / "completed" / name).exists() or (root / "completed" / name).is_symlink()
                   for name in pending)):
        raise RuntimeError("QA metadata changed while reading")
    return execution, comparisons


def write_tables(root: Path, station: str, output_root: Path):
    root = Path(root).resolve(strict=True)
    output = Path(output_root)
    if not output.is_absolute() or output.is_symlink() or not output.is_dir():
        raise ValueError("Require initialized absolute QA output root")
    output = output.resolve(strict=True)
    if output == root or output in root.parents or root in output.parents:
        raise ValueError("QA output overlaps station root")
    execution, comparisons = tables(root, station)
    for filename, fields, rows in ((f"station_{station}_execution.csv", EXECUTION_FIELDS, execution),
                                   (f"station_{station}_calibration.csv", COMPARISON_FIELDS, comparisons)):
        fd, temporary = tempfile.mkstemp(prefix=".step1-qa-", dir=output)
        try:
            with os.fdopen(fd, "w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
            os.replace(temporary, output / filename)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
    return execution, comparisons


def plot_history(comparisons, output_root: Path, station: str, family: str):
    """Explicitly requested, descriptive parameter history from the same table."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = [r for r in comparisons if r["family"] == family and r["value_status"] == "present"]
    if not rows:
        raise ValueError(f"No finite values for requested family: {family}")
    labels = sorted({(r["element"], r["coefficient"]) for r in rows})
    fig, axes = plt.subplots(len(labels), 1, figsize=(9, max(2, 1.8 * len(labels))), squeeze=False)
    for axis, (element, coefficient) in zip(axes[:, 0], labels):
        series = [r for r in rows if (r["element"], r["coefficient"]) == (element, coefficient)]
        axis.plot([r["acquisition"] for r in series], [r["current_value"] for r in series], marker=".")
        axis.set_ylabel(f"{element} {coefficient}".strip())
        axis.tick_params(axis="x", labelrotation=90)
    fig.tight_layout()
    fig.savefig(output_root / f"station_{station}_{family}_history.png")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--station", choices=tuple(str(n) for n in range(5)), required=True)
    parser.add_argument("--output-root", type=Path)
    parser.add_argument("--plot-family", choices=("qf_pedestal", "qb_pedestal", "tdif_offset_ns",
                        "qfb_coefficients", "qtdif_coefficients", "tsum_offset_ns", "slewing_model"))
    args = parser.parse_args()
    if args.plot_family and args.output_root is None:
        parser.error("--plot-family requires --output-root")
    if args.output_root is None:
        print(json.dumps(collect(args.root, args.station), sort_keys=True, allow_nan=False))
    else:
        execution, comparisons = write_tables(args.root, args.station, args.output_root)
        if args.plot_family:
            plot_history(comparisons, args.output_root, args.station, args.plot_family)
        print(json.dumps({"execution_rows": len(execution), "calibration_rows": len(comparisons)}, sort_keys=True))


if __name__ == "__main__":
    main()
