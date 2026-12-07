# C-014 — Task 4 batch refactor real-acquisition validation

Date: 2026-12-07 UTC
Repository: `csoneira/mingo-computing`
Branch: `fix/task2-calibration-contract`
Code checkpoint: `5095df460093ba8e17f4d97bb2e8c36a77a5beb8`
Machine-readable evidence: [TASK4_FIT_BATCHES_C014_EVIDENCE.json](TASK4_FIT_BATCHES_C014_EVIDENCE.json)

## Setup and preflight

The local audit branch began at `aad2ccbe1fdf4f975677ce5198a15056c1668861`, was clean, and fast-forwarded to synchronized remote HEAD `ce97c369d846c3b9ba45c3d3cad50fb847cbff40`. The pre-existing `stash@{0}` was preserved. The applied code checkpoint was `5095df460093ba8e17f4d97bb2e8c36a77a5beb8`; its descendant changed documentation only. PR #5 remained open. CI run [47818906089](https://github.com/csoneira/mingo-computing/actions/runs/47818906089) completed successfully for the code checkpoint.

The prescribed `py_compile` completed with exit 0. The prescribed focused set passed **30 tests**: `test_task4_fit_batches.py`, `test_task4_timtrack.py`, and `test_task4_fit_closure.py`.

Two fresh detached worktrees were created at the code checkpoint under `/home/mingo/c014-task4-20261207T122515Z/{coin,self}`. Both resolved their isolated `repo_root` via `DATAFLOW_PATHS_CONFIG`, had no symlinks in the relevant station tree, used a copied C-007 configuration tree, the shared interpreter `/home/mingo/mingo-computing/.venv/bin/python`, one BLAS/OMP/MKL thread, and `MPLBACKEND=Agg`. The optional C-007 `CURRENT.json` was absent in both sources and therefore not copied. The effective Task 4 configuration hash in both candidate outputs is `a0c0d62ed50a217f6edd7f9c9b6e8487dc36c7e5d84681c81b255c080872d28b`.

The exact C-007 listed inputs were copied byte-for-byte, with unique non-null event IDs and Task 3 provenance at `49e1c990bfe7099962d9eeb3d6e0247c3ed0c9b8`:

- Coincidence: `/home/mingo/c007-coin/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_3/OUTPUT_FILES/listed_mi0126317171353.parquet`; SHA-256 `4c3b3ba29c061d56ef8ada976be64c33c247fb57da08af5ace786137531419ad`; 12,137×490.
- Self-trigger: `/home/mingo/c007-self/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_3/OUTPUT_FILES/listed_selftrigger_mi0126317171353.parquet`; SHA-256 `80759510da80fd37401cc06565425985a4752c4f87f789c108e19f3b4bd94caf`; 54,347×406.

The genuine self-trigger marker `/home/mingo/mingo-c002-normal-current/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_0/OUTPUT_FILES/selftrigger_state_mi0126317171353.json` is `ready`, has the input's exact Stage 0 generation `b1817969cf6548339156ce2435f20e3c`, and SHA-256 `68932b0236d86f688ee8a8c1ae0393e78a3106820c45acae800f52851bfd3f70`. The byte-identical marker copy was placed only in the isolated self-trigger worktree.

## Commands and exit statuses

From the audit repository root, compilation and tests were run using:

```bash
/home/mingo/mingo-computing/.venv/bin/python -m py_compile \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_4/script_4_list_to_fit.py \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/task4_fit_batches.py \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_task4_fit_batches.py
/home/mingo/mingo-computing/.venv/bin/python -m pytest -q \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_task4_fit_batches.py \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_task4_timtrack.py \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_4/tests/test_task4_fit_closure.py
```

Both actual reconstructions exited **0**. Each was run once from its corresponding scratch root with the `replay_paths.json` path config and copied input:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg \
DATAFLOW_PATHS_CONFIG=/home/mingo/c014-task4-20261207T122515Z/coin/replay_paths.json \
PYTHONPATH=/home/mingo/c014-task4-20261207T122515Z/coin \
MPLCONFIGDIR=/home/mingo/c014-task4-20261207T122515Z/coin/mplconfig \
/home/mingo/mingo-computing/.venv/bin/python -u \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_4/script_4_list_to_fit.py \
1 --input-file /home/mingo/c014-task4-20261207T122515Z/coin/replay_input/listed_mi0126317171353.parquet
```

The self-trigger invocation used the same command with the `coin` worktree path replaced by `self` and input `listed_selftrigger_mi0126317171353.parquet`. Full logs are `/home/mingo/c014-task4-20261207T122515Z/coin-task4.log` and `/home/mingo/c014-task4-20261207T122515Z/self-task4.log`; exit-status files are adjacent as `coin-task4.exit` and `self-task4.exit`.

## Numerical and lifecycle comparison

The saved C-008-R1 candidate outputs were used as references, with their provenance and hashes reverified before execution:

| Population | Candidate output | Candidate SHA-256 | Reference output SHA-256 | Exact table shape |
|---|---|---|---|---:|
| Coincidence | `/home/mingo/c014-task4-20261207T122515Z/coin/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_4/OUTPUT_FILES/fitted_mi0126317171353.parquet` | `064a7ff2ff8e9e1d1bd0d3460a11cf3d54e3edd12b4d72facb6bd6a4f6124fb4` | `6827301679fd5cfa22eb2b8a58c2cf15b0e35dc7c9fb8451c099dcc2b57bd362` | 12,137×745 |
| Self-trigger | `/home/mingo/c014-task4-20261207T122515Z/self/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_4/OUTPUT_FILES/fitted_selftrigger_mi0126317171353.parquet` | `75fed23596c42bee109293dcdb5b25f618749357e7b9e48b7174f27286d6f30d` | `f7aa48598b4007522268298c899ca835cd38fed399d418df9a719b40e54a480f` | 54,347×661 |

Candidate metadata directories are `/home/mingo/c014-task4-20261207T122515Z/coin/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_4/METADATA` and `/home/mingo/c014-task4-20261207T122515Z/self/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_4/METADATA`. The matching reference metadata directories are `/home/mingo/c008-r1-run-n9ke1i3k/coin-after/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_4/METADATA` and `/home/mingo/c008-r1-run-n9ke1i3k/self-after/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_4/METADATA`; each CSV's full path and SHA-256 are listed in the machine evidence.

Both decoded DataFrames are exactly equal to their references: values and NaN placements, ordered schema, dtypes and index all match. Stable attrs and geometry match after excluding only run-specific Task 4 provenance fields. Candidate provenance identifies code commit `5095df4`, the copied Task 3 input lineage, and the same effective config hash as the reference. Candidate generations are `e7a0f8eefa03428283e6166a5c504b2c` (coincidence) and `451fc9d96a484abea1dfeb83381e8840` (self-trigger).

All Task 4 lifecycle counts match the packet expectations and references:

- Coincidence: 8,560 eligible, attempted, successful, accepted, and TimTrack-converged events.
- Self-trigger: 774 eligible, attempted, successful, accepted, and TimTrack-converged events.

The final filter flagged 82 coincidence rows and 4,130 self-trigger rows; it reported zero values zeroed in both runs. Output population and all masks remain exactly equal to the C-008 references. Both logs report 100% data purity. No runtime warning or error was observed.

The packet named the LOO residual bases `tim_ext_res_{ystr,tsum,tdif}_{1..4}`. In the actual published schema these 12 columns carry an `event_` prefix (`event_tim_ext_res_*`); the bare names are absent. All 12 corresponding fields exist in both candidate and reference outputs and match exactly. Finite values per plane, repeated for each of the three residual bases, are:

- Coincidence: `[429, 504, 515, 294]`.
- Self-trigger: `[71, 84, 83, 41]`.

LOO profiling metadata also agrees exactly by name: coincidence has 2,873 eligible events, 554 processed, 1,742 refits/iterations; self-trigger has 392 eligible, 85 processed, 279 refits/iterations. Both use `every_n=5`, `iter_max=10`, `cocut=1.0`, and `single_step` mode.

All 3,302 stable named metadata fields for coincidence and 3,252 for self-trigger agree exactly or within the specified absolute `1e-12` numeric tolerance; there are no stable-field differences, including LOO counters. The comparison included all 11 metadata CSV files and their full field sets. Excluded differences were run-specific timestamps/dates, code commit and generation provenance, total execution duration, and per-stage elapsed profiling fields. Profiling counters and configuration fields remained in the stable comparison. No path-valued metadata differed.

## Assessment and limitations

C-014 is EXECUTED. The Task 4 batch refactor preserved both tested real-acquisition tables, masks, lifecycle counts, LOO residual values, geometry, stable attrs and stable metadata. The `event_` prefix is part of the published residual-column names and is present in both input reference and candidate schemas; it is recorded here to make the name check explicit. This validates only the two specified MINGO01 acquisitions and effective configuration; no performance claim is made from single runs and no other stations/acquisitions or downstream tasks were tested. Codex made no source, test or configuration edits. Next responsible agent: ChatGPT.
