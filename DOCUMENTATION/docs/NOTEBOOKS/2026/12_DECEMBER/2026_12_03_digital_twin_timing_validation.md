---
title: Digital twin timing validation and simulation cadence
description: MINGO01 data versus simulation, STEP 4 timing tuning, Task 5 recovery and the production rollout.
---

# Digital twin timing validation and simulation cadence

**3 December 2026.** The digital twin now uses **320 ps** Gaussian timing
smearing per hit strip in STEP 4, down from the checked-in **500 ps**. The
simulation scheduler can enqueue a batch every **10 minutes**, down from one
hour. The first batch ran through STEP 4 and STEP FINAL published new files.

## Evidence from reconstructed data and simulation

At the common MINGO01 geometry of 90 / 100 / 230 mm plane gaps, the detector
comparison used 49 experimental and 11 simulated acquisitions. Timing metrics
standardized the four-plane sample over 23 common reconstructed zenith,
strip-orientation and charge cells. Intervals resampled whole acquisitions.

| Observable | Experimental | Simulation |
| --- | ---: | ---: |
| Plane timing scatter | 0.318 ns (0.312–0.324) | 0.503 ns (0.494–0.512) |
| Fractional slowness RMS relative to 1/c | 0.326 | 0.449 |
| Along-strip leave-one-plane-out position scatter | 30.6 mm | 19.9 mm |
| Across-strip leave-one-plane-out position scatter | 62.3 mm | 52.5 mm |
| Measured fiducial efficiency, P1/P2/P3/P4 | 43.6% / 53.3% / 60.4% / 42.8% | 20.3% / 40.5% / 40.0% / 23.9% |

The wider simulation efficiency scan used 57 acquisitions across five geometries.
Higher efficiency was associated with more four-plane fits. After adjustment
for charge and the available acquisition covariates, the relationship between
efficiency and plane timing scatter remained unresolved. Reconstructed
efficiency and the configured intrinsic RPC efficiency describe different
stages of the detector response.

In the expanded angular analysis, 57 corrected simulation acquisitions
contributed 144,835 truth-matched events and 49 experimental acquisitions
contributed 275,267 events. The matched across-minus-along strip timing
contrast was −0.004 ± 0.011, with variation between acquisitions. For 14,874
four-plane simulated events, the median per-file timing-gradient standard
deviation was 0.455, versus 0.454 predicted from calibrated plane-time
scatter. The benchmark cannot isolate intrinsic detector resolution.

## Timing change and validation

The STEP 4 setting applies a shared time displacement to both endpoints of
each individual strip, with separate draws for different hit strips. STEP 8
FEE jitter remains 30 ps per endpoint and STEP 10 TDC jitter remains 16 ps per
endpoint. The event-wide DAQ offset remains uniform over ±5 ns and cancels in
interplane differences.

The initial tuning estimate was 500 ps × 0.318 / 0.503 ≈ 316 ps. A controlled
test of 20,000 vertical tracks at the common geometry, with fixed strip
selection and known offsets removed, measured 0.502 ns plane scatter at the
old setting and 0.322 ns at the new setting. Fractional gradient RMS went from
0.479 to 0.307. This check bypassed charge selection and does not replace the
production comparison after full reconstruction. Historical configuration
archives and reused run names do not establish the per-file STEP 4 setting
on their own. Keep the 320 ps acquisitions identified by their actual
upstream lineage when comparing them to the historical cohort.

## Production rollout and Task 5

The 600-second enqueue gate retains the 20-file backlog guard, processing
lock and cron resource limits. At 07:53 UTC the scheduler admitted five rows
from snapshot `SIM-20261203T075300Z-159419145832`. The detail log confirmed new
STEP 4 outputs, and the final registry recorded `mi0009313000000.dat` through
`mi0009315000000.dat` between 07:55 and 07:57 UTC. Those first three
publications have other plane spacings. The batch also included a row at
90 / 100 / 230 mm. The matched production comparison remains pending.

Task 5 attempted to record acquisition exposure before initializing its
metadata dictionary. Initialization now precedes exposure recording.
Subsequent MINGO01 cron executions reached completion. The acquisition
exposure tests passed, as did 44 simulation configuration and geometry tests.

The reusable diagnostics and their invocation notes are under
`PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/SLOWNESS_VALIDATION/`.
Run the same standardized selection for the production comparison and
report timing scatter, slowness RMS and measured efficiency separately.
