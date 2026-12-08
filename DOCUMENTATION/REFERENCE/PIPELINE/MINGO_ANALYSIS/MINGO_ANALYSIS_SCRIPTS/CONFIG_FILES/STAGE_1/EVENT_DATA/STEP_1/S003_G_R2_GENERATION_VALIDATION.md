# S-003-G-R2 controlled generation validation

**Status: BLOCKED. Next actor: ChatGPT.** Executed on `rewrite/step1-essential`, starting code revision `7b32adf5f03e0d3d163105629e5561613aa8d879`. The branch was clean and already matched `origin/rewrite/step1-essential` after fetch; no merge was needed. This report records the single authorized controlled-generation invocation and its genuine validator failure. No retry or repair was performed.

## Validation

- `py_compile` of `PIPELINE/MINGO_DIGITAL_TWIN/MASTER_STEPS/controlled_slew_benchmark.py` exited 0. Log: `/home/mingo/s003-generation-retry2-validation-20261208/py_compile.log`.
- The prescribed focused suite exited 0: **9 passed in 0.54 s**. Log: `/home/mingo/s003-generation-retry2-validation-20261208/pytest.log`.
- Exactly one generation invocation was run with the pinned path config and one-thread environment:

  ```bash
  DATAFLOW_PATHS_CONFIG=/home/mingo/e004-task2-essential-20261207/DATAFLOW_PATHS_CONFIG.yaml SIM_STRUCTURED_LOGS_ENABLED=0 PYTHONPATH="$PWD" OPENBLAS_NUM_THREADS=1 BLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/mingo/mingo-computing/.venv/bin/python -u PIPELINE/MINGO_DIGITAL_TWIN/MASTER_STEPS/controlled_slew_benchmark.py --root /home/mingo/s003-two-arm-20261208
  ```

  Exit status: **1**. Full console: `/home/mingo/s003-generation-retry2-validation-20261208/generation_console.log`.

The shared STEP 0–7 generation and both STEP 8–10 arms completed with exit 0. The driver reports 49,700 matched STEP-10 rows, 162,767 complete strip instances, exact equality for non-timing columns, and maximum injected rounded-slewing response error `5.484501741648273e-14 ns`. These checks concern the simulation's known injected response, not recovery of experimental calibration or detector resolution.

The no-slew STEP_FINAL command itself exited 0 and wrote `/home/mingo/s003-two-arm-20261208/no_slew/FINAL/FILES/mi0000001000000.dat` and `/home/mingo/s003-two-arm-20261208/no_slew/FINAL/FILES_SIDECARS/sidecar_mi0000001000000.parquet`. The benchmark then failed in `controlled_slew_benchmark.py:293` while validating FINAL z positions: it indexed `z_p1` through `z_p4` in `step_final_simulation_params.csv`, but the actual columns are `z_plane_1` through `z_plane_4`. Pandas raised `KeyError: "None of [Index(['z_p1', 'z_p2', 'z_p3', 'z_p4'], dtype='object')] are in the [columns]"`. The expected values `[0, 90, 190, 420] mm` are present under the latter column names. This is a driver postcondition failure; the first arm's product is partial evidence. The rounded-slew FINAL product and remaining FINAL validations were not produced, so no complete arm-to-arm FINAL comparison is available.

## Evidence and limits

The generation root is `/home/mingo/s003-two-arm-20261208`; its progress record is `/home/mingo/s003-two-arm-20261208/generation_progress.json`. The no-slew `.dat` SHA-256 is `ae31551539c8dc15ba24a233a80ac1ee0be4383f5090d4e8ef0fdf12599cbe0b`; the sidecar SHA-256 is `389ff0243136d34073ec7f6555183495ec6dce2413ecfedc1c602fcafe8d0a9b`. The progress record SHA-256 is `cb57e9134ef20800d07f9a663cc5e5594591b0be5da146313b7608124dca129e`. Exact command statuses, file identities and hashes are in [S-003-G-R2 machine evidence](S003_G_R2_GENERATION_EVIDENCE.json).

This is a controlled simulation, not an experimental reconstruction. No experimental timing-resolution result, calibration recovery result, or slewing benefit claim follows from it. Tasks 3–4, other reconstructions, production data/operations, source/test/config changes, and main were untouched. Preserve the partial artifacts. Do not retry until ChatGPT reviews the validator/schema discrepancy and issues an authorized replacement packet.
