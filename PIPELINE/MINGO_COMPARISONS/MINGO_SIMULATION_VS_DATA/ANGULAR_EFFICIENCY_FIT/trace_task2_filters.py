"""Replay Task2 strip acceptance on P029's unchanged probe population.

Diagnostic counterfactuals only. No estimator, reconstruction or publication.
"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .fit_angular_efficiency import probe_selection, read_sample
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.completed import (
    CompletedAcquisition, IDENTITY, align, bit_support, fresh_output, masks,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip import (
    STRIP_COMPONENTS, STRIP_KEYS, strip_magnitudes, strip_filter_mask,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_task2_config import load_config
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.config_loader import load_parameter_overrides
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_calibration_steps import apply_pedestals
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.reconstruction_activity import (
    MEASUREMENT_COLUMNS, planes_from_strips,
)

WIDE = 1e12
CONFIG = Path(__file__).resolve().parents[3] / "MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_2"
CAL_COLUMNS = tuple(f"p{p}_s{s}_{v}_cal" for p,s in STRIP_KEYS for v in STRIP_COMPONENTS)


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pack(support):
    return np.sum(support*(np.uint16(1)<<np.arange(16,dtype=np.uint16)), axis=1, dtype=np.uint16)


def relax(relations, prefixes, *, keys=None, relation_names=("same_plane", "any")):
    """Disable only named pair constraints, preserving all self constraints."""
    result = deepcopy(relations)
    for name in relation_names:
        if name not in ("same_plane", "any"):
            raise ValueError("Only distinct-strip relations may be relaxed")
        for key in result[name]:
            if keys is not None and key not in keys:
                continue
            if key.startswith(prefixes):
                result[name][key] = -WIDE if key.endswith("_left") else WIDE
    return result


QSUM_PAIR_KEYS = ("q_sum_sum_left", "q_sum_sum_right", "q_sum_dif_threshold")


def configured_qsum_pair_limits(directory, station):
    """Read the three unused generic CSV entries, not a production policy."""
    config = load_parameter_overrides(
        Path(directory) / "config_filter_parameters_task_2.csv", station,
        resolve_references=False)
    limits = {key: float(config[f"strip_combination_{key}"]) for key in QSUM_PAIR_KEYS}
    if not np.isfinite(list(limits.values())).all() or limits["q_sum_sum_left"] > limits["q_sum_sum_right"]:
        raise ValueError("Invalid configured Qsum pair limits")
    limits["q_sum_dif_threshold"] = abs(limits["q_sum_dif_threshold"])
    return limits


def with_configured_qsum(relations, limits, relation_names):
    """Explicit diagnostic relation overlay: leave self, Qdif and timing alone."""
    if set(limits) != set(QSUM_PAIR_KEYS) or not set(relation_names) <= {"same_plane", "any"}:
        raise ValueError("Invalid Qsum-only relation overlay")
    result = deepcopy(relations)
    for name in relation_names:
        result[name].update(limits)
    return result


def variants(values, pre, condition, gate, relations, *, configured_qsum=None):
    """Exact baseline, nested stages, and isolated pair-filter counterfactuals."""
    active = bit_support(pre,16)
    if np.any(np.abs(values[active & np.isfinite(values).all(axis=2)]) >= WIDE/100):
        raise ValueError("Counterfactual bound not safely outside magnitude support")
    baseline = strip_filter_mask(values,pre,gate_limits=gate,relation_limits=relations)
    if not np.array_equal(baseline,condition):
        return None, {"mismatched_rows":int(np.count_nonzero(baseline!=condition)),
                      "mismatched_active_strips":int(bit_support((baseline^condition)&pre,16).sum())}
    valid = active & np.isfinite(values).all(axis=2) & (values[:,:,0]>0)
    gated = valid.copy()
    if gate is not None:
        bounds = np.asarray([gate[k] for k in STRIP_COMPONENTS],dtype=float)
        gated &= ((values>=bounds[:,0]) & (values<=bounds[:,1])).all(axis=2)
    result = {"pre":pre, "positive_finite":pack(valid), "absolute_gate":pack(gated)}
    for label, setting in (
        ("self_only",relax(relations,("q_","t_"))),
        ("no_pair_charge",relax(relations,("q_",))),
        ("no_pair_time",relax(relations,("t_",))),
        ("no_pair_qsum_mean",relax(relations,("q_",),keys={"q_sum_sum_left","q_sum_sum_right"})),
        ("no_pair_qsum_difference",relax(relations,("q_",),keys={"q_sum_dif_threshold"})),
    ):
        result[label] = pre & strip_filter_mask(values,pre,gate_limits=gate,relation_limits=setting)
    result["no_interplane_charge"] = pre & strip_filter_mask(
        values,pre,gate_limits=gate,relation_limits=relations,
        interplane_charge_compatibility=False)
    result["no_within_plane_pair_charge"] = pre & strip_filter_mask(
        values,pre,gate_limits=gate,relation_limits=relax(
            relations,("q_",),relation_names=("same_plane",)))
    for name, keys in (
        ("no_interplane_qsum_mean", {"q_sum_sum_left","q_sum_sum_right"}),
        ("no_interplane_qsum_difference", {"q_sum_dif_threshold"}),
    ):
        result[name] = pre & strip_filter_mask(values,pre,gate_limits=gate,
            relation_limits=relax(relations,("q_",),keys=keys,relation_names=("any",)))
    if configured_qsum is not None:
        for name, relation_names in (
            ("configured_interplane_qsum", ("any",)),
            ("configured_all_pair_qsum", ("same_plane", "any")),
        ):
            setting = with_configured_qsum(relations, configured_qsum, relation_names)
            result[name] = pre & strip_filter_mask(
                values, pre, gate_limits=gate, relation_limits=setting)
    result["baseline"] = pre&baseline
    for a,b in zip(("pre","positive_finite","absolute_gate","self_only"),
                   ("positive_finite","absolute_gate","self_only","baseline")):
        if np.any(result[b]&~result[a]):
            raise RuntimeError(f"Unexpected support gain {a} -> {b}")
    return result, None


def counts(pattern, baseline, rows, target):
    """Count gained and lost planes relative to the original graph decision."""
    flag = 1<<target
    hit = (planes_from_strips(pattern[rows])&flag)!=0
    reference = (planes_from_strips(baseline[rows])&flag)!=0
    return dict(n=len(rows), present=int(hit.sum()),
                recovered=int((hit&~reference).sum()), newly_lost=int((reference&~hit).sum()))


def distribution(a):
    a = a[np.isfinite(a)]
    return dict(n=len(a), quantiles=np.quantile(a,[0,.05,.5,.95,1]).tolist() if len(a) else [])


def run(prior, trace, output, *, reference_attribution=None):
    prior, trace = Path(prior).resolve(strict=True), Path(trace).resolve(strict=True)
    metadata = json.loads((prior/"study.json").read_text())
    old_trace = json.loads((trace/"trace.json").read_text())
    if old_trace["prior_study_sha256"] != digest(prior/"study.json") or old_trace["prior_fits_sha256"] != digest(prior/"fits.csv"):
        raise ValueError("P029 evidence differs from P030")
    spec, selection = metadata["input_spec"], metadata["effective_selection"]
    if metadata["comparison_mode"]!="descriptive" or not 0<selection["max_rows_per_acquisition"]<=250000:
        raise ValueError("Unsupported prior selection")
    output = fresh_output(output,prior,trace,spec["real"]["root"],spec["simulation"]["root"],
                          spec["simulation"]["registry"],"/home/mingo/mingo-computing")
    old_fits=pd.read_csv(prior/"fits.csv")
    reference = None
    if reference_attribution is not None:
        reference_attribution = Path(reference_attribution).resolve(strict=True)
        reference = json.loads(reference_attribution.read_text())
        if reference["source_study_sha256"] != digest(prior/"study.json"):
            raise ValueError("Reference attribution population differs")
    report={"scope":"Selected P029 probe events; candidate current config replay, not historical config provenance",
            "source_study_sha256":digest(prior/"study.json"),"datasets":{}}
    rows_out=[]
    for label in ("simulation","real"):
        sample=read_sample(spec[label],simulation=label=="simulation",
                           max_rows=selection["max_rows_per_acquisition"],descriptive=True)
        if sample["provenance"]!=metadata["samples"][label]:
            raise ValueError("P029 provenance mismatch")
        reader=CompletedAcquisition(spec[label]["root"],spec[label]["acquisition"])
        for product in ("cleaned","calibrated","listed"):
            if digest(reader.paths[product])!=old_trace["input_product_sha256"][label][product]:
                raise ValueError("P030 input hash mismatch")
        listed=reader.read("listed",(*IDENTITY,"activity_4bit_pre","activity_4bit_filter","activity_4bit_pos"))
        selected=[]
        for target in range(4):
            probe=probe_selection(sample["x"],sample["y"],sample["active"],sample["z"],target,sample["combos"],
                        halfwidth_mm=selection["fiducial_halfwidth_mm"],theta_max_deg=selection["theta_max_deg"],
                        max_reference_residual_mm=selection["max_reference_residual_mm"])
            selected.append(np.array([],dtype=np.intp) if probe is None else probe[1])
        union=np.unique(np.concatenate(selected))
        if not len(union) or len(union)>10000:
            raise ValueError("Probe union outside declared diagnostic bound")
        selected=[np.searchsorted(union,v) for v in selected]
        listed=listed.iloc[union].reset_index(drop=True)
        calibrated=align(reader.read("listed",IDENTITY),reader.read("calibrated",(*IDENTITY,*CAL_COLUMNS,
                                  "activity_16bit_pre","activity_16bit_filter","activity_16bit_pos"))).iloc[union].reset_index(drop=True)
        cleaned=align(reader.read("listed",IDENTITY),reader.read("cleaned",(*IDENTITY,*MEASUREMENT_COLUMNS,
                                   "activity_32bit_pre","activity_32bit_filter","activity_32bit_pos"))).iloc[union].reset_index(drop=True)
        align(listed,calibrated)
        align(listed,cleaned)
        pre,condition,pos=masks(calibrated,2)
        _,_,listed_pos=masks(listed,3)
        if not np.array_equal(planes_from_strips(pos),listed_pos):
            raise ValueError("Task2/Task3 plane support mismatch")
        values=calibrated.loc[:,CAL_COLUMNS].to_numpy(dtype=float).reshape(len(union),16,4)
        raw=strip_magnitudes(cleaned,pre)
        record=reader.calibration()
        cal=record["calibration"]
        corrected=apply_pedestals(raw,pre,cal["qf_pedestal"],cal["qb_pedestal"])
        active=bit_support(pre,16)
        raw_q,cal_q=raw[:,:,0][active],values[:,:,0][active]
        expected_q=corrected[:,:,0][active]
        error=np.abs(expected_q.astype(float)-cal_q)
        config=load_config(CONFIG,reader.station)
        result={"station":reader.station,"unique_probe_events":len(union),"gate_limits":config["gate_limits"],
                "relation_limits":config["relation_limits"],
                "raw_qsum":distribution(raw_q),"calibrated_qsum":distribution(cal_q),
                "raw_positive_to_cal_nonpositive":int(((raw_q>0)&(cal_q<=0)).sum()),
                "qsum_pedestal_max_abs_error":float(error.max()) if len(error) else None,
                "qsum_pedestal_matches":bool(np.allclose(expected_q,cal_q,rtol=1e-6,atol=1e-6,equal_nan=False)),
                "qf_pedestal":cal["qf_pedestal"],"qb_pedestal":cal["qb_pedestal"]}
        report["datasets"][label]=result
        configured = configured_qsum_pair_limits(CONFIG, reader.station)
        result["configured_qsum_pair_limits"] = configured
        result["configured_qsum_csv_sha256"] = digest(CONFIG / "config_filter_parameters_task_2.csv")
        baseline_relations = config["relation_limits"]
        if reference is not None:
            old = reference["datasets"][label]
            if not old["baseline_reproduced"] or old["station"] != reader.station:
                raise ValueError("Reference baseline or station differs")
            if old["gate_limits"] != config["gate_limits"] or old["configured_qsum_pair_limits"] != configured:
                raise ValueError("Reference gate or configured Qsum values differ")
            baseline_relations = old["relation_limits"]
            if config["relation_limits"] != with_configured_qsum(baseline_relations, configured, ("any",)):
                raise ValueError("Loaded candidate differs from the intended interplane-only overlay")
            result["reference_relation_limits"] = baseline_relations
            result["reference_attribution_sha256"] = digest(reference_attribution)
        cases, mismatch=variants(values,pre,condition,config["gate_limits"],baseline_relations,
                                 configured_qsum=configured)
        if reference is not None and cases is not None:
            cases["loaded_candidate"] = pre & strip_filter_mask(
                values,pre,gate_limits=config["gate_limits"],relation_limits=config["relation_limits"])
            if not np.array_equal(cases["loaded_candidate"],cases["configured_interplane_qsum"]):
                raise ValueError("Loaded candidate support differs from P035 overlay")
        result["baseline_reproduced"]=mismatch is None
        if mismatch is not None:
            result["mismatch"]=mismatch
            reader.verify_unchanged()
            sample["reader"].verify_unchanged()
            continue
        for target,indices in enumerate(selected):
            old=old_fits[(old_fits.dataset==label)&(old_fits.plane==target+1)]
            actual=counts(pos,pos,indices,target)
            if len(old)!=1 or (actual["n"],actual["present"])!=(int(old.iloc[0].n),int(old.iloc[0].k)):
                raise ValueError("P029 numerator/denominator mismatch")
            for name,pattern in cases.items():
                rows_out.append(dict(dataset=label,plane=target+1,variant=name,**counts(pattern,pos,indices,target)))
        reader.verify_unchanged()
        sample["reader"].verify_unchanged()
    output.mkdir(mode=0o700,parents=False,exist_ok=False)
    (output/"task2_attribution.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    table=pd.DataFrame(rows_out,columns=["dataset","plane","variant","n","present","recovered","newly_lost"])
    table.to_csv(output/"task2_counterfactuals.csv",index=False)
    print(json.dumps(report,indent=2,allow_nan=False))
    print(table.to_string(index=False))
    return output


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prior",required=True,type=Path)
    p.add_argument("--trace",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--reference-attribution",type=Path,
                   help="Explicit P035 attribution JSON for historical baseline replay")
    a=p.parse_args()
    run(a.prior,a.trace,a.output,reference_attribution=a.reference_attribution)
