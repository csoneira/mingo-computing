# J-006 task-local schema and publication validation

**Status: EXECUTED. Next responsible agent: ChatGPT for scientific review.** The new task-local primary schema, Task 4 science sidecar, and v3 hard-link publication were exercised on isolated Station 1 acquisitions. All three full reconstructions exited 0. Exact retained-value parity, fit-quality recomputation, retention behavior, lake publication, and pinned-input integrity passed. No source, test, tracked configuration, production data, `main`, cron, or PR #5 changes were made.

## Revisions and environment

- Repository: `csoneira/mingo-computing`; branch `rewrite/step1-essential`; worktree `/home/mingo/mingo-step1-essential`.
- Starting local HEAD was `341ae8a90509873245672c2f674bc5d9ef6624b1`. The worktree was clean. `git fetch origin` found five remote commits; `git merge --ff-only origin/rewrite/step1-essential` fast-forwarded to `86aa3511615db4f8352d4aebaefba6f218d8bd35`.
- J-006 substantive code checkpoint: `b1b2c1e98c07cd297da1bc58b7245d5c4c0dc3bc`, an ancestor of the synchronized HEAD. The final validation handover is documentation-only.
- Interpreter: `/home/mingo/mingo-computing/.venv/bin/python`. Replays used a clean environment with one BLAS/OMP/MKL thread and `MPLBACKEND=Agg`.
- Evidence and logs are under `/home/mingo/j006-task-local-lake-20261209/`.

## Compilation, tests, and consumer inventory

Changed-Python compilation exited **0** for the Python diff from `341ae8a90509873245672c2f674bc5d9ef6624b1` to `b1b2c1e98c07cd297da1bc58b7245d5c4c0dc3bc`.

The 21 tracked paths specified by J-006 were confirmed present and passed with **172 passed, 15 warnings in 10.18 s; exit 0**. The warnings were 13 NumPy timedelta deprecations in `essential_join_policy.py` and 2 SciPy covariance warnings from the existing Task 2 flow test. Logs: `logs/compile.log` and `logs/focused_pytest.log`.

The scoped `git grep` inventory returned 57 lines including its exit-status record. Essential schema/reader references are in the new Step 1 tasks, shared helpers, and tests. Existing Step 2 guide/driver/metadata files still refer to the historical `STAGE_1_PRODUCTS/EVENT_DATA/FITTED_LAKE` layout; consumer migration remains a production blocker. No Step 2 or Task 5 code was changed or executed. Full output: `logs/consumer_references.log`.

## Pinned inputs and immutability

Input A `mi0126317171353` SHA256: `d3def52ce35e9416510ccf2ca8eb66e6d173531541654d1827f210c716218e6a`. Input B `mi0126317172949` SHA256: `3cb1ea7c236bb2c33f70221f2011c936cea878d9d6d9f357a26c32face55e3b0`. Run dictionary SHA256: `044074d5a45f3c9ad891ec154f1298f40ee9b5dd48028ccdf7cd1dceb9d87a23`.

All 96 snapshotted input, reference, and configuration files and all 208 snapshotted tracked Step 1 files retained their exact before/after hashes. Every archived DAT copy also matches its pinned source hash. Evidence: `pinned_pre.json`, `pinned_post.json`, `pinned_immutability.json`, and `archived_input_validation.json`.

## Independent A replay

The guide initialized a fresh v3 root and processed A once under `strace`; exit **0**, elapsed **11.214770 s**. Root: `/home/mingo/j006-task-local-lake-20261209/independent/station1`. Run log and trace: `logs/run_independent_A.log` and `logs/independent_A_file_open.strace`.

All primary stages exactly matched the retained J-005/O004 values, including identity, order, dtypes, and NaN support. The common retained columns compared were 71, 71, 75, 27, and 34 for Tasks 0–4; the two new Task 4 quality fields have no J-005 predecessor and were independently recomputed below. Exact default widths were **71/71/75/27/36**. Task 0 partitions were **12,137 coincidence / 54,347 self-trigger / 0 auxiliary**. The four `p*_zpos` columns were float64 `[0, 90, 190, 420]` mm. Parquet attrs, inherited activity, forward projections, exposure fields, and aliases were absent.

All 15 stored local PRE/FILTER/POS masks had the required local `PRE & FILTER = POS` relation. The four receiver PRE masks exactly matched projections of predecessor POS. All ten transient forward projections reconstructed from each owner PRE exactly matched their J-005 reference fields. The 12,137 × 25 science sidecar preserved event IDs and all 24 Cartesian TimTrack residual values exactly against J-005.

Calibration JSON numerical payload and geometry matched the J-005 independent reference. Detector acceptance was **12,055** and track acceptance **8,560**, unchanged from the reference. All eight expected archive/lake products were same-device hard links; the original DAT and all stage files were archived, inbox/working were empty, and there was no old `FITTED_LAKE` duplicate. Five status CSVs each held one UTC start and completion row; the calibration JSON was the only other metadata file. Detailed evidence: `independent_validation.json`.

## Joined A+B replay

The scratch copy of `config_step_1.yaml` changed only `joined_analysis_files: 1 -> 2`; both retention flags stayed false. B was delivered before A. The guide sorted and processed **A then B**, exited **0** in **27.519070 s**, and invoked Task 2 once for the pooled calibration. Root: `/home/mingo/j006-task-local-lake-20261209/joint/station1`; log and trace: `logs/run_joint_AB.log` and `logs/joint_AB_file_open.strace`.

Every retained Task 0–4 value for both members matched the corresponding J-005 joined output exactly. Widths remained **71/71/75/27/36**. Raw partitions matched their references exactly: A **12,137 / 54,347 / 0**, B **38,299 / 19,343 / 0**. Both per-acquisition calibration records matched J-005 exactly and identify the same acquisition group `[A, B]`. Each sidecar contained every event ID and all 24 exact J-005 TimTrack residuals. Every stage transition, ten reconstructed projections per acquisition, and all 16 archive/lake hard links passed.

| Acquisition | Rows at each task | Detector accepted | Track accepted | Successful fits with finite quality, including rejected tracks | Max absolute `chi2` error | Max absolute `ndf` error |
|---|---:|---:|---:|---:|---:|---:|
| A | 12,137 | 12,052 | 8,524 | 8,524 | 0 | 0 |
| B | 38,299 | 37,987 | 26,986 | 26,987 | 0 | 0 |

Task 4 ran with `fixed_speed=false`, `fit_method=both`, `sigma_x=14.98962290749481 mm`, `sigma_y=25 mm`, `sigma_t=0.35 ns`, and time offset `0.7505192138205825 ns`. I recomputed the weighted final-track residual sum from the published six parameters and the matched listed plane inputs using the configured Cartesian uncertainties. `track_ndf` exactly followed `3 × active_planes − 6`; unsuccessful fits had NaN for both fields. The one successful-but-track-rejected B event retained finite quality, so quality did not impose a new track acceptance cut. No timing-resolution improvement is inferred.

The empty repeat exited **0** in **0.425030 s** and left all 43 station-root file hashes unchanged. A duplicate A probe was rejected before claim with `FileExistsError` (exit **1**, **0.405020 s**); removing only the probe restored all 43 hashes exactly. Logs and snapshots: `logs/empty_repeat.*`, `logs/duplicate_redelivery.*`, `joint_before_empty.json`, `joint_after_empty.json`, and `joint_after_duplicate.json`. Detailed comparisons: `joint_validation.json`.

## Full retention and compressed sizes

With both optional retention flags enabled, one fresh A replay exited **0** in **11.807697 s**. Primary widths were **71/71/139/155/164** and the Task 4 science sidecar was **12,137 × 28**. Projecting each primary onto its default schema reproduced the independent default replay exactly. Task 2 retained 64 raw measurement fields; Tasks 3 and 4 retained the 64 raw and 64 calibrated strip fields from the preceding stage exactly. All three optional diagnostics matched J-005 retained values; residual columns matched the default sidecar. No exposure, plane Qdif/Tdif, forward projection, or topology aliases appeared. All eight products were same-device hard links. Evidence: `retention_validation.json`.

Actual compressed file sizes (bytes):

| Task | J-006 default primary | J-006 full primary | Full retention overhead | J-005 full primary |
|---|---:|---:|---:|---:|
| 0 | 1,154,066 | 1,154,066 | 0 | 1,214,606 |
| 1 | 1,156,231 | 1,156,231 | 0 | 1,319,531 |
| 2 | 1,409,292 | 2,446,654 | 1,037,362 | 2,692,641 |
| 3 | 801,166 | 3,151,123 | 2,349,957 | 3,449,968 |
| 4 | 1,340,478 | 3,690,441 | 2,349,963 | 4,399,127 |

Task 4’s separate science sidecar measured **415,127 bytes** by default and **502,982 bytes** with ancillary diagnostics. Primary plus sidecar was **1,755,605 bytes** default and **4,193,423 bytes** full; compared with J-005’s single Task 4 Parquet, these are 205,651 and 205,704 bytes smaller, respectively. Full compressed measurements for A/B and per-task comparisons are in `storage_measurements.json`.

## Row-fitted validator and file-open evidence

The standalone `validate_row_fitted` accepted all four produced primary/listed/science combinations (independent A, joint A/B, and full-retention A), including companions in reverse row order after event-ID alignment. It rejected duplicate IDs, incomplete populations, and a finite residual outside accepted plane support. Evidence: `row_fitted_validation.json`.

All three full guide runs were traced in the same execution. The `strace -f -e trace=%file` summaries show:

| Replay | Successful opens under station root | Expected working Parquet inputs | DAT reads | Completed/lake Parquet content reads | Status/calibration content reads | Status CSV paths opened for writing | Calibration JSON paths opened for writing | Successful hard links |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Independent A | 51 | 4 | 1 | 0 | 0 | 5 | 1 | 8 |
| Joined A+B | 91 | 8 | 2 | 0 | 0 | 5 | 2 | 16 |
| Full retention A | 51 | 4 | 1 | 0 | 0 | 5 | 1 | 8 |

Each task’s status CSV was opened with append/write flags. Calibration JSONs were created for writing only. The trace shows each prior task Parquet read from `working`, atomic temporary product writes/renames, the group archive rename, and the expected hard links into the lake. No archived or lake Parquet was opened for content, and no completion manifest/report was produced or read. Same-device/inode checks independently confirm publication uses hard links. Trace parsing excludes directory `open` calls from content-read counts; existence/size `stat` checks still occur. The `%file` trace does not measure byte-level read/write volumes. Parsed evidence: `file_open_trace_summary.json`; raw traces are in `logs/*file_open.strace`.

## Corrections, scope, and handover

Scratch verifier corrections were needed for the historical `pre_to` reference naming, the coincidence partition’s 12,137-row count, the task-local receiver ownership of Task 4 masks, and per-acquisition status ordering around the pooled Task 2 stage. The first trace parser classified read-only directory opens as content reads and was narrowed to Parquet files. These were verifier assumptions, not reconstruction failures; each correction was made before its corresponding comparison passed. No source, input, reference, or output was modified by these corrections.

No J-006 calibration-reuse replay was run: the packet directs reuse of the exact J-005 file-mode result and focused regression coverage, and J-006 made no calibration change. No other station, simulation, Task 5, production data, live cron, `main`, or PR #5 was touched. No pull request is associated with `rewrite/step1-essential`; no J-006 branch CI run was listed. PR #5 is separate and its passing checks do not validate this rewrite checkpoint.

ChatGPT is next to review task-local primary/sidecar ownership, exact parity and the new final-track quality convention. Remaining deployment blockers are Task 5/Step 2 consumer migration, other-station and simulation validation, and review of path/inode inventory scaling and multi-link publication durability. No timing-resolution improvement is claimed.
