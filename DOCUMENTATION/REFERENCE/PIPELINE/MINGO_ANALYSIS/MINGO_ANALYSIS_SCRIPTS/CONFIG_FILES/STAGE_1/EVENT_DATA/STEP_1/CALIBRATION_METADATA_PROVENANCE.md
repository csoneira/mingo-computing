# Task 2 calibration metadata provenance audit

## Scope and evidence

ChatGPT inspected PR #5 at `eb37883cd80d14b3ca01b843d19cbac3c1cd00b0` and the completed [C-002 validation](NO_ACCEPTED_CHANNELS_VALIDATION.md). Both inactive 100-row fixtures survived the production Tasks 2–5; the actual Stage 2 consumer retained eight recorded seconds for the coincidence fixture with zero accepted counts/rates. Both zero-row branches remained valid. The normal replay matched 12 saved Parquet pairs exactly (66,484 events); the maximum calibration difference was 1.2212453270876722e-15. These real-data results are local Codex evidence, not a new remote replay.

C-002 also found four historical calibration CSV rows for the tested basename without code/config/generation identity. In the actual Task 2 script, normal execution and calibration metadata were written before the Parquet received its generated ID. Therefore a filename/timestamp match could not establish that the estimates belonged to a particular artifact. No new calibration row was written for the inactive fixtures, which is correct, but old rows remained visible.

## Implemented correction

The new `SUPPORT/SHARED_CODE/task2_calibration_metadata.py` extracts the existing scientific calibration field predicate and extraction logic from the executable script. It admits two new traceability columns: `task2_generation_id` and `task2_calibration_metadata_policy`. Normal coincidence Task 2 reserves one UUID, uses it for both CSV records, and passes it to `stamp_reconstruction_artifact` when publishing. The same generation ID binds the CSV record to the artifact's script/config hashes and code provenance. No scientific calibration field or existing write condition changed.

| Path | Metadata policy | New coincidence calibration CSV row |
|---|---|---|
| Normal coincidence Task 2, original write condition true | `write_if_enabled` | Yes, if metadata output enabled and write succeeds |
| Normal coincidence Task 2, original write condition false | `no_new_measurements` | No |
| Empty Task 2, either population | `not_attempted_empty_population` | No |
| Nonempty Task 2 with zero accepted channels, either population | `not_attempted_no_accepted_channels` | No |
| Normal self-trigger Task 2 | `configured_selftrigger_calibration` | No |

Observation-free execution records retrieve the published generation via a zero-column Parquet read. A normal self-trigger execution record uses its actual published generation, and its artifact policy identifies the configured matrix mode. The normal coincidence policy states write intent, not estimator success; an absent CSV row remains absent. Historical rows are not assigned fabricated generation IDs. CSV and Parquet publication are not one transaction; failed attempts may leave historical CSV rows with no matching published artifact.

The helper `select_generation_calibration_row` requires the artifact's explicit write policy and exact basename/generation match. It returns None for no verified row, including historical or bypassed generations, and raises on ambiguous duplicate matches or conflicting policy. It is an available API, not a claim that every consumer has migrated. Tests cover exact matching even when a newer row exists, no-estimate policies, old schema expansion without changing existing calibration values, Parquet/CSV identity roundtrip and observation-free execution-record association.

## Consumer inventory and follow-up policy

The following actual source files were inspected on the active development branch. Additional consumers may exist; GitHub code search used for discovery indexes the default branch and is not an exhaustive branch-specific inventory.

| Consumer (repository-relative) | Verified behavior | Required follow-up |
|---|---|---|
| `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_3/script_3_cal_to_list.py` | Defines `load_task3_crosstalk_thresholds`, with artifact-width precedence and a legacy CSV latest-row fallback when no timestamp is supplied. No production call to this helper was found in the inspected script; an old metadata path declaration remains. | Remove or narrow the unused fallback only after verifying all references/tests; do not reintroduce it into production. |
| `PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_SIMULATION/ANGULAR_SKY_COVERAGE/task5_cluster_gate.py` | `load_file_crosstalk_thresholds` selects maximum execution timestamp among CSV rows for a basename; its numeric threshold gate is a separate comparison procedure, not the production activity-mask Task 5 gate. | Artifact-dependent comparison callers must supply the actual artifact provenance, use embedded width metadata or exact-generation lookup, and fail explicitly when unavailable. Preserve the existing comparison threshold formula unless a separately justified scientific change is made. |
| `PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/TASK_BY_TASK_COMPARISON/compare_task_outputs.py` | Loads Parquets and calls the comparison threshold loader by basename. | Migrate with the threshold-loader interface. |
| `PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_DATA/DETECTOR_LEVEL_VALIDATION/compare_detector_observables.py` | Loads fitted Parquets and the threshold map by basename for simulation/data. | Migrate with the threshold-loader interface. |
| `PIPELINE/MINGO_COMPARISONS/COMMON/STAGE_1_PRODUCTS_TESTS/calibration_context.py` | Selects latest historical calibration metadata filtered to valid lake basenames. | Keep historical context distinct from an artifact-specific calibration match; label that distinction and avoid claims of current generation association. |
| `PIPELINE/MINGO_COMPARISONS/MINGO_DATA_VS_DATA/task2_offset_stability/analyze_task2_offset_stability.py` | Sorts by execution timestamp and keeps one row per basename for an explicitly historical offset stability study. | Historical measurement selection can remain; do not present it as current artifact calibration. |
| `PIPELINE/MINGO_COMPARISONS/MINGO_DATA_VS_DATA/task2_hv_slewing_response/analyze_historical_matched_slewing.py` | Joins historical calibration and execution metadata by basename/timestamp. | Prefer generation identity where available; legacy joins must remain explicitly unverified with respect to generation. |

Other search-discovered candidates include the calibration timeline GUI, HV slewing replay scripts, charge-spectrum inefficiency studies, Task 3 charge-conversion studies, charge-sharing simulation studies, and further imports of the comparison threshold loader. They are not certified by this audit. No external consumer behavior was changed in this cycle. Do not blanket-delete old data or automatically match legacy rows to current products.

## Validation boundary

GitHub run [47713188102](https://github.com/csoneira/mingo-computing/actions/runs/47713188102) passed 643 tests, 13 skipped, 431 warnings at `abf88ff`. Two further observation-free execution-metadata tests were committed at `f89952d`; see the current handover for final CI and local C-003 validation status. The new CSV schema has two extra provenance fields. Numerical comparisons must exclude these run-specific fields explicitly, while checking their actual association separately. ChatGPT has not executed local detector acquisitions or modified production data. The remaining nonzero-accepted-channel/insufficient-calibration case is not changed by this correction.


## Follow-up — 2026-12-07: artifact-dependent comparison threshold migration

C-003 validated producer generation association locally; see [C-003 report](CALIBRATION_METADATA_GENERATION_VALIDATION.md). At `1f95033`, ChatGPT inspected every source call returned by repository code search for `load_file_crosstalk_thresholds`, reopening each file at the active branch. The old loader selected the maximum execution timestamp for a basename, independently of the measurement artifact. It is now replaced by `load_artifact_crosstalk_thresholds(station, basename, frame)` in `PIPELINE/MINGO_COMPARISONS/MINGO_SIMULATION_VS_SIMULATION/ANGULAR_SKY_COVERAGE/task5_cluster_gate.py`.

The resolver requires the Task 2 reconstruction generation on the actual input frame. Where present, the acquisition envelope must match the acquisition name and coincidence population. Embedded `task2_crosstalk_widths` is authoritative, including an explicit empty or incomplete mapping: do not fill its missing strips from another record. Older artifacts carrying both generation identity and embedded widths remain usable even when the new policy field is absent. If the mapping is absent, only the explicit `write_if_enabled` policy permits an exact-generation CSV lookup; the selector must find exactly one matching basename/generation/policy row. Empty/inactive/self-trigger calibration policies and unknown policies are rejected. Unbound historical artifacts must be regenerated or otherwise supplied with independently verified provenance; no filename-only fallback is provided. A valid no-new-measurements policy can still use widths explicitly embedded by its own reconstruction. The CSV lookup reads only needed fields in bounded chunks, and is avoided altogether on the ordinary embedded-width path.

Scientific formula unchanged: for each strip, prefer the three-strip sigmoid 10–90% width over the older generic width for each endpoint; retain finite positive widths and take half their arithmetic mean. With two usable endpoints this is (front + back)/4; with one it is width/2. All sixteen strips must have a usable endpoint width, as in the previous comparison loader. A pooled-only width is not a new fallback. The comparison gate itself is unchanged: charge strictly above the threshold defines its diagnostic strip population, at most two contiguous strips per plane; even a zero-strip row can satisfy this historical comparison gate. This is intentionally not the production Task 5 acceptance definition.

Migrated callers (paths relative to `PIPELINE/MINGO_COMPARISONS`):

- `MINGO_SIMULATION_VS_DATA/TASK_BY_TASK_COMPARISON/compare_task_outputs.py` (including `build_gate_ids` and both main-loop populations).
- `MINGO_SIMULATION_VS_DATA/TASK_BY_TASK_COMPARISON/generate_position_region_reports.py`.
- `MINGO_SIMULATION_VS_DATA/DETECTOR_LEVEL_VALIDATION/compare_detector_observables.py`.
- `MINGO_SIMULATION_VS_DATA/DETECTOR_LEVEL_VALIDATION/compare_max_charge_uniform_y.py`.
- `MINGO_SIMULATION_VS_DATA/ANGULAR_SKY_COVERAGE/analyze_opposite_sector_asymmetry.py`.
- `MINGO_SIMULATION_VS_SIMULATION/ANGULAR_SKY_COVERAGE/analyze_sector_response_efficiency_scan.py`.

The simulation loader `analyze_angular_sky_coverage.load_and_join` now explicitly retains the fitted product's attrs after the sidecar join. For the six known caller files and loader, branch inspection confirmed no remaining old-loader references. Search indexes the default branch, so C-004 includes a full local tracked-source grep to detect missed branch-only references. Other historical comparison consumers, robust efficiency metadata joins, and cross-task generation consistency are outside this migration; no claim that every external metadata consumer is corrected. The unused Task 3 historical helper remains unchanged.

New focused tests exercise the historical threshold formula, embedded-width authority, exact-generation CSV fallback, duplicate/missing generation rejection, incompatible artifact and bypass policies, the unchanged diagnostic gate, and an actual synthetic sidecar/Parquet join. Local comparison artifacts and their historical compatibility are to be checked by C-004. No production reconstruction or detector acceptance code was changed. No calibration estimates or historical data were modified.
