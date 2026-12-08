# S-003-G controlled simulation generation validation

**Date:** 2026-12-08
**Branch:** `rewrite/step1-essential`
**Starting revision:** `708a2d96938b961ff77f0a18f7e7a137b44a88f6`
**Applicable code checkpoint:** `ec6561af3cb3040d67322a392dcff8604a64f175` (ancestor)
**Outcome:** BLOCKED before generation; no simulation outputs were created.

## Synchronization and scope

The worktree was clean at session start. `git fetch origin` and `git merge --ff-only origin/rewrite/step1-essential` exited 0; the branch fast-forwarded from `a5a7fd4ca19f78398a768c0ce82ede4e32d1c6b4` to `708a2d96938b961ff77f0a18f7e7a137b44a88f6`. The previous stash `stash@{0}` was left untouched. The applicable code checkpoint is an ancestor. GitHub PR #5 remains OPEN on `fix/task2-calibration-contract`, based on `main`; this experimental branch was not merged.

Only the authorized compile, focused tests and generation preconditions were executed. The benchmark driver was **not invoked** because its required station configuration input is absent. No source, tests, simulation configuration, production data, mesh, station output, service or `main` branch was modified.

## Validation gate

The exact compile command exited 0:

```bash
/home/mingo/mingo-computing/.venv/bin/python -m py_compile \
  PIPELINE/MINGO_DIGITAL_TWIN/MASTER_STEPS/controlled_slew_benchmark.py \
  PIPELINE/MINGO_DIGITAL_TWIN/MASTER_STEPS/STEP_FINAL/step_final_daq_to_station_dat.py \
  PIPELINE/MINGO_DIGITAL_TWIN/MASTER_STEPS/tests/test_controlled_slew_benchmark.py \
  PIPELINE/MINGO_DIGITAL_TWIN/MASTER_STEPS/tests/test_step_final_publication.py
```

Log: `/home/mingo/s003-generation-validation-20261208/py_compile.log`.

The first pytest invocation used the packet's stale path `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/.../test_timing_channel_truth.py`; pytest exited 4 before collecting any tests because that path does not exist. The tracked test is under `DOCUMENTATION/REFERENCE/...`. Re-running the same six suites with that existing test path exited 0: **79 passed in 1.81 s**. No assertions or tests were changed.

Log: `/home/mingo/s003-generation-validation-20261208/pytest_corrected_path.log`. The initial no-collection invocation is preserved at `/home/mingo/s003-generation-validation-20261208/pytest.log`.

## Pre-generation checks

- Authorized benchmark root `/home/mingo/s003-two-arm-20261208` is absent and was not created.
- Available scratch disk at `/home/mingo`: **40,495,857,664 bytes**, exceeding the 5 GiB requirement.
- The pinned `DATAFLOW_PATHS_CONFIG` is `/home/mingo/e004-task2-essential-20261207/DATAFLOW_PATHS_CONFIG.yaml`, SHA-256 `62014c7272265e9133b03d24ded27089cb129cbac6b629420af74a639f0c50f2`. Its `repo_root` is `/home/mingo/mingo-step1-essential`; `get_repo_root()` under that environment returned that exact path. No conflicting `DATAFLOW_PATHS_CONFIG`, `SIM_STRUCTURED_LOGS_ENABLED` or BLAS/OpenMP thread overrides were present in the shell environment.
- Every exact STEP 0–10 and STEP_FINAL entrypoint in the driver exists.
- The ToT calibration file exists at `/home/mingo/mingo-step1-essential/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/ANCILLARY/CALIBRATIONS_AND_LUTS/TOT_TO_CHARGE_CAL/tot_to_charge_calibration.csv`, SHA-256 `87cc1abd4f0a5271008fdb5febda78b87f499f31d43596438045d6957e7cda2a`.
- **Blocking missing input:** `/home/mingo/mingo-step1-essential/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY` is absent, and `git ls-tree -r HEAD` lists no tracked file beneath that path. No station CSVs are present under the tracked `SUPPORT/CONFIG_FILES/STAGE_0` subtree. `controlled_slew_benchmark.py` explicitly passes this missing directory as STEP 0 `station_config_root`. STEP 0 checks `station_root.exists()` at `PIPELINE/MINGO_DIGITAL_TWIN/MASTER_STEPS/STEP_0/step_0_setup_to_blank.py:903` and raises `FileNotFoundError` before the benchmark can produce STEP 0 outputs; it then also requires station CSVs. This is a concrete blocker, not an expected scientific failure. Do not substitute files from the production checkout, create/fabricate station configs, or alter the driver in this packet.

Source/config hashes for the driver, STEP_FINAL, STEP 0, STEP 8, ToT calibration and pinned path file are in `/home/mingo/s003-generation-validation-20261208/input_hashes.log`.

## Commands and status

Compilation: exit 0. Corrected-path focused suite: exit 0, 79 passed, 0 failed. Initial pytest with stale test path: exit 4, no tests collected. The bounded prerequisite checks confirmed the missing station dictionary; no benchmark/generation command was run, so there is no generation exit status, simulation row count, timing comparison, DAT file, sidecar or simulation parameter index. The only logs are the compile/test logs and `input_hashes.log` under `/home/mingo/s003-generation-validation-20261208`.

The branch worktree remains free of source/config modifications. S-003-G is **BLOCKED**. Next responsible agent: **ChatGPT**, to supply/track the required station-run dictionary or decide on a separately scoped and explicitly validated input contract. Do not rerun this packet or invoke the driver until a replacement READY packet addresses that prerequisite.
