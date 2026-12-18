"""Geometry-corrected timing and strip-local slewing on temporary fit support.

No plots, CRT studies, residual statistics or mutation of event activity.
"""
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

from ...ANCILLARY.CALIBRATIONS_AND_LUTS.TIME_CALIBRATION_ITINERARIES.itineraries_finder import (
    canonical_edge, itinerary_edges, load_itineraries_from_file,
    structural_edge_set, validate_itineraries,
)
from .essential_strip import STRIP_KEYS, _validate_values
from .essential_strip_calibration import topology_rows
from .input_file_config import validate_detector_z
from .reconstruction_numerics import (
    gaussian_timing_fit, timing_graph_offsets, validate_tsum_offset_matrix,
)
from .task2_slewing import charge_coordinate

LABELS = tuple(f"P{p}s{s}" for p,s in STRIP_KEYS)
PAIR_COLUMNS = ("label1","label2","Q_sum_1","Q_sum_2","delta_t_corrected")
ITINERARIES_FILE = (Path(__file__).resolve().parents[2] / "ANCILLARY" /
                    "CALIBRATIONS_AND_LUTS" / "TIME_CALIBRATION_ITINERARIES" /
                    "itineraries.csv")
# Dedicated subprocess status, not a generic numerical or I/O failure.
INSUFFICIENT_TIMING_EXIT = 76


class DisconnectedTimingGraph(ValueError):
    """The configured strip-pair constraints cannot identify all offsets."""

# Preserve the reference Tsum estimator's exact directed strip-pair allowlist.
# Its missing (4,1) pair is not silently restored in this transfer.
TSUM_STRIP_PAIRS = ((1,1),(2,2),(3,3),(4,4),(1,2),(2,1),(2,3),(3,2),
                    (3,4),(4,3),(1,3),(3,1),(2,4),(4,2),(1,4))
TSUM_PLANE_PAIRS = ((1,3),(1,4),(2,4),(3,4),(1,2),(2,3))


def timing_pairs(values, support, *, fit_topology, y_mm, z_mm, tdiff_to_x, c_mm_ns):
    """Build the minimal transient pair table for fitting, not for publication.

    R = T2 - T1 - distance/c with planes ordered by physical index,
    matching the reference down-going timing convention. Explicit support
    replaces the historical zero Tdif/Tsum missing-value tests.
    """
    active = _validate_values(values,support)
    y = np.asarray(y_mm,dtype=float)
    z = validate_detector_z(z_mm,source="essential Task 2")
    if y.shape!=(4,4) or not np.isfinite(y).all():
        raise ValueError("Require finite 4x4 strip centers in mm")
    if not np.isfinite([tdiff_to_x,c_mm_ns]).all() or tdiff_to_x==0 or c_mm_ns<=0:
        raise ValueError("Invalid timing geometry conversion")
    keep = topology_rows(support,fit_topology["plane_combination"],fit_topology["strip_topology"])
    selected = active & keep[:,None] & np.isfinite(values[:,:,[0,2,3]]).all(axis=2)
    result=[]
    for a,(p,s) in enumerate(STRIP_KEYS):
        for b,(p2,s2) in enumerate(STRIP_KEYS):
            if p2<=p:
                continue
            rows=selected[:,a]&selected[:,b]
            if not rows.any():
                continue
            va,vb=values[rows,a].astype(float),values[rows,b].astype(float)
            dx=va[:,3]*tdiff_to_x-vb[:,3]*tdiff_to_x
            dy=y[p-1,s-1]-y[p2-1,s2-1]
            dz=z[p-1]-z[p2-1]
            flight=np.sqrt(dx**2+dy**2+dz**2)/c_mm_ns
            result.append(pd.DataFrame({"label1":LABELS[a],"label2":LABELS[b],
                "Q_sum_1":va[:,0],"Q_sum_2":vb[:,0],
                "delta_t_corrected":vb[:,2]-va[:,2]-flight}))
    if result:
        return pd.concat(result,ignore_index=True)
    return pd.DataFrame({name:pd.Series(dtype=str if name.startswith("label") else float)
                         for name in PAIR_COLUMNS})


def _fit_pair_data(pairs):
    """Keep the legacy nonzero charge criterion explicitly as estimator support."""
    data=pairs.loc[:,list(PAIR_COLUMNS)]
    values=data.loc[:,list(PAIR_COLUMNS[2:])].to_numpy(dtype=float)
    keep=np.isfinite(values).all(axis=1)&(values[:,0]!=0)&(values[:,1]!=0)
    if not data["label1"].isin(LABELS).all() or not data["label2"].isin(LABELS).all():
        raise ValueError("Unknown timing pair strip label")
    return data.loc[keep]


def _tsum_itineraries(path):
    """Require a complete, valid route set for the configured T-sum geometry."""
    itineraries=load_itineraries_from_file(path)
    allowed=structural_edge_set()
    validate_itineraries(itineraries,allowed)
    covered={edge for route in itineraries for edge in itinerary_edges(route)}
    if covered!=allowed:
        raise ValueError(f"Tsum itineraries do not cover all configured pair edges: "
                         f"{len(covered)}/{len(allowed)}")
    return itineraries


def _itinerary_base(complete, offsets):
    """Average each complete route's gauge-fixed cumulative pair offsets."""
    candidates={label:[] for label in LABELS}
    for route in complete:
        values={route[0]:0.0}
        for a,b in zip(route,route[1:]):
            values[b]=values[a]-offsets[a,b]
        gauge=values[LABELS[0]]
        for label in LABELS:
            candidates[label].append(values[label]-gauge)
    return {label:float(np.mean(values)) for label,values in candidates.items()}


def estimate_tsum_offsets(pairs, *, use_high_common_charge_cut, q_cut_quantiles,
                          min_events_per_pair, min_events_per_q_cut,
                          gaussian_tail_probability, itineraries_file=ITINERARIES_FILE):
    """Build a complete-route base, then refine it with every fitted pair."""
    itineraries=_tsum_itineraries(itineraries_file)
    data=_fit_pair_data(pairs)
    if min(min_events_per_pair,min_events_per_q_cut)<1 or not 0<=gaussian_tail_probability<.5:
        raise ValueError("Invalid timing fit support or tail probability")
    cuts=np.array([],dtype=float)
    if use_high_common_charge_cut:
        quantiles=np.asarray(q_cut_quantiles,dtype=float)
        if quantiles.ndim!=1 or not len(quantiles) or not np.isfinite(quantiles).all() or np.any((quantiles<0)|(quantiles>=1)):
            raise ValueError("Invalid common-charge quantiles")
        if not data.empty:
            cuts=np.unique(np.quantile(np.minimum(data["Q_sum_1"],data["Q_sum_2"]),quantiles))
    offsets,uncertainties,provenance={},{},{}
    for p,p2 in TSUM_PLANE_PAIRS:
        for s,s2 in TSUM_STRIP_PAIRS:
            a,b=f"P{p}s{s}",f"P{p2}s{s2}"
            group=data.loc[(data["label1"]==a)&(data["label2"]==b)]
            if len(group)<max(2,min_events_per_pair):
                continue
            sample=group["delta_t_corrected"].to_numpy(dtype=float)
            chosen=None
            for cut in cuts:
                cut_values=group.loc[(group["Q_sum_1"]>cut)&(group["Q_sum_2"]>cut),"delta_t_corrected"]
                if len(cut_values)>=min_events_per_q_cut:
                    sample=cut_values.to_numpy(dtype=float)
                    chosen=float(cut)
            mean=float(np.mean(sample))
            _,width=gaussian_timing_fit(sample,gaussian_tail_probability)
            if len(sample)<2 or not np.isfinite([mean,width]).all():
                continue
            sigma=max(0.001,np.sqrt(np.pi/2)*width/np.sqrt(len(sample)))
            offsets[a,b]=mean
            offsets[b,a]=-mean
            uncertainties[a,b]=uncertainties[b,a]=sigma
            provenance[f"{a}:{b}"]={"offset_ns":mean,"weight_scale_ns":float(sigma),
                                      "fit_n":len(sample),"charge_cut":chosen}
    measured_edges={canonical_edge(a,b) for a,b in offsets}
    complete=[route for route in itineraries
              if all(edge in measured_edges for edge in itinerary_edges(route))]
    route_edges={edge for route in complete for edge in itinerary_edges(route)}
    if not complete:
        _,components=timing_graph_offsets(LABELS,offsets,uncertainties)
        # Diagnostic only: do not relax support, fabricate offsets, or alter the fit.
        pair_counts = []
        degrees = {label: 0 for label in LABELS}
        for p,p2 in TSUM_PLANE_PAIRS:
            for s,s2 in TSUM_STRIP_PAIRS:
                a,b=f"P{p}s{s}",f"P{p2}s{s2}"
                n=int(((data["label1"]==a)&(data["label2"]==b)).sum())
                if n:
                    pair_counts.append(n)
                if (a,b) in offsets:
                    degrees[a]+=1
                    degrees[b]+=1
        isolated = ",".join(label for label,degree in degrees.items() if not degree)
        reason=(f"Tsum calibration has {components} disconnected strip groups"
                if components!=1 else "Tsum calibration has no complete measured itinerary")
        raise DisconnectedTimingGraph(
            f"{reason}; measured_graph_components={components}, "
            f"eligible_pair_rows={len(data)}, observed_allowed_pairs={len(pair_counts)}, "
            f"largest_pair_count={max(pair_counts,default=0)}, "
            f"pairs_above_count_threshold={sum(n>=max(2,min_events_per_pair) for n in pair_counts)}, "
            f"accepted_edges={len(offsets)//2}, complete_itineraries={len(complete)}, "
            f"itinerary_edges={len(route_edges)}, isolated_strips={isolated}, "
            f"min_events_per_pair={min_events_per_pair}"
        )
    base=_itinerary_base(complete,offsets)
    # Every measured pair refines the route base once. Discarding edges outside
    # complete routes worsens fit quality in sparse but otherwise valid groups.
    residual={(a,b):value-(base[a]-base[b]) for (a,b),value in offsets.items()}
    correction,components=timing_graph_offsets(LABELS,residual,uncertainties)
    if components!=1:
        raise DisconnectedTimingGraph(f"Tsum itinerary refinement has {components} disconnected strip groups")
    solved=np.array([base[label] for label in LABELS])+correction
    return validate_tsum_offset_matrix(solved.reshape(4,4)), {
        "gauge":"P1s1=0","pairs":provenance,"connected_components":components,
        "itineraries":{"sha256":hashlib.sha256(Path(itineraries_file).read_bytes()).hexdigest(),
                       "available":len(itineraries),"complete":len(complete),
                       "route_edges":len(route_edges),
                       "refinement_edges":len(measured_edges),
                       "base_offset_ns":[base[label] for label in LABELS]},
    }


def estimate_slewing(pairs, *, degree, use_log_qsum):
    """Centered pair-difference least squares with no additive intercept.

    Missing or rank-deficient fits return explicit unavailable status; the
    caller must record whether any correction is applied. No partial-residual
    sample arrays or statistical validation products are constructed.
    """
    if not isinstance(degree,int) or isinstance(degree,bool) or degree<1:
        raise ValueError("Slewing degree must be a positive integer")
    data=_fit_pair_data(pairs)
    q1=charge_coordinate(data["Q_sum_1"].to_numpy(dtype=float),use_log_qsum=use_log_qsum)
    q2=charge_coordinate(data["Q_sum_2"].to_numpy(dtype=float),use_log_qsum=use_log_qsum)
    a=data["label1"].to_numpy()
    b=data["label2"].to_numpy()
    # Preserve observation ordering within each label for centering.
    samples={label:[] for label in LABELS}
    for l,r,x,y in zip(a,b,q1,q2):
        samples[l].append(float(x))
        samples[r].append(float(y))
    labels=sorted(label for label,values in samples.items() if len(values)>=degree+1)
    if len(labels)<2:
        return {},{"status":"insufficient_support"}
    means,domains={},{}
    for label in labels:
        x=np.asarray(samples[label],dtype=float)
        means[label]={p:float(np.mean(x**p)) for p in range(1,degree+1)}
        domains[label]={"min":float(x.min()),"max":float(x.max())}
    keep=np.isin(a,labels)&np.isin(b,labels)
    a,b,q1,q2=a[keep],b[keep],q1[keep],q2[keep]
    rhs=data["delta_t_corrected"].to_numpy(dtype=float)[keep]
    if not len(rhs):
        return {},{"status":"insufficient_support"}
    matrix=np.zeros((len(rhs),len(labels)*degree),dtype=float)
    # R=s_right(Q2)-s_left(Q1). Use the same centered powers as the reference.
    for i,label in enumerate(labels):
        left,right=a==label,b==label
        for p in range(1,degree+1):
            matrix[left,i*degree+p-1]-=q1[left]**p-means[label][p]
            matrix[right,i*degree+p-1]+=q2[right]**p-means[label][p]
    if not np.isfinite(matrix).all():
        return {},{"status":"nonfinite_design"}
    try:
        solution,_,rank,_=np.linalg.lstsq(matrix,rhs,rcond=None)
    except np.linalg.LinAlgError:
        return {},{"status":"solve_failed"}
    if rank<matrix.shape[1] or not np.isfinite(solution).all():
        return {},{"status":"rank_deficient_or_nonfinite","rank":int(rank),"unknowns":matrix.shape[1]}
    model={"degree":degree,"charge_coordinate":"signed_log1p(Q_sum)" if use_log_qsum else "Q_sum",
           "residual_column":"delta_t_corrected",
           "coefficients":{label:solution[i*degree:(i+1)*degree].tolist() for i,label in enumerate(labels)},
           "basis_means":means,"domains":domains}
    return model,{"status":"fit_succeeded","fit_n":len(rhs),"rank":int(rank),
                  "unknowns":matrix.shape[1]}


def apply_slewing(values,pre,model,*,outside_domain_mode):
    """Subtract strip-local charge-dependent response, without requiring pairs."""
    active=_validate_values(values,pre)
    if outside_domain_mode not in ("clip","skip"):
        raise ValueError("Unknown slewing domain policy")
    result=np.where(active[:,:,None],values,np.nan)
    if not model:
        # Explicit unavailable model is owned by the caller's calibration policy.
        return result
    degree=model["degree"]
    coordinate=model["charge_coordinate"]
    if not isinstance(degree,int) or degree<1 or coordinate not in ("Q_sum","signed_log1p(Q_sum)"):
        raise ValueError("Invalid slewing model basis")
    coeffs=model["coefficients"]
    if set(coeffs)-set(LABELS) or set(model["basis_means"])!=set(coeffs) or set(model["domains"])!=set(coeffs):
        raise ValueError("Inconsistent slewing model labels")
    for bit,label in enumerate(LABELS):
        if label not in coeffs:
            continue
        coeff=np.asarray(coeffs[label],dtype=float)
        means=np.array([model["basis_means"][label][p] for p in range(1,degree+1)],dtype=float)
        lo,hi=(float(model["domains"][label][key]) for key in ("min","max"))
        if coeff.shape!=(degree,) or not np.isfinite(coeff).all() or not np.isfinite(means).all() or not np.isfinite([lo,hi]).all() or lo>hi:
            raise ValueError(f"Invalid slewing curve {label}")
        q=result[:,bit,0].astype(float)
        t=result[:,bit,2].astype(float)
        eligible=active[:,bit]&np.isfinite(q)&np.isfinite(t)&(q!=0)
        x=charge_coordinate(q[eligible],use_log_qsum=coordinate=="signed_log1p(Q_sum)")
        rows=np.flatnonzero(eligible)
        if outside_domain_mode=="skip":
            keep=(x>=lo)&(x<=hi)
            rows,x=rows[keep],x[keep]
        else:
            x=np.clip(x,lo,hi)
        correction=np.zeros(len(rows),dtype=float)
        for p in range(1,degree+1):
            correction+=coeff[p-1]*(x**p-means[p-1])
        if not np.isfinite(correction).all():
            raise ValueError(f"Nonfinite slewing correction {label}")
        result[rows,bit,2]=t[rows]-correction
    return result
