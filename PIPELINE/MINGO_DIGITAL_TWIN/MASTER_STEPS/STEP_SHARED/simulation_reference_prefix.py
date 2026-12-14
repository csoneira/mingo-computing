"""Bounded in-memory reference execution of planned STEP 1 through STEP 10.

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


def run_prefix(plan_json, *, through=2, store=None):
    """Return {planned node ID: DataFrame} for distinct STEP 1–through computations.

    Consume one verified immutable plan, calculate each shared node once,
    and never discover inputs from the filesystem. Frames are ephemeral
    numerical references, optionally persisted in a private reference store.
    Reuse is scoped to the same planned node and actual parent product ID.
    """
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
        if work > MAX_REFERENCE_WORK:
            raise ValueError("Reference work exceeds bounded in-memory limit")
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
    if store is not None and not isinstance(store, ReferenceProductStore):
        raise TypeError("store must be a ReferenceProductStore")
    products = {}
    actual_ids = {}

    def reuse(node_id, parent):
        if store is None:
            return False
        hit = store.load(node_id, actual_ids[parent] if parent is not None else None)
        if hit is None:
            return False
        products[node_id], actual_ids[node_id] = hit
        return True

    def remember(node_id, parent, frame):
        if store is not None:
            actual_ids[node_id] = store.commit(
                node_id, actual_ids[parent] if parent is not None else None, frame)
        products[node_id] = frame

    for node_id, node in nodes.items():
        if node["step"] != 1 or reuse(node_id, None):
            continue
        cfg = node["configuration"]
        x, y = float(cfg["xlim_mm"]), float(cfg["ylim_mm"])
        rate = (2.0 * x) * (2.0 * y) / 100.0 * float(cfg["flux_cm2_min"]) / 60.0
        args = dict(n_tracks=cfg["n_tracks"], xlim=x, ylim=y,
                    z_plane=float(cfg["z_plane_mm"]), cos_n=cfg["cos_n"],
                    seed=cfg["seed"], thick_rate_hz=rate, drop_last_second=True)
        if cfg.get("chunk_rows"):
            frames = generation.generate_muon_batches(**args, batch_size=cfg["chunk_rows"])
            result = pd.concat(
                [generation.prune_step1(frame) for frame in frames], ignore_index=True
            )
        else:
            result = generation.prune_step1(generation.generate_muon_sample(**args))
        remember(node_id, None, result)
    for node_id, node in nodes.items():
        if through < 2 or node["step"] != 2:
            continue
        parent = node["parent_node_id"]
        if reuse(node_id, parent):
            continue
        cfg = node["configuration"]
        parent_cfg = nodes[parent]["configuration"]
        bounds, _ = crossing.resolve_active_area_bounds(cfg)
        z = crossing.normalize_positions(cfg["z_positions"], cfg.get("normalize_to_first_plane", True))
        speed = float(cfg.get("c_mm_per_ns", parent_cfg.get("c_mm_per_ns", 299.792458)))
        frame = crossing.calculate_intersections(products[parent], z, bounds, speed)
        frame = frame[frame["tt_crossing"].notna()].reset_index(drop=True)
        remember(node_id, parent, crossing.prune_step2(frame))
    # Each node has a single RNG and consumes its parent's packed chunks.
    for stage in range(3, through + 1):
        for node_id, node in nodes.items():
            if node["step"] != stage:
                continue
            parent = node["parent_node_id"]
            if reuse(node_id, parent):
                continue
            cfg = node["configuration"]
            parent_cfg = nodes[parent]["configuration"]
            rng = np.random.default_rng(cfg["seed"])
            chunks = _input_chunks(products[parent], parent_cfg.get("chunk_rows") if cfg.get("chunk_rows") else None)
            if stage == 3:
                frames = [
                    avalanche.prune_step3(avalanche.build_avalanche(
                        chunk, cfg["efficiencies"],
                        float(cfg.get("townsend_alpha_per_mm", 0.1)),
                        float(cfg.get("avalanche_gap_mm", 1.0)),
                        float(cfg.get("avalanche_electron_sigma", 0.2)), rng))
                    for chunk in chunks
                ]
            elif stage == 4:
                geometry_cfg = nodes[nodes[parent]["parent_node_id"]]["configuration"]
                geometry_bounds, _ = crossing.resolve_active_area_bounds(geometry_cfg)
                metadata = {"active_area_bounds_mm": induction.rect_bounds_to_dict(geometry_bounds)}
                bounds, _ = induction.resolve_step4_active_area_bounds(cfg, metadata)
                readout, _ = induction.resolve_step4_readout_geometry(cfg, bounds)
                gamma = cfg.get("lorentzian_gamma_mm")
                if gamma in (None, ""):
                    gamma = 0.5 * float(cfg.get("avalanche_width_mm", 40.0))
                gamma = float(gamma)
                fraction = float(cfg.get("induced_charge_fraction", 1.0))
                if not np.isfinite(gamma) or gamma <= 0 or not 0 <= fraction <= 1:
                    raise ValueError("Invalid signal induction width or fraction")
                frames = [
                    induction.prune_step4(induction.induce_signal(
                        induction.select_step4_input_columns(chunk),
                        float(cfg.get("x_noise_mm", 0.0)),
                        float(cfg.get("time_sigma_ns", 0.0)), gamma, fraction,
                        readout, rng, None, None))
                    for chunk in chunks
                ]
            elif stage == 5:
                # The existing helper selects the closest declared upstream c.
                lineage = []
                cursor = nodes[parent]
                while True:
                    lineage.append(cursor["configuration"])
                    if cursor["parent_node_id"] is None:
                        break
                    cursor = nodes[cursor["parent_node_id"]]
                metadata = None
                for ancestor in reversed(lineage):
                    metadata = {"config": ancestor, "upstream": metadata}
                speed = differences.resolve_c_mm_per_ns(cfg, metadata)
                width = float(cfg["qdiff_width"])
                if not np.isfinite(speed) or speed <= 0 or not np.isfinite(width) or width < 0:
                    raise ValueError("Invalid signal propagation speed or charge-difference width")
                frames = [differences.prune_step5(differences.compute_tdiff_qdiff(
                    chunk, speed, width, rng)) for chunk in chunks]
            elif stage == 6:
                frames = [endpoints.prune_step6(endpoints.compute_front_back(chunk))
                          for chunk in chunks]
            elif stage == 7:
                frames = [offsets.prune_step7(offsets.apply_calibration(chunk, cfg))
                          for chunk in chunks]
            elif stage == 8:
                (t_sigma, q_sigma, model, factor, calibration, qfront, qback,
                 threshold, _) = fee_settings[node_id]
                frames = []
                for chunk in chunks:
                    frame = electronics.apply_fee(chunk, t_sigma, q_sigma, model,
                                                  factor, calibration, qfront, qback, rng)
                    frame = electronics.apply_threshold(frame, threshold)
                    frame = electronics.apply_charge_offsets(frame, qfront, qback)
                    frames.append(electronics.prune_step8(frame))
            elif stage == 9:
                # One counter per planned trigger node, not per input chunk.
                rate_counter = trigger.GeometricRateCounter()
                frames = [trigger.prune_step9(trigger.apply_trigger(
                    chunk, cfg["trigger_combinations"], rate_counter)) for chunk in chunks]
            else:
                width = float(cfg.get("jitter_width_ns", 10.0))
                sigma = float(cfg.get("tdc_sigma_ns", 0.016))
                if not np.isfinite(width) or width < 0 or not np.isfinite(sigma) or sigma < 0:
                    raise ValueError("Invalid digitization noise settings")
                frames = [digitization.prune_step10(digitization.apply_jitter(
                    chunk, width, sigma, rng)) for chunk in chunks]
            result = pd.concat(frames, ignore_index=True)
            if stage == 9:
                # Reference-only metadata; retains denominators even with no
                # accepted events. A future publisher must carry it durably.
                result.attrs["geometric_rate_counters"] = rate_counter.summary()
            elif stage == 10:
                result.attrs["geometric_rate_counters"] = dict(
                    products[parent].attrs["geometric_rate_counters"])
            remember(node_id, parent, result)
    return products
