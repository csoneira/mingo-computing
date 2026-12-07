"""Temporary calibration support and production estimators for essential Task 2.

These selections never modify event PRE, POS, or inherited measurement values.
Configuration arguments are resolved for the station before entry.
"""
import numpy as np

from .essential_strip import strip_support, STRIP_KEYS, _validate_values, _range
from .reconstruction_activity import MEASUREMENT_COLUMNS
from .task2_calibration_estimators import fit_logistic_cdf_to_crosstalk_sample
from .task2_pedestal_application import _select_charge_pedestal_offset
from .task2_tdif import estimate_tdif_offset, validate_tdif_offset_matrix
from .task2_charge_polynomial import fit_charge_polynomial, polynomial, validate_polynomial_coefficients


def endpoints(frame, pre):
    """Return original front/back Q/T on complete strip support, not channel masks."""
    active = strip_support(pre, len(frame))
    source = frame.loc[:, list(MEASUREMENT_COLUMNS)].to_numpy(dtype=float)
    source = source.reshape(len(frame), 4, 2, 4, 2)
    result = source.transpose(0, 1, 3, 2, 4).reshape(len(frame), 16, 2, 2)
    if not np.isfinite(result[active]).all():
        raise ValueError("Nonfinite endpoint on complete strip")
    return np.where(active[:, :, None, None], result, np.nan)


def _pack(active):
    return np.sum(active * (np.uint16(1) << np.arange(16,dtype=np.uint16)),
                  axis=1,dtype=np.uint16)


def _within(values, limits):
    low, high = limits
    return np.isfinite(values) & (values >= low) & (values <= high)


def charge_selection(raw_endpoints, pre, bounds):
    """Sequential private charge selection: channel, strip, plane, detector.

    Require both endpoints to survive the channel cut. Unlike legacy zeroing,
    a failed endpoint cannot contribute an artificial half-strip to the fit.
    """
    if raw_endpoints.shape != (len(pre),16,2,2):
        raise ValueError("Expected endpoint array (events,16,2,2)")
    active = strip_support(pre,len(pre))
    if set(bounds) != {"channel","strip","plane","detector"}:
        raise ValueError("Require four levels of calibration charge bounds")
    bounds = {k:_range(v,k) for k,v in bounds.items()}
    charge = raw_endpoints[:,:,:,0]
    active &= _within(charge,bounds["channel"]).all(axis=2)
    qsum = charge.mean(axis=2)
    active &= _within(qsum,bounds["strip"])
    plane_charge = np.where(active,qsum,0).reshape(len(pre),4,4).sum(axis=2)
    plane_keep = _within(plane_charge,bounds["plane"])
    active &= np.repeat(plane_keep,4,axis=1)
    detector_charge = np.where(active,qsum,0).sum(axis=1)
    active &= _within(detector_charge,bounds["detector"])[:,None]
    return _pack(active)


def topology_rows(support, plane_combinations, strip_topologies):
    """Exact topology selection, physical plane/strip order, no string arrays."""
    active = strip_support(support,len(support)).reshape(len(support),4,4)
    if not plane_combinations or not strip_topologies:
        raise ValueError("Explicit nonempty topology allowlists required")
    plane_codes = []
    for entry in plane_combinations:
        label = str(entry)
        if not label or any(c not in "1234" for c in label) or len(set(label)) != len(label):
            raise ValueError(f"Invalid plane topology {entry!r}")
        plane_codes.append(sum(1 << (int(c)-1) for c in label))
    strip_codes = []
    for label in strip_topologies:
        if not isinstance(label,str) or len(label)!=4 or set(label)-{"0","1"}:
            raise ValueError(f"Invalid strip topology {label!r}")
        strip_codes.append(sum((c=="1") << bit for bit,c in enumerate(label)))
    weights = np.array([1,2,4,8],dtype=np.uint8)
    planes = np.sum(active.any(axis=2)*weights,axis=1,dtype=np.uint8)
    strips = np.sum(active*weights,axis=2,dtype=np.uint8)
    return np.isin(planes,plane_codes) & ((strips==0)|np.isin(strips,strip_codes)).all(axis=1)


def main_calibration_support(raw, raw_endpoints, pre, *, charge_bounds,
                             topology, raw_tsum_bounds):
    """Return a temporary 16-bit estimator support, retaining event alignment.

    Explicit None disables a selection. Zero support means no fit observations,
    not event rejection. The calling calibration mode must handle empty support.
    """
    _validate_values(raw,pre)
    support = pre.copy() if charge_bounds is None else charge_selection(raw_endpoints,pre,charge_bounds)
    if topology is not None:
        keep = topology_rows(support,topology["plane_combination"],topology["strip_topology"])
        support[~keep] = 0
    if raw_tsum_bounds is not None:
        active = strip_support(support,len(support))
        limits = _range(raw_tsum_bounds,"raw Tsum")
        keep = active.any(axis=1) & ((~active)|_within(raw[:,:,2],limits)).all(axis=1)
        support[~keep] = 0
    return support


def restrict_calibration_support(values, support, component, limits):
    """Post-application fit-river selection; never the working strip filter."""
    active = _validate_values(values,support)
    if component not in ("qsum","qdif","tsum","tdif"):
        raise ValueError("Unknown strip component")
    index = ("qsum","qdif","tsum","tdif").index(component)
    return _pack(active & _within(values[:,:,index],_range(limits,component)))


def estimate_pedestals(raw_endpoints, pre, *, charge_range, historical_medians):
    """Production 3-strip minimum-charge sigmoid, without comparison fits.

    Fit each endpoint once on the original paired strip support, bypassing
    main calibration topology/Tsum cuts. Tied minima all contribute, as before.
    Missing direct centers use the existing same-kind historical/current median
    policy, never a zero fallback. Return coefficients and compact fit provenance.
    """
    if raw_endpoints.shape != (len(pre),16,2,2):
        raise ValueError("Expected endpoint array (events,16,2,2)")
    active = strip_support(pre,len(pre)).reshape(len(pre),4,4)
    q = raw_endpoints[:,:,:,0].reshape(len(pre),4,4,2)
    qsum = q.mean(axis=3)
    finite = active & np.isfinite(qsum)
    minimum = np.min(np.where(finite,qsum,np.inf),axis=2)
    selected = finite & (qsum==minimum[:,:,None]) & (active.sum(axis=2)==3)[:,:,None]
    limits = _range(charge_range,"pedestal charge")
    fits = {}
    for p,s in STRIP_KEYS:
        for i,side in enumerate(("F","B")):
            values = q[:,p-1,s-1,i]
            fit = fit_logistic_cdf_to_crosstalk_sample(values[selected[:,p-1,s-1]&_within(values,limits)])
            fits[(p,s,side)] = {"three_strip":fit}
    front,back = np.empty((4,4)),np.empty((4,4))
    provenance = {}
    for (p,s,side),entry in fits.items():
        fit = entry["three_strip"]
        offset,source = _select_charge_pedestal_offset(
            np.nan,"unused",fit,"three_strip_crosstalk_sigmoid",
            plot_key=(p,s,side),fits=fits,historical_medians=historical_medians,
        )
        (front if side=="F" else back)[p-1,s-1] = offset
        provenance[f"P{p}_s{s}_{side}"] = {"offset":float(offset),"source":source,
            "fit_status":fit["status"],"fit_n":int(fit.get("sample_count",0))}
    return front,back,provenance


def estimate_tdif(raw_endpoints, support, *, fit_topology, relative_threshold, absolute_threshold):
    """Reuse the production histogram/median estimator on exact paired samples."""
    if raw_endpoints.shape != (len(support),16,2,2):
        raise ValueError("Expected endpoint array (events,16,2,2)")
    if not np.isfinite([relative_threshold,absolute_threshold]).all() or min(relative_threshold,absolute_threshold)<0:
        raise ValueError("Invalid Tdif histogram thresholds")
    rows = topology_rows(support,fit_topology["plane_combination"],fit_topology["strip_topology"])
    active = strip_support(support,len(support))
    offsets = np.full((4,4),np.nan)
    provenance = {}
    for bit,(p,s) in enumerate(STRIP_KEYS):
        pair = raw_endpoints[rows&active[:,bit],bit,:,1]
        offset,details = estimate_tdif_offset(pair[:,0],pair[:,1],
            relative_threshold=relative_threshold,absolute_threshold=absolute_threshold)
        offsets[p-1,s-1] = offset
        provenance[f"P{p}_s{s}"] = {"fit_n":len(details["values"]),"status":details["status"]}
    return validate_tdif_offset_matrix(offsets,mode="make"),provenance


def estimate_qdif_polynomials(values, support, *, predictor, fit_config, degree,
                             x_bounds, y_bounds, residual_abs_max):
    """Existing two-pass Qdif estimator, using temporary strip support.

    Missing polynomial fits preserve the legacy explicit skip policy. They are
    returned in provenance, not fabricated as measured zero coefficients.
    """
    active = _validate_values(values,support)
    if predictor not in ("qsum","tdif"):
        raise ValueError("Unknown Qdif predictor")
    if not isinstance(degree,int) or isinstance(degree,bool) or degree<0:
        raise ValueError("Invalid polynomial degree")
    xlo,xhi = _range(x_bounds,"predictor"); ylo,yhi = _range(y_bounds,"Qdif")
    if not np.isfinite(residual_abs_max) or residual_abs_max<=0:
        raise ValueError("Invalid residual cut")
    rows = topology_rows(support,fit_config["plane_combination"],fit_config["strip_topology"])
    coefficients,provenance = {},{}
    for bit,(p,s) in enumerate(STRIP_KEYS):
        sample = values[rows&active[:,bit],bit]
        x = sample[:,0 if predictor=="qsum" else 3]
        y = sample[:,1]
        coeff = fit_charge_polynomial(x,y,degree=degree,x_left=xlo,x_right=xhi,
            y_low=ylo,y_high=yhi,residual_abs_max=residual_abs_max)
        if coeff is not None:
            coefficients[(p,s)] = coeff
        provenance[f"P{p}_s{s}"] = {"fit_n_selected":len(sample),
            "status":"fit_succeeded" if coeff is not None else "unavailable_no_correction"}
    return coefficients,provenance


def apply_qdif_polynomials(values, pre, coefficients, *, predictor):
    """Subtract a fitted polynomial on current strip support, including zeros."""
    active = _validate_values(values,pre)
    if predictor not in ("qsum","tdif"):
        raise ValueError("Unknown Qdif predictor")
    if set(coefficients)-set(STRIP_KEYS):
        raise ValueError("Unknown strip coefficient key")
    result = np.where(active[:,:,None],values,np.nan).astype(float)
    for (p,s),coeff in coefficients.items():
        coeff = validate_polynomial_coefficients(coeff,label=f"P{p}s{s}")
        bit = 4*(p-1)+s-1
        rows = active[:,bit]
        x = result[rows,bit,0 if predictor=="qsum" else 3]
        result[rows,bit,1] -= polynomial(x,*coeff)
    return result
