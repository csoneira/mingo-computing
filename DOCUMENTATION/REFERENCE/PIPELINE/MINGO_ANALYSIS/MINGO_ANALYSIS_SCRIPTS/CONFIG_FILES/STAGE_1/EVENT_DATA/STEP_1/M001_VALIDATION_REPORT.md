# M-001 three-station validation and correlation diagnostics

**Status: EXECUTED. Next responsible agent: ChatGPT.**
Validated code checkpoint: `2f883486faa798965c559c575aa5bea01d3a384d`.
Validation worktree and branch: `/home/mingo/mingo-step1-essential`, `rewrite/step1-essential`.
Validation began and ended on code revision `2d5224253cb3d3e53e627f6e8b159e1480d782ad`; the handover below is documentation-only.
Machine-readable evidence: [M001_VALIDATION_EVIDENCE.json](M001_VALIDATION_EVIDENCE.json).

## Execution summary

The focused ancillary compilation and test run passed. Station 0 and Station 2 each completed a fresh, isolated, single-acquisition essential Step 1 reconstruction with explicit verified configuration. Station 1 reused the already validated J-006 independent A lake. The full five-task latest dispatcher ran once for all three stations and then repeated successfully through its `already_rendered` path. No scientific source, tests, configuration or production data were changed.

| Station | Acquisition | Input population | Track accepted | Geometry z (mm) | Core widths Task 0–4 | Replay |
|---|---|---:|---:|---|---|---|
| 0 | `mi0000001000000` | 49,700 coincidence | 24,800 | 0, 90, 190, 420 | 71/71/75/27/36 | Fresh, exit 0 |
| 1 | `mi0126317171353` | 12,137 coincidence; 54,347 archived self-trigger raw | 8,560 | 0, 90, 190, 420 | 71/71/75/27/36 | Reused J-006 A |
| 2 | `mi0226307211752` | 15,518 coincidence; 17,297 archived self-trigger raw | 6,415 | 0, 145, 290, 435 | 71/71/75/27/36 | Fresh, exit 0 |

Task 4 also produced the required 25-column science sidecar for each acquisition. All primary task outputs preserve exact event-ID order and aligned identity fields; event IDs are unique. All local packed masks obey PRE AND FILTER equals POS. Four predecessor POS-to-receiver PRE transitions were exact; ten transient forward projections were recoverable from each owning task's PRE. Geometry was normalized and homogeneous for each acquisition. All eight archive/lake links per acquisition had matching content hashes and the same inode. The independently recomputed Task 4 chi-square matched published values exactly (maximum absolute difference 0) and NDF matched in all three station products. These are contract checks, not a cross-station equality claim.

Compilation exited 0. The exact focused test files collected **35 passed in 43.07 s**, exit 0. No new CI run was performed for this packet. Commands and their exit evidence are listed in the JSON; raw logs are retained under `/home/mingo/m001-multistation-20261209/logs/`.

## Inputs, provenance and calibration

- Station 0 source `/home/mingo/s003-two-arm-20261208/no_slew/FINAL/FILES/mi0000001000000.dat`, SHA-256 `ae31551539c8dc15ba24a233a80ac1ee0be4383f5090d4e8ef0fdf12599cbe0b`. Explicit registry `/home/mingo/s003-two-arm-20261208/no_slew/FINAL/step_final_simulation_params.csv`, SHA-256 `11467ccd687e3b5d6488e346b72325d33f74b7999a926c7f59750639d5c6a74d`. The resolved parameter hash was `9c32406180f1841390b2b4c07925a88a87c1baf37f30c6944c2163b9f3114596`, geometry `[0,90,190,420]` mm.
- Station 1 reused J-006 independent A at `/home/mingo/j006-task-local-lake-20261209/independent/station1`, acquisition `mi0126317171353`; no duplicate reconstruction was run.
- Station 2 source `/home/mingo/mingo-computing/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO02/STAGE_1/EVENT_DATA/STEP_1/TASK_0/INPUT_FILES/UNPROCESSED_DIRECTORY/mi0226307211752.dat`, SHA-256 `180035738e0cfc386b0981e4b5d26a56f374fa7a94753c58aa6d02ea8b8848f1`. The verified Station 2 dictionary is `/home/mingo/mingo-computing/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY/STATION_2/input_file_mingo02.csv`, SHA-256 `e415d3dfd5d329f40f17f8ee9a1d4aceeb83f9847b73d0cd9fa154e9d632cc90`; it resolves configuration 5, geometry `[0,145,290,435]` mm, valid on `[2025-10-10, 2026-11-05)`.

All three used make-mode calibration with outside-domain clipping and explicit-reference-skip policy. The Tsum gauge was `P1s1=0`. Tsum pair support/counts were 86 / 127,508 summed fit rows (Station 0), 73 / 21,541 (Station 1), and 55 / 13,945 (Station 2). The slewing fit succeeded at rank 16/16 with 129,998, 22,790 and 16,181 rows, respectively. Tdif fallback/non-plateau counts were 3, 12 and 10; these are recorded, not silently treated as fit successes. Calibration metadata JSONs and hashes are included in the machine evidence. These separate acquisitions and configurations do not support a pooled calibration or timing-resolution comparison.

## Correlation diagnostics and execution cost

Each task's matrix inventory, all 16 pattern counts and per-element hit counts matched authoritative POS support. Pair sample counts matched; independently recalculated off-diagonal Pearson coefficients were within `rtol=1e-10`, `atol=1e-12`; diagonal coefficients were correctly undefined. Legitimate zero-supported measurements were retained: Task 2 had 1/3/5 across Stations 0/1/2, Task 3 had 1/1/5, and Task 4 had 0/0/0. Matrix counts per station were 31/19/12 for Tasks 2/3/4, with 310/190/180 pair rows. PNG inventories and exact per-file hashes/dimensions are in the JSON.

The first full three-station dispatcher pass produced 246 readable PNGs across all five task diagnostics (per station task counts 3/3/37/22/17), 306 files total and 53,562,443 bytes in the diagnostics root. One measured sequential task duration was 8.284 s, 10.383 s, 54.022 s, 28.483 s and 26.151 s for Tasks 0–4. Repeating the same commands returned `already_rendered` for all 15 station/task combinations, each in about 0.31 s; output hashes did not change. This single sample fits comfortably inside staggered hourly ten-minute slots, but does not establish a production timing bound or authorize scheduling.

The syscall traces show only each task's own Parquet products, with Task 4's constrained listed-product join. The dispatcher did not open DAT contents, calibration JSON contents or execution/task metadata contents, and no input-root mutating syscalls were observed. The Task 4 allowed selected-column contract is established by its source/tests; a file-open trace alone cannot prove the selected columns.

## Geometry and accepted X tails

The tracked physics configuration resolves strip length `L=300 mm` and `tdiff_to_x=199.86163876659748 mm/ns`. Therefore nominal half-length corresponds to `|Tdif|=0.750519 ns`. The actual Task 3 filter allows self and pair Tdif support through `±2 ns`, equivalent to approximately `±399.723 mm`; no direct plane-X acceptance cut is configured. The audit independently reconstructed every active plane X from the charge-weighted Task 2 POS strip Tdif, with maximum equation discrepancy **0.0 mm**. The coordinates are therefore consistent with the accepted measured timing and configured scale. Their allowance past nominal strip bounds follows from the wider configured Tdif acceptance window; the underlying physical cause of the extreme timing support remains unestablished.

| Station | `|X|>150 mm`, P1–P4 | `|X|>300 mm`, P1–P4 | Maximum `|X|` mm, P1–P4 | Matched accepted final tracks `|X|>150 mm`, P1–P4 |
|---|---|---|---|---|
| 0 | 0, 0, 2, 0 | 0, 0, 0, 0 | 146.866, 146.220, 151.355, 148.397 | 0, 0, 2, 0 |
| 1 | 1, 12, 1, 1 | 0, 1, 1, 0 | 163.903, 371.112, 394.488, 150.396 | 1, 6, 0, 1 |
| 2 | 3, 16, 22, 3 | 0, 0, 0, 0 | 274.684, 223.066, 211.374, 157.325 | 1, 3, 1, 0 |

All measured `|X|>300 mm` cases remain within the configured ±2 ns mapping limit. No cut, calibration, physical constant or event population was changed. This is a geometry/acceptance observation, **not an experimental timing-resolution improvement**. The check is limited to these three acquisitions; causes such as detector response, calibration tail behavior or other effects require separate scientific review.

## Immutable diagnostic figures

Fifteen actual measured matrix PNGs (five per station) were exported at original byte content to the separate evidence branch, with SHA-256, dimensions, selection and source/export paths recorded in its index. None exceeded 1 MiB; none was rescaled. Evidence branch `review/diagnostic-pngs-20261209` is at `938fac798b4bae9b88bd05517980a65e1ed3bdb0`. The figures live under `DIAGNOSTIC_EVIDENCE/20261209/M001/`; no scientific data, raw files or logs were exported. The earlier A001R PNG evidence remains intact.

## Immutability, discrepancies and limits

Pre/post hashes matched for the original DAT inputs, run dictionaries/registry, tracked Step 1 configuration, reused Station 1 lake products and relevant metadata. Staged/archived DAT hashes match their verified source hashes. The main and operational PR #5 heads were unchanged at verification (`4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4` and `c44b8cee314b2a20190a1332365e27cda946ad21`). Production checkout, stashes and independent worktrees were not modified; no Task 3–4 source edits or new runs were performed beyond the authorized full Task 0–4 station replays.

Several preliminary scratch audit invocations exposed command/script issues (Station 2 CSV header-row assumption, verifier import name, nullable diagonal convention, packed-mask pattern labels, and a product-summary key). Each was corrected in the scratch-only validator after checking the relevant source/data contract. Final validator exit was 0. These were audit-script corrections, not reconstruction or test failures. An initial station0 manifest comparison named a nonexistent manifest file; the corrected before/after comparison passed. No unresolved technical blocker remains for M-001.

Limitations: only one fresh acquisition each for Stations 0 and 2, with one prevalidated Station 1 acquisition reused; no truth-matched simulation study, exhaustive element-pattern mode, additional run regimes, live scheduling, production activation, downstream Task 5 migration or publication-failure injection was part of this packet. A failed physics measurement was not “repaired”; outlier source is a question for ChatGPT scientific review.

## Handover

M-001 is **EXECUTED**, with no scientific implementation changes. ChatGPT is next responsible to review the measured matrices, station-specific calibration and outlier results and decide whether any bounded scientific follow-up is warranted. The local execution evidence and raw logs are retained under `/home/mingo/m001-multistation-20261209/`; this report and the machine-readable evidence are committed on `rewrite/step1-essential`.
