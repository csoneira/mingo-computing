# Task 2 calibration application replay — C-012

**Status: EXECUTED. Next actor: ChatGPT.** Local Codex executed C-012 on 2026-12-07. The packet authorized evidence collection only; no source, test, configuration, production or `main` files were changed.

## Checkpoint and validation

- Audit branch `fix/task2-calibration-contract`; starting HEAD `230b61ad4b68a2d2fe0a7e252cded1dc8e6bde89`; substantive replay checkpoint `07a28317f1777fb03d678879a2b957a939d22c29`.
- Started clean on the audit branch at `6db91e5d9eea327fe1accb94b0384d752acf834d`; ran `git fetch origin` and `git merge --ff-only origin/fix/task2-calibration-contract`, fast-forwarding to `230b61ad4b68a2d2fe0a7e252cded1dc8e6bde89`. Preserved `stash@{0}`. No unrelated worktree changes were found.
- CI for that checkpoint: run [47806848297](https://github.com/csoneira/mingo-computing/actions/runs/47806848297), completed successfully.
- Compilation exited 0:
  `/home/mingo/mingo-computing/.venv/bin/python -m py_compile PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/script_2_clean_to_cal.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/task2_calibration_application.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_task2_calibration_application.py PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/test_calibration_flow.py`.
- Focused tests:
  - `/home/mingo/mingo-computing/.venv/bin/python -m pytest -q PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_task2_calibration_application.py` — **8 passed**.
  - `/home/mingo/mingo-computing/.venv/bin/python -m pytest -q PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/test_calibration_flow.py -k deferred_timing_materialization_with_skipped_modes` — **1 passed, 19 deselected**.
- One fresh detached worktree at the code checkpoint was used. The resolver preflight bound master config, station data and operations runtime paths to that worktree; no symlinks were found. Shared venv, one BLAS/OMP/MKL thread, `MPLBACKEND=Agg`, and the copied plot allowlist (empty enabled-plot list) were used.

## Inputs, reference and command

- Input: `/home/mingo/mingo-c002-normal-current/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/INPUT_FILES/COMPLETED_DIRECTORY/cleaned_mi0126317171353.parquet`; SHA-256 `5ea6c8530b3a2b96710211f1f019452c1573d3c79e52e656970e8f3bf72408da`; shape 12,137 × 183. The copied input hash matched.
- C-011 reference: `/home/mingo/c011-tdif-20261207T103732Z/normal/worktree/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/OUTPUT_FILES/calibrated_mi0126317171353.parquet`; SHA-256 `b9474af3bb81ccdac429539e55486e5ff046e95b09a7c5acceeb43a870b1a53e`; generation `867103a6d8fd4cffa9d40ece9ab273b3`; code checkpoint `0fa553d08736be906b512815687a1cfcba487c47`. The reference log is `/home/mingo/c011-tdif-20261207T103732Z/normal/candidate.log`.
- Configuration source `/home/mingo/c006-normal/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES`; Task 1 metadata source `/home/mingo/c006-normal/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_1/METADATA`; effective Task 2 config SHA-256 `2f0295f50a8df4f837a9cfe856615d0e11c25643849d034eb8651ce1d27b3a18`.

The sole actual Task 2 command exited **0**:

```bash
cd /home/mingo/c012-application-20261207T112722Z/worktree
DATAFLOW_PATHS_CONFIG=/home/mingo/c012-application-20261207T112722Z/paths.yaml \
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg \
/home/mingo/mingo-computing/.venv/bin/python -u \
PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/script_2_clean_to_cal.py \
1 --input-file /home/mingo/c012-application-20261207T112722Z/worktree/replay_input/cleaned_mi0126317171353.parquet
```

Full stdout/stderr is captured at `/home/mingo/c012-application-20261207T112722Z/candidate.log` (SHA-256 `5cfa77bcbafef0436ca3ddae03f570367a1e896803f90f8e83ae555dc58e4dcf`). No baseline rerun was needed because the verified C-011 reference was present.

## Reconstruction comparison

Candidate output: `/home/mingo/c012-application-20261207T112722Z/worktree/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2/OUTPUT_FILES/calibrated_mi0126317171353.parquet`, SHA-256 `4e0fa92cac8d6f13b9fe630651a19946bfb7a0b75b2f16c988bad2f704c1da7b`.

The candidate is **exactly equal** to the C-011 decoded table: 12,137 × 438; ordered data columns, dtypes, index, values, missing-value placements, event IDs and both activity masks match. All stable attrs match after excluding only per-run Task 2 provenance fields `code_commit_id`, `generation_id`, `execution_timestamp` and `script_sha256`. The differing Parquet byte hashes reflect run-specific provenance. Geometry is `input_file_conf_17` (exact-overlap/latest-start), z = [0, 90, 190, 420] mm. Actual calibration support was 12,137 input rows, 12,134 accepted-channel rows, 4,968 topology rows and 4,968 raw-Tsum rows; all five modes were `make`. The new Task 2 generation is `5c13dcdcda1d41dc98b77d9fd770faa1` and it matches its execution metadata row.

Activity-bit populations were measured directly: 40,451 pre-strip candidate strip observations and 25,057 accepted strip observations, matching the packet's expected counts. These are bit populations summed across event rows (distinct from 12,066 rows with any candidate strip and 12,055 rows with any accepted strip).

Tsum diagnostics: one connected component, 73 accepted CRT pairs, CRT average 521.1 ps and standard deviation 61.15 ps. Slewing fit: 22,766/22,766 rows, 16 channels, rank 16. Application corrected 20,262 canonical and 40,451 working hits.

## Read-only missing-value and activity audit

The output contains `pre_strip_activity` as `uint16`; its bit mapping is plane-major/strip-major, `(plane-1)*4+(strip-1)`, from production `strip_activity(channel_bits)` using accepted Task 1 channel bits. It is the population mask used below, never numerical nonzero occupancy. The candidate and reference `pre_strip_activity` and `pos_strip_activity` masks are identical.

For every strip, each of raw and `_cal` Qsum, Qdif, Tsum and Tdif was checked in both pre-strip-active and inactive rows. Across all 256 strip/family/kind/population combinations, the counts of NaN, +inf and -inf were each **zero**. Denominators were:

| Strip | Pre-strip active rows | Inactive rows |
|---|---:|---:|
| P1s1 | 1,778 | 10,359 |
| P1s2 | 2,654 | 9,483 |
| P1s3 | 2,753 | 9,384 |
| P1s4 | 3,044 | 9,093 |
| P2s1 | 3,787 | 8,350 |
| P2s2 | 3,142 | 8,995 |
| P2s3 | 3,023 | 9,114 |
| P2s4 | 3,132 | 9,005 |
| P3s1 | 2,534 | 9,603 |
| P3s2 | 2,793 | 9,344 |
| P3s3 | 2,413 | 9,724 |
| P3s4 | 3,184 | 8,953 |
| P4s1 | 1,742 | 10,395 |
| P4s2 | 1,643 | 10,494 |
| P4s3 | 1,550 | 10,587 |
| P4s4 | 1,279 | 10,858 |

No accepted strip had a nonfinite calibrated component. For all 16 × 4 accepted observables, `_task2` copies equal `_cal`; all rejected copies are zero. Candidate and reference finite component values and nonfinite placements also match exactly. This ordinary acquisition contains no missing/nonfinite raw component observations, so it does not exercise the new behavior on malformed measurements. No differing rows or event IDs were found; no underlying-event discrepancy investigation was triggered.

## Generation-selected metadata and schema findings

Calibration metadata CSVs each have 1,109 fields and the **same exact field-name set**; each has one row, and its generation ID matches its corresponding execution metadata row. The two excluded calibration fields are `execution_timestamp` (run time) and `task2_generation_id` (run link). After exclusion, 1,046 nonnull stable values were compared: 948 numeric (maximum absolute delta `1.1102230246251565e-15`, tolerance `1e-12`) and 98 exact text values. Another 61 fields are null in both selected rows. There are no value differences. This reconciles the prior C-011/C-010 count: 1,046 is the nonnull comparison count; including the 61 paired-null fields gives 1,107 stable named fields, with the same 948 numeric fields.

The calibration CSV field **order differs at 42 of 1,109 positions** even though the field-name set and values by name match. These positional permutations affect 20 Q_FB coefficient-field positions and 22 Q_TDIF coefficient-field positions. All exact candidate/reference field pairs are recorded in the machine evidence. This metadata serialization-order difference is not a reconstruction-table difference; downstream sensitivity to CSV column order was not assessed and is left for ChatGPT review.

Execution metadata has 26 identical field names. Excluded run-specific fields: `execution_timestamp`, `total_execution_time_minutes`, `task2_generation_id` and `code_commit_id`. The other 16 nonnull stable fields (8 numeric) match exactly; six additional stable fields are null in both; no differences were found.

The actual calibration CSV header and selected row were checked for `P1_s1_T_dif_FWHM_sample_count` and the corresponding fields for the other 15 strips (including the no-`P` prefix variant): **all 16 fields are absent**, not null or populated. The header includes each strip's FWHM width and status fields, but no FWHM sample-count field. No support count was inferred from the separate softplus diagnostic.

## Evidence and limitations

Strict machine-readable evidence (no JSON NaN/Infinity tokens): [TASK2_CALIBRATION_APPLICATION_C012_EVIDENCE.json](TASK2_CALIBRATION_APPLICATION_C012_EVIDENCE.json). It includes the complete sorted 1,109-field calibration metadata set, all per-strip raw/calibrated nonfinite counts, accepted-copy checks, generation links, metadata exclusions, exact field-order mismatches, output hashes, and absolute artifact paths. All replay artifacts are retained under `/home/mingo/c012-application-20261207T112722Z`.

The saved read-only comparison and evidence-generation command exited 0:

```bash
/home/mingo/mingo-computing/.venv/bin/python \
/home/mingo/c012-application-20261207T112722Z/audit_c012.py \
/home/mingo/c012-application-20261207T112722Z
```

This is one MINGO01 coincidence acquisition. It establishes ordinary finite-data equivalence and that no missing components occurred in this sample; it does not test a synthetic accepted measurement with nonfinite calibrated values, dedicated self-trigger Task 2, other stations, or downstream readers that may depend on metadata column order. No code change or scientific policy adjustment was made.
