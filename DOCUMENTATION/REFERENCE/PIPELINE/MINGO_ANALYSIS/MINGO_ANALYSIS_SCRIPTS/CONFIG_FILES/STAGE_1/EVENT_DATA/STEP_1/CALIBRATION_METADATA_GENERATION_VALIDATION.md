# Task 2 calibration metadata generation validation — C-003

**Date:** 2026-12-07
**Code under test:** `c52b18b59a889eabfb2c1c4808967945fd829ab3`
**Branch:** `fix/task2-calibration-contract` (PR #5, open; not merged)

## Result

C-003 passed locally. Normal coincidence Task 2, normal self-trigger Task 2, both nonempty zero-accepted-channel paths, and both valid empty-input paths published Task 2 products whose execution rows identify the generation stamped into the Parquet. The coincidence calibration CSV row for the normal artifact carries that same generation and policy. Generation-aware selection ignores both older unbound rows and a newer row for a different generation.

No source code, production configuration, historical metadata, acquisition data, or production output was changed. All processing and CSV mutation checks were in isolated worktrees. The intentionally seeded scratch tables were copies of saved references.

## Normal Task 2 replay

The saved Station 1 Task 1 products from the C-002 replay were used as inputs. The ordinary Task 2 entry scripts ran at `c52b18b`; the coincidence run used the local Station 1 geometry dictionary required by the script.

| Population | Task 2 output | Generation | Metadata policy |
|---|---:|---|---|
| Coincidence | 12,137 rows × 438 columns | `0b1b8bc2dbab436e8cbdcc66920652c7` | `write_if_enabled` |
| Self-trigger | 54,347 rows × 351 columns | `03fa7f0b207a4b7494f1391662ad0cf0` | `configured_selftrigger_calibration` |

Both output tables matched the saved C-002 Task 2 artifacts exactly, including values, schema/order/dtypes, event IDs and activity/topology columns. The Task 2 effective-configuration hashes also matched the saved references. The calibration metadata comparison covered 1,105 selected fields including the filename key (1,104 numerical calibration fields); maximum absolute numerical difference was `1.4988010832439613e-15`, within the existing `1e-12` tolerance.

The coincidence `task_2_metadata_execution.csv` generation and policy matched its Parquet attributes exactly. Its `task_2_metadata_calibration.csv` had one row and 1,109 columns, including `task2_generation_id` and `task2_calibration_metadata_policy`; the row matched the artifact generation, basename and `write_if_enabled` policy. `select_generation_calibration_row` returned that exact row. The self-trigger execution row matched its artifact generation and configured-matrix policy; the self-trigger metadata directory contained no calibration measurement CSV.

The first isolated coincidence invocation could not resolve geometry because the ignored Station 1 input dictionary was absent in the new worktree. It stopped before publishing an artifact. After copying the same host-local dictionary used for the C-002 replay, Task 2 completed. The saved C-002 dictionary and the available local dictionary differed only in the validity end date and a comment for the selected geometry period; both included the tested 2026-11-13 acquisition and selected the same geometry. The resulting Task 2 table and effective-configuration hash matched the C-002 reference.

## Observation-free Task 2 products

The C-002 Task 1 fixtures were replayed through the actual Task 2 entry points at `c52b18b`:

| Population | Task 2 output | Generation | Policy | Result |
|---|---:|---|---|---|
| Coincidence, 100 recorded rows, no accepted channels | 100 × 316 | `df65c7de71f34615a7a1fb2c45894935` | `not_attempted_no_accepted_channels` | All original IDs/order, datetimes, trigger topology and zero channel mask preserved; 100 retained, 0 active, 100 inactive |
| Coincidence, valid empty input | 0 × 279 | `73bcf70601c74d5680002947819fb6eb` | `not_attempted_empty_population` | Typed empty handoff and original coverage preserved |
| Self-trigger, 100 recorded rows, no accepted channels | 100 × 217 | `c9c7fe794d3d4cd5a11ffdf92f9b1c2c` | `not_attempted_no_accepted_channels` | All original IDs/order, datetimes, trigger topology and zero channel mask preserved; 100 retained, 0 active, 100 inactive |
| Self-trigger, valid empty input | 0 × 214 | `53d78fff80444e36857bd306b6935ef3` | `not_attempted_empty_population` | Typed empty handoff and original coverage preserved |

For all four artifacts, the Task 2 execution CSV contained exactly one row for that Task 2 generation and the same policy as the Parquet. Coincidence coverage remained 17:13:52–17:13:59 UTC for the inactive fixture and 17:17:01–17:18:01 UTC for the empty fixture. Self-trigger coverage remained 17:17:01 UTC for the inactive fixture and 17:13:52–17:29:48 UTC for the empty fixture.

Each coincidence scratch metadata directory was seeded with two saved rows: one generation-less legacy calibration row and the newly generated normal coincidence row. After inactive and empty Task 2 runs, both CSVs remained exactly equal cell-by-cell and in row/column order to their two-row seeds; neither bypass wrote a calibration row. The selector returned `None` for each bypass artifact despite the same-basename normal and legacy rows. A selector check with the normal row, an artificially newer row carrying a different generation, and a legacy row still returned only the exact normal artifact generation. No fabricated generation was assigned to the legacy row.

## Automated validation and CI

- Complete tracked-test discovery, warnings enabled: **645 passed, 13 skipped, 441 warnings, zero failed** (41.12 seconds).
- Skips were the existing inference tests requiring unavailable dictionary/dataset CSV resources. Warnings were reported, not suppressed; the large majority remain the existing NumPy generic-timedelta deprecations.
- GitHub Simulation Checks at `c52b18b`: [run 47713610154](https://github.com/csoneira/mingo-computing/actions/runs/47713610154), success.
- PR #5 remains open and unmerged.

This verifies Task 2 generation binding and the selector contract with these Station 1 artifacts. It does not migrate historical comparison consumers, establish transactional CSV/Parquet publication, or resolve the separate nonzero-channel/insufficient-calibration case.
