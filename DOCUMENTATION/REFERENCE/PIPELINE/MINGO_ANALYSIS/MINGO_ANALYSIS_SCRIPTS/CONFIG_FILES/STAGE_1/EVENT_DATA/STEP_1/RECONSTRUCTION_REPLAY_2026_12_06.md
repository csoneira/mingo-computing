# Stage 1 reconstruction validation and module extraction

## Baseline and scope

The local development worktree fast-forwarded to the GitHub PR #5 head at `cac1cb43e044cb28b834867a7dae2db7f4e3734c`. The branch had 53 PR commits and 44 changed files. There were no unpublished development commits or tracked worktree changes. The existing independent stash was preserved. The local baseline matched GitHub run 47336543055 with 629 passes, 13 skips and 460 warnings. Production continued from its existing `main` checkout.

The reconstruction contract remains in [ACTIVITY_CONTRACT.md](ACTIVITY_CONTRACT.md). This validation cycle covers a limited set of extractions following the replay. The existing sign conventions, calibration policies, thresholds, DAQ exposure interpretation and fit equations were retained.

## Architecture and corrected behavior

| Task | Baseline script lines | Refactored script lines | Change |
|---|---:|---:|---|
| 2 | 17,878 | 16,743 | Calibration population and strip selection are independently importable. |
| 3 | 8,121 | 8,107 | Strip charge and timing aggregation is independently importable. |
| 4 | 7,950 | 7,958 | Actual solver attempts are tracked explicitly and accepted observables are materialized in a batch. |

- `task2_calibration_population.py` owns calibration topology and charge population selection and temporary sequential charge zeroing. It accepts a frame and explicit selection parameters. Charge matrices are reused within stages between mutations.
- `task2_strip_filtering.py` owns production calibrated range gates, strip relationship evaluation and offender selection. It reuses the strip column mapper and shared minimum vertex cover. It leaves calibration-population selection separate. The transferred filter and population tests call the production functions directly.
- `task3_plane_observables.py` takes four strip observable arrays and the authoritative accepted mask for one plane. It delegates the existing timing estimator to the shared reconstruction numerics. Tests cover true zeros, inactive large measurements and missing active time. The later strip-to-fC conversion is unchanged.
- `task4_fit_state.py` uses actual detached-fit batches and TimTrack iteration counts to record attempts. Eligibility requires at least two finite accepted spatial and timing observations. A configured solver that executes no iterations does not count as an attempt. A finite result outside a fit attempt does not count as a successful fit. Detector acceptance continues to be computed separately.
- Task 4 handoff now batches accepted and diagnostic columns into a single table operation while preserving column order, data types, and acquisition attributes. Warnings are enabled throughout.

No fit-state flags changed on the two replayed acquisitions. The change addresses configurations and inputs where a solver can be enabled without entering a numerical fit.

## Real acquisitions and artifact comparison

The baseline and refactored copies ran in separate Git worktrees with only read access to production acquisition files. Each run used the same Python environment and copied input. BLAS and OpenMP thread counts were set to one. Raw acquisition files and intermediate artifacts were retained in the local replay worktrees.

| Acquisition | Output mode | Coincidence rows | Self-trigger rows | Compared Parquets |
|---|---|---:|---:|---:|
| `mi0126317171353` | Checked-in settings | 12,137 | 54,347 | 12 |
| `mi0126317171353` | Full output explicitly enabled for Tasks 1–5 | 12,137 | 54,347 | 12 |
| `mi0126317172949` | Checked-in settings | 38,299 | 19,343 | 12 |

Checked-in settings select compact output for Tasks 1–3 and 5, and full output for Task 4. All 36 before/after Parquet pairs from the three complete replays matched exactly for table values, column names and order, data types, event IDs and order, activity patterns, topologies, and fit parameters. Acquisition coverage, the measured-live-time indicator, angular units, azimuth frame, charge convention, and stage provenance keys matched. Run-specific provenance values such as execution timestamps and generation IDs were excluded from equality by design. Each comparison also checked event ID uniqueness and that acceptance cleared or retained bits only.

Each Task 2 calibration CSV comparison covered 1,105 acquisition and per-plane fields. The maximum absolute numeric differences across the three runs were 1.28e-15, 1.11e-15 and 8.88e-16, all in serialized slewing coefficients. The tolerance was 1e-12 absolute and relative for these floating-point metadata comparisons. There was no difference in the stored reconstruction values.

For the first acquisition, there were 8,560 accepted coincidence fits and 774 accepted self-trigger fits. The second had 26,988 attempted coincidence fits, of which 26,987 passed the final fit filter, and 288 accepted self-trigger fits. Rows with zero accepted detector activity remained present in both populations.

Two-file joined analysis was attempted with both compact and full output at the baseline. Both stopped at the Task 1 guard, `Per-acquisition scientific metadata requires joined_analysis_files: 1.` The intentional guard remains in place. A joined scientific replay would require per-partition calibration and metadata semantics agreed separately.

## Performance and warnings

Measurements below are single observations of wall seconds and peak RSS in KiB. The post-extraction replays ran concurrently in isolated worktrees, so wall-time differences include contention and do not establish a speedup or a regression.

| First acquisition, checked-in mode | Baseline wall seconds | Refactored wall seconds | Baseline peak RSS | Refactored peak RSS |
|---|---:|---:|---:|---:|
| Task 2 coincidence | 12.04 | 13.02 | 495,188 | 509,780 |
| Task 3 coincidence | 2.56 | 2.99 | 502,840 | 502,608 |
| Task 4 coincidence | 5.14 | 5.50 | 752,216 | 761,100 |
| Task 4 self-trigger | 9.46 | 18.85 | 2,857,348 | 2,844,984 |

Task 4 fragmentation warnings in the replay logs went from 26–55 per run to zero. The full local suite moved from 460 to 379 warnings, with 631 passes and 13 skips. The recovery-manifest dry run passed. The remaining warnings include Task 2 and Task 3 wide table construction and generic-timedelta deprecations in Stage 2 schema, daily distribution, test code and pandas internals. No Stage 2 time arithmetic was changed in this cycle.

## Zero-event acquisition lifecycle

A replay copy containing only the self-trigger records of the first acquisition reproduced the empty-branch defect. Task 0 successfully parsed 54,347 self-trigger rows and wrote a schema-valid zero-row coincidence artifact with recorded coverage from 17:17:01 to 17:18:01 UTC. Task 1 moved the coincidence artifact to `ANCILLARY/EMPTY_FILES` without creating a cleaned product. Later stages have their own early exits on missing row timestamps or empty tables. Task 0 currently classifies raw inputs with no valid parsed rows as errors. A completely empty raw file carries no evidence of an acquisition's coverage by itself.

An end-to-end correction should use an explicitly validated acquisition envelope with identity, trigger population, timestamp bounds, coverage basis and provenance. A valid empty branch should emit typed empty artifacts through Tasks 1–5 and bypass estimators that require data. A nonempty acquisition with no accepted measurements should retain every original row, with zero accepted masks. Malformed input and missing metadata should get distinct failure states. Stage 2 should receive authoritative recorded coverage separately from counts, using its current interval union to prevent counting shared trigger-branch coverage twice where those populations are combined. This needs dedicated tests and a downstream metadata contract before activation. Empty-branch publication remained unresolved at this checkpoint. The follow-up report documents the implementation and validation.

## Remaining work

Task 2 calibration-stage orchestration, pedestal and slewing application, diagnostics and metadata serialization still occupy much of its entry script. Task 3 still mixes position reconstruction and plotting with executable control flow. Task 4 still owns the iterative fit loops, leave-one-out orchestration and diagnostic efficiency code. The next extractions should retain these saved comparisons and add more than one station, controlled serial profiling, and a valid zero-event acquisition regression through accumulation. This replay covers one station and two acquisitions. It does not certify performance on all stations, calibration periods or detector operating conditions.

### Replay count reconciliation

The 36 pairs count the complete Tasks 0–5 replay sets. A separate Task 4 compact-output experiment compared the fitted and Task 5 output Parquets for the first acquisition, using saved upstream input. Including those two independent artifact comparisons gives 38 pairs.
