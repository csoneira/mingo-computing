# J-004 compact-schema validation — blocked

## Scope and revisions

Execution packet J-004 authorized compile, a focused regression suite, then isolated single and joined O004 replays, Task4 residual validation, retention/reuse checks, and documentation handover. The packet required stopping at the first unexpected failure. No scientific source, test, or configuration changes were authorized.

- Starting local revision before synchronization: `30814433a7ccfaeee9e07fd13f17d3a6a78679b0`.
- Starting worktree: clean, branch `rewrite/step1-essential`.
- Synchronized validation checkpoint: `33557e6b59cd69a65d5828699d7fe907fa20d8ed` (fast-forward from origin; no local divergence).
- Final source revision validated: `33557e6b59cd69a65d5828699d7fe907fa20d8ed`; subsequent changes in this handover are documentation only.

## Commands and outcomes

Changed-Python compilation exited **0**:

```bash
git diff --name-only -z 47e90a99f95b4bd4e93d8be9e3e247ca329b85bd 1663a4a8541634b24016b1f5c60fd539f01eafe8 -- '*.py' | xargs -0 /home/mingo/mingo-computing/.venv/bin/python -m py_compile
```

The focused-suite invocation exited **4**, before test collection; pytest reported `no tests ran in 0.00s` and `ERROR: file or directory not found` for the guide-test path. The path in the executed command was incorrectly given under `CONFIG_FILES`; tracked discovery shows the test at `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/test_guide_essential.py`. No test was collected, so this is not a test failure or scientific result. Per packet, the command was not retried and no later validation step was started.

The executed command was:

```bash
set -o pipefail; env OPENBLAS_NUM_THREADS=1 BLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/mingo/mingo-computing/.venv/bin/python -u -m pytest -q PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/test_guide_essential.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_reconstruction_core_modules.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_reconstruction.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_step1_raw_parser.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_acquisition_exposure.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_channel.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_strip.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_plane.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_task4.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_fitted_lake.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_task2_strip_sequence.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_strip_calibration.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_strip_timing.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_task2_flow.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_task2_boundary.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_joined_task2.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_task3_boundary.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_physical_configuration.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_columns.py 2>&1 | tee /home/mingo/j004-compact-schema-20261209/logs/focused_pytest.log
```

The original O004 inputs and run dictionary were hash-checked after the command failure and matched their pinned values:

| Input | Absolute path | SHA256 |
|---|---|---|
| A DAT | `/home/mingo/o004-essential-batch-20261209/station1/completed/mi0126317171353/mi0126317171353.dat` | `d3def52ce35e9416510ccf2ca8eb66e6d173531541654d1827f210c716218e6a` |
| B DAT | `/home/mingo/o004-essential-batch-20261209/station1/completed/mi0126317172949/mi0126317172949.dat` | `3cb1ea7c236bb2c33f70221f2011c936cea878d9d6d9f357a26c32face55e3b0` |
| Run dictionary | `/home/mingo/mingo-c003-normal-current/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY/STATION_1/input_file_mingo01.csv` | `044074d5a45f3c9ad891ec154f1298f40ee9b5dd48028ccdf7cd1dceb9d87a23` |

These are point-in-time hash checks, not before/after immutability evidence. No reconstruction inputs were copied or processed. Fresh evidence parent: `/home/mingo/j004-compact-schema-20261209/`; pytest log: `/home/mingo/j004-compact-schema-20261209/logs/focused_pytest.log`. No replay output directories or scientific comparison results exist.

## Scientific result and limitations

There are **no numerical results**. The J-004 schema, event populations, calibration, mask identities, PRE/POS relations, fitted values, TimTrack residuals/chi-squared, retention modes, calibration reuse, publication behavior, and metadata-read profile remain unvalidated. Task5 compatibility remains a documented migration blocker, not assessed here. No claim of timing or resolution improvement is made.

No source repair, suite retry, O004/J002 replay, Task3–4 execution outside the prescribed test suite, production-data modification, cron operation, or `main` change occurred. No genuine runtime or scientific blocker was demonstrated; the immediate blocker is the command-path failure and packet's stop-first-failure rule. Next responsible agent: ChatGPT to review the recorded path error and issue a new execution packet if appropriate.
