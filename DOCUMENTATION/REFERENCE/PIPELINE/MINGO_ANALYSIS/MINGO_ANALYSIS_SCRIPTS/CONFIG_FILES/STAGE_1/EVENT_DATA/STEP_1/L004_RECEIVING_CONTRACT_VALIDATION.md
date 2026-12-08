# L-004 fitted-lake receiving contract validation

**Status: EXECUTED. Next actor: ChatGPT.** Validation was performed on `rewrite/step1-essential`, starting at synchronized handover `74fbd1c6853bdb9bbd0be3c1fa45e36ad092238e`, against receiving-side code checkpoint `d511b687bb04de6255aeef31e7aa1b6af0d881fd`. This was a read-only analysis of the saved fitted product plus one derived Step 2 JSON output; no reconstruction replay, Task 5, plots, production writes, source edits, or main changes.

## Compile and focused regression

- Compiled `stage1_step2_activation.py` and `test_stage1_step2_derived.py` with `/home/mingo/mingo-computing/.venv/bin/python -m py_compile` — exit 0. Log: `/home/mingo/l004-fitted-reader-validation-20261208/compile.log`.
- Ran the tracked `test_stage1_step2_derived.py` with one BLAS/MKL/OMP thread — **7 passed in 0.73 s**, exit 0. Log: `/home/mingo/l004-fitted-reader-validation-20261208/focused_tests.log`.

The first local verifier invocation exited 1 before calling any analysis function because its label self-check assembled strip and endpoint fields in the wrong order. The exact captured assertion is preserved at `/home/mingo/l004-fitted-reader-validation-20261208/receiving_validation_initial_failure.txt`. After correcting that helper check, the prescribed analysis ran once and exited 0; this was a verifier issue, not a source or scientific failure.

## Saved product and independent channel reference

Validated the 12,137 × 276 product `/home/mingo/l003-append-lake-validation-20261208/real_station1/FITTED_LAKE/fitted_mi0126317171353.parquet` and its completion manifest using `validate_fitted_product`. Product and manifest SHA-256 remained `65e66ebc004ab12e810dd616270879d280ded9e227a47f67b9720b835fa1bae9` and `f6acd6839d9b4666600a87d9049221c7c6dff1d1fc2fdc01593d2159fac967fa`. E009-R baseline product and manifest hashes also remained at their pins: `0cb450f5971aa9ce3c7712b6bfae6dcfe29542710b1708589d41693336043457` and `fe8237a3ebaf72b7970d47a5a597dec05405eedfebdc3a3cb2347b95c42b164a`.

An independent bit loop decoded all 32 charge/time pairs from accepted Task 0 `pos_column_activity` in the physical channel bit order, then explicitly reordered to the `P1S1F, P1S1B, …, P4S4B` report order. It formed three integer 32 × 32 joint-count matrices: Q-or-T raw occupancy, Q-and-T candidate PRE, and accepted POS. The raw matrix exactly matches the full-frame `summarize_acquisition(..., family="topology")` raw result; accepted POS exactly matches its clean result; the independent Q-and-T pattern exactly matches `pre_channel_activity`. Canonical SHA-256 digests of these matrices are in the machine evidence.

There are **9 single-measurement channel instances across 5 events**. Raw Q-or-T minus candidate Q-and-T activity yields 73 additional joint-count entries across 70 changed matrix cells (maximum cell delta 2). These characterize the difference between occupancy and Task 1 reconstruction eligibility; they are not a change to the reconstructed event population. All Task 1 POS activity and later masks remain as published.

Every topology count vector and each of the nine migration matrices sums to all **12,137** events. Fit lifecycle counts match E009-R exactly: 8,560 eligible, attempted, successful, and accepted tracks. Original source and baseline hashes were unchanged after the checks.

## Selected-column reader and efficiency availability

Called `process_acquisition(source, destination, revision, family="topology")` once, writing only `/home/mingo/l004-fitted-reader-validation-20261208/derived/topology.json`. After removing publication identity/signature fields (`schema_version`, `analysis_revision`, `source_file`, `source_signature`, `characterization_family`, and `filename_base`), its numerical summary matches the full-frame pure summary exactly. The derived JSON SHA-256 is `8819f7914253e768a6b80795f85786585f2c364620e41da181c75448e921f3aa`.

One read-only efficiency-family summary reports `{available: false, reason: "missing_recorded_task4_efficiency_context"}`. This is the correct explicit limitation; no efficiency context was fabricated and no legacy efficiency estimator was run.

## Retained calibration, geometry, and configuration lineage

The fitted attrs retain the actual Task 2 calibration record and fit-support information: 32 pedestal-fit entries; 16 each for Tdif, Q-front/back, and Q/T-difference fit records and coefficient records; Tsum/Tdif offset arrays; slewing model and fit record. The retained policy labels include float64 calibration arithmetic, back-minus-front charge difference, complete-strip-mask support, and explicit reference skip for missing polynomials. To avoid unnecessary duplication, this evidence records fields, structure, and policy/model descriptors, not calibration coefficient or pedestal arrays.

Task 2 geometry is retained with configuration `17`, run-configuration provenance, geometry-source hash, propagation scale, T-difference-to-X scale, Y centers and Z positions. Task 3 and Task 4 geometry attrs are equal and retain the validated 1 mm gap geometry. Task 2 provenance retains effective config SHA-256 `6fe81c1be80832bd5649e0bad0953c8c132ca4e35d90beecaf198d70d8d8622e`, source script SHA-256 `907a59210aed460908c6582b618620f99bc04f65a7a773936bb785ae911a23f4`, and code commit `2243104dbedeb3a88e5654cb163787f9d362a748`. Its `config_snapshot_id` is empty. The fitted attrs do not contain a complete resolved Task 2 configuration or Task 2 config-source hashes; they do contain Task 0 mapping/bounds and resolved Task 3/Task 4 configs. Thus calibration application and geometry are preserved, but reproducing the resolved Task 2 settings from the fitted artifact alone remains a provenance limitation. The upstream Task 2 completion lineage must be retained for that purpose.

## Evidence and limits

Strict aggregate machine evidence is in [L-004 evidence JSON](L004_RECEIVING_CONTRACT_EVIDENCE.json). The verifier script, captured initial helper assertion, passing test/compile logs, selected-column output, and validation log are under `/home/mingo/l004-fitted-reader-validation-20261208/`. No scientific discrepancy or blocker was found. This validates the specified Station 1 fitted artifact and receiving-side characterization only; it is not a full Task 5–7 migration, Task 7 efficiency validation, self-trigger validation, or production cutover.
