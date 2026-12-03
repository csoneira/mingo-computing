---
title: Forensic audit resolution, R17–R37
description: Reconstruction, Stage 2 count and exposure integrity, and simulation provenance regressions.
---

# Forensic audit resolution, R17–R37

This iteration changed implementation and added small numerical regressions.
The STEP 4 detector timing configuration was left unchanged. No simulation or
reconstruction jobs were started for validation.

## Resolution and counterexamples

“Task 1” through “Task 5” below refer to the Stage 1 coincidence scripts.
“STEP FINAL” refers to the digital twin publisher. The focused tests are
`test_reconstruction_audit.py`, `test_stage2_accumulation.py` and
`test_step_final_publication.py`, alongside existing calibration and fit closure tests.

| ID | Status and modified code | Minimal counterexample and regression |
| --- | --- | --- |
| R17 | Corrected in Task 3 and `reconstruction_numerics.py`. Spatial reconstruction and plane timing use the same thresholded strip activity. | A positive strip below its threshold must affect neither position selection nor timing. A stronger, invalid infinite strip is inactive. |
| R18 | Corrected in Task 2 and `reconstruction_numerics.py`. Pair centroids solve a graph of offset differences with one gauge per connected component. | Edges A–C, B–C and B–D connect all four strips without a complete predefined itinerary. The synthetic fit recovers the known offsets and sign. |
| R19 | Corrected in Task 2 and `reconstruction_numerics.py`. The timing width uses Gaussian quantile scaling on the original finite sample. | Fitting an ordinary Gaussian to the middle 70% narrows a noiseless Gaussian quantile grid. The corrected estimate recovers 0.42 ns. |
| R20 | Corrected in Task 4 and `reconstruction_numerics.py`. The charge cut for the efficiency denominator uses the three reference planes. | Changing the tested plane charge from 0 to 1,000 leaves the denominator charge at 90. |
| R21 | Corrected in Task 4 and `reconstruction_numerics.py`. Stored slopes derive from the combined angular coordinates. | The slope conversion round-trips vertical, oblique and wrapped directions. Detached-only events no longer inherit TimTrack slopes. |
| R22 | Corrected in STEP FINAL. Reservoir samples sort in time order while moving their payloads and sidecar identities together. | Samples arrive in order 3, 1, 2 with a tied timestamp on 1 and 2. Publication keeps 1, 2, 3 and preserves their identities. The writer also rejects unordered offsets. |
| R23 | Corrected in Task 3 and `reconstruction_numerics.py`. Strip-position draws remain uniform and are keyed by acquisition, event and plane. | Reordering or subsetting events reproduces the same draws. Different acquisitions produce independent keys. |
| R24 | Corrected in Task 1. Front/back counters use the parsed canonical endpoint. | One `_ef_q` mismatch and one `_eb_q` mismatch populate different row masks and each increments its own counter. |
| R25 | Corrected in Task 2. Rank-deficient slewing fits return no model. | Two channels with identical charge coordinates have only one identifiable slope contrast. The rank-one test returns no correction. |
| R26 | Corrected in Task 4. Both angular efficiency center fields use `center_deg`; position centers use `center_mm`. | An azimuth bin center previously received a millimetre field name. The metadata test checks all four axis labels. |
| R27 | Corrected in `corrected_to_accumulated.py` and `stage2_accumulation.py`. The input adapter reads Task 5's canonical fields and accepted `tt_task5_post`. | A canonical accepted three-plane row with positive fourth-plane legacy charge stays three-plane. |
| R28 | Corrected in the Stage 2 input adapter and accumulator. Region assignment adds the station's historical signed north rotation to detector azimuth and wraps to ±180°. | A detector azimuth of 170° plus 30° becomes −160°. Tagged geographic inputs retain their orientation. |
| R29 | Corrected in the Stage 2 accumulator and configuration. Published rates retain count fluctuations. Explicit excluded UTC seconds remove both events and exposure. | A 100-event second survives. Excluding that second removes its counts and one second of coverage. |
| R30 | Corrected in `stage2_accumulation.py`. Inclusive recorded seconds become half-open intervals ending one second after the last timestamp. | Seconds 59 and 60 contribute one second to different minute bins. |
| R31 | Corrected in the accumulator, distributor and daily joiner. Per-file contributions survive distribution and overlapping products deduplicate by source. | Joining A+B and a newer B+C preserves A and C and uses B once with its newer count. |
| R32 | Corrected in the Stage 2 accumulator and reconstruction artifact metadata. The exposure grid exists independently of accepted events. | A zero-count exposed minute and an empty Task 5 Parquet with recorded bounds both produce zero-rate rows. |
| R33 | Corrected in the Stage 2 legacy topology fallback. A charge contributes a plane only if it is finite and positive. | NaN, infinity and negative legacy charges do not activate a plane. Invalid modern topology labels fail validation. |
| R34 | Corrected in Stage 2 accumulation and the daily joiner. Coverage is the union of clipped half-open intervals. | Two sources covering the same minute contribute 60 seconds of live time, not 120, and keep both sources' events. |
| R35 | Corrected for new products in digital-twin STEP 4 and STEP FINAL, Stage 1 Tasks 0–5, and comparison readers. | Both 500 ps and 320 ps inputs round-trip through the STEP FINAL parameter CSV and sidecar. A filtered-empty Task 5 product retains its Task 4 stamp and acquisition exposure. |
| R36 | Corrected in the timing-gradient and angular diagnostics. The truth covariance removes only the event-common time origin. | A pure slope error is invisible after fitting that same slope. Against generated times, the longitudinal residual survives exactly. |
| R37 | Corrected in Task 3 and the timing-gradient trace. Artifacts record effective masks and weighting, and both paths share the same aggregation. | A large time on a below-threshold strip has no effect; the same surviving hits give 2.0 ns with charge weights and 2.5 ns with arithmetic weights. |

## Validation and limitations

- The targeted test run passed **204 tests**, including reconstruction closure,
  Stage 2 transport, simulation configuration, and STEP FINAL restart.
- Four retained Task 5 Parquets from MINGO00 and MINGO01 passed a read-only
  Stage 2 check. Their accepted event totals were conserved and live time
  stayed at or below 60 seconds per minute. Routine production metadata also
  showed five newly published acquisitions with a direct 0.320 ns setting.
- Legacy aggregates without recoverable per-file contributions may require
  rebuilding from their original Task 5 files. The daily joiner flags
  unresolved inputs and leaves the existing daily output in place.
- Historical files without effective per-file simulation physics or embedded
  reconstruction stamps cannot be assigned those values reliably after the
  fact. Existing reports retain their original scope. The older acquisition
  time-span fallback remains available where explicit recorded bounds are
  absent. Exposure-only intervals require an input artifact or recorded
  exposure metadata.
- Disconnected timing-calibration components have independent gauges. Their
  relative time offsets remain unmeasured. The truth covariance eliminates
  only the event-common mode. Old Task 3 files without exact masks require an
  explicitly labelled diagnostic approximation.
