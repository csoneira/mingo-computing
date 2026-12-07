# C-018 cross-step gate-reference validation

**Status: EXECUTED. Next actor: ChatGPT.** Local Codex began at `a927a7c4544262843071c7f89d66d5db638c30be`, safely fast-forwarded the clean audit worktree to `911475a8c40d32053429e4711097e06d4dae6760`, and validated source checkpoint `ce88d47c9202e5f35dd073ee627123262ad201bb` plus its documentation-only descendant. PR #5 remains open. `main`, the production checkout and the existing stash were untouched. No source or test files were changed.

Machine-readable results and absolute paths are in [C018 evidence JSON](C018_CROSS_STEP_GATE_REFERENCE_VALIDATION_EVIDENCE.json). Fresh detached scratch worktree: `/home/mingo/c018-step2-reference-20261207T911475a/run`. No Task 0–4 reconstruction was rerun.

## Commands and outcomes

- Synchronized with `git fetch origin` and `git merge --ff-only origin/fix/task2-calibration-contract`; exit 0. The branch was clean before synchronization.
- Compiled `config_loader.py` and `guide_step_2.py` with `/home/mingo/mingo-computing/.venv/bin/python -m py_compile`; exit 0.
- Ran `.../SUPPORT/SHARED_CODE/tests/test_stage1_step2_chain.py`; **4 passed in 0.51 s**.
- CI run [47844242188](https://github.com/csoneira/mingo-computing/actions/runs/47844242188) for the applicable code checkpoint completed successfully. Documentation-head run [47844462625](https://github.com/csoneira/mingo-computing/actions/runs/47844462625) also completed successfully.
- The C-017 effective configuration tree was copied into the fresh scratch worktree, excluding `STEP_2/TASK_4`. All **38** Step 1 event-data config files matched their C-017 source SHA-256 values. The temporary Step 2 Task 4 parameter directory was absent; there were no Step 2 Task 2 or Task 3 config directories. The original C-017 fitted Parquet was copied with attrs intact. `DATAFLOW_PATHS_CONFIG=/home/mingo/c018-step2-reference-20261207T911475a/paths.yaml` resolved both repo root and master config root to the fresh worktree.
- Ran only the default Task 5 script:

  ```text
  DATAFLOW_PATHS_CONFIG=/home/mingo/c018-step2-reference-20261207T911475a/paths.yaml
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg
  /home/mingo/mingo-computing/.venv/bin/python -u
  /home/mingo/c018-step2-reference-20261207T911475a/run/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_2/TASK_5/script_5_fit_to_gated.py
  1 --input-file
  /home/mingo/c018-step2-reference-20261207T911475a/run/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1_PRODUCTS/EVENT_DATA/FITTED_LAKE/fitted_mi0126317171353.parquet
  ```

  Exit status **0**. Log: `/home/mingo/c018-step2-reference-20261207T911475a/task5-default.log`. There were no warnings, missing `det_pos_filter`, unresolved numbered references, or traceback. The script reported 100% data purity.

## Numerical and provenance comparison

Candidate output `/home/mingo/c018-step2-reference-20261207T911475a/run/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1_PRODUCTS/EVENT_DATA/PARQUET_LAKE/postprocessed_mi0126317171353.parquet` is **12,137×688** and exactly equals the decoded C-017 default product `/home/mingo/c018-step2-reference-20261207T911475a/expected-default.parquet` by `pandas.testing.assert_frame_equal(check_exact=True, check_like=False)`. All columns and dtypes, values, NaN placements, index, event IDs/order, gate masks and gate values matched. No differing columns or rows were found.

Both products record Task 4 generation `4f3f4aef377143b4a038c5c8860de061`, default profile and the same six gate definitions. Thus resolving the numbered Step 1 parameter references removes the C-017 scratch-only workaround without changing this acquisition's Task 5 numerical product.

Fitted source SHA-256 remained `f37c31f89ab1596e93c3c1956564686970ba90fdcf041a26ec508fb76709fade`; size remained 18,860,323 bytes and mtime remained `1796653126977138231` ns. The copied Step 1 Task 4 metadata/configuration snapshots were unchanged. Task 5 wrote only into the isolated scratch Step 2 product and metadata paths.

## Limitations and handover

This validates cross-step parameter resolution on one Station 1 coincidence acquisition and does not establish behavior for other stations or parameter configurations. It does not broaden gate dependency freshness beyond the focused scheduler cache regression tests already run in the same packet. No scientific discrepancy or technical blocker remains for C-018.

C-018 is **EXECUTED**. Next responsible agent: ChatGPT, to review the result and continue the audit. No production scheduler activation or merge to `main` occurred.
