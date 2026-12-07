# C-024 blocked by current CI failures

**Status: BLOCKED. Next actor: ChatGPT.** The packet requires stopping on a known CI failure. No source, test, configuration or scratch changes were made.

## Synchronization and CI

- Local audit branch started at `75af9a4204d362a9f42ac35e920a1bc3c81c5892`, clean on `fix/task2-calibration-contract`; fetched and fast-forwarded to remote HEAD `8860fb830db37a53ceabc0a3cb7b67cfb639afee`. PR #5 remains OPEN against `main`. Production `main` and unrelated stash were untouched.
- C-024 code checkpoint is `c1c951dd66c6642c69f24d15ec8b4a7bdcf0248b` plus subsequent cleanup commits and documentation-only descendants.
- Synchronized-head CI run [47860019562](https://github.com/csoneira/mingo-computing/actions/runs/47860019562) failed. Job `simulation-checks`, step `Run repository test suites`, exited 1. Suite totals: **3 failed, 779 passed, 13 skipped, 441 warnings** (41.65 s).

## Exact failures and tracked references

All three failures originate from `SUPPORT/SHARED_CODE/tests/test_reconstruction_audit.py` dynamically locating functions in Task 3's principal script and receiving `StopIteration` because the definitions are absent:

1. `test_source_tt_min_charge_requires_every_trigger_plane`, test line 208: expects `compute_source_tt_min_charge`.
2. `test_task3_crosstalk_uses_artifact_not_newer_metadata`, test line 385: expects `load_task3_crosstalk_thresholds`.
3. `test_source_tt_min_charge_requires_finite_measurements`, test line 520: expects `compute_source_tt_min_charge`.

The AST loader at test line 65 searches `STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_3/script_3_cal_to_list.py`, then raises `StopIteration` when the expected top-level function is not present. The current legacy-helper manifest lists both names as deleted Task 3 helpers. `git grep` confirms the two test references remain in tracked active tests; the rest of the selected active tree search returned no other references to these identifiers. This is a concrete test dependency that conflicts with the deletion; its scientific ownership and appropriate resolution require ChatGPT's review. No repair or test change was attempted.

## Execution disposition

The packet's first step says to stop on known failing CI. Consequently no C-024 local compile/test command, active-reference broadening, worktree setup or Task 2/3/4 real-data replay was run. Those validation outputs do not exist; no numerical comparison is claimed. No task is marked executed. The failure should be reviewed and the packet replaced or reauthorized on a passing code checkpoint before any replay. Full CI failure details are available from the linked run and `gh run view 47860019562 --log-failed`.

Strict machine-readable evidence: [C024_BLOCKED_CI_REMOVED_TASK3_TEST_HELPERS_EVIDENCE.json](C024_BLOCKED_CI_REMOVED_TASK3_TEST_HELPERS_EVIDENCE.json).
