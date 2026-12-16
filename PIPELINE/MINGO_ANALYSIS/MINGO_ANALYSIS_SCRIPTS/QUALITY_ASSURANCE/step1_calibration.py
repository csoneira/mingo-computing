"""Metadata-only Step 1 QAR (Quality Assurance Reanalysis).

Read task execution CSVs and Task 2 calibration JSON, never event payloads.
A pooled calibration is one reference observation, not one per member.
Quality decisions require explicitly selected criteria; no default numerical cuts.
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

import yaml

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.completed import acquisition_identity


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


def _metadata(root, station):
    if station not in {str(n) for n in range(5)}:
        raise ValueError("Invalid station")
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Invalid station root")
    metadata = root / "metadata"
    if metadata.is_symlink() or not metadata.is_dir():
        raise ValueError("Invalid metadata directory")
    return metadata


def collect(root: Path, station: str) -> dict:
    """Inventory the calibration JSON alone, independent of event publication."""
    metadata = _metadata(root, station)
    paths = sorted(metadata.glob("calibration_*.json"))
    signatures = {path: _signature(path) for path in paths}
    associations, unique, record_groups, identities = [], {}, {}, {}
    for path in paths:
        item = read_record(path, station)
        group = item["calibration_group_id"]
        for name in item["acquisitions"]:
            identity = acquisition_identity(name)
            if identities.setdefault(identity, name) != name:
                raise ValueError("Ambiguous acquisition alias in calibration inventory")
        record_groups[path.name] = group
        unique.setdefault(group, item)
        associations.append({"record": path.name,
                             "acquisition": path.stem.removeprefix("calibration_"),
                             "calibration_group_id": group,
                             "fit_group_id": item["fit_group_id"],
                             "acquisitions": item["acquisitions"]})
    incomplete = set()
    for group, item in unique.items():
        for name in item["acquisitions"]:
            member = record_groups.get(f"calibration_{name}.json")
            if member is None:
                incomplete.add(group)
            elif member != group:
                raise ValueError("Conflicting pooled calibration record")
    if (sorted(metadata.glob("calibration_*.json")) != paths
            or any(path.is_symlink() or _signature(path) != sig for path, sig in signatures.items())):
        raise RuntimeError("Calibration inventory changed while reading")
    return {"station": station,
            "fit_groups": [item for item in unique.values() if item["mode"] == "make"],
            "application_groups": [item for item in unique.values() if item["mode"] == "file"],
            "associations": associations, "incomplete_groups": incomplete,
            "assessment": "not_assessed"}


EXECUTION_FIELDS = ("acquisition", "task", "execution_date", "completion_fraction",
                    "execution_status", "calibration_status")
COMPARISON_FIELDS = ("acquisition", "mode", "fit_origin", "calibration_group_id",
                     "family", "element", "coefficient", "unit", "value_status",
                     "current_value", "history_status", "history_n", "history_median",
                     "difference", "baseline_method", "record_status", "quality_mode",
                     "min_samples", "tolerance_mode", "tolerance", "lower_bound",
                     "upper_bound", "quality_status", "acquisition_quality_status")
BASELINE = "median of earlier comparable independent completed Task 2 make-mode fit groups"
FAMILIES = ("qf_pedestal", "qb_pedestal", "tdif_offset_ns", "qfb_coefficients",
            "qtdif_coefficients", "tsum_offset_ns", "slewing_model")
DEFAULT_CONFIG = Path(__file__).with_name("config.yaml")


def load_criteria(path=DEFAULT_CONFIG):
    with Path(path).open(encoding="utf-8") as handle:
        config = yaml.safe_load(handle)
    if (not isinstance(config, dict) or set(config) != {"reference", "min_samples", "parameters"}
            or config["reference"] != "historical_median"
            or type(config["min_samples"]) is not int or config["min_samples"] < 1
            or not isinstance(config["parameters"], dict)
            or set(config["parameters"]) != set(FAMILIES)):
        raise ValueError("Invalid QAR criteria configuration")
    for family, rule in config["parameters"].items():
        if not isinstance(rule, dict) or rule.get("mode") not in ("ignore", "plot_only", "quality"):
            raise ValueError(f"Invalid QAR mode: {family}")
        if rule["mode"] != "quality":
            if set(rule) != {"mode"}:
                raise ValueError(f"Unexpected tolerance for {family}")
            continue
        keys = set(rule) - {"mode"}
        if keys not in ({"tolerance_absolute"}, {"tolerance_percent"}):
            raise ValueError(f"Select one tolerance for {family}")
        value = rule[next(iter(keys))]
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError(f"Invalid tolerance for {family}")
    return config


def _judge(row, criteria):
    rule = criteria["parameters"][row["family"]]
    mode = rule["mode"]
    row.update(quality_mode=mode, min_samples="", tolerance_mode="", tolerance="",
               lower_bound="", upper_bound="", quality_status="not_assessed")
    if mode != "quality":
        row["quality_status"] = "plot_only"
        return
    minimum = criteria["min_samples"]
    key = "tolerance_absolute" if "tolerance_absolute" in rule else "tolerance_percent"
    tolerance = rule[key]
    row.update(min_samples=minimum, tolerance_mode=key, tolerance=tolerance)
    if row["record_status"] != "task2_completed":
        return
    if row["value_status"] != "present":
        row["quality_status"] = "missing_or_invalid_value"
        return
    if row["history_n"] < minimum:
        row["quality_status"] = "insufficient_reference"
        return
    center = row["history_median"]
    if key == "tolerance_percent" and center == 0:
        row["quality_status"] = "zero_reference"
        return
    width = tolerance if key == "tolerance_absolute" else abs(center) * (tolerance / 100)
    low, high = center - width, center + width
    if not (math.isfinite(low) and math.isfinite(high)):
        row["quality_status"] = "invalid_limits"
        return
    row.update(lower_bound=low, upper_bound=high,
               quality_status="pass" if low <= row["current_value"] <= high else "fail")


def _aggregate(rows):
    selected = [r["quality_status"] for r in rows if r.get("quality_mode") == "quality"]
    return ("fail" if "fail" in selected else
            "pass" if selected and all(value == "pass" for value in selected) else "not_assessed")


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
    model = model if isinstance(model, dict) else {}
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
            if reader.fieldnames not in (["acquisition", "execution_date", "completion_fraction"],
                                         ["acquisition", "execution_date", "completion_fraction", "active_retention_fraction"]):
                raise ValueError(f"Invalid execution metadata columns: {path}")
            for row in reader:
                if None in row or any(value is None for value in row.values()):
                    raise ValueError(f"Malformed execution metadata: {path}")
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


def _observation(latest, name, task):
    observation = latest.get((name, task))
    if observation is None:
        return "missing", "", ""
    row, when = observation
    date, fraction = row["execution_date"], row["completion_fraction"]
    try:
        numeric = float(fraction)
    except (TypeError, ValueError):
        numeric = float("nan")
    status = {0.0: "started", 1.0: "completed", -1.0: "failed"}.get(
        numeric, "incomplete" if 0 < numeric < 1 else "invalid")
    return (status if when is not None else "invalid"), fraction, date


def tables(root: Path, station: str, *, config_path=DEFAULT_CONFIG):
    """Two observational tables, using only the two canonical metadata families."""
    metadata = _metadata(root, station)
    root = metadata.parent
    criteria = load_criteria(config_path)
    def paths():
        return sorted([*metadata.glob("calibration_*.json"),
                       *(metadata / f"task_{task}.csv" for task in range(5)
                         if (metadata / f"task_{task}.csv").exists()
                         or (metadata / f"task_{task}.csv").is_symlink())])
    before = paths()
    signatures = {path: _signature(path) for path in before}
    inventory = collect(root, station)
    records = _records(root, inventory)
    latest, execution_names, _ = _execution(root, station)
    group_for = {a["acquisition"]: a["calibration_group_id"] for a in inventory["associations"]}
    associated_names = {name for record in records.values() for name in record["acquisitions"]}
    names = sorted(execution_names | associated_names, key=lambda n: (acquisition_identity(n)[1], n))
    incomplete = inventory["incomplete_groups"]
    def record_status(group):
        if group in incomplete:
            return "incomplete_group"
        if all(_observation(latest, name, 2)[0] == "completed" for name in records[group]["acquisitions"]):
            return "task2_completed"
        return "task2_not_completed"
    record_states = {group: record_status(group) for group in records}
    execution = []
    for name in names:
        group = group_for.get(name)
        for task in range(5):
            status, fraction, date = _observation(latest, name, task)
            execution.append(dict(zip(EXECUTION_FIELDS, (name, task, date, fraction, status,
                             "missing" if group is None else record_states[group]))))
    fit_groups = [item for item in inventory["fit_groups"]
                  if record_states[item["calibration_group_id"]] == "task2_completed"]
    parameter_cache = {
        group: {(family, element, coefficient): (unit, value, definition)
                for family, element, coefficient, unit, value, definition in _parameters(record)
                if criteria["parameters"][family]["mode"] != "ignore"}
        for group, record in records.items()}
    fit_stamps = {item["calibration_group_id"]:
                  max(acquisition_identity(n)[1] for n in item["acquisitions"])
                  for item in fit_groups}
    comparisons = []
    for name in names:
        group = group_for.get(name)
        if group is None:
            comparisons.append({**dict.fromkeys(COMPARISON_FIELDS, ""), "acquisition": name,
                                "value_status": "missing_calibration", "history_status": "unavailable",
                                "quality_status": "not_assessed", "acquisition_quality_status": "not_assessed",
                                "baseline_method": BASELINE})
            continue
        record = records[group]
        stamp = acquisition_identity(name)[1]
        rows = []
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
            row = dict(zip(COMPARISON_FIELDS[:14], (name, record["mode"],
                "new_fit" if record["mode"] == "make" else "reused_fit_origin_unresolved",
                group, family, element, coefficient, unit, current["status"],
                current["value"] if current["status"] == "present" else "",
                "available" if history else "unavailable", len(history), median,
                current["value"] - median if history and current["status"] == "present" else "")))
            row.update(baseline_method=BASELINE, record_status=record_states[group])
            _judge(row, criteria)
            rows.append(row)
        judgment = _aggregate(rows)
        if not rows:
            rows.append({**dict.fromkeys(COMPARISON_FIELDS, ""), "acquisition": name,
                         "mode": record["mode"], "calibration_group_id": group,
                         "record_status": record_states[group], "value_status": "not_selected",
                         "quality_status": "not_assessed"})
        for row in rows:
            row["acquisition_quality_status"] = judgment
        comparisons.extend(rows)
    if (paths() != before or any(path.is_symlink() or _signature(path) != sig
                                for path, sig in signatures.items())):
        raise RuntimeError("QAR metadata changed while reading")
    return execution, comparisons


def write_tables(root: Path, station: str, output_root: Path, *, config_path=DEFAULT_CONFIG):
    root = Path(root).resolve(strict=True)
    output = Path(output_root)
    if not output.is_absolute() or output.is_symlink() or not output.is_dir():
        raise ValueError("Require initialized absolute QA output root")
    output = output.resolve(strict=True)
    if output == root or output in root.parents or root in output.parents:
        raise ValueError("QA output overlaps station root")
    execution, comparisons = tables(root, station, config_path=config_path)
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
        axis.scatter([r["acquisition"] for r in series], [r["current_value"] for r in series],
                     s=12, c=["red" if r["quality_status"] == "fail" else "tab:blue" for r in series],
                     label="current")
        references = [r for r in series if r["history_median"] != ""]
        if references:
            axis.scatter([r["acquisition"] for r in references], [r["history_median"] for r in references],
                         s=10, marker="+", color="black", label="reference")
        judged = [r for r in series if r["lower_bound"] != ""]
        if judged:
            for field in ("lower_bound", "upper_bound"):
                axis.scatter([r["acquisition"] for r in judged], [r[field] for r in judged],
                             s=8, marker="_", color="orange", label=field)
        axis.legend(loc="best", fontsize="x-small")
        axis.set_ylabel(f"{element} {coefficient}".strip())
        axis.tick_params(axis="x", labelrotation=90)
    fig.tight_layout()
    fig.savefig(output_root / f"station_{station}_{family}_history.png")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--station", choices=tuple(str(n) for n in range(5)), required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--plot-family", choices=FAMILIES)
    args = parser.parse_args()
    execution, comparisons = write_tables(args.root, args.station, args.output_root, config_path=args.config)
    if args.plot_family:
        plot_history(comparisons, args.output_root, args.station, args.plot_family)
    print(json.dumps({"execution_rows": len(execution), "calibration_rows": len(comparisons)}, sort_keys=True))


if __name__ == "__main__":
    main()
