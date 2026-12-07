# Task 2 calibration support audit and explicit skip mode

**Date:** 2026-12-07  
**Starting checkpoint:** `f785b1e054af9f24137d8d9efef2553296393d07`  
**Substantive implementation/test checkpoint:** `2c67fa1c0776bbf142455e6f733cf1922f6dc65e`

## Previous validation: C-004

[The completed C-004 report](COMPARISON_CROSSTALK_GENERATION_VALIDATION.md) records 654 passed, 13 skipped, 441 warnings locally, successful CI and all eight changed comparison files compiling. No removed loader references remain. The actual Station 1 artifacts lack usable endpoint crosstalk widths for P1s1, P3s4 and P4s2. Both embedded and exact-generation paths correctly reject the incomplete map. No real threshold/mask equivalence is available for that sample, and no fitted simulation product was available for an actual truth-sidecar join. The synthetic complete-width tests passed. This is a measurement-support limitation, not permission to invent missing widths or borrow another generation. No further comparison-gate changes are made here.

## Verified mode defect

The checked-in Task 2 YAML documents three modes: null (skip), file (load), make (compute). The old _resolve_station_mode converted explicit None to make, both for a scalar null and a null entry of a station list. A station beyond the end of a short list also defaults to make, but that is a distinct documented default. Consequently a user explicitly disabling calibration could unintentionally invoke an estimator, with a different analysis_mode and potentially different reconstruction.

The new shared module `SUPPORT/SHARED_CODE/task2_calibration_support.py` preserves explicit None, defaults an absent list entry to make, and validates selected modes. The main script imports this function instead of defining a duplicate. Checked-in [make] settings and station fallback to make are unchanged. An explicit quoted string "null" is not YAML null and now gives an early configuration error.

## Verified global support defect and policy

The previous script rejected an empty calibration subsample after exact topology or raw T_sum selection, regardless of which calibrations were configured. These selections operate on a private copy and are not production acceptance cuts.

The narrow policy implemented in this cycle:

| Recorded/accepted population and main sample | Action |
|---|---|
| Zero recorded rows, valid recorded coverage | Existing validated typed empty path, unchanged |
| Recorded rows, zero authoritative accepted channels | Existing validated inactive path, unchanged |
| Accepted channels, nonempty main sample | Existing ordinary pipeline; new support metadata does not certify per-strip fits |
| Accepted channels, empty main sample, all five modes explicitly null and slewing stage plus both switches off | Continue ordinary explicitly uncalibrated reconstruction without fitting/applying unavailable calibration; preserve every row and normal production strip selection |
| Accepted channels, empty main sample, make or file mode, or active slewing configuration | Raise a typed insufficient-support exception, preserve input and do not publish a new successful artifact |

The latter restriction is deliberate. A file-mode calibration can theoretically be independent of current main sample statistics, but the imported QA table and all associated estimator/diagnostic dependencies must be validated before enabling that path. No automatic make-to-file/null fallback is authorized.

The support assessor raises InsufficientCalibrationSample (RuntimeError subtype) with input and accepted-channel row counts, topology and raw T_sum counts, explicit stage of exhaustion, resolved modes and slewing switches. If the topology fails, raw_tsum_rows is None because the subsequent selection was not reached. For successful ordinary reconstruction, the structured support dictionary is embedded under task2_main_calibration_sample in the output artifact; six scalar support fields are added to execution metadata. New support status nonempty_main_sample means only that global selection found rows. Status empty_explicitly_disabled means the existing explicit skip configuration permitted the empty temporary population. The working event dataframe is not replaced by the calibration selection. The new path uses the normal production strip filtering, not the zero-accepted-channel bypass.

## Remaining estimator-specific concerns (not changed)

- The charge pedestal policy uses the configured same-end historical three-strip center median, otherwise the median of successful direct current-acquisition three-strip centers. It does not supply missing timing or charge-correction constants or missing crosstalk widths.
- The raw Tdif estimator returns NaN with status empty when there are no valid paired endpoint times. The existing sanitize_tdiff_offsets_matrix replaces nonfinite offsets with zero and prints a warning. A zero offset is physically distinct from unavailable calibration. It also affects file mode if an imported value is missing. This legacy policy requires explicit per-strip support/provenance auditing and a scientific decision; no change in this cycle.
- The T_sum validator requires a finite 4x4 offset matrix, and make mode additionally requires a connected timing graph. Do not remove those checks or use arbitrary zero offsets for a disconnected component.
- Imported file modes currently read a QA calibration CSV and use get_reprocessing_value, which selects the first DataFrame row. Finite, correctly shaped values and source applicability must be verified before supporting sample-free file mode; a missing scalar returns None, not a measured zero. Qdif coefficient convention remains explicit. No arbitrary historical fallback is introduced.
- Global sample nonemptiness does not ensure support for every strip or every later estimator-specific fit mask. Detailed per-estimator policies remain a subsequent scientific task.

## Implementation and verification

- `ab8b5e8`: shared mode resolver, support assessor and structured failure.
- `bc20ff2`: Task 2 integration, explicit mode map, main support metadata and conditional empty-sample guard.
- `2c67fa1`: 28 focused tests, including station-indexed null, absent station defaults, invalid modes, empty sample policy, each requested make/file mode, slewing switches, distinct T_sum failure, count invariants and typed empty temporary sample without changing input rows.
- GitHub [run 47771071614](https://github.com/csoneira/mingo-computing/actions/runs/47771071614): **682 passed, 13 skipped, 441 warnings, zero failed**, success (28.80 s).

No calibration coefficient, threshold, activity-mask rule, production configuration or production data was changed. The explicit-null behavior is an intentional correction to the documented configuration contract. Main-sample metadata is additive. ChatGPT has not executed the local pipeline; C-005 validates the new explicit skip path and ordinary numerical equivalence. If an empty temporary sample triggers a later diagnostic assumption, record the exact failure rather than changing the science or suppressing all diagnostics. The general active-channel/insufficient-calibration production case remains unresolved for required estimators and imported tables.


## C-005 follow-up: actual deferred timing materialization (2026-12-07)

The [entry-point validation](TASK2_CALIBRATION_SUPPORT_VALIDATION.md) establishes that normal make-mode output is exactly unchanged and the two required-estimator empty-sample controls fail at the intended boundaries. However, each of the three all-null configurations failed at the final calibrated strip gate because timing _cal columns were missing, even with a nonempty main sample. The problem is the two conditional deferred timing materialization blocks in script_2_clean_to_cal.py, not the final strip gate.

Correction at `bd8d1e7`: for an enabled timing stage with explicit null mode, materialize its 16 output columns by copying the corresponding measured working-population strip semisum or semidifference directly, preserving index, dtype, nonfinite values and sign. Do not invoke the application mask or read an offset matrix in that branch. No estimation, fitted zero, imputation, threshold change, or bypass is authorized. The _cal suffix is the established processing-stage schema, not evidence that a correction was applied; resolved mode and the existing T_sum validity metadata distinguish this case. Normal make/file and previously stage-disabled paths retain their existing code verbatim. Ordinary strip acceptance still operates on all four observables and may reject uncorrected measurements. Do not claim null-mode physical equivalence to calibrated data.

Test checkpoint `cd3fac8` exercises the actual deferred entry-point block for all four T_sum/T_dif apply/skip combinations with ordered nontrivial indices, float32 measurements, a nonfinite observation and no matrix supplied for skipped stages. It checks the complete timing schema, correction signs, mask calls, unchanged input and existing final gate decisions. It is an entry-point-block regression, not a full pipeline replay. C-006 is the bounded actual replay; see root CONTINUATION.md. No acquisition data were accessed or production settings changed by ChatGPT.
