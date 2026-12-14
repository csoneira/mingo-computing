#!/usr/bin/env python3
"""Task 6: exact historical topology statistics from completed compact products."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

import numpy as np
import pandas as pd

CHECKOUT = next(p.parent for p in Path(__file__).resolve().parents if p.name == "PIPELINE")
sys.path.insert(0, str(CHECKOUT))
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.completed import (
    CompletedAcquisition, align, masks, fresh_output,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_columns import IDENTITY, ACTIVITY_OWNED
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import reconstruction_input_activity
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_topology import derive_plane_topologies, summarize_topology

LEVELS = ("column", "channel", "strip", "plane", "event")
PRODUCTS = ("raw", "cleaned", "calibrated", "listed", "fitted")


def compact_topology(frames):
    """Align the same coincidence population, validate transitions, derive counts.

    Detector acceptance and measured-plane topology are separate. No Task 5
    gates, fitted-track acceptance or nonzero-charge inference enter this study.
    """
    if len(frames) != 5:
        raise ValueError("Require all five coincidence products")
    for task, frame in enumerate(frames):
        if not frame.columns.is_unique or not set((*IDENTITY, *ACTIVITY_OWNED[task])).issubset(frame.columns):
            raise ValueError(f"Missing or duplicate Task {task} topology inputs")
        if not frame.acquisition_type.eq(1).all():
            raise ValueError("Require coincidence population")
    ref = frames[-1]
    result = pd.DataFrame(index=range(len(ref)))
    previous = None
    for task, (level, frame) in enumerate(zip(LEVELS, frames)):
        frame = align(ref, frame)
        pre, _, pos = masks(frame, task)
        if previous is not None and not np.array_equal(reconstruction_input_activity(previous, task), pre):
            raise ValueError(f"Task {task - 1} POS to Task {task} PRE mismatch")
        result[f"pre_{level}_activity"] = pre
        result[f"pos_{level}_activity"] = pos
        previous = pos
    labels = derive_plane_topologies(result)
    return summarize_topology(result, labels, fitted_only=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--acquisition", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    view = CompletedAcquisition(args.root, args.acquisition)
    output = fresh_output(args.output_dir, view.root)
    frames = [view.read(product, (*IDENTITY, *ACTIVITY_OWNED[task]))
              for task, product in enumerate(PRODUCTS)]
    result = compact_topology(frames)
    payload = json.dumps({"version": 1, "acquisition": view.name,
                          "station": view.station, "coincidence_rows": len(frames[-1]),
                          "statistics": result}, indent=2, allow_nan=False)
    view.verify_unchanged()
    output.mkdir(exist_ok=False)
    target = output / f"topology_{view.name}.json"
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output,
                                         prefix=".topology-", delete=False) as handle:
            temp = Path(handle.name)
            handle.write(payload + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        view.verify_unchanged()
        os.replace(temp, target)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    print(f"{target}: {len(frames[-1])} events", flush=True)


if __name__ == "__main__":
    main()
