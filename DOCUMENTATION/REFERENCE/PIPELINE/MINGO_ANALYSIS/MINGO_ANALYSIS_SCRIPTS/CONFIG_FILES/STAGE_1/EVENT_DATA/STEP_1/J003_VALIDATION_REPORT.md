# J-003 row-contract validation — blocked by exact datetime dtype assertions

**Status: BLOCKED. Next responsible agent: ChatGPT.**

## Revisions and scope

Safely synchronized `rewrite/step1-essential` to `0925f38b064a44f163fbe10569e356c37c8e8e41`. The substantive implementation checkpoint is `93c7b677ef6f1eef35497215510c9bac954f5d48`. No tracked source, test, or config files were edited. The pre-existing stash was preserved. No production inputs, `main`, cron, or prior archive outputs were used.

## Validation performed

Changed-Python compilation passed (exit 0). The prescribed one-thread focused suite exited 1 after **122 passed, 2 failed, 13 warnings in 10.31 s**. Both failures are exact decoded-frame comparisons involving the new ordinary row geometry/exposure contract:

1. `test_metadata_free_task3_task4_and_receiver` fails after Task 3 when comparing original columns from `listed` against the input frame. `acquisition_start_utc` is `datetime64[ms, UTC]` after Parquet decode versus `datetime64[s, UTC]` in memory.
2. `test_scratch_publication_exact_and_no_overwrite` fails on the same dtype difference after fitted Parquet decode: `datetime64[ms, UTC]` versus `datetime64[s, UTC]`.

The exact pytest command and failure excerpts are saved at `/home/mingo/j003-essential-row-contract-20261209/logs/focused_test_failure_excerpt.log`. Warnings were 11 NumPy timedelta deprecations in filename group tests and 2 covariance `OptimizeWarning`s in the synthetic Task 2 numeric-chain test.

This is an observed schema/dtype mismatch under the packet’s exact equality criteria. Its intended resolution is not determined here. No test was weakened, no implementation repair was attempted, and the required real-data replay, joined guide run, calibration reuse, publication/storage checks and strace inspection were not started. The J-003 scratch parent contains only the failure record; no acquisitions or earlier outputs were changed.

## Handover

J-003 is **BLOCKED** pending ChatGPT review of whether Parquet round trips must preserve timestamp resolution or whether the ordinary row contract should define a normalized timestamp dtype. After that decision and any authorized implementation update, prepare a replacement validation packet. No real-data numerical results are claimed for J-003. CI was not run.
