"""Explicit reference execution of planned STEP 1 through STEP 10.

This is not a production executor. Optional trusted scratch-store reuse only;
no legacy registry, production publication, scheduler, or DAT modifications.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .simulation_plan import _digest
from .simulation_reference_store import ReferenceProductStore
from ..STEP_1 import step_1_blank_to_generated as generation
from ..STEP_2 import step_2_generated_to_crossing as crossing
from ..STEP_3 import step_3_crossing_to_hit as avalanche
from ..STEP_4 import step_4_hit_to_measured as induction
from ..STEP_5 import step_5_measured_to_triggered as differences
from ..STEP_6 import step_6_triggered_to_timing as endpoints
from ..STEP_7 import step_7_timing_to_uncalibrated as offsets
from ..STEP_8 import step_8_uncalibrated_to_threshold as electronics
from ..STEP_9 import step_9_threshold_to_trigger as trigger
from ..STEP_10 import step_10_triggered_to_jitter as digitization

# Bound the total input-row upper bound across all executed nodes.
MAX_REFERENCE_WORK = 100_000


def _input_chunks(frame, chunk_rows):
    """Match the prior stage's packed output chunks, without serialization."""
    if not chunk_rows or frame.empty:
        yield frame
    else:
        for start in range(0, len(frame), chunk_rows):
            yield frame.iloc[start:start + chunk_rows].reset_index(drop=True)


def _prepare(plan_json, through, max_work):
    if type(max_work) is not int or max_work <= 0:
        raise ValueError("max_work must be a positive integer")
    if type(through) is not int or not 1 <= through <= 10:
        raise ValueError("Reference prefix supports stages 1 through 10")
    plan = json.loads(plan_json)
    identity = plan.pop("plan_id")
    if plan.get("schema_version") != 1 or _digest(plan) != identity:
        raise ValueError("Invalid plan identity")
    nodes = plan["nodes"]
    if not nodes or not plan["targets"]:
        raise ValueError("Empty plan")
    for node_id, node in nodes.items():
        if node_id != _digest(node):
            raise ValueError("Invalid node identity")
        stage = node["step"]
        parent = node["parent_node_id"]
        if type(stage) is not int or not 1 <= stage <= 10:
            raise ValueError("Invalid stage")
        if stage == 1:
            if parent is not None:
                raise ValueError("Generation cannot have a parent")
        elif parent not in nodes or nodes[parent]["step"] != stage - 1:
            raise ValueError("Invalid parent stage")
    if any(target not in nodes or nodes[target]["step"] != 10
           for target in plan["targets"].values()):
        raise ValueError("Invalid request target")
    work = 0
    for node in nodes.values():
        if node["step"] > through:
            continue
        gen = node
        while gen["step"] > 1:
            gen = nodes[gen["parent_node_id"]]
        count = gen["configuration"]["n_tracks"]
        if type(count) is not int or count <= 0:
            raise ValueError("Invalid generation count")
        work += count
        if work > max_work:
            raise ValueError("Reference work exceeds bounded execution limit")
    # Resolve external calibration assets before running any kernel. Compare
    # actual bytes against the planned digest, not a filename or timestamp.
    fee_settings = {}
    if through >= 8:
        for node_id, node in nodes.items():
            if node["step"] != 8:
                continue
            cfg = node["configuration"]
            model = str(cfg.get("charge_conversion_model", "linear_q_to_time_factor")).strip().lower()
            expected = cfg.get("tot_calibration_sha256")
            if model == "tot_curve_inverse" and not expected:
                raise ValueError("Planned inverse ToT calibration requires its content SHA-256")
            fee_settings[node_id] = electronics.resolve_fee_settings(
                cfg, {}, expected_calibration_sha256=expected)
    return nodes, fee_settings


def _generate(cfg):
    x, y = float(cfg["xlim_mm"]), float(cfg["ylim_mm"])
    rate = (2.0 * x) * (2.0 * y) / 100.0 * float(cfg["flux_cm2_min"]) / 60.0
    args = dict(n_tracks=cfg["n_tracks"], xlim=x, ylim=y,
                z_plane=float(cfg["z_plane_mm"]), cos_n=cfg["cos_n"],
                seed=cfg["seed"], thick_rate_hz=rate, drop_last_second=True)
    if cfg.get("chunk_rows"):
        for frame in generation.generate_muon_batches(**args, batch_size=cfg["chunk_rows"]):
            yield generation.prune_step1(frame)
    else:
        yield generation.prune_step1(generation.generate_muon_sample(**args))


def _transform(node_id, nodes, chunks, fee_settings, metadata, parent_metadata):
    """Call the scientific kernels once, with one RNG and explicit input stream."""
    node = nodes[node_id]
    stage = node["step"]
    parent = node["parent_node_id"]
    cfg = node["configuration"]
    parent_cfg = nodes[parent]["configuration"]
    rng = np.random.default_rng(cfg["seed"])
    if stage == 2:
        bounds, _ = crossing.resolve_active_area_bounds(cfg)
        z = crossing.normalize_positions(cfg["z_positions"], cfg.get("normalize_to_first_plane", True))
        speed = float(cfg.get("c_mm_per_ns", parent_cfg.get("c_mm_per_ns", 299.792458)))
        for chunk in chunks:
            frame = crossing.calculate_intersections(chunk, z, bounds, speed)
            frame = frame[frame["tt_crossing"].notna()].reset_index(drop=True)
            yield crossing.prune_step2(frame)
    elif stage == 3:
        for chunk in chunks:
            yield avalanche.prune_step3(avalanche.build_avalanche(
                chunk, cfg["efficiencies"],
                float(cfg.get("townsend_alpha_per_mm", 0.1)),
                float(cfg.get("avalanche_gap_mm", 1.0)),
                float(cfg.get("avalanche_electron_sigma", 0.2)), rng))
    elif stage == 4:
        geometry_cfg = nodes[nodes[parent]["parent_node_id"]]["configuration"]
        geometry_bounds, _ = crossing.resolve_active_area_bounds(geometry_cfg)
        geometry_meta = {"active_area_bounds_mm": induction.rect_bounds_to_dict(geometry_bounds)}
        bounds, _ = induction.resolve_step4_active_area_bounds(cfg, geometry_meta)
        readout, _ = induction.resolve_step4_readout_geometry(cfg, bounds)
        gamma = cfg.get("lorentzian_gamma_mm")
        if gamma in (None, ""):
            gamma = 0.5 * float(cfg.get("avalanche_width_mm", 40.0))
        gamma = float(gamma)
        fraction = float(cfg.get("induced_charge_fraction", 1.0))
        if not np.isfinite(gamma) or gamma <= 0 or not 0 <= fraction <= 1:
            raise ValueError("Invalid signal induction width or fraction")
        for chunk in chunks:
            yield induction.prune_step4(induction.induce_signal(
                induction.select_step4_input_columns(chunk),
                float(cfg.get("x_noise_mm", 0.0)),
                float(cfg.get("time_sigma_ns", 0.0)), gamma, fraction,
                readout, rng, None, None))
    elif stage == 5:
        lineage = []
        cursor = nodes[parent]
        while True:
            lineage.append(cursor["configuration"])
            if cursor["parent_node_id"] is None:
                break
            cursor = nodes[cursor["parent_node_id"]]
        upstream = None
        for ancestor in reversed(lineage):
            upstream = {"config": ancestor, "upstream": upstream}
        speed = differences.resolve_c_mm_per_ns(cfg, upstream)
        width = float(cfg["qdiff_width"])
        if not np.isfinite(speed) or speed <= 0 or not np.isfinite(width) or width < 0:
            raise ValueError("Invalid signal propagation speed or charge-difference width")
        for chunk in chunks:
            yield differences.prune_step5(differences.compute_tdiff_qdiff(chunk, speed, width, rng))
    elif stage == 6:
        for chunk in chunks:
            yield endpoints.prune_step6(endpoints.compute_front_back(chunk))
    elif stage == 7:
        for chunk in chunks:
            yield offsets.prune_step7(offsets.apply_calibration(chunk, cfg))
    elif stage == 8:
        (t_sigma, q_sigma, model, factor, calibration, qfront, qback,
         threshold, _) = fee_settings[node_id]
        for chunk in chunks:
            frame = electronics.apply_fee(chunk, t_sigma, q_sigma, model,
                                          factor, calibration, qfront, qback, rng)
            frame = electronics.apply_threshold(frame, threshold)
            frame = electronics.apply_charge_offsets(frame, qfront, qback)
            yield electronics.prune_step8(frame)
    elif stage == 9:
        counter = trigger.GeometricRateCounter()
        for chunk in chunks:
            yield trigger.prune_step9(trigger.apply_trigger(
                chunk, cfg["trigger_combinations"], counter))
        metadata["geometric_rate_counters"] = counter.summary()
    else:
        width = float(cfg.get("jitter_width_ns", 10.0))
        sigma = float(cfg.get("tdc_sigma_ns", 0.016))
        if not np.isfinite(width) or width < 0 or not np.isfinite(sigma) or sigma < 0:
            raise ValueError("Invalid digitization noise settings")
        for chunk in chunks:
            yield digitization.prune_step10(digitization.apply_jitter(chunk, width, sigma, rng))
        metadata["geometric_rate_counters"] = dict(parent_metadata["geometric_rate_counters"])


def _ordered(nodes, through):
    for stage in range(1, through + 1):
        for node_id, node in nodes.items():
            if node["step"] == stage:
                yield node_id, node


def run_prefix(plan_json, *, through=2, store=None):
    """Small in-memory numerical reference; optionally reuse whole-frame products."""
    nodes, fee_settings = _prepare(plan_json, through, MAX_REFERENCE_WORK)
    if store is not None and not isinstance(store, ReferenceProductStore):
        raise TypeError("store must be a ReferenceProductStore")
    products, actual_ids = {}, {}
    for node_id, node in _ordered(nodes, through):
        parent = node["parent_node_id"]
        parent_id = actual_ids.get(parent)
        if store is not None:
            hit = store.load(node_id, parent_id)
            if hit is not None:
                products[node_id], actual_ids[node_id] = hit
                continue
        metadata = {}
        cfg = node["configuration"]
        if parent is None:
            frames = _generate(cfg)
        else:
            size = nodes[parent]["configuration"].get("chunk_rows")
            if node["step"] == 2 or not cfg.get("chunk_rows"):
                size = None
            frames = _transform(node_id, nodes, _input_chunks(products[parent], size),
                                fee_settings, metadata, products[parent].attrs)
        frame = pd.concat(list(frames), ignore_index=True)
        frame.attrs.update(metadata)
        if store is not None:
            actual_ids[node_id] = store.commit(node_id, parent_id, frame)
        products[node_id] = frame
    return products


def _pack_frames(frames, size):
    """Pack filtered outputs in order, preserving an empty schema if necessary."""
    pending = None
    empty = None
    emitted = False
    for frame in frames:
        if frame.empty:
            empty = frame.iloc[:0]
            continue
        if pending is not None:
            frame = pd.concat([pending, frame], ignore_index=True)
            pending = None
        for start in range(0, len(frame) - size + 1, size):
            yield frame.iloc[start:start + size].reset_index(drop=True)
            emitted = True
        remainder = len(frame) % size
        if remainder:
            pending = frame.iloc[-remainder:].reset_index(drop=True).copy()
    if pending is not None:
        yield pending
    elif not emitted and empty is not None:
        yield empty.reset_index(drop=True)


def run_stream(plan_json, *, store, through=10, max_work):
    """Execute chunked products on disk; return lightweight committed handles.

    Explicit work bound is the sum of ancestor generation counts for all
    requested nodes (including hits), not an estimate of actual trigger rows.
    Each stage must specify a positive chunk size <= 100,000. The legacy
    generator can additionally buffer a final time second; no universal
    process-RSS guarantee is made. Only private scratch storage is supported.
    """
    if not isinstance(store, ReferenceProductStore):
        raise TypeError("store must be a ReferenceProductStore")
    nodes, fee_settings = _prepare(plan_json, through, max_work)
    for _, node in _ordered(nodes, through):
        size = node["configuration"].get("chunk_rows")
        if type(size) is not int or not 0 < size <= MAX_REFERENCE_WORK:
            raise ValueError("Streaming requires positive chunk_rows <= 100000 at every executed stage")
    products = {}
    for node_id, node in _ordered(nodes, through):
        parent = node["parent_node_id"]
        parent_product = products.get(parent)
        parent_id = parent_product.product_id if parent_product is not None else None
        hit = store.load_stream(node_id, parent_id)
        if hit is not None:
            products[node_id] = hit
            continue
        metadata = {}
        cfg = node["configuration"]
        if parent_product is None:
            frames = _generate(cfg)
        else:
            frames = _transform(node_id, nodes, parent_product.iter_frames(),
                                fee_settings, metadata, parent_product.metadata)
        products[node_id] = store.commit_stream(
            node_id, parent_id, _pack_frames(frames, cfg["chunk_rows"]), metadata,
            max_chunk_rows=cfg["chunk_rows"])
    return products
