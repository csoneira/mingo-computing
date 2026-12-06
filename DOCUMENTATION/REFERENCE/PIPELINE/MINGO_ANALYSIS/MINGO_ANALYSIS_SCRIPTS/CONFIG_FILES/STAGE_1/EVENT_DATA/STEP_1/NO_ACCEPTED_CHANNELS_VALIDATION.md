# Nonempty acquisition with no accepted channels: C-002 validation

**Date:** 2026-12-06
**Code under test:** `28a10ed4870336b9a1f2267a604d9649f8b762d5`
**Branch:** `fix/task2-calibration-contract` (PR #5, open; not merged)

## Result

The observation-free publication path for a nonempty acquisition with no accepted Task 1 channels passed local synthetic-entry-point validation for both coincidence and self-trigger processing. The ordinary Station 1 replay was unchanged from the saved predecessor reference. Stage 2 retained recorded exposure while producing zero accepted counts and rates, including when overlapping zero-row trigger artifacts were deliberately accumulated together.

No reconstruction code, production configuration, acquisition data, or production output was changed for this validation. Generated artifacts stayed in isolated scratch worktrees.

## 100-row zero-measurement acquisitions

The coincidence fixture used 100 rows from `mi0126317171353`, zeroed measurement values, unique ordered event IDs, and timestamps from 2026-11-13 17:13:52 through 17:13:59 UTC. The self-trigger fixture used 100 self-trigger records from the same source; its timestamps all fell at 17:17:01 UTC. Stage 2 correctly reports timestamp coverage, not measured DAQ live time.

| Check | Coincidence | Self-trigger |
|---|---:|---:|
| Task 5 rows / columns | 100 / 498 | 100 / 399 |
| IDs, timestamps, trigger code and upstream channel mask preserved in order | Yes | Yes |
| Recorded interval | 17:13:52–17:13:59 (8 seconds) | 17:17:01 (1 second) |
| State | `valid_no_accepted_channels` | `valid_no_accepted_channels` |
| Task 2/3/4 pre, pass and pos masks | All zero; required unsigned widths | All zero; required unsigned widths |
| Task 2–5 execution metadata | 100 retained, 0 active, 100 inactive | 100 retained, 0 active, 100 inactive |
| Task 2 calibration / Task 4 fit | `not_attempted_no_accepted_channels` | `not_attempted_no_accepted_channels` |
| Task 5 topology | `tt_task5_gated=0`, `tt_task5_post=0`; `gate_mask:uint64=1`, `gate=all_events` | Same |

All stages retained provenance through Task 5. For the coincidence fixture, its already valid Task 0–1 inputs came from generation `70325cb`; Tasks 2–5 recorded the tested commit `28a10ed`. Every stage of the self-trigger fixture recorded `28a10ed`. The Task 5 artifacts had zero event charge, all four fit lifecycle flags false, and unavailable fit quantities remained missing. The Task 3 charge classification remained missing. The inclusive all-events gate was not counted as accepted detector activity.

The coincidence Task 5 product was consumed by the actual Stage 2 accumulation entry point using the checked-in accepted-rate schema. It produced one minute bin (`2026-11-13 17:13`), `__bin_live_seconds=8`, `Q_event_count=0`, zero accepted group counts and zero rates.

## Empty trigger populations

Both pre-existing zero-row sibling branches were rerun through Tasks 2–5 on `28a10ed`. They published typed `(0, 361)` coincidence and `(0, 296)` self-trigger Task 5 Parquets. The coincidence interval remained 17:17:01–17:18:01 UTC; self-trigger remained 17:13:52–17:29:48 UTC. Both products had stage provenance 0–5, and activity masks retained their declared dtypes (`uint32` channels, `uint16` strips, `uint8` planes/events; Task 5 gate mask `uint64`). Empty populations remain distinct from the 100-row `valid_no_accepted_channels` state.

To exercise overlap in the real Stage 2 entry point, both zero-row artifacts were placed in a fresh scratch lake and the scratch copy of the config set `cluster_of_files: 2` (the checked-in value is 0). Stage 2 included both files. Their individual recorded coverage totals 1,017 seconds, with a 60-second overlap; the accumulated output covered the 957-second union across 17 minute bins. Every `Q_event_count`, accepted group count and rate was zero. In the shared 17:17 and 17:18 bins the contribution metadata listed both input basenames while live seconds remained the interval union. This verifies no duplicated exposure for these overlapping recorded intervals; it does not establish physical DAQ live time.

## Normal acquisition comparison

The production Task 0–5 scripts were run in a fresh worktree on `mi0126317171353`, for both trigger populations, then compared with the saved reference replay at `cac1cb4` (an ancestor of the previously validated `2aa0570` line). All **12** Parquet pairs matched exactly for table values, schema, dtypes, column order, event identity/order, activity masks, topologies and fit columns:

- 12,137 coincidence events.
- 54,347 self-trigger events.
- 1,105 calibration metadata fields compared; maximum absolute difference `1.2212453270876722e-15` in `P4_s1_T_slew_coeffs__0`, within the existing `1e-12` tolerance.

The replay runner completed Tasks 0–5 for coincidence and the dedicated self-trigger Tasks 1–2 plus shared Tasks 3–5. It used the local Station 1 acquisition and scratch-only outputs; no production artifact was overwritten.

## Calibration metadata caveat

The no-accepted-channel Task 2 run wrote its execution/status record and did **not** write a new calibration row. The scratch Task 2 calibration CSV did not exist for either run. The station-local historical Station 1 calibration CSV contains four existing rows for basename `mi0126317171353`; its schema has filename, execution timestamp, parameter hash and calibration values, but no code commit, configuration snapshot or generation identifier. The new Parquet provenance and Task 2 execution record do identify the current generation and explicitly state that calibration was not attempted. The old CSV rows remain visible and cannot be assigned a reconstruction generation from that CSV alone. The inspected Tasks 3–5 and Stage 2 paths did not read this calibration CSV to obtain constants; any external consumer of the historical CSV remains outside this validation. Historical rows were not changed or removed.

## Automated validation and CI

- Full tracked-test discovery, warnings enabled: **637 passed, 13 skipped, 431 warnings, 0 failed**.
- Recovery manifest dry run: passed (330 directories and 50 cron jobs planned; no execution).
- GitHub Simulation Checks for `28a10ed`: [run 47707876725](https://github.com/csoneira/mingo-computing/actions/runs/47707876725), success.
- PR #5 remains open and clean/mergeable; it was not merged.

The 13 skips are the existing resource-dependent tests. This is a focused Station 1 validation, not a physical DAQ live-time measurement, all-station certification, nor a review of arbitrary external calibration metadata consumers.
