"""Essential Task 3 numerical operations, independent of geometry selection and I/O.

The receiving entrypoint establishes four-bit PRE. Accepted strip support is
used only to define the numerical input set of each plane estimator.
"""
from collections import defaultdict
import numpy as np

from .essential_strip import STRIP_KEYS, STRIP_COMPONENTS, strip_support
from .reconstruction_activity import project_activity
from .task3_plane_observables import (
    aggregate_plane_observables, reconstruct_plane_y, reference_plane_times,
)
from .reconstruction_numerics import acquisition_event_uniform
from .reconstruction_vertex_cover import select_exact_minimum_vertex_cover

PLANE_COMPONENTS = ("qsum", "qdif", "tsum", "tdif", "xpos", "ypos")
FILTER_COMPONENTS = ("qsum", "qdif", "tsum", "tdif", "ypos")


def plane_support(pre, rows):
    """Expand only the current four-bit mask; high bits are invalid."""
    if not isinstance(pre, np.ndarray) or pre.dtype != np.uint8 or pre.shape != (rows,):
        raise ValueError("Expected one uint8 plane PRE per event")
    if np.any(pre & np.uint8(0xF0)):
        raise ValueError("Plane PRE contains bits outside its four-bit width")
    return (pre[:, None] & (np.uint8(1) << np.arange(4, dtype=np.uint8))) != 0


def accepted_strip_inputs(frame, strip_pos):
    """Boundary operation: materialize numerical membership from Task 2 POS.

    Return event × plane × strip × component values and their explicit
    membership. Inherited PRE magnitudes rejected by Task 2 are never used.
    """
    active = strip_support(strip_pos, len(frame)).reshape(len(frame), 4, 4)
    names = [f"p{p}_s{s}_{name}_cal" for p,s in STRIP_KEYS for name in STRIP_COMPONENTS]
    values = frame.loc[:, names].to_numpy(dtype=float).reshape(len(frame),4,4,4)
    if not np.isfinite(values[active]).all() or np.any(values[...,0][active] <= 0):
        raise ValueError("Invalid accepted Task 2 strip magnitudes")
    return np.where(active[...,None],values,np.nan),active


def _check_inputs(values, members, pre):
    if (values.ndim != 4 or values.shape[1:] != (4,4,4)
            or members.shape != values.shape[:3] or members.dtype != bool):
        raise ValueError("Expected accepted strip arrays (events,4,4,4) and Boolean membership")
    planes = plane_support(pre, len(values))
    if not np.array_equal(members.any(axis=2),planes):
        raise ValueError("Plane PRE disagrees with strip input membership")
    if not np.isfinite(values[members]).all() or np.any(values[...,0][members] <= 0):
        raise ValueError("Invalid accepted strip magnitudes")
    return planes


def aggregate_planes(values, members, pre, *, weighted):
    """Plane charge sums and charge-weighted (or arithmetic) time estimates.

    Output order Qsum,Qdif,Tsum,Tdif; no separate numerical presence test.
    Empty planes are represented by NaN rather than legacy zero sentinels.
    """
    planes = _check_inputs(values,members,pre)
    if not isinstance(weighted,bool):
        raise ValueError("weighted must be Boolean")
    result = np.full((len(values),4,4),np.nan)
    for p in range(4):
        q,qd,t,td = (values[:,p,:,i] for i in range(4))
        tsum,tdif,qsum,qdif = aggregate_plane_observables(
            t,td,q,qd,members[:,p],weighted=weighted)
        result[:,p] = np.column_stack((qsum,qdif,tsum,tdif))
    result[~planes] = np.nan
    return result


def plane_positions(aggregated, values, members, pre, *, centers_mm, widths_mm,
                    tdiff_to_x, acquisition, event_ids, charge_weighted):
    """X from Tdif; Y from the configured legacy position estimator.

    The default historical Y estimator selects the maximum-charge strip
    (first index on ties) and uses the existing acquisition/event-keyed
    uniform coordinate. The optional alternative uses a charge centroid for
    multiple strips, with the same single-strip uniform estimator.
    Geometry is explicit. No assumed layout or global RNG.
    """
    planes = _check_inputs(values,members,pre)
    if aggregated.shape != (len(values),4,4):
        raise ValueError("Expected aggregated plane magnitudes")
    centers = np.asarray(centers_mm,dtype=float)
    widths = np.asarray(widths_mm,dtype=float)
    if centers.shape != (4,4) or widths.shape != (4,4):
        raise ValueError("Expected four centers and widths for every plane")
    if not np.isfinite(centers).all() or not np.isfinite(widths).all() or np.any(widths<=0):
        raise ValueError("Invalid strip geometry")
    if np.any((centers[:,:-1]+widths[:,:-1]/2) > (centers[:,1:]-widths[:,1:]/2)+1e-9):
        raise ValueError("Overlapping or misordered strip geometry")
    if not np.isfinite(tdiff_to_x) or tdiff_to_x==0:
        raise ValueError("Invalid strip propagation scale")
    if not isinstance(charge_weighted,bool):
        raise ValueError("charge_weighted must be Boolean")
    ids = np.asarray(event_ids)
    if ids.shape != (len(values),) or ids.dtype.kind not in "iu" or not isinstance(acquisition,str) or not acquisition:
        raise ValueError("Require one integer event ID and a stable acquisition name")
    uniform = acquisition_event_uniform(acquisition,ids)
    positions = np.full((len(values),4,2),np.nan)
    positions[:,:,0] = aggregated[:,:,3]*tdiff_to_x
    for p in range(4):
        positions[:,p,1] = reconstruct_plane_y(
            values[:,p,:,0],members[:,p],centers[p],widths[p],uniform[:,p],
            charge_weighted=charge_weighted)
    positions[~planes] = np.nan
    return positions


def reference_times(magnitudes, pre):
    """Reference timing to first valid PRE plane at 1 ns, before local cuts."""
    if magnitudes.ndim != 3 or magnitudes.shape[1:] != (4,6):
        raise ValueError("Expected six plane magnitudes")
    planes = plane_support(pre,len(magnitudes))
    result = magnitudes.copy()
    t = np.where(planes,result[:,:,2],np.nan)
    q = np.where(planes,result[:,:,0],np.nan)
    result[:,:,2] = reference_plane_times(t,q)
    result[~planes] = np.nan
    return result


def _bounds(mapping):
    if set(mapping) != set(FILTER_COMPONENTS):
        raise ValueError("Require explicit bounds for Qsum,Qdif,Tsum,Tdif,Y")
    array = np.asarray([mapping[k] for k in FILTER_COMPONENTS],dtype=float)
    if array.shape != (5,2) or not np.isfinite(array).all() or np.any(array[:,0]>array[:,1]):
        raise ValueError("Invalid plane filter intervals")
    return array


def plane_filter_mask(magnitudes, pre, *, self_bounds, pair_mean_bounds, pair_abs_differences):
    """One local condition mask with same-plane and interplane constraints.

    Nonfinite magnitudes are mandatory failures. Finite planes are evaluated
    against inclusive self limits and interplane semisum/semidifference limits.
    Preserve the reference minimum-cardinality and severity tie-break policy.
    No diagnostic arrays are published; inactive bits retain pass=1.
    """
    if magnitudes.ndim!=3 or magnitudes.shape[1:]!=(4,6):
        raise ValueError("Expected six plane magnitudes")
    active = plane_support(pre,len(magnitudes))
    own = _bounds(self_bounds)
    means = _bounds(pair_mean_bounds)
    if set(pair_abs_differences)!=set(FILTER_COMPONENTS):
        raise ValueError("Require explicit pair difference limits")
    delta = np.asarray([pair_abs_differences[k] for k in FILTER_COMPONENTS],dtype=float)
    if delta.shape!=(5,) or not np.isfinite(delta).all() or np.any(delta<0):
        raise ValueError("Invalid pair difference thresholds")
    values = magnitudes[:,:,[0,1,2,3,5]].astype(float)
    eligible = active & np.isfinite(magnitudes).all(axis=2)
    weights = np.uint8(1) << np.arange(4,dtype=np.uint8)
    rejected = np.sum((active & ~eligible)*weights,axis=1,dtype=np.uint8)
    forced = defaultdict(set)
    edges = defaultdict(list)
    for a in range(4):
        fail = eligible[:,a] & ((values[:,a]<own[:,0]) | (values[:,a]>own[:,1])).any(axis=1)
        for row in np.flatnonzero(fail):
            forced[int(row)].add(a)
        for b in range(a+1,4):
            rows = np.flatnonzero(eligible[:,a]&eligible[:,b])
            if not len(rows):
                continue
            va,vb = values[rows,a],values[rows,b]
            mean,dif = (va+vb)/2,(va-vb)/2
            mean_excess = np.maximum.reduce((np.zeros_like(mean),means[:,0]-mean,mean-means[:,1]))
            dif_excess = np.maximum(np.abs(dif)-delta,0)
            failed = ((mean_excess>0)|(dif_excess>0)).any(axis=1)
            m = mean_excess/np.maximum(means[:,1]-means[:,0],1e-9)
            d = dif_excess/np.maximum(delta,1e-9)
            # Match reference addition order: mean then difference for each variable.
            severity = m[:,0]+d[:,0]+m[:,1]+d[:,1]+m[:,2]+d[:,2]+m[:,3]+d[:,3]+m[:,4]+d[:,4]
            for j in np.flatnonzero(failed):
                edges[int(rows[j])].append((a,b,float(severity[j]) or 1.0))
    for row in sorted(set(forced)|set(edges)):
        mandatory = forced[row]
        remaining = [(a,b,w) for a,b,w in edges[row] if a not in mandatory and b not in mandatory]
        selected = mandatory | set(select_exact_minimum_vertex_cover(remaining,lambda bit:(bit,)))
        if any(a not in selected and b not in selected for a,b,_ in edges[row]):
            raise RuntimeError("Unresolved plane relation")
        rejected[row] |= np.uint8(sum(1<<p for p in selected))
    return np.uint8(15)^rejected
