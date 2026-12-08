# L-002 direct fitted-lake validation

**Status: EXECUTED. Next actor: ChatGPT.** This is a validation-only replay of essential Task 4's experimental `--scratch-lake-root` publication path on the `rewrite/step1-essential` branch. No source, test, scientific configuration, production data, or main-branch changes were made.

## Execution

- Starting synchronized revision: `c452acd6dd48595f4ef32606da9d1e621d70813e` (`rewrite/step1-essential`, equal to origin at start). The implementation checkpoint `78a1540517e17199e305a8c37e0b079eb48e6ed6` is an ancestor. Worktree was clean; fast-forward fetch/merge reported already up to date.
- Compile: `/home/mingo/mingo-computing/.venv/bin/python -m py_compile PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_4/script_4_list_to_fit.py tests/test_essential_task4.py` — exit 0. Log: `/home/mingo/l002-direct-lake-validation-20261208/compile.log`.
- Focused tests (one thread): `/home/mingo/mingo-computing/.venv/bin/python -m pytest -q tests/test_essential_task4.py tests/test_essential_fitted_lake.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_4/tests/test_task4_fit_closure.py` with `OPENBLAS_NUM_THREADS=1 BLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1` — **35 passed in 3.68 s**, exit 0. Log: `/home/mingo/l002-direct-lake-validation-20261208/focused_tests.log`.
- Input provenance and pinned hashes verified before replay: Task 3 listed Parquet `/home/mingo/e008-task3-essential-20261208/output/listed_mi0126317171353.parquet`, SHA-256 `0d00e0471030874a15c8087a7b017323df70cd87aa800a37b5c0a0110b192bb1`; Task 3 `complete.json`, SHA-256 `9e7957a582ed2ef11bdde9361a4dde469240091dd6314a017694ea8a1f05774a`. E009-R baseline fitted Parquet `/home/mingo/e009-task4-essential-20261208/output/fitted_mi0126317171353.parquet`, SHA-256 `0cb450f5971aa9ce3c7712b6bfae6dcfe29542710b1708589d41693336043457`; baseline `complete.json`, SHA-256 `fe8237a3ebaf72b7970d47a5a597dec05405eedfebdc3a3cb2347b95c42b164a`.
- The one authorized Task 4 replay exited 0. Exact argv and environment are preserved in [machine evidence](L002_DIRECT_FITTED_LAKE_EVIDENCE.json); stdout log: `/home/mingo/l002-direct-lake-validation-20261208/task4_replay.log`. It published 12,137 events to the fresh external scratch lake.
- Product validation using the existing `validate_fitted_product` and `pandas.testing.assert_frame_equal(check_exact=True)` exited 0; log: `/home/mingo/l002-direct-lake-validation-20261208/product_validation.log`.

## Results

The candidate `/home/mingo/l002-direct-lake-validation-20261208/lake/FITTED_LAKE/fitted_mi0126317171353.parquet` and E009-R baseline decode to identical `(12137, 276)` tables: exact values, columns/order, dtypes and index. Inherited Task 0–3 provenance and reconstruction attributes are equal. Task 4 effective configuration and geometry are equal. The only expected provenance difference is the new Task 4 run identity/source execution stamp: upstream generation `d3ef055297df48d6998797a387116b3a`, candidate Task 4 generation `0e15f0fab9f14e3b912df1a8c5893a4e`.

Event/track acceptance therefore matches exactly: `track_fit_accepted` is true for 8,560 of 12,137 events, and nonzero POS event activity occurs for 12,055. The full POS plane-activity population is recorded in the machine evidence. The manifest binds the candidate to the actual listed input path and the same upstream generation. No `.task4-staging-*` directory remains after successful publication. The output directory contains only the Parquet product and its completion manifest.

Candidate Parquet SHA-256: `65e66ebc004ab12e810dd616270879d280ded9e227a47f67b9720b835fa1bae9` (7,104,735 bytes). Candidate manifest SHA-256: `f6acd6839d9b4666600a87d9049221c7c6dff1d1fc2fdc01593d2159fac967fa` (3,105 bytes). Task 4 entry point SHA-256: `c2d13b0de60151c787b3f4e38fd62e23f40c7b3c43d36089b94ed03edddcd41f`. Effective Task 4 parameter, filter, and YAML configuration hashes: `4cec19376b27b24b3258b3c311477c59e4d0a78b0cbae531bd5995af82d628e7`, `f076e5c8f1eb564ebe9e9e36d7f36ed6f369b7cd23cbf0551decfa077834ff52`, and `6ad20c3e0a4b2c669a4b02562549711c2e50ec7f476993c6623f5cc396839adc`.

## Limits

This establishes exact single-acquisition numerical parity and successful isolated scratch publication for the tested Task 4 code/config/input. It does not validate multi-acquisition append behavior, production migration, other acquisitions/stations, Task 5 orchestration, or deployment readiness. No scientific discrepancy or technical blocker was observed. Scratch outputs and logs remain outside Git under `/home/mingo/l002-direct-lake-validation-20261208/`.
