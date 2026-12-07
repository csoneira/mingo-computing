"""The essential Task 2 production-calibration sequence.

A private fit support evolves; the complete working PRE never changes.
All physical calculations use current-level support. No event diagnostics.
"""
import numpy as np

from .essential_strip import apply_strip_offsets, _validate_values
from .essential_strip_calibration import (
    main_calibration_support, restrict_calibration_support, estimate_pedestals,
    estimate_tdif, estimate_qdif_polynomials, apply_qdif_polynomials,
)
from .essential_strip_timing import timing_pairs, estimate_tsum_offsets, estimate_slewing, apply_slewing


def _post(values,support,component,bounds):
    if bounds is None:
        return support
    return restrict_calibration_support(values,support,component,bounds)


def _coefficients(coeff):
    return {f"P{p}s{s}":np.asarray(v,dtype=float).tolist() for (p,s),v in coeff.items()}


def calibrate_strips(raw,endpoints,pre,config,geometry):
    """Estimate and apply the configured all-make calibration on paired strips.

    Return calibrated magnitudes and coefficient/fit provenance. Fit selections
    are transient; local acceptance is a separate caller-owned operation.
    """
    _validate_values(raw,pre)
    # Use float64 for successive calibration arithmetic. Raw input semisums
    # retain their source precision; original input columns remain unchanged.
    raw=raw.astype(float)
    support=main_calibration_support(raw,endpoints,pre,
        charge_bounds=config["charge_bounds"],topology=config["topology"],
        raw_tsum_bounds=config["raw_tsum_bounds"])
    if not np.any(support):
        raise ValueError("Empty main Task 2 calibration support; no fallback authorized")

    qf,qb,pedestal=estimate_pedestals(endpoints,pre,**config["pedestal"])
    pending=np.zeros((4,4))
    values=apply_strip_offsets(raw,pre,qf_pedestal=qf,qb_pedestal=qb,
                              tdif_offset=pending,tsum_offset=pending)
    support=_post(values,support,"qsum",config["post_pedestal"])

    tdif,tdif_provenance=estimate_tdif(endpoints,support,**config["tdif"])
    values=apply_strip_offsets(raw,pre,qf_pedestal=qf,qb_pedestal=qb,
                              tdif_offset=tdif,tsum_offset=pending)
    support=_post(values,support,"tdif",config["post_tdif"])

    qfb,qfb_provenance=estimate_qdif_polynomials(values,support,**config["qfb"])
    values=apply_qdif_polynomials(values,pre,qfb,predictor="qsum")
    qtdif,qtdif_provenance=estimate_qdif_polynomials(values,support,**config["qtdif"])
    values=apply_qdif_polynomials(values,pre,qtdif,predictor="tdif")
    support=_post(values,support,"qdif",config["post_qtdif"])

    pairs=timing_pairs(values,support,fit_topology=config["tsum_topology"],**geometry)
    tsum,tsum_provenance=estimate_tsum_offsets(pairs,**config["tsum"])
    # Add Tsum offsets without recalculating other calibrated magnitudes.
    active=_validate_values(values,pre)
    values[:,:,2]=np.where(active,values[:,:,2]+tsum.reshape(16),np.nan)
    support=_post(values,support,"tsum",config["post_tsum"])

    pairs=timing_pairs(values,support,fit_topology=config["slewing_topology"],**geometry)
    slewing,slewing_provenance=estimate_slewing(pairs,**config["slewing"])
    values=apply_slewing(values,pre,slewing,outside_domain_mode=config["outside_domain_mode"])

    # No later estimator consumes the legacy post-slewing private fit cut.
    # Do not compute it merely for diagnostic statistics.
    provenance={
        "charge_difference_convention":"back_minus_front",
        "qf_pedestal":qf.tolist(),"qb_pedestal":qb.tolist(),"pedestal_fit":pedestal,
        "tdif_offset_ns":tdif.tolist(),"tdif_fit":tdif_provenance,
        "qfb_coefficients":_coefficients(qfb),"qfb_fit":qfb_provenance,
        "qtdif_coefficients":_coefficients(qtdif),"qtdif_fit":qtdif_provenance,
        "tsum_offset_ns":tsum.tolist(),"tsum_fit":tsum_provenance,
        "slewing_model":slewing,"slewing_fit":slewing_provenance,
        "arithmetic":"float64_calibration",
        "fit_support_policy":"complete_strip_mask",
        "missing_polynomial_policy":"explicit_reference_skip",
    }
    return values,provenance
