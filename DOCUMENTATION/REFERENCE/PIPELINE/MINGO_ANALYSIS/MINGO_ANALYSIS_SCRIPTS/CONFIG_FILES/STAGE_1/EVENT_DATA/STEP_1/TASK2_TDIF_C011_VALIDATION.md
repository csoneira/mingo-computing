# Task 2 Tdif validity replay — C-011

**Status: EXECUTED. Next actor: ChatGPT.** Local Codex executed the C-011 packet on 2026-12-07. No source, test, production, or main-branch files were changed.

## Checkpoint and validation

- Audit branch: `fix/task2-calibration-contract`.
- Audit branch at start: `1e3ef7c7d4e5d0334bfafe8e76da7a53281ec000`; code checkpoint replayed: `0fa553d08736be906b512815687a1cfcba487c47`.
- CI for the code checkpoint: workflow run [47801125585](https://github.com/csoneira/mingo-computing/actions/runs/47801125585), completed successfully.
- Compile command (exit 0):
  `/home/mingo/mingo-computing/.venv/bin/python -m py_compile PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/script_2_clean_to_cal.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/task2_tdif.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_task2_tdif.py`.
- Focused tests:
  - `python -m pytest -q PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_task2_tdif.py` — **15 passed**.
  - `python -m pytest -q PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/test_calibration_flow.py -k deferred_timing_materialization_with_skipped_modes` — **1 passed, 19 deselected**.
- The three runs used separate detached worktrees at the code checkpoint, the shared venv `/home/mingo/mingo-computing/.venv/bin/python`, one BLAS/OMP/MKL thread, `MPLBACKEND=Agg`, and the copied plot allowlist (empty enabled-plot list). Each `DATAFLOW_PATHS_CONFIG` resolved all writes into that case's isolated worktree. No symlinks were found in the worktrees.

## Input and reference provenance

- Input: `/home/mingo/mingo-c002-normal-current/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/INPUT_FILES/COMPLETED_DIRECTORY/cleaned_mi0126317171353.parquet`; SHA-256 `5ea6c8530b3a2b96710211f1f019452c1573d3c79e52e656970e8f3bf72408da`; 12,137 × 183. The copied input has the same hash.
- Reference output: `/home/mingo/c010-candidate-nd1lg87z/worktree/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/OUTPUT_FILES/calibrated_mi0126317171353.parquet`; SHA-256 `9b7e206a6c74724d601a604bc6bcbbf8493f94a15962d2073ebc6246ff7a7623`; C-010 generation `13211b04ce1e43d9ac3cde70939264bc`, code checkpoint `598d787653b70823634becd3e7ccaa3654b6893f`.
- Ordinary configuration came from `/home/mingo/c006-normal/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES`; effective Task 2 config SHA-256 `2f0295f50a8df4f837a9cfe856615d0e11c25643849d034eb8651ce1d27b3a18`. Task 1 metadata source: `/home/mingo/c006-normal/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_1/METADATA`. Geometry selected from `input_file_conf_17` by exact-overlap/latest-start, z = [0, 90, 190, 420] mm.

## Actual Task 2 results

Normal command, executed from its isolated worktree (exit **0**):

```bash
DATAFLOW_PATHS_CONFIG=/home/mingo/c011-tdif-20261207T103732Z/normal/paths.yaml \
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg \
/home/mingo/mingo-computing/.venv/bin/python -u \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/script_2_clean_to_cal.py \
1 --input-file /home/mingo/c011-tdif-20261207T103732Z/normal/worktree/replay_input/cleaned_mi0126317171353.parquet
```

The candidate Parquet is `/home/mingo/c011-tdif-20261207T103732Z/normal/worktree/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/OUTPUT_FILES/calibrated_mi0126317171353.parquet` (SHA-256 `b9474af3bb81ccdac429539e55486e5ff046e95b09a7c5acceeb43a870b1a53e`). Its decoded DataFrame matches the C-010 reference **exactly**: 12,137 × 438; column order/schema, dtypes, index, values, missing values and event identities agree. The differing Parquet byte hashes reflect run-specific provenance. After excluding only Task 2 `code_commit_id`, `generation_id`, `execution_timestamp` and `script_sha256` from provenance attrs, all remaining attrs match exactly.

Compared 1,046 stable calibration metadata fields (948 numeric); no differences, maximum absolute numeric delta `1.2212453270876722e-15` (tolerance `1e-12`). The new generation is `867103a6d8fd4cffa9d40ece9ab273b3`.

The normal acquisition had 12,137 input rows, 12,134 accepted-channel rows, 4,968 topology rows and 4,968 raw-Tsum rows. All five calibration modes were `make`. All 16 measured Tdif offsets were finite:

| Plane | Strip 1 | Strip 2 | Strip 3 | Strip 4 |
|---|---:|---:|---:|---:|
| P1 | 0.0596752167 | -0.0964241028 | -1.0354995728 | -0.7878494263 |
| P2 | 0.9005977796 | 0.8433742523 | 0.1428489685 | -0.5022506714 |
| P3 | -0.8178426027 | -1.1659011841 | -1.0009994507 | -2.4090003967 |
| P4 | -1.5534000397 | -2.1270484924 | -1.7104511261 | -3.0289001465 |

All 16 persisted calibrated Tdif FWHM statuses are `ok`; widths range from 0.8591 to 1.1562 ns. The separately recorded softplus-CDF diagnostic fit supports range from 288 to 626 samples per strip, all status `fit_succeeded`. These diagnostic fit counts are not the production offset estimator's valid-endpoint counts. The code computes FWHM sample counts, but the current metadata output does not persist them; raw production estimator valid-pair counts are also not persisted.

Other observed diagnostics: Tsum graph one connected component and 73 accepted CRT pairs (CRT mean 521.1 ps, std 61.15 ps); slewing fit 22,766/22,766 rows, 16 channels, rank 16; correction applied to 20,262 canonical and 40,451 working hits. No scientific discrepancy was observed for this tested acquisition.

## Fail-closed cases

**Insufficient make** used the same input and normal configuration except the Tdif fit-mask topology was changed to `strip_topology: ["1000"]`. Modified config SHA-256: `708d445ef3dad54ef5978e3926ed69f63b1a583fae4b785db6e0f4c41d63cf1d`. Actual Task 2 exited **1** at `validate_tdif_offset_matrix` with mode `make`, naming P1s2–P1s4, P2s2–P2s4, P3s2–P3s4 and P4s2–P4s4 as unavailable. This is the intended validation failure.

Exact invocation (exit **1**):

```bash
DATAFLOW_PATHS_CONFIG=/home/mingo/c011-tdif-20261207T103732Z/insufficient-make/paths.yaml \
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg \
/home/mingo/mingo-computing/.venv/bin/python -u \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/script_2_clean_to_cal.py \
1 --input-file /home/mingo/c011-tdif-20261207T103732Z/insufficient-make/worktree/replay_input/cleaned_mi0126317171353.parquet
```

**Invalid file** changed only `time_dif_calibration` to scalar `file`; the existing resolver returned `file` for station 1 and the other calibration modes remained `make`. The isolated test-only import fixture was derived from the genuine C-010 metadata generation above; all 16 source offsets were finite before only `P3_s2_T_dif` was blanked. Fixture SHA-256: `72adba8279c295c67837f66f5d9fc196e874f8d6a3b7d87cf30f1a2e0286e3fc`; changed Task 2 config SHA-256: `0a63137cb354e3666b2e0b83ae37cf39bc7f327d466471fee30d4718673f4e51`. Actual Task 2 exited **1** at the validator with mode `file`, naming `P3s2`. This is the intended validation failure; the fixture is not a production calibration table.

Exact invocation (exit **1**):

```bash
DATAFLOW_PATHS_CONFIG=/home/mingo/c011-tdif-20261207T103732Z/invalid-file/paths.yaml \
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg \
/home/mingo/mingo-computing/.venv/bin/python -u \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/script_2_clean_to_cal.py \
1 --input-file /home/mingo/c011-tdif-20261207T103732Z/invalid-file/worktree/replay_input/cleaned_mi0126317171353.parquet
```

Both negative runs stopped before final calibrated Parquet, calibration-measurement metadata, execution metadata or successful completion status were published. Each has only the startup status row with `completion_fraction=0.5`. The imported fixture and all outputs were confined to isolated worktrees.

## Evidence, limitations and handover

Machine-readable comparison: [TASK2_TDIF_C011_VALIDATION_EVIDENCE.json](TASK2_TDIF_C011_VALIDATION_EVIDENCE.json). Full candidate logs, output Parquet, metadata and fixtures are retained under `/home/mingo/c011-tdif-20261207T103732Z`; specifically `normal/candidate.log`, `insufficient-make/candidate.log`, and `invalid-file/candidate.log`. Input and reference remain at the absolute paths above. Both configs and the invalid fixture are hashed in the JSON record.

This replay verifies the extracted estimator and full finite-offset guard on one ordinary coincidence acquisition plus two deliberately invalid configurations. It does not establish a minimum statistical support policy, validate a successful real QA-table import, prove imported calibration applicability, or test the dedicated self-trigger Task 2. FWHM sample counts and production offset valid-pair counts were not available in persisted metadata. No repair or acceptance-criteria change was made.
