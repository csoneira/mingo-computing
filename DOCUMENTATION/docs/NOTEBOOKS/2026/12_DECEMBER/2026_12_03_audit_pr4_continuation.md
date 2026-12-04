---
title: PR 4 continuation and scientific audit register
---

# PR 4 continuation and scientific audit register

The isolated audit checkout started at `be96221e1d3b523525a017a5f8ca36aa3a6b1de1`,
which contains local main `8a1414c` and all 17 commits from PR #4. The
historical CI result was independently reproduced with 542 tests passed,
13 skipped and 284 warnings. The skips require local inference dictionary
and dataset CSVs. The recovery manifest dry run completed without writing
or installing anything. The production checkout was untouched.

## Resolved defects and decisions

| ID | Evidence and correction | Regression |
| --- | --- | --- |
| F1 | `estimate_parameters.py::_prepare_efficiency_vector_group_payloads` passed Task 4's Wilson interval half-width into distances and embeddings that treated it as a standard deviation. New weights use the conditional binomial plug-in variance from each bin's measured trial count. The existing numerical floor remains. If either cohort has finite bins without valid counts, that plane/axis group uses equal weights for both cohorts. | Two bins at 50% with counts 4 and 100 use standard deviations 0.25 and 0.05, regardless of the interval field. Removing the denominator from one cohort disables weighting on both sides. |
| F2 | `DEFINITIVE_METHOD/step_0_load_inputs.py::_add_trigger_ratio_efficiencies` accepted a negative missing-plane rate or an infinite rate. For example, 4 divided by 4−1 gave 1.333. The ratio now requires finite nonnegative rates and a finite positive denominator. | Zero successes still yield zero; all successes yield one; negative, infinite or all-zero inputs leave the ratio missing. |
| B1 | `stage2_accumulation.py::accumulate` merged accepted events after classification by fitted topology, without recording the acquisition populations. Each acquisition/minute contribution now carries counts by acquisition code and output region, including unknown. | A same-second mixture of coincidence, self-trigger and unknown events retains all events and separately accounts for each code. The published inclusive rates and exposure rules stay as configured. |

Task 4 efficiency is a diagnostic conditional on the reconstructed pool
and its reference-plane selection. This round preserves the estimator and
its Wilson confidence limits. Conditional binomial weights in F1 are a
diagonal sampling approximation for the comparative inference features.
They do not model covariance between planes or the X/Y/zenith projections
of the same tracks, or calibration uncertainty.

## Open scientific and production audit

| Priority | Source and conclusion | Remaining work |
| --- | --- | --- |
| A · Exposure | Task 0 stamps an acquisition-level timestamp span before splitting event types. `step1_shared.py::acquisition_exposure_intervals` validates/coalesces recorded inclusive seconds. Stage 2 transports coverage independently of accepted events and unions overlaps, with midnight splitting and authoritative replacement handled in distribution and the daily join. The provenance flag identifies this as recorded coverage rather than measured live time. | Within-acquisition periods without recorded events and DAQ interruptions can be indistinguishable from normal gaps at this timestamp resolution. Subsecond dead time and physical live time need DAQ counters or validated acquisition-state logs. Do not assign mode-specific live time from the mixed file span. |
| B · Acquisition populations | Task 0 records code 1 coincidence and code 2 self-trigger in separate products. The coincidence rate in Task 0 is normalized by full recorded file coverage. Stage 2's topology grouping alone does not distinguish sampling mode. The new per-acquisition transport preserves the observed mode without filtering the population. | The intended combined physics-rate policy and relative trigger sampling probabilities remain unresolved. Daily public rates retain the configured inclusive grouping; per-mode numerators are available in the accumulation/distribution transport. There are no independent mode exposures. |
| C · Event identity | Tasks 1–5 validate acquisition event IDs. Stage 2 daily aggregation resolves per-acquisition versions and unions overlapping recorded intervals. Sharing a timestamp does not make events duplicates. | Different filenames can still represent the same raw acquisition or partially repeated detector records. Detector event keys or verified raw-content fingerprints are needed before cross-file deduplication. No historical acquisitions were deleted. |
| D · Generations | PR #4 guards self-trigger input generations and embeds calibration identity. Stage 2 authoritative coverage can replace/retract newer inputs within the documented R47 transport contract. | Historical aggregates without exact transport may need rebuilding. No blanket end-to-end invalidation from every calibration/configuration change or all-writer transaction guarantee was established. |
| E · Geometry/calibration | PR #4 validates geometry and associates Task 3 crosstalk widths with Task 2 generations. The timing graph rejects unidentifiable systems and rank loss. `input_file_config.py` retains nearest-valid-geometry selection where applicable. | Maximum calibration age, acquisitions crossing a configuration epoch, partial strip/plane operation and missing crosstalk policy require detector operating evidence. The existing zero-threshold fallback and geometry-age policy were left unchanged. Covariance propagation remains open. |
| F · Downstream science | `task5_topology_gates_mingo02_20261102/fiducial_efficiency_real_vs_simulation.py::analyze_one` reads postprocessed Parquets, predicts the target crossing with the three reference planes, and applies reference-only gates and fiducial/zenith cuts. Target response supplies the numerator. The script publishes binomial counts and Wilson limits. `DEFINITIVE_METHOD/step_0_load_inputs.py` reads configurable observed-efficiency coordinates and emits a separately named post-Task 5 trigger-ratio observable. | A configured LUT can still use Task 4 diagnostic efficiency columns as features. They must be identified as proxy coordinates, not reported as physical efficiency. Task 5 selection still conditions the fiducial sample. Neither the fiducial intervals nor the post-Task 5 rate ratio establish the covariance, trigger-selection correction or systematic uncertainty needed for definitive flux inference. |
| G · Validation | Same-input replay on two existing MINGO01 Task 5 Parquets, through the Stage 2 adapter and accumulator only. Main and audit each retained 15,019 events, 5,781 recorded seconds, 98 bins and identical numerical CSV content. The new transport reported all 15,019 as coincidence. | This was not a raw-to-inference replay. One local run measured 1.47/1.50 s and 1,078,616/1,114,432 KiB peak RSS on main/audit, including interpreter and Parquet loading. Serialized CSV size was 22,517/27,856 bytes. These measurements describe this small replay, not production throughput. Full inference needs compatible dictionary/dataset inputs and exposure certification needs DAQ records. |


## Online continuation: Stage 2 integrity

- **G1 (event conservation):** accepted rows with missing timestamps, source identity or output classification previously disappeared during dropna/groupby. Accumulation now rejects those malformed inputs before exclusion or aggregation. Intentional upstream physics cuts and configured time exclusions remain unchanged.
- **G2 (replacement ordering):** same-second executions could silently select conflicting contributions by filename order, including a header-only authoritative replacement tied with a nonempty snapshot. Equal execution-date contributions must now agree; authoritative snapshots include the entire declared day, including empty replacements. Identical repetitions remain idempotent. New accumulation headers retain microseconds using the historical local-clock convention, not a new timezone assumption. Existing ambiguous histories require explicit rebuilding; clock synchronization and cross-host timezone policy remain external requirements.
- Regression tests cover missing keys, conflicting equal-date contributions, identical repetitions, tied authoritative empty replacements and strictly newer empty replacements. CI must validate the complete suite.
- Scope: no changes to Task 4 diagnostics, configured inclusive rates, physical live-time model, calibration policy or historical acquisition files. Full generation-aware queue invalidation and cross-file physical duplicate detection remain unresolved.

- **G3 (legacy normalization):** the legacy daily join inferred missing counts as rate times 60 even when its inferred or supplied exposure was shorter, then divided by the shorter exposure. For a supplied rate of 2 Hz and 30 seconds this yielded 4 Hz. Inferred transport counts now use the same exposure as normalization, preserving the original rate. They remain estimates, not measured event counts. Malformed timestamps in legacy inputs now fail closed rather than silently deleting rows.
- **G4 (distribution):** validate all declared coverage dates and source-name lists before publishing any split; malformed later days previously left a partial publication. The distributor now returns a nonzero exit status if any input fails. This is prevalidation and error reporting, not a multi-file transaction or a concurrent-writer guarantee.

- **G5 (historical recovery):** a newer complete authoritative snapshot now resolves older tied authoritative conflicts, without deleting archived inputs. Exact transport cannot silently replace newer or unordered indivisible legacy rates in the same bin. A provably older legacy result can be superseded. These safeguards do not establish end-to-end automatic upstream generation invalidation.
