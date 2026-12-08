# S-004 paired slew identification — blocked

**Status: BLOCKED. Next actor: ChatGPT.** Executed at synchronized code checkpoint `02b7325bbad61edcae09eb01be8933ceeef625af` on `rewrite/step1-essential`. The analysis compiled and its two focused regression tests passed. The one authorized read-only diagnostic exited 1 at the fixed injected-response consistency check. No tolerance was changed and the analysis was not rerun.

## Commands and outcome

Compilation exited 0:

```bash
/home/mingo/mingo-computing/.venv/bin/python -m py_compile \
  DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/S004_slew_identification.py \
  DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/test_S004_slew_identification.py
```

The prescribed focused test command exited 0: **2 passed in 1.17 s**. Its log is `/home/mingo/s004-slew-identification-20261208/tests.log`.

The single diagnostic invocation was:

```bash
DATAFLOW_PATHS_CONFIG=/home/mingo/e004-task2-essential-20261207/DATAFLOW_PATHS_CONFIG.yaml PYTHONPATH="$PWD" OPENBLAS_NUM_THREADS=1 BLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/mingo/mingo-computing/.venv/bin/python -u DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/S004_slew_identification.py --output /home/mingo/s004-slew-identification-20261208/identification.json
```

It exited **1** with:

```text
Traceback (most recent call last):
  File "/home/mingo/mingo-step1-essential/DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/S004_slew_identification.py", line 257, in <module>
    main()
  File "/home/mingo/mingo-step1-essential/DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/S004_slew_identification.py", line 247, in main
    out=analyze(frames,manifests,physics)
  File "/home/mingo/mingo-step1-essential/DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/S004_slew_identification.py", line 180, in analyze
    raise ValueError("Serialized differential inconsistent with injected response")
ValueError: Serialized differential inconsistent with injected response
```

The failed check is `max(abs(measured-injected)) <= 1e-4 ns` over the common support. The failure means that guard was exceeded. No maximum, support count, calibration fit, coefficient comparison, or physical-charge curve summary was written: `/home/mingo/s004-slew-identification-20261208/identification.json` does not exist. The script had already validated the pinned S-003 product/manifest/sidecar hashes and passed its preceding restoration and metadata checks. This report does not assign a cause to the response discrepancy.

## Preserved inputs and limits

No input product was changed. The no-slew Task 2 input is `/home/mingo/s003-geometry-truth-20261208/no_slew/task2/calibrated_mi0000001000000.parquet` (SHA-256 `8fe386bd7fbe181b066b31ed7a79cb26a03a8d4f4502959edf4b4e3175d4c2a`; manifest `70788bf176cba9730691c465bd8f0cd8351ddceaca0627c6133fe0313264b40e`). Rounded-slew Task 2 input is `/home/mingo/s003-geometry-truth-20261208/rounded_slew/task2/calibrated_mi0000001000000.parquet` (SHA-256 `f92f4885d6a1aa34c9c5dba4f5ba3695ef441b73fcff8fab76ac62cc75fafae5`; manifest `c003d3797b70252f93ca8e18e4ae64974cb1865fc28eb7d3cf79ce8e18b467db`). The corresponding truth sidecars and both generation-record hashes are recorded in [S-004 machine evidence](S004_SLEW_IDENTIFICATION_BLOCKED_EVIDENCE.json).

Compilation, test and diagnostic logs are under `/home/mingo/s004-slew-identification-20261208/`. No simulation, reconstruction, production estimator, source, test, or configuration was changed. No individual event rows were copied into the repository. ChatGPT should review the consistency failure and decide whether to prepare a new bounded packet; this S-004 packet is blocked and must not be repeated as-is.
