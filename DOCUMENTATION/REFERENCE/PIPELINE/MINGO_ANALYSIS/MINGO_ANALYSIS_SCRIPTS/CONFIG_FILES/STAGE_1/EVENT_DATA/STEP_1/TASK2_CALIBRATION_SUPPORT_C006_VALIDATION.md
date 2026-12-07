# Task 2 explicit-null calibration replay (C-006)

**Date:** 2026-12-07

**Code under test:** `bd8d1e737939b04bed4e5cc2ecc31537bc01ed75` (branch head `49663604820e13933fa072cbb5c33f51319224a3`)

**PR:** [#5](https://github.com/csoneira/mingo-computing/pull/5), open; no merge or production deployment

## Setup and tests

The audit worktree fast-forwarded cleanly from `8a638d6` to remote `4966360`; the existing stash was preserved. Four fresh detached worktrees were created at that checkpoint. Each used the saved Station 1 Task 1 coincidence artifact for `mi0126317171353`, copied Task 1 metadata and the local Station 1 geometry dictionary, and wrote to its own scratch outputs. No production files were changed. The run resolved geometry to conf 17, z `[0, 90, 190, 420]` mm. `create_plots` was false in these replay configurations.

The focused regression specified by C-006 passed:

```text
python -m pytest -q PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/test_calibration_flow.py -k deferred_timing_materialization_with_skipped_modes
1 passed, 19 deselected
```

Per the packet, the full local suite was not repeated because code/test CI was green. GitHub [run 47777029410](https://github.com/csoneira/mingo-computing/actions/runs/47777029410) passed on `4966360`: **683 passed, 13 skipped, 441 warnings**, and recovery-manifest validation succeeded. GitGuardian also passed.

## Four actual Task 2 runs

All entry-point invocations exited **0**: ordinary make mode and null cases A, B and C.

### Ordinary make-mode control

Compared with the saved C-005 Task 2 product:

- The `12,137 × 438` table is exactly equal by values, columns/order, dtypes, index, event identities, activity masks and topology.
- Support is 12,137 input rows, 12,134 accepted-channel rows, 4,968 exact-topology rows and 4,968 raw-Tsum rows. All five calibration modes are `make`; slewing flags are enabled as in the reference.
- Pre-filter candidate strip population is 40,451; accepted strip population is 25,057.
- There are 1,104 named calibration fields, 1,008 numeric. Numeric values match the saved C-005 metadata within `1.23e-15` maximum absolute difference, with identical null placement. Calibration CSV columns have the same set but a different order; values were matched by field name. The event table itself has identical column order.
- Parquet provenance, execution metadata and calibration CSV all bind to Task 2 generation `05659a70c0e54548a24d807b3aab467e`.

### Explicit-null cases

All three configs resolved all five modes to null. Execution CSV mode fields are blank/NaN, which is the CSV representation of YAML null; `analysis_mode=1`. Slewing stage, diagnostic and application switches are false. All three report `task2_calibration_metadata_policy=no_new_measurements`, `task2_tsum_calibration.status=not_applied`, and have no calibration-measurement CSV. Each output binds its own Task 2 generation to the execution row:

| Case | Main calibration support | Exact entry-point counts | Task 2 generation | Accepted strips |
|---|---|---|---|---:|
| A: scalar null, empty exact topology | `empty_explicitly_disabled`, stage `exact_topology` | input 12,137; accepted channels 12,134; topology 0; raw Tsum 0 | `9a43ee8b05e042529ed11cae2492fa4f` | 11,854 |
| B: station-list null, empty raw-Tsum window | `empty_explicitly_disabled`, stage `raw_tsum` | input 12,137; accepted channels 12,134; topology 4,968; raw Tsum 0 | `4dac87172f064521b3bd5b96fafc5b3e` | 11,854 |
| C: scalar null, nonempty selection | `nonempty_main_sample` | input 12,137; accepted channels 12,134; topology 4,968; raw Tsum 4,968 | `3802f2221f694e0f942c3d7f647be4ca` | 11,854 |

The exact A/B/C Task 2 tables all compare equal (`DataFrame.equals`), including all 438 columns, ordered schema, dtypes, event order, strip masks and topology. All retain 12,137 unique ordered event IDs (1–66,484). `datetime`, `tt_task0_acq`, `tt_task0_raw`, `tt_task1_clean`, `acquisition_type` and upstream `pos_channel_activity` exactly match the input. All three retain 40,451 pre-filter strip bits and 11,854 accepted strip bits; `pre_strip_activity`/`pos_strip_activity` are `uint16`, and `tt_task2_cal` is `int16`.

Each output has the 16 `*_tdif_cal` and 16 `*_tsum_cal` columns. For every row, each timing `_cal` column exactly equals its measured source column, including nonfinite-value placement; the skipped-stage branch did not apply an offset or an application mask. The mode metadata is the signal that these are measured uncorrected quantities.

No slewing fit/application or mode-selected calibration fit was invoked in these null-mode runs; the calibration modes are null, all slewing switches are off, no calibration CSV is created, and no-new-measurements is recorded. The Task 2 production filtering still ran on the recorded working population. It accepted 11,854 strips in each null case (compared with 25,057 under normal calibration); this change is expected from the unchanged production strip cuts applied to uncalibrated values. No equality to normal make-mode values is claimed.

### Support-count detail

For A, the observed artifact reports `raw_tsum_rows=0`, not `null`, while `empty_stage=exact_topology` and `topology_rows=0`. In the earlier required-estimator make-mode failure, the Tsum selection was not reached and the support field was null. Under explicitly disabled modes, execution continues and evaluates the Tsum selection on the already-empty topology sample, yielding zero. The stage label remains `exact_topology`; no change was made to production code or support semantics.

## Limits and handover

This verifies the narrow explicit-null timing materialization fix on one Station 1 coincidence acquisition. It does not validate self-trigger acquisitions, another station, Tasks 3–5, Stage 2, or other detector periods. The C-006 replay worktrees, Parquets and logs remain under `/home/mingo/c006-*` outside Git. No source or production configuration/data/output changed during this validation.

**C-006 status: EXECUTED; all four actual Task 2 entry points succeeded, with exact normal-reference and A/B/C checks as above.** Next actor: ChatGPT to review the handover and resume the prioritized Task 3 position/plane reconstruction audit.
