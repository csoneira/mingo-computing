#!/usr/bin/env python3
"""S-004: paired, read-only slew identification on the saved simulation.

No truth-assisted production calibration. Restore the exact fit support from
saved measurements and metadata; compare the differential injected response
under alternative charge coordinates and nuisance-constant treatments.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from E006_y_geometry_compare import read_product,matrix,NEW_Y
from E007_timing_holdout import assert_metadata
from timing_channel_truth import compare_offsets
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_fitted_lake import sha256_file
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip import strip_magnitudes,strip_support
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip_calibration import (
    endpoints,main_calibration_support,restrict_calibration_support,topology_rows,
)
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_strip_timing import (
    timing_pairs,estimate_slewing,LABELS,apply_slewing,
)

EVIDENCE=Path(__file__).with_name("S003_F_R_GEOMETRY_TRUTH_EVIDENCE.json")
ARMS=("no_slew","rounded_slew")
GRID=(2.,5.,12.,20.,50.)


def stats(v):
    v=np.asarray(v,dtype=float)
    if not v.size or not np.isfinite(v).all():
        raise ValueError("Require finite nonempty diagnostic sample")
    return {"n":int(v.size),"mean":float(v.mean()),"rms":float(np.sqrt(np.mean(v*v))),
            "max_abs":float(np.max(np.abs(v)))}


def signed_log(q):
    return np.sign(q)*np.log1p(np.abs(q))


def restore(frame,m):
    """Recover the saved production pre-slew values and estimator support."""
    c,cal=m["config"],m["calibration"]
    pre=frame.pre_strip_activity.to_numpy()
    raw=strip_magnitudes(frame,pre).astype(float)
    ep=endpoints(frame,pre)
    support=main_calibration_support(raw,ep,pre,charge_bounds=c["charge_bounds"],
        topology=c["topology"],raw_tsum_bounds=c["raw_tsum_bounds"])
    values=raw.copy()
    for k,i in (("qsum",0),("qdif",1),("tdif",3)):
        values[:,:,i]=matrix(frame,k)
    for stage,k in (("post_pedestal","qsum"),("post_tdif","tdif"),("post_qtdif","qdif")):
        if c[stage] is not None:
            support=restrict_calibration_support(values,support,k,c[stage])
    values[:,:,2]+=np.asarray(cal["tsum_offset_ns"]).reshape(16)
    if c["post_tsum"] is not None:
        support=restrict_calibration_support(values,support,"tsum",c["post_tsum"])
    g={k:m["geometry"][k] for k in ("y_mm","z_mm","c_mm_ns","tdiff_to_x")}
    np.testing.assert_array_equal(g["y_mm"],NEW_Y)
    pairs=timing_pairs(values,support,fit_topology=c["slewing_topology"],**g)
    model,fit=estimate_slewing(pairs,**c["slewing"])
    assert_metadata(model,cal["slewing_model"])
    assert_metadata(fit,cal["slewing_fit"])
    corrected=apply_slewing(values,pre,model,outside_domain_mode=c["outside_domain_mode"])
    np.testing.assert_allclose(corrected[:,:,2],matrix(frame,"tsum"),rtol=0,atol=1e-10,equal_nan=True)
    topo=c["slewing_topology"]
    rows=topology_rows(support,topo["plane_combination"],topo["strip_topology"])
    selected=strip_support(support,len(frame))&rows[:,None]
    selected &= np.isfinite(values[:,:,[0,2,3]]).all(axis=2)&(values[:,:,0]!=0)
    return values,ep,selected,fit


def pedestal_error(cal,physics):
    f=np.asarray(cal["qf_pedestal"],float)-np.asarray(physics["STEP_8"]["qfront_offsets"],float)
    b=np.asarray(cal["qb_pedestal"],float)-np.asarray(physics["STEP_8"]["qback_offsets"],float)
    return (f+b).reshape(16)/2


def applied(model,label,q,mode):
    if model["degree"]!=1 or model["charge_coordinate"]!="signed_log1p(Q_sum)":
        raise ValueError("Expected degree-one signed-log model")
    x=signed_log(np.asarray(q,float))
    d=model["domains"][label]
    lo,hi=d["min"],d["max"]
    means=model["basis_means"][label]
    value=model["coefficients"][label][0]*(np.clip(x,lo,hi)-float(means.get("1",means.get(1))))
    if mode=="skip":
        value=np.where((x>=lo)&(x<=hi),value,0.)
    elif mode!="clip":
        raise ValueError("Unknown slew policy")
    return np.where(np.asarray(q)!=0,value,0.)


def physical_charge_report(cal,physics,mode):
    """Evaluate the fitted response at the SAME physical pre-pedestal ToT."""
    model=cal["slewing_model"]
    e=pedestal_error(cal,physics)
    injected=physics["STEP_8"]["slewing"]
    pivot=float(injected.get("pivot_tot_ns",12.))
    def target(q):
        if injected["model"]=="none":
            return 0.
        return float(injected["slope_ns"]*(np.log1p(np.clip(q,injected["min_tot_ns"],injected["max_tot_ns"]))-np.log1p(pivot)))
    # Q_fit = Q_true - pedestal error (up to serialization precision).
    reference=np.array([applied(model,label,pivot-e[i],mode) for i,label in enumerate(LABELS)])
    offset=np.asarray(cal["tsum_offset_ns"],float).reshape(16)-reference
    offset-=offset[0]
    corrected={**cal,"tsum_offset_ns":offset.reshape(4,4).tolist()}
    front=physics["STEP_7"]["tfront_offsets"]
    back=physics["STEP_7"]["tback_offsets"]
    result={"mean_endpoint_pedestal_error_ns":e.reshape(4,4).tolist(),
        "effective_offsets_at_true_charge":compare_offsets(front,back,corrected),"curve":{}}
    for q in GRID:
        fit=np.array([applied(model,label,q-e[i],mode) for i,label in enumerate(LABELS)])-reference
        inside=[]
        for i,label in enumerate(LABELS):
            dom=model["domains"][label]
            inside.append(all(dom["min"]<=signed_log(v)<=dom["max"] and v!=0 for v in (q-e[i],pivot-e[i])))
        result["curve"][str(q)]={"injected_ns":target(q),"fitted_relative_ns":fit.tolist(),
            "error_ns":stats(fit-target(q)),"common_true_charge_domain_count":int(sum(inside))}
    return result


def pair_design(left,right,x1,x2):
    """Centered strip slopes and one-gauge incidence for joint OLS."""
    left,right=np.asarray(left),np.asarray(right)
    x1,x2=np.asarray(x1,float),np.asarray(x2,float)
    n=len(left)
    count=np.bincount(np.r_[left,right],minlength=16)
    if np.any(count==0):
        raise ValueError("Incomplete strip support")
    mean=np.bincount(np.r_[left,right],weights=np.r_[x1,x2],minlength=16)/count
    rows=np.arange(n)
    design=np.zeros((n,16))
    incidence=np.zeros_like(design)
    design[rows,left]-=x1-mean[left]
    design[rows,right]+=x2-mean[right]
    incidence[rows,left]=-1
    incidence[rows,right]=1
    return design,incidence[:,1:]


def fit_slopes(design,incidence,rhs,*,joint):
    a=np.column_stack((design,incidence)) if joint else design
    sol,_,rank,_=np.linalg.lstsq(a,rhs,rcond=None)
    if rank!=a.shape[1]:
        raise ValueError(f"Unidentifiable paired design: {rank}/{a.shape[1]}")
    return {"rank":int(rank),"slopes_ns":dict(zip(LABELS,sol[:16].tolist())),
        "slope_error_ns":stats(sol[:16]+.5),"residual_ns":stats(rhs-a@sol)}


def serialize_float32(values):
    """Match FINAL format_value (.4f) and the Task 0 numeric parser."""
    a=np.asarray(values,dtype=float)
    flat=np.fromiter((float(f"{v:.4f}") if np.isfinite(v) else 0.
                     for v in a.ravel()),dtype=np.float64,count=a.size)
    return flat.astype(np.float32).reshape(a.shape).astype(float)


def read_step10_truth(generation,arm,truth):
    """Recover the actual pre-DAT endpoint values in serialized event order."""
    stage=generation["arms"][arm]["10"]
    root=Path("/home/mingo/s003-two-arm-20261208")/arm/"STEP_10_TO_FINAL"
    paths=[Path(p) for p in stage["chunks"]]
    if len(set(paths))!=len(paths):
        raise ValueError("Duplicated STEP10 chunk")
    for p in paths:
        if root.resolve() not in p.resolve().parents or sha256_file(p)!=generation["step10_chunk_sha256"][str(p)]:
            raise ValueError(f"Unmatched STEP10 chunk {p}")
    frame=pd.concat([pd.read_pickle(p) for p in paths],ignore_index=True)
    if len(frame)!=stage["row_count"] or not frame.event_id.is_unique:
        raise ValueError("Invalid STEP10 identity population")
    aligned=frame.set_index("event_id").loc[truth.sim_event_id.to_numpy()]
    np.testing.assert_array_equal(aligned.index.to_numpy(),truth.sim_event_id.to_numpy())
    for k in ("X_gen","Y_gen","Theta_gen","Phi_gen"):
        np.testing.assert_array_equal(aligned[k],truth[k])
    columns=[f"{quantity}_{p}_s{s}" for p in range(1,5) for s in range(1,5)
             for side in ("front","back") for quantity in (f"Q_{side}",f"T_{side}")]
    return aligned[columns].to_numpy(dtype=float).reshape(len(aligned),16,2,2)


def verify_serialized_response(ep0,ep1,source0,source1,qoff,selected,injected):
    """Check exact recorded rounding, rather than loosen a residual guard."""
    for ep,source in ((ep0,source0),(ep1,source1)):
        np.testing.assert_array_equal(ep[selected],serialize_float32(source[selected]))
    np.testing.assert_array_equal(source0[:,:,:,0][selected],source1[:,:,:,0][selected])
    qtrue=source1[:,:,:,0]-qoff
    q=qtrue.mean(axis=2)
    if not ((qtrue[selected]>0).all() and np.isfinite(source0[selected]).all() and np.isfinite(source1[selected]).all()):
        raise ValueError("Invalid matched pre-serialization endpoint support")
    clipped=np.clip(q,injected["min_tot_ns"],injected["max_tot_ns"])
    exact=injected["slope_ns"]*(np.log1p(clipped)-np.log1p(injected["pivot_tot_ns"]))
    pre_delta=source1[:,:,:,1]-source0[:,:,:,1]
    np.testing.assert_allclose(pre_delta[selected],np.repeat(exact[selected][:,None],2,axis=1),rtol=0,atol=1e-10)
    measured=(ep1[:,:,:,1]-ep0[:,:,:,1]).mean(axis=2)
    q_serial=(ep1[:,:,:,0]-qoff).mean(axis=2)
    expected_serial=injected["slope_ns"]*(np.log1p(np.clip(q_serial,injected["min_tot_ns"],injected["max_tot_ns"]))-np.log1p(injected["pivot_tot_ns"]))
    old_error=measured-expected_serial
    result={"pre_serialization_endpoint_error_ns":stats((pre_delta-exact[:,:,None])[selected]),
            "serialized_response_error_ns":stats((measured-exact)[selected]),
            "original_guard_error_ns":stats(old_error[selected]),
            "original_guard_exceedances":int((np.abs(old_error[selected])>1e-4).sum()),
            "serialized_charge_error_ns":stats((q_serial-q)[selected]),
            "exact_float32_serialized_endpoint_match":True}
    return q,clipped,exact,measured,result


def analyze(frames,manifests,physics,sources):
    restored=[restore(f,m) for f,m in zip(frames,manifests)]
    (v0,e0,s0,_),(v1,e1,s1,_)=restored
    config=manifests[1]["config"]
    cal0,cal1=(m["calibration"] for m in manifests)
    # Under a paired positive-endpoint support, the difference removes the
    # common geometry, physical flight time, cable delays and stochastic noise.
    qoff=np.stack([physics[1]["STEP_8"][k] for k in ("qfront_offsets","qback_offsets")],axis=-1).reshape(16,2)
    qtrue=sources[1][:,:,:,0]-qoff
    common=s0&s1&np.isfinite(qtrue).all(axis=2)&(qtrue>0).all(axis=2)
    np.testing.assert_array_equal(e0[:,:,:,0][common],e1[:,:,:,0][common])
    np.testing.assert_array_equal(v0[:,:,0][common],v1[:,:,0][common])
    injected=physics[1]["STEP_8"]["slewing"]
    if injected["model"]!="strip_common_log1p_tot_v1" or injected["slope_ns"]!=-.5 or injected["pivot_tot_ns"]!=12.:
        raise ValueError("Unexpected injected response")
    q,clipped,exact,measured,serialization=verify_serialized_response(e0,e1,*sources,qoff,common,injected)
    e=pedestal_error(cal1,physics[1])
    coordinate_error=v1[:,:,0]-(q-e)
    # Same pair rows for every candidate coordinate. The private support
    # intersection is after each arm's topology gate, not a new physics cut.
    records=[]
    for i in range(16):
        for j in range(i+1,16):
            if i//4==j//4:
                continue
            r=np.flatnonzero(common[:,i]&common[:,j])
            if len(r):
                records.append((r,np.full(len(r),i,int),np.full(len(r),j,int)))
    if not records:
        raise ValueError("No paired fit support")
    rows,left,right=(np.concatenate([r[k] for r in records]) for k in range(3))
    def delta(v):
        return v[rows,right]-v[rows,left]
    rhs=delta(measured)
    truth_rhs=delta(exact)
    dc=(np.asarray(cal1["tsum_offset_ns"])-np.asarray(cal0["tsum_offset_ns"])).reshape(16)
    sequential_rhs=rhs+dc[right]-dc[left]
    out={"matched_strip_instances":int(common.sum()),"matched_pair_rows":len(rows),
         "clipped_instances":int((common&(q>injected["max_tot_ns"])).sum()),
         "serialization":serialization,
         "charge_coordinate_rounding_error_ns":stats(coordinate_error[common]),
         "coordinate_models":{}}
    for name,x in (("estimated_signed_log",signed_log(v1[:,:,0])),
                   ("true_log_unclipped",signed_log(q)),
                   ("true_log_clipped",np.log1p(clipped))):
        design,incidence=pair_design(left,right,x[rows,left],x[rows,right])
        out["coordinate_models"][name]={
            "ideal_injected_joint":fit_slopes(design,incidence,truth_rhs,joint=True),
            "measured_joint":fit_slopes(design,incidence,rhs,joint=True),
            "measured_sequential_centered":fit_slopes(design,incidence,sequential_rhs,joint=False)}
    out["production_coefficient_difference_ns"]={k:cal1["slewing_model"]["coefficients"][k][0]-cal0["slewing_model"]["coefficients"][k][0] for k in LABELS}
    out["physical_charge_reference"]={arm:physical_charge_report(cal,ph,config["outside_domain_mode"])
        for arm,cal,ph in zip(ARMS,(cal0,cal1),physics)}
    out["interpretation"]="Joint fit with nuisance constants is a diagnostic only; not an authorized production estimator. True charge uses recorded simulation offsets. Fixed support, no reconstruction reruns or new simulation."
    return out


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    evidence=json.loads(EVIDENCE.read_text())["subtask_B_geometry_truth_reconstruction"]["arms"]
    frames=[];manifests=[];physics=[];truths=[];hashes={}
    for arm in ARMS:
        info=evidence[arm]
        prod=info["task0_to_task4_products"][2]
        p=Path(prod["path"]); side=Path(info["final_products"]["sidecar"])
        for path,h in ((p,prod["sha256"]),(p.with_name("complete.json"),prod["manifest_sha256"]),(side,info["final_products"]["hashes"][str(side)])):
            if sha256_file(path)!=h:
                raise ValueError(f"Unexpected saved input {path}")
            hashes[str(path)]=h
        f,m=read_product(p)
        t=pd.read_parquet(side)
        np.testing.assert_array_equal(f.event_id,t.event_id)
        if len(f)!=49700 or not f.event_id.is_unique or not t.sim_event_id.is_unique or not f.param_hash.eq(info["param_hash"]).all() or not t.param_hash.eq(info["param_hash"]).all():
            raise ValueError("Invalid acquisition identity")
        frames.append(f);manifests.append(m);truths.append(t)
        physics.append(t.attrs["effective_upstream_physics"])
    np.testing.assert_array_equal(truths[0].sim_event_id,truths[1].sim_event_id)
    if physics[0]["STEP_8"]["slewing"]!={"model":"none"}:
        raise ValueError("Require no-slew control")
    for k in ("qfront_offsets","qback_offsets"):
        if physics[0]["STEP_8"][k]!=physics[1]["STEP_8"][k]:
            raise ValueError("Arm charge offsets differ")
    completed=Path("/home/mingo/s003-two-arm-20261208/generation_completed.json")
    expected="1774e1b5d204881a35d11e0004e8a0911c3c542f14e026109c4a9478d8f5dd33"
    if sha256_file(completed)!=expected:
        raise ValueError("Unexpected completed generation record")
    generation=json.loads(completed.read_text())
    hashes[str(completed)]=expected
    sources=[read_step10_truth(generation,arm,t) for arm,t in zip(ARMS,truths)]
    hashes.update(generation["step10_chunk_sha256"])
    out=analyze(frames,manifests,physics,sources)
    if hashes!={p:sha256_file(p) for p in hashes}:
        raise RuntimeError("Read-only input changed")
    out["input_sha256"]=hashes
    with args.output.open("x") as f:
        json.dump(out,f,indent=2,allow_nan=False)
        f.write("\n")


if __name__=="__main__":
    main()
