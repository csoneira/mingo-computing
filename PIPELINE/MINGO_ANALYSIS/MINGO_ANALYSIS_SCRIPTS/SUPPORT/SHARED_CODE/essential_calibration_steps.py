"""Six explicit Task 2 calibration stages, without I/O or event acceptance.

The task script owns the sequence and provenance schema. Pedestal selection uses the original endpoint PRE as before; subsequent
estimators use the supplied private support. All corrections apply on PRE. The
private support is never used as reconstruction acceptance. File-mode
application shares the same numerical corrections and never calls estimators.
"""
import numpy as np

from .essential_strip import apply_strip_offsets, _validate_values
from .essential_strip_calibration import (
    restrict_calibration_support, estimate_pedestals, estimate_tdif,
    estimate_qdif_polynomials, apply_qdif_polynomials,
)
from .essential_strip_timing import timing_pairs, estimate_tsum_offsets, estimate_slewing, apply_slewing


def _post(values,support,component,bounds):
    if bounds is None:
        return support
    return restrict_calibration_support(values,support,component,bounds)


def apply_pedestals(raw,pre,qf,qb):
    """Apply endpoint pedestals, with no pending timing corrections."""
    pending=np.zeros((4,4))
    return apply_strip_offsets(raw,pre,qf_pedestal=qf,qb_pedestal=qb,
                               tdif_offset=pending,tsum_offset=pending)


def apply_tdif_offset(values,pre,tdif):
    """Subtract selected Tdif offset in place on PRE."""
    active=_validate_values(values,pre)
    values[:,:,3]=np.where(active,values[:,:,3]-tdif.reshape(16),np.nan)
    return values


def apply_tsum_offset(values,pre,tsum):
    """Add selected Tsum offset in place on PRE."""
    active=_validate_values(values,pre)
    values[:,:,2]=np.where(active,values[:,:,2]+tsum.reshape(16),np.nan)
    return values


def calibrate_pedestals(raw,endpoints,pre,support,config):
    """1. Estimate QF/QB, correct Qsum/Qdif and restrict fit support."""
    qf,qb,provenance=estimate_pedestals(endpoints,pre,**config["pedestal"])
    values=apply_pedestals(raw,pre,qf,qb)
    support=_post(values,support,"qsum",config["post_pedestal"])
    return values,support,qf,qb,provenance


def calibrate_tdif(values,endpoints,pre,support,config):
    """2. Estimate and subtract the strip timing-difference offset."""
    tdif,provenance=estimate_tdif(endpoints,support,**config["tdif"])
    values=apply_tdif_offset(values,pre,tdif)
    support=_post(values,support,"tdif",config["post_tdif"])
    return values,support,tdif,provenance


def calibrate_qfb(values,pre,support,config):
    """3. Fit and subtract Qdif(Qsum)."""
    coefficients,provenance=estimate_qdif_polynomials(values,support,**config["qfb"])
    values=apply_qdif_polynomials(values,pre,coefficients,predictor="qsum")
    return values,coefficients,provenance


def calibrate_qtdif(values,pre,support,config):
    """4. Fit and subtract Qdif(Tdif), then restrict fit support."""
    coefficients,provenance=estimate_qdif_polynomials(values,support,**config["qtdif"])
    values=apply_qdif_polynomials(values,pre,coefficients,predictor="tdif")
    support=_post(values,support,"qdif",config["post_qtdif"])
    return values,support,coefficients,provenance


def calibrate_tsum(values,pre,support,config,geometry):
    """5. Estimate additive offsets from geometry-corrected timing pairs."""
    pairs=timing_pairs(values,support,fit_topology=config["tsum_topology"],**geometry)
    tsum,provenance=estimate_tsum_offsets(pairs,**config["tsum"])
    values=apply_tsum_offset(values,pre,tsum)
    support=_post(values,support,"tsum",config["post_tsum"])
    return values,support,tsum,provenance


def calibrate_slewing(values,pre,support,config,geometry):
    """6. Fit and apply the strip slewing response, with configured domain policy."""
    pairs=timing_pairs(values,support,fit_topology=config["slewing_topology"],**geometry)
    model,provenance=estimate_slewing(pairs,**config["slewing"])
    values=apply_slewing(values,pre,model,outside_domain_mode=config["outside_domain_mode"])
    return values,model,provenance
