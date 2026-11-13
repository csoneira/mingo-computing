#!/usr/bin/env python3
"""Generate only the station position-region figures and their PDFs.

This focused runner loads the Task 1/3/4/5 products needed by the region plots,
builds the no-extra-gate and Task-1 cluster-size-1 selections, and skips the
legacy task-by-task grids and calibration-history diagnostics.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

import compare_task_outputs as engine


def report_files_to_rotate(position_dir: Path) -> list[Path]:
    patterns = ("121_*.png", "122_*.png", "123_*.png", "125_*.png", "126_*.png",
                "127_*.png", "130_*.pdf")
    found = {path for pattern in patterns for path in position_dir.glob(pattern)
             if path.is_file()}
    return sorted(found)


def rotate_report_files(position_dir: Path) -> None:
    previous = position_dir / "LAST"
    if previous.exists():
        shutil.rmtree(previous)
    files = report_files_to_rotate(position_dir)
    if not files:
        return
    previous.mkdir(parents=True)
    for source in files:
        shutil.move(str(source), previous / source.name)


def shared_ids(frames: dict[int, pd.DataFrame]) -> set[int]:
    id_sets = [set(frame["event_id"].astype(int)) for frame in frames.values()]
    return set.intersection(*id_sets)


def configured_efficiencies(row: pd.Series) -> np.ndarray | None:
    raw = row.get("efficiencies")
    if raw is None or pd.isna(raw):
        return None
    try:
        values = np.asarray(json.loads(str(raw)), dtype=float)
    except (TypeError, ValueError, json.JSONDecodeError):
        return None
    return values if values.shape == (4,) else None


def remove_charge_rows_from_existing_pdf(config: dict, config_path: Path, station: str) -> None:
    """Filter charge panels from saved PNG/PDF output without opening task parquet files."""
    profile = {key: value for key, value in config.items()
               if key not in {"stations_to_run", "station_profiles"}}
    profile.update(config.get("station_profiles", {}).get(station, {}))
    output_dir = Path(profile.get("output_dir", f"{station}"))
    output_dir = output_dir if output_dir.is_absolute() else (config_path.parent / output_dir).resolve()
    position_dir = output_dir / "TASK_4" / "ANGLE_POSITION"
    complete_pdf = position_dir / "130_angle_position_complete.pdf"
    metrics_path = output_dir / "TASK_4" / "127_position_variable_shape_metrics.csv"
    if not complete_pdf.is_file() or not metrics_path.is_file():
        raise FileNotFoundError(f"Existing complete PDF or position metrics missing for {station}")

    station_profile = config.get("station_profiles", {}).get(station, profile)
    triggers = tuple(str(value) for value in station_profile.get("triggers", profile.get("triggers", [])))
    if not triggers:
        raise ValueError(f"No trigger list configured for {station}")
    metrics = pd.read_csv(metrics_path)
    variable_config = profile.get("position_variable_comparisons", {})
    rows_per_page = int(variable_config.get("rows_per_page", 4))
    dpi = int(variable_config.get("dpi", 200))
    row_height_px = int(round(1.62 * dpi))
    charge_variables = {"plane_qsum", "plane_qdif", "qsum_cal_per_strip", "qdif_cal_per_strip",
                        "qf_raw_per_strip", "qb_raw_per_strip"}
    gate_names = ("no_extra_gate", "cluster_size_1_from_task1")

    pdf_page = 1  # The shared position map is the report's first page.
    plan: list[dict] = [{"source_page": pdf_page, "kind": "keep"}]
    for gate in gate_names:
        for _ in range(2):  # Gate divider and empirical-efficiency page.
            pdf_page += 1
            plan.append({"source_page": pdf_page, "kind": "keep"})
        for trigger_order, trigger in enumerate(triggers, start=1):
            pattern = f"121_TT_{trigger_order:02d}_{trigger}__comparison__{gate}__page_*.png"
            panels = sorted(position_dir.glob(pattern))
            rows = (metrics.loc[(metrics["gate"] == gate) & (metrics["trigger"].astype(str) == trigger),
                                ["variable", "component"]]
                    .drop_duplicates())
            row_specs = list(rows.itertuples(index=False, name=None))
            slices = engine.balanced_page_slices(len(row_specs), rows_per_page)
            first_variable_page = int(math.ceil((3 + len(trigger)) / rows_per_page)) + 1
            slices_by_page = {first_variable_page + offset: row_slice
                              for offset, row_slice in enumerate(slices)}
            for panel in panels:
                match = re.search(r"__page_(\d+)\.png$", panel.name)
                if not match:
                    raise ValueError(f"Unexpected report image name: {panel.name}")
                panel_number = int(match.group(1))
                pdf_page += 1
                if panel_number == 2:
                    plan.append({"source_page": pdf_page, "kind": "omit", "panel": panel})
                    continue
                if panel_number == 1 and len(trigger) == 4:
                    plan.append({"source_page": pdf_page, "kind": "crop",
                                 "panel": panel, "slots": 4, "keep_slots": [0, 1, 2]})
                    continue
                if panel_number >= first_variable_page:
                    offset = panel_number - first_variable_page
                    if offset >= len(slices):
                        raise ValueError(f"No variable-row mapping for {panel.name}")
                    start, stop = slices[offset]
                    page_rows = row_specs[start:stop]
                    keep_slots = [slot for slot, (variable, _) in enumerate(page_rows)
                                  if str(variable).lower() not in charge_variables]
                    if not keep_slots:
                        plan.append({"source_page": pdf_page, "kind": "omit", "panel": panel})
                    elif len(keep_slots) != len(page_rows):
                        plan.append({"source_page": pdf_page, "kind": "crop", "panel": panel,
                                     "slots": len(page_rows), "keep_slots": keep_slots})
                    else:
                        plan.append({"source_page": pdf_page, "kind": "keep"})
                    continue
                plan.append({"source_page": pdf_page, "kind": "keep"})

    info = subprocess.run(["pdfinfo", str(complete_pdf)], check=True, capture_output=True, text=True)
    page_match = re.search(r"^Pages:\s+(\d+)", info.stdout, re.MULTILINE)
    if not page_match or int(page_match.group(1)) != pdf_page:
        raise ValueError(f"PDF/page-image order mismatch for {station}: "
                         f"PDF has {page_match.group(1) if page_match else 'unknown'} pages, expected {pdf_page}")

    with tempfile.TemporaryDirectory(prefix=f"{station}_charge_free_") as temporary:
        temp_dir = Path(temporary)
        subprocess.run(["pdfseparate", str(complete_pdf), str(temp_dir / "source-%d.pdf")], check=True)
        assembled: list[str] = []
        for item in plan:
            if item["kind"] == "omit":
                continue
            source_page = int(item["source_page"])
            if item["kind"] == "keep":
                assembled.append(str(temp_dir / f"source-{source_page}.pdf"))
                continue
            panel = Path(item["panel"])
            from PIL import Image

            with Image.open(panel) as source_image:
                image = source_image.convert("RGB")
                slots = int(item["slots"])
                if image.height % slots:
                    raise ValueError(f"Cannot divide {panel.name} into {slots} row panels")
                slot_height = image.height // slots
                if item["kind"] == "crop" and slots == 4 and item["keep_slots"] == [0, 1, 2]:
                    filtered = image.crop((0, 0, image.width, 3 * slot_height))
                else:
                    filtered = Image.new("RGB", (image.width, slot_height * len(item["keep_slots"])), "white")
                    for output_slot, input_slot in enumerate(item["keep_slots"]):
                        row = image.crop((0, input_slot * slot_height,
                                          image.width, (input_slot + 1) * slot_height))
                        filtered.paste(row, (0, output_slot * slot_height))
                filtered.save(panel, format="PNG")
                replacement = temp_dir / f"filtered-{source_page}.pdf"
                filtered.save(replacement, format="PDF", resolution=dpi)
                assembled.append(str(replacement))

        rebuilt = complete_pdf.with_name("130_angle_position_complete_charge_free.tmp.pdf")
        subprocess.run(["pdfunite", *assembled, str(rebuilt)], check=True)
        rebuilt.replace(complete_pdf)
    for item in plan:
        if item["kind"] == "omit" and "panel" in item:
            Path(item["panel"]).unlink(missing_ok=True)
    print(f"[{station}] Removed charge rows from the existing complete PDF without loading task data: "
          f"{complete_pdf}", flush=True)


def run_station(config: dict, config_path: Path, station: str) -> None:
    profile = {key: value for key, value in config.items()
               if key not in {"stations_to_run", "station_profiles"}}
    profile.update(config.get("station_profiles", {}).get(station, {}))
    profile["data_station"] = station

    engine.DATA_STATION = station
    engine.GEOMETRY = tuple(float(value) for value in profile.get("geometry_mm", engine.GEOMETRY))
    engine.COS_N = float(profile.get("cos_n", engine.COS_N))
    engine.SIM_TRIGGER_COMBINATIONS = json.dumps(
        profile.get("simulation_trigger_combinations", ["12", "23", "34", "13"]))
    engine.TRIGGERS = tuple(str(value) for value in profile.get("triggers", engine.TRIGGERS))
    engine.POSITION_REGION_DIVISIONS = int(profile.get("position_regions_per_axis", 3))
    engine.POSITION_CENTER_REGION_WIDTH_MM = float(profile.get("position_center_region_width_mm", 150.0))

    basename = str(profile["data_basename"])
    output_dir = Path(profile.get("output_dir", f"{station}"))
    output_dir = output_dir if output_dir.is_absolute() else (config_path.parent / output_dir).resolve()
    position_dir = output_dir / "TASK_4" / "ANGLE_POSITION"
    output_dir.mkdir(parents=True, exist_ok=True)
    position_dir.mkdir(parents=True, exist_ok=True)
    rotate_report_files(position_dir)

    data_eff_rows = engine.latest_efficiency_rows(station)
    if basename not in data_eff_rows.index:
        raise KeyError(f"No Task-4 robust-efficiency row for {station}/{basename}")
    efficiency_columns = [f"P{plane}_eff_robust_xyphi" for plane in range(1, 5)]
    data_eff = data_eff_rows.loc[basename, efficiency_columns].to_numpy(float)
    fallback = data_eff_rows.loc[basename, [f"P{plane}_eff_robust" for plane in range(1, 5)]].to_numpy(float)
    data_eff = np.where(np.isfinite(data_eff), data_eff, fallback)
    if not np.isfinite(data_eff).all():
        raise ValueError(f"No finite robust-efficiency vector for {station}/{basename}")

    simulations, _ = engine.select_simulations(
        basename, data_eff, profile.get("simulation_basenames"),
        int(profile.get("n_simulations", engine.N_SIMULATIONS)))
    simulation_names = simulations["basename"].astype(str).tolist()
    required_tasks = (1, 3, 4, 5)
    datasets: list[dict] = []
    threshold_map = engine.load_file_crosstalk_thresholds(station, [basename])
    data_frames = {task: engine.load_task(station, task, basename) for task in required_tasks}
    thresholds, _ = threshold_map[basename]
    active = engine.active_strip_lookup(data_frames[3], thresholds)
    cluster1_ids = engine.cluster_size_1_event_ids(data_frames[3], thresholds)
    data_common = shared_ids(data_frames)
    datasets.append({
        "station": station, "basename": basename, "source": "data",
        "mean_efficiency": float(np.mean(data_eff)), "eff_distance": 0.0,
        "frames": data_frames, "active_lookup": active,
    })
    gate_ids: dict[str, dict[str, set[int]]] = {
        "no_extra_gate": {basename: data_common},
        "cluster_size_1_from_task1": {basename: data_common & cluster1_ids},
    }

    threshold_map = engine.load_file_crosstalk_thresholds("MINGO00", simulation_names)
    for _, row in simulations.iterrows():
        sim_name = str(row["basename"])
        frames = {task: engine.load_task("MINGO00", task, sim_name) for task in required_tasks}
        thresholds, _ = threshold_map[sim_name]
        sim_active = engine.active_strip_lookup(frames[3], thresholds)
        sim_common = shared_ids(frames)
        sim_cluster1_ids = engine.cluster_size_1_event_ids(frames[3], thresholds)
        datasets.append({
            "station": "MINGO00", "basename": sim_name, "source": "simulation",
            "mean_efficiency": float(row["mean_efficiency"]),
            "eff_distance": float(row["eff_distance"]),
            "configured_efficiencies": configured_efficiencies(row),
            "frames": frames, "active_lookup": sim_active,
        })
        gate_ids["no_extra_gate"][sim_name] = sim_common
        gate_ids["cluster_size_1_from_task1"][sim_name] = sim_common & sim_cluster1_ids
        print(f"[{station}] Loaded {sim_name}; robust-efficiency distance={row['eff_distance']:.4f}", flush=True)

    angle_gates = ("no_extra_gate", "cluster_size_1_from_task1")
    position_config = profile.get("position_variable_comparisons", {})
    variables = list(position_config.get("variables", []))
    limits = dict(position_config.get("limits", {}))
    custom = list(position_config.get("custom_variables", []))
    adaptive = dict(position_config.get("adaptive_binning", {}))
    rows_per_page = int(position_config.get("rows_per_page", 4))
    dpi = int(position_config.get("dpi", 200))

    print(f"[{station}] Rendering continuous 3×3 region comparisons", flush=True)
    angle_metrics = engine.make_angle_model_position_study(
        datasets, gate_ids, output_dir, gates=angle_gates,
        rows_per_page=rows_per_page, dpi=dpi, limits=limits,
        custom_variables=custom, adaptive_binning=adaptive, triggers=engine.TRIGGERS)
    variable_metrics, _ = engine.make_position_variable_study(
        datasets, gate_ids, output_dir, variables, angle_gates,
        bins=int(position_config.get("bins", 50)),
        quantile_range=tuple(position_config.get("quantile_range", [.005, .995])),
        custom_variables=custom, rows_per_page=rows_per_page, dpi=dpi,
        limits=limits,
        required_event_columns=list(position_config.get("require_finite_event_columns", [])),
        adaptive_binning=adaptive)
    qsum_metrics = engine.make_tt12_angle_qsum_scatter_study(datasets, output_dir)

    pdf_options = profile.get("pdf_generation", {})
    if pdf_options.get("complex", pdf_options.get("complete", True)):
        engine.make_angle_position_pdf(position_dir, angle_gates, engine.TRIGGERS, datasets, gate_ids)
    if pdf_options.get("simple", True):
        simple_triggers = tuple(str(value) for value in
                                pdf_options.get("simple_triggers", engine.TRIGGERS))
        engine.make_angle_model_position_study(
            datasets, gate_ids, output_dir, gates=angle_gates, rows_per_page=2, dpi=dpi,
            theta_phi_only=True, limits=limits, custom_variables=custom,
            adaptive_binning=adaptive, triggers=simple_triggers)
        engine.make_angle_position_pdf(
            position_dir, angle_gates, simple_triggers, datasets, gate_ids, theta_phi_only=True)

    print(f"[{station}] Done: angle metrics={len(angle_metrics)}, variable metrics={len(variable_metrics)}, "
          f"TT12 angle/Qsum rows={len(qsum_metrics)}; reports in {position_dir}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=engine.DEFAULT_CONFIG)
    parser.add_argument("--station", action="append", help="Station override; may be repeated")
    parser.add_argument("--remove-charge-histograms-only", action="store_true",
                        help="Filter existing complete PDFs/PNGs without loading task parquet data")
    args = parser.parse_args()
    config_path = args.config.resolve()
    config = json.loads(config_path.read_text(encoding="utf-8"))
    stations = [value.upper() for value in args.station] if args.station else [
        str(value).upper() for value in config.get("stations_to_run", [config.get("data_station", "MINGO01")])]
    for station in stations:
        if args.remove_charge_histograms_only:
            remove_charge_rows_from_existing_pdf(config, config_path, station)
        else:
            run_station(config, config_path, station)


if __name__ == "__main__":
    main()
