"""Bounded in-memory reference execution of planned STEP 1 through STEP 4.

This is not a production executor. No product persistence, cache lookup,
registry, publication, scheduler, or DAT modifications.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .simulation_plan import _digest
from ..STEP_1 import step_1_blank_to_generated as generation
from ..STEP_2 import step_2_generated_to_crossing as crossing
from ..STEP_3 import step_3_crossing_to_hit as avalanche
from ..STEP_4 import step_4_hit_to_measured as induction

# Bound the total input-row upper bound across all executed nodes.
MAX_REFERENCE_WORK = 100_000


def _input_chunks(frame, chunk_rows):
    """Match the prior stage's packed output chunks, without serialization."""
    if not chunk_rows or frame.empty:
        yield frame
    else:
        for start in range(0, len(frame), chunk_rows):
            yield frame.iloc[start:start + chunk_rows].reset_index(drop=True)


def run_prefix(plan_json, *, through=2):
    """Return {planned node ID: DataFrame} for distinct STEP 1–through computations.

    Consume one verified immutable plan, calculate each shared node once,
    and never discover inputs from the filesystem. Frames are ephemeral
    numerical references, not durable realization or publication records.
    """
    if type(through) is not int or not 1 <= through <= 4:
        raise ValueError("Reference prefix supports stages 1 through 4")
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
    products = {}
    for node_id, node in nodes.items():
        if node["step"] != 1:
            continue
        cfg = node["configuration"]
        x, y = float(cfg["xlim_mm"]), float(cfg["ylim_mm"])
        rate = (2.0 * x) * (2.0 * y) / 100.0 * float(cfg["flux_cm2_min"]) / 60.0
        args = dict(n_tracks=cfg["n_tracks"], xlim=x, ylim=y,
                    z_plane=float(cfg["z_plane_mm"]), cos_n=cfg["cos_n"],
                    seed=cfg["seed"], thick_rate_hz=rate, drop_last_second=True)
        if cfg.get("chunk_rows"):
            frames = generation.generate_muon_batches(**args, batch_size=cfg["chunk_rows"])
            products[node_id] = pd.concat(
                [generation.prune_step1(frame) for frame in frames], ignore_index=True
            )
        else:
            products[node_id] = generation.prune_step1(generation.generate_muon_sample(**args))
    for node_id, node in nodes.items():
        if through < 2 or node["step"] != 2:
            continue
        parent = node["parent_node_id"]
        cfg = node["configuration"]
        parent_cfg = nodes[parent]["configuration"]
        bounds, _ = crossing.resolve_active_area_bounds(cfg)
        z = crossing.normalize_positions(cfg["z_positions"], cfg.get("normalize_to_first_plane", True))
        speed = float(cfg.get("c_mm_per_ns", parent_cfg.get("c_mm_per_ns", 299.792458)))
        frame = crossing.calculate_intersections(products[parent], z, bounds, speed)
        frame = frame[frame["tt_crossing"].notna()].reset_index(drop=True)
        products[node_id] = crossing.prune_step2(frame)
    # Each node has a single RNG and consumes its parent's packed chunks.
    for stage in range(3, through + 1):
        for node_id, node in nodes.items():
            if node["step"] != stage:
                continue
            parent = node["parent_node_id"]
            cfg = node["configuration"]
            parent_cfg = nodes[parent]["configuration"]
            rng = np.random.default_rng(cfg["seed"])
            chunks = _input_chunks(products[parent], parent_cfg.get("chunk_rows"))
            if stage == 3:
                frames = [
                    avalanche.prune_step3(avalanche.build_avalanche(
                        chunk, cfg["efficiencies"],
                        float(cfg.get("townsend_alpha_per_mm", 0.1)),
                        float(cfg.get("avalanche_gap_mm", 1.0)),
                        float(cfg.get("avalanche_electron_sigma", 0.2)), rng))
                    for chunk in chunks
                ]
            else:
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
            products[node_id] = pd.concat(frames, ignore_index=True)
    return products
