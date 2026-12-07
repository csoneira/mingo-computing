# E-003 activity-projection validation

**Status: EXECUTED. Next actor: ChatGPT.** Validation ran on experimental branch `rewrite/step1-essential`, code checkpoint `9b234becf780df5d924a075e06471d9b9aec0e0d`. Starting revision was the same. No source, test, configuration, production, or `main` files were changed.

## Commands and outcomes

Python compilation exited **0** for canonical Task 0 and Task 1, `raw_activation.py`, `test_raw_activation.py`, and `test_essential_reconstruction.py`, using `/home/mingo/mingo-computing/.venv/bin/python -m py_compile`.

The prescribed seven focused suites exited **0**: **145 passed in 7.09 s**. Selectors were `test_raw_activation.py`, `test_essential_reconstruction.py`, `test_essential_channel.py`, `test_reconstruction_audit.py`, `test_hierarchical_activity.py`, `test_reconstruction_activity.py`, and `test_step1_runtime_final_plot_split.py`, run with `/home/mingo/mingo-computing/.venv/bin/python -m pytest -q` from the experimental checkout root.

Task 0 replay exited **0** from the exact E-001 raw acquisition (66,484 lines parsed and valid), using `config_task_0_essential.yaml` (SHA-256 `b3f3d0f6676f5d6e608f20a7ac7e6e37f78050581aa379cbf5035c2ec60e4b0a`). Task 1 replay exited **0** from the new Task 0 coincidence product and `config_filter_parameters_task_1.csv` (SHA-256 `a7a0428fe31bab9a4ee139a2e893a85ea6f857afad91757bc90eac2c8ab63055`). Both replay commands used `DATAFLOW_PATHS_CONFIG=/home/mingo/e003-forward-activity-20261207/DATAFLOW_PATHS_CONFIG.yaml` and BLAS/MKL/OMP thread counts of 1. The exact commands, paths and artifact digests are recorded in [machine evidence](E003_ACTIVITY_PROJECTIONS_EVIDENCE.json).

## Scientific and schema results

- Source acquisition: `/home/mingo/mingo-c002-normal-current/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_0_TO_1/mi0126317171353.dat`, SHA-256 `d3def52ce35e9416510ccf2ca8eb66e6d173531541654d1827f210c716218e6a` both before and after. All 66,484 lines parsed as valid.
- Task 0 produced 12,137 coincidence, 54,347 self-trigger, and 0 auxiliary rows. All outputs have 82 columns. Every old E-001 column, including the three existing activity masks, is exactly unchanged in every partition. The pre-existing mask comparisons pass for coincidence, self-trigger, and the typed-empty auxiliary output.
- An independent bitwise implementation confirms all eight Task 0 Q∧T and Q∨T projection columns for 64→32/16/4/1 bits in all three partitions. It confirms the Task 1 PRE mask is the projection of Task 0 POS and all six 32→16/4/1 Task 1 Q∧T and Q∨T projections from Task 1 PRE. Task 1 stored projection values are intentionally based on PRE: recomputing them from POS differs on 3,407/2,952 rows for 16-bit AND/OR, 1,105/275 rows for 4-bit AND/OR, and 64/2 rows for 1-bit AND/OR.
- Task 0 and Task 1 manifests and Parquet attributes carry `activity-projections-v2`. Task 0 has the expected typed projection widths (`uint32`, `uint16`, `uint8`); empty auxiliary retains its full 82-column typed schema. Task 1 has 91 columns, retains the first 82 Task 0 columns exactly, and its six prior masks all match E-002 exactly. The new Task 1 table also compares exactly to the complete 77-column E-002 table, preserving order, values, dtypes, index and accepted mask (89,730 active channels; 101,206 PRE channels).
- Task 0 and Task 1 generation IDs are `45b3edd683db44f6a01b196750d79e60` and `92f60d08806f4df6a5771358d8bb3abe`; Task 1's upstream generation matches Task 0. No diagonal duplicate aliases or histogram/filter-loss metadata columns were found.
- No numerical or acceptance discrepancy was observed in this one MINGO01 coincidence acquisition. The PRE-versus-POS row differences are expected and confirm the documented PRE ownership rule.

## Artifacts and scope

Scratch outputs and logs remain under `/home/mingo/e003-forward-activity-20261207/`: Task 0 output in `task0_output/`, Task 1 output in `task1_output/`, logs `task0.log` and `task1.log`, and original independent checks in `independent_evidence.json` (copied to the tracked machine-evidence file). The JSON records SHA-256 and byte sizes for input, output Parquets, manifests and logs, plus command/exit status and mask/schema comparisons.

Validation covers one Station 1 coincidence Task 1 replay plus all three Task 0 partitions from one acquisition. It does not cover self-trigger Task 1, Task 2–4, other stations, scheduling, or full CI. The initial throwaway evidence harness had a setup typo (`AttributeError` on `.name`); it was corrected before the successful independent evidence analysis and did not affect reconstruction or tests.

The operational checkout `/home/mingo/mingo-computing` remains clean on `main`; `/home/mingo/mingo-task2-contract` remains clean on `fix/task2-calibration-contract`. PR #5 remains open on that operational branch; its latest observed `simulation-checks` run succeeded. This packet touched neither branch.
