# Task 2 calibration support validation (C-005)

**Date:** 2026-12-07

**Code checkpoint:** `9aa5768914dfab21acfbea149b1bf385ca7e48aa`

**PR:** [#5](https://github.com/csoneira/mingo-computing/pull/5), open; no merge or production deployment

**Scope:** Isolated Station 1 coincidence Task 2 runs using the saved Task 1 artifact for `mi0126317171353`. No reconstruction code, production configuration, or production artifacts were modified.

## Validation setup

The audit worktree was synchronized with `origin/fix/task2-calibration-contract` at `9aa5768`. The working directory was clean before this validation; the existing stash was preserved. Each run used a separate scratch worktree and wrote only to that worktree's output/metadata directories. The input was the existing 12,137-row Task 1 cleaned artifact in the saved C-002 replay. The Station 1 geometry dictionary was copied into each scratch tree; the Task 2 log selected `input_file_conf_17:exact_overlap_latest_start`, with z positions `[0, 90, 190, 420]` mm. Task 2 config had `create_plots: false`, so no plots were run.

The full tracked-test discovery command selected **78 modules** and completed with **682 passed, 13 skipped, 441 warnings** in 42.22 s. The 13 skips require unavailable inference dictionary/dataset CSV resources. Focused `test_task2_calibration_support.py`: **28 passed** in 0.36 s. The 441 warnings are principally the existing generic NumPy timedelta deprecations (including Stage 2 tests); they were not suppressed.

GitHub PR #5 was open and mergeable at the synchronized code checkpoint. Simulation Checks [run 47771678143](https://github.com/csoneira/mingo-computing/actions/runs/47771678143) and GitGuardian both succeeded on `9aa5768`. This CI result predates this documentation-only handover commit.

## Ordinary make-mode replay

The new Task 2 output exactly matches the saved C-003 reference table:

| Check | Result |
|---|---|
| Rows and columns | Both `12,137 × 438` |
| Ordered columns, dtypes, index, values | Exact equality (`DataFrame.equals == True`) |
| Event IDs | Unique; first/last IDs 1 and 66,484 |
| Activity/topology columns | Included in the exact table comparison |
| Task 2 generation binding | Parquet provenance and calibration CSV both `8edc7846433d42cf8f89fcc4f92ab32a`; execution CSV agrees |
| Selected geometry | `input_file_conf_17:exact_overlap_latest_start`, `[0, 90, 190, 420]` mm |

The Parquet `task2_main_calibration_sample` and execution CSV report the same support:

| Support field | Actual entry-point value |
|---|---:|
| Status | `nonempty_main_sample` |
| Input rows | 12,137 |
| Accepted-channel rows | 12,134 |
| Exact-topology rows | 4,968 |
| Raw-Tsum rows | 4,968 |
| Five calibration modes | All `make` |
| Slewing stage / diagnostics / application | All enabled |

The calibration CSV has 1,109 columns: five identity/provenance fields and 1,104 calibration fields. Of those calibration fields, 1,008 are numeric. All numeric values match the saved C-003 row within `1.12e-15` maximum absolute difference; null placement also matches. (The earlier packet's “1,104 numerical fields” count refers to calibration fields overall, including status/text fields.)

For context, this output contains 40,451 pre-filter active strips and 25,057 accepted strips across its 12,137 events; `pos_strip_activity` is `uint16`, `tt_task2_cal` is `int16`, and both are present for all rows. These are ordinary calibrated-mode values, not the expected result of explicitly disabling calibration.

## Empty-sample make-mode controls

Both configurations retained the normal `make` modes and enabled slewing. They altered only temporary main calibration-subsample row filters; the input and production `working_sample` filters were unchanged.

| Scratch case | Entry-point outcome | Reported support | Publication |
|---|---|---|---|
| Exact topology restricted to plane combination `[1234]` and strip topology `0000` | Nonzero exit with `InsufficientCalibrationSample`; `empty_stage=exact_topology` | Input 12,137; accepted-channel 12,134; topology 0; raw-Tsum `null` because the later window was not reached | No calibrated Parquet or calibration CSV row; status completion fraction 0.5 |
| Original topology, Station 1 raw-Tsum window `[133.0903930664, 134.0903930664]` ns | Nonzero exit with `InsufficientCalibrationSample`; `empty_stage=raw_tsum` | Input 12,137; accepted-channel 12,134; topology 4,968; raw-Tsum 0 | No calibrated Parquet or calibration CSV row; status completion fraction 0.5 |

The second window is finite, ordered, and above the observed active raw-Tsum maximum of 132.09039 ns. The earlier helper-only preflight reported different charge-zeroing and selection counts. It did not reproduce the entry point's complete sequential path and is not authoritative. The actual script logs consistently report charge-zeroing failures `{channel: 0, strip: 0, plane: 0, detector: 489}` and the support values above. No scientific behavior was changed to reconcile the obsolete preflight.

## Explicit-null cases: verified integration defect

Three separate configs were exercised with all five station-resolved calibration modes explicitly null and all three slewing switches off:

| Case | YAML null representation | Main calibration selection |
|---|---|---|
| A | Scalar `null` | Empty exact-topology sample (`plane_combination: [1234]`, `strip_topology: [0000]`) |
| B | Station-indexed list element `null` at station 1 | Original topology, empty raw-Tsum window above observed values |
| C | Scalar `null` | Original, nonempty topology/Tsum selection |

The shared production resolver returns `None` for each of the five modes in all three configs. All slewing switches are false. However, **all three actual Task 2 invocations exit before output publication** with:

```text
KeyError: Final calibrated strip gate cannot run before all four calibrated columns exist;
missing: p1_s1_tsum_cal, p1_s1_tdif_cal
```

The exception originates in `task2_strip_filtering.py:apply_task2_final_calibrated_strip_gate`, called from the Task 2 entry point at line 14763. With calibration explicitly skipped, the required `_cal` columns are not materialized, while the production gate still requires them. This is a verified integration defect in the explicit-null execution path.

Consequences and evidence:

- No A/B/C calibrated Parquet was emitted; therefore their recorded rows, masks and topologies cannot be compared, and the required empty-sample support metadata is not persisted in an artifact.
- No calibration CSV was created and no successful Task 2 generation was published in any of the three isolated output directories.
- Each run's status file records completion fraction `0.5`.
- Config resolution was independently checked with the production `resolve_station_mode` helper. The runtime logs show the failure occurs after input loading, charge-zeroing diagnostics, and geometry lookup, at the final calibrated strip gate.
- Because the approved packet requires identical production filters across A/B/C, the gate was not disabled to force these runs through. No new fallback values or zero-filled calibration results were invented.

The code-level contract tests for null resolution and empty-sample assessment pass, but the real entry point does **not** yet satisfy the claimed end-to-end skip contract. ChatGPT should specify the correction. A focused future repair will need to decide how the final calibrated-strip gate behaves when calibration modes are intentionally disabled, while preserving the explicit distinction between unavailable calibration and a measured zero. Until then, explicit-null Task 2 processing is not usable end to end under the checked-in production gate configuration.

## Existing calibration metadata / QA table inspection

Read-only inspection of the saved C-003 normal calibration CSV found:

- 16 per-strip scalar `T_dif` estimates: **0 missing/nonfinite, 0 zero**.
- 16 per-strip `T_dif_FWHM_ns` fields: **16 finite**, all 16 status fields `ok`.
- Station-local imported QA file `calibrations_task_2.csv` at the configured MINGO01 quality-assurance path: **absent**. No QA rows or imported coefficients were available to inspect or apply.

## Limits and handover

This was one coincidence acquisition at Station 1. No self-trigger rerun, additional station, fitting comparison, or production replay was performed. Null-mode end-to-end table equality is blocked by the verified final-gate exception. All scratch outputs and logs remain outside Git under `/home/mingo/c005-*` and `/home/mingo/c005-evidence`; no acquisition/Parquet artifacts were added to the repository.

**C-005 status: EXECUTED with an integration defect found.** Next actor: ChatGPT to review the defect evidence and prepare a narrow correction packet; do not infer null-mode output semantics from the incomplete runs.
