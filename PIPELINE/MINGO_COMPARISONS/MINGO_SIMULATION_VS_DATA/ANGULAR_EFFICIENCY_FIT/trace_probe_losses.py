"""Trace P029's exact probe populations through existing Tasks 0–3.

Read-only descriptive analysis. No truth matching or reconstruction.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from .fit_angular_efficiency import probe_selection, read_sample
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.completed import (
    CompletedAcquisition, IDENTITY, PREFIXES, WIDTHS, align, bit_support, fresh_output, masks,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_reconstruction import (
    reconstruction_input_activity,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
    project_activity,
)


def plane_support_trace(patterns):
    """Project PRE/POS masks to plane occupancy, verifying physical boundaries."""
    if len(patterns) != 4:
        raise ValueError("Require four task mask triples")
    result = {}
    previous = None
    for task, (pre, condition, pos) in enumerate(patterns):
        if not np.array_equal(pre & condition, pos):
            raise ValueError(f"Task {task} local mask mismatch")
        if task and not np.array_equal(reconstruction_input_activity(previous, task), pre):
            raise ValueError(f"Task {task} predecessor projection mismatch")
        for label, mask in (("pre", pre), ("pos", pos)):
            result[f"task{task}_{label}"] = bit_support(project_activity(mask, task, 3), 4)
        previous = pos
    values = list(result.values())
    if any(np.any(b & ~a) for a, b in zip(values, values[1:])):
        raise ValueError("Unexpected appearance of plane occupancy")
    return result


def trace_rows(support, selected, target):
    """Count first losses and survivors in the fixed denominator."""
    n = len(selected)
    previous = n
    records = []
    for stage, active in support.items():
        count = int(active[selected, target].sum())
        if count > previous:
            raise ValueError("Plane count increased")
        records.append(dict(stage=stage, denominator=n, present=count,
                            lost_here=previous-count, fraction=count/n if n else None))
        previous = count
    return records


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(prior_output, output):
    prior_output = Path(prior_output).resolve(strict=True)
    metadata_path, fits_path = prior_output/"study.json", prior_output/"fits.csv"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    old_fits = pd.read_csv(fits_path)
    if metadata["comparison_mode"] != "descriptive":
        raise ValueError("Expected descriptive study evidence")
    spec = metadata["input_spec"]
    selection = metadata["effective_selection"]
    maximum = selection["max_rows_per_acquisition"]
    if type(maximum) is not int or not 0 < maximum <= 250000:
        raise ValueError("Invalid acquisition limit")
    output = fresh_output(output, prior_output, spec["real"]["root"], spec["simulation"]["root"],
                          spec["simulation"]["registry"], "/home/mingo/mingo-computing")
    records, input_digests = [], {}
    for label in ("real", "simulation"):
        sample = read_sample(spec[label], simulation=label=="simulation",
                             max_rows=maximum, descriptive=True)
        if sample["provenance"] != metadata["samples"][label]:
            raise ValueError("P029 input provenance differs")
        reader = CompletedAcquisition(spec[label]["root"], spec[label]["acquisition"])
        frames = []
        input_digests[label] = {}
        for task in range(4):
            product = PREFIXES[task]
            path = reader.paths[product]
            if pq.ParquetFile(path).metadata.num_rows != sample["provenance"]["rows"]:
                raise ValueError("Acquisition population differs across tasks")
            columns = (*IDENTITY, *(f"activity_{WIDTHS[task]}bit_{key}"
                                    for key in ("pre", "filter", "pos")))
            frames.append(reader.read(product, columns))
            input_digests[label][product] = digest(path)
        # Task3 is in the same immutable stored order as read_sample.
        listed = frames[3]
        patterns = [masks(align(listed, frame), task) for task, frame in enumerate(frames)]
        support = plane_support_trace(patterns)
        if not np.array_equal(support["task3_pos"], sample["active"]):
            raise ValueError("Probe position/mask alignment differs")
        for target in range(4):
            selected = probe_selection(
                sample["x"], sample["y"], sample["active"], sample["z"], target,
                sample["combos"], halfwidth_mm=selection["fiducial_halfwidth_mm"],
                theta_max_deg=selection["theta_max_deg"],
                max_reference_residual_mm=selection["max_reference_residual_mm"],
            )
            if selected is None:
                rows = np.array([], dtype=np.intp)
            else:
                _, rows = selected
            old = old_fits[(old_fits.dataset == label) & (old_fits.plane == target+1)]
            if len(old) != 1:
                raise ValueError("Missing or duplicate prior fit")
            observed = trace_rows(support, rows, target)
            if (len(rows), observed[-1]["present"]) != (int(old.iloc[0].n), int(old.iloc[0].k)):
                raise ValueError("P029 denominator/numerator not reproduced")
            records.extend(dict(dataset=label, plane=target+1, **row) for row in observed)
        sample["reader"].verify_unchanged()
        reader.verify_unchanged()
    table = pd.DataFrame(records)
    checkout = next(p.parent for p in Path(__file__).resolve().parents if p.name == "PIPELINE")
    revision = subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True).strip()
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    table.to_csv(output/"probe_loss_trace.csv", index=False)
    (output/"trace.json").write_text(json.dumps({
        "source_revision": revision, "prior_study_sha256": digest(metadata_path),
        "prior_fits_sha256": digest(fits_path), "input_product_sha256": input_digests,
        "selection": selection,
        "limitations": "Conditional selected tracks, not true geometrical crossings. Task0 PRE is finite nonzero recorded measurement occupancy, not avalanche truth. Unknown real trigger/HV. No causal inference within a local filter."
    }, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(table.to_string(index=False))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prior-output", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.prior_output, args.output)


if __name__ == "__main__":
    main()
