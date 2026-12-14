"""Scratch-only STEP_FINAL adapter for verified explicit stream products.

Uses the existing DAT, v2 physical hash, truth sidecar and master CSV functions.
No production mesh assignments, scheduler, backpressure or history mutation.
"""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd

from . import simulation_reference_prefix as reference
from .simulation_reference_store import ReferenceProductStore
from ..STEP_FINAL import step_final_daq_to_station_dat as final

# Restrict publication to the physical fields in the current supported YAMLs.
# Unknown settings must be reviewed rather than silently omitted from the hash.
PHYSICAL_FIELDS = {
    1: {"xlim_mm", "ylim_mm", "z_plane_mm", "c_mm_per_ns", "cos_n", "flux_cm2_min"},
    2: {"active_area_bounds_mm", "z_positions"},
    3: {"avalanche_gap_mm", "townsend_alpha_per_mm", "avalanche_electron_sigma", "efficiencies"},
    4: {"x_noise_mm", "time_sigma_ns", "lorentzian_gamma_mm", "induced_charge_fraction", "readout_geometry_mm"},
    5: {"qdiff_width"},
    6: set(),
    7: {"tfront_offsets", "tback_offsets"},
    8: {"t_fee_sigma_ns", "q_fee_sigma_ns", "charge_threshold_fc", "charge_conversion_model",
        "tot_to_charge_calibration_path", "tot_calibration_sha256", "q_to_time_factor",
        "qfront_offsets", "qback_offsets"},
    9: {"trigger_combinations"},
    10: {"jitter_width_ns", "tdc_sigma_ns"},
}
RUNTIME_FIELDS = {1: {"n_tracks"}, 2: {"normalize_to_first_plane"}}


def _chain(nodes, target):
    result = []
    while target is not None:
        result.append((target, nodes[target]))
        target = nodes[target]["parent_node_id"]
    return list(reversed(result))


def resolved_physics(chain):
    """Produce existing STEP_FINAL lineage for the supported explicit settings."""
    upstream = None
    geometry = None
    for _, node in chain:
        step = node["step"]
        cfg = node["configuration"]
        fields = PHYSICAL_FIELDS[step]
        if step == 8 and cfg.get("charge_conversion_model") == "linear_q_to_time_factor":
            fields = fields - {"tot_to_charge_calibration_path", "tot_calibration_sha256"}
        expected = fields | RUNTIME_FIELDS.get(step, set()) | {"chunk_rows", "seed"}
        if set(cfg) != expected:
            raise ValueError(f"Unsupported publication settings for STEP {step}: {sorted(set(cfg) ^ expected)}")
        physics = {key: cfg[key] for key in fields}
        if step == 2:
            z = cfg["z_positions"]
            if z[0] != 0 or any(b <= a for a, b in zip(z, z[1:])):
                raise ValueError("Publication requires increasing plane positions with z1=0")
            geometry, _ = reference.crossing.resolve_active_area_bounds(cfg)
            physics["active_area_bounds_mm"] = reference.induction.rect_bounds_to_dict(geometry)
        elif step == 4:
            bounds, _ = reference.induction.resolve_step4_active_area_bounds(
                cfg, {"active_area_bounds_mm": reference.induction.rect_bounds_to_dict(geometry)})
            readout, _ = reference.induction.resolve_step4_readout_geometry(cfg, bounds)
            physics["geometry_schema_version"] = reference.induction.GEOMETRY_SCHEMA_VERSION
            physics["readout_geometry_mm"] = reference.induction.readout_geometry_to_dict(readout, detailed=False)
        elif step == 8:
            reference.electronics.resolve_fee_settings(
                cfg, physics, expected_calibration_sha256=cfg.get("tot_calibration_sha256"))
        upstream = {"step": f"STEP_{step}", "config": physics, "upstream": upstream}
    return final.lineage_physics(upstream)


def _sample(product, requested_rows, rng):
    """One bounded, nonwrapping contiguous selection from verified chunks."""
    if not 0 < requested_rows <= product.row_count:
        raise ValueError("Requested publication rows exceed the available trigger population")
    start = int(rng.integers(0, product.row_count - requested_rows + 1))
    cursor = 0
    payloads, records, times = [], [], []
    for frame in product.iter_frames():
        final.require_payload_channels(frame.columns)
        stop = cursor + len(frame)
        lo, hi = max(start, cursor), min(start + requested_rows, stop)
        if lo < hi:
            for index, row in enumerate(frame.iloc[lo-cursor:hi-cursor].itertuples(index=False), lo):
                values = row._asdict()
                payloads.append(final.build_payload(values))
                records.append(final.build_sidecar_source_record(values, index))
                times.append(float(values["T_thick_s"]))
        cursor = stop
    if cursor != product.row_count or len(payloads) != requested_rows:
        raise ValueError("Publication source row count changed")
    times = np.asarray(times)
    if not np.isfinite(times).all() or np.any(np.diff(times) < 0):
        raise ValueError("Invalid chronological source population")
    return payloads, pd.DataFrame(records), (times - times[0]).tolist(), start


def publish_example(plan_json, request_id, *, store, output, start_time,
                    requested_rows, seed, param_set_id, max_work):
    """Publish one fresh, isolated MINGO00 example using the existing contracts.

    param_set_id is an explicitly caller-assigned scratch identity, not an
    allocated production mesh ID. Never use this function on a live queue.
    """
    if not isinstance(store, ReferenceProductStore):
        raise TypeError("Require a trusted reference store")
    if type(requested_rows) is not int or not 1 <= requested_rows <= 50000:
        raise ValueError("requested_rows must be in [1, 50000]")
    if type(param_set_id) is not int or param_set_id < 1:
        raise ValueError("Require positive scratch param_set_id")
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("Require explicit unsigned 32-bit publication seed")
    if not isinstance(start_time, datetime) or start_time.tzinfo is not None or not 2000 <= start_time.year <= 2099 or start_time.microsecond:
        raise ValueError("Require a whole-second naive UTC acquisition time in 2000–2099")
    output = Path(output).resolve()
    checkout = Path(__file__).resolve().parents[4]
    if (output == checkout or checkout in output.parents or output in checkout.parents
            or output == store.root or store.root in output.parents or output in store.root.parents):
        raise ValueError("Publication requires fresh external scratch separate from the store")
    if output.exists():
        raise FileExistsError(output)
    nodes, _ = reference._prepare(plan_json, 10, max_work)
    plan = json.loads(plan_json)
    chain = _chain(nodes, plan["targets"][request_id])
    physics = resolved_physics(chain)
    parent_id = None
    identities = []
    for node_id, node in chain:
        product = store.load_stream(node_id, parent_id)
        if product is None:
            raise ValueError(f"Missing completed STEP {node['step']} product")
        parent_id = product.product_id
        identities.append({"node_id": node_id, "product_id": parent_id,
                           "realization_id": product.realization_id})
    rng = np.random.default_rng(seed)
    payloads, selected, offsets, sample_start = _sample(product, requested_rows, rng)
    step1, step3, step9 = (physics[f"STEP_{i}"] for i in (1, 3, 9))
    z = physics["STEP_2"]["z_positions"]
    params = {"cos_n": step1["cos_n"], "flux_cm2_min": step1["flux_cm2_min"],
              **{f"z_plane_{i}": value for i, value in enumerate(z, 1)},
              "efficiencies": step3["efficiencies"], "trigger_combinations": step9["trigger_combinations"]}
    param_hash = final.compute_physical_param_hash(params, physics)
    out_name = final.build_sim_filename(start_time)
    date = start_time.date().isoformat()
    file_id = uuid4().hex
    run_id = product.realization_id
    output.mkdir(exist_ok=False)
    dat = output / out_name
    csv = output / "step_final_simulation_params.csv"
    sidecar = output / f"sidecar_{dat.stem}.parquet"
    evidence = output / "explicit_publication.json"
    with final.FinalPublication(output / ".publication.json",
                                [sidecar, csv, evidence, dat], consumable_last=True).prepare() as tx:
        count, last_time, times = final.write_with_timestamps(
            payloads, tx.staged_path(dat), start_time, 0., rng,
            offsets_s=offsets, param_hash=param_hash)
        if count == 0:
            raise ValueError("No events fit in the requested acquisition day")
        final.write_sidecar_atomic(selected, count, dat, tx.staged_path(sidecar),
                                   param_hash, param_set_id, date, sample_start, times,
                                   simulation_run_id=run_id, file_id=file_id,
                                   upstream_physics=physics)
        span = (last_time - start_time).total_seconds()
        crossing, ideal, status = final.aligned_geometric_rates(
            selected, count, span, "sequential_random_start")
        row = final.build_simulation_parameter_row(
            out_name=out_name, simulation_run_id=run_id, file_id=file_id,
            param_hash=param_hash, param_set_id=param_set_id, param_date=date,
            upstream_physics=physics, step1_cfg=step1, step3_cfg=step3,
            step9_cfg=step9, z_vals=z, total_rows=product.row_count,
            requested_for_file=requested_rows, selected_rows=count,
            particle_crossing_rate_hz=crossing, trigger_rate_unit_efficiency_hz=ideal,
            trigger_rate_hz=(count-1)/span if count > 1 and span > 0 else 0.,
            sample_start_index=sample_start, sidecar_file_name=sidecar.name,
            last_time=last_time)
        final.write_csv_atomic(final.order_simulation_parameter_columns(pd.DataFrame([row])),
                               tx.staged_path(csv), index=False)
        tx.staged_path(evidence).write_text(json.dumps({
            "scope": "scratch-example", "plan_id": plan["plan_id"], "request_id": request_id,
            "implementation_id": plan["implementation_id"], "products": identities,
            "publication_seed": seed, "geometric_rate_status": status,
            "param_hash": param_hash, "file_id": file_id,
        }, sort_keys=True, indent=2), encoding="utf-8")
        tx.commit()
    return dat, csv, sidecar
