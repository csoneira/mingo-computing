# E-008 — essential Task 3 validation blocked at prescribed tests

**Status: BLOCKED. Next responsible agent: ChatGPT.** The active packet's required stop condition was met: the focused scientific/audit test command exited 1. No Task 3 replay or independent product verifier was run.

## Synchronization and preflight

Started from clean `rewrite/step1-essential` at `44b99d5eb818df0df4ec6be16e8d8812c7a61cd9`; fetched and fast-forwarded from `6d64d229ce7839d9941c081e32eb89e1e73d7f44` to this revision. The packet applies to substantive code checkpoint `925b5c203b5c91e52733b35ed379416f0b172075`. The existing stash was preserved. The Task 3 legacy file's Git blob hash equals the required original `747e9033b647f2a63ded33bc1e22dbbe0089621b`.

The E-005 baseline and E-006-G candidate parquet and manifest hashes matched all four packet values before tests. The expected scratch root `/home/mingo/e008-task3-essential-20261208` did not exist and remains unused. No source, test, configuration, acquisition, or production artifact was modified.

Compilation passed (exit 0) for canonical and archived Task 3, `essential_plane.py`, `essential_task3_config.py`, `essential_task3_boundary.py`, the two Task 3 tests, and `E008_task3_compare.py`.

## Reference scan and test result

A read-only repository-wide reference scan found canonical entrypoint references in the Stage 1 guide, offload script, `test_step1_runtime_final_plot_split.py`, and `test_essential_task3_boundary.py`; these are expected current-entrypoint consumers and their selected tests passed. `test_reconstruction_audit.py` uses a task-script glob/AST loader and contains assertions tied to the old Task 3 entrypoint's source structure and helper functions.

The prescribed 13-suite command completed in 6.35 s with **122 passed, 5 failed, 2 warnings** (exit 1). The five failures are:

1. `test_coincidence_input_boundaries_require_original_event_ids` expects the literal legacy call `capture_event_population(joined_frame, source=joined_path)` in each selected canonical script; it fails on the Task 3 entrypoint.
2. `test_local_acceptance_blocks_precede_monitoring` expects the old Task 3 statement `valid_plane_activity = pre_plane_activity.copy()` and the old finalization/monitoring source sequence; its initial `source.index(start)` raises `ValueError: substring not found`.
3. `test_task3_diagnostic_populations_use_explicit_pre_and_post_masks` AST-loads `_task3_plane_charge_arrays`; the canonical Task 3 entrypoint no longer defines it, producing `StopIteration`.
4. `test_task3_charge_topology_does_not_reactivate_rejected_planes` AST-loads `compute_task3_charge_topology_codes`; it is absent from the canonical entrypoint, producing `StopIteration`.
5. `test_task3_missing_streamer_threshold_is_not_inactive_detector_metadata` AST-loads `store_task3_charge_topology_metadata`; it is absent from the canonical entrypoint, producing `StopIteration`.

The two warnings are SciPy covariance `OptimizeWarning`s in `test_full_numeric_chain_with_known_offsets_and_slewing`. These failures are recorded without deciding locally whether each old assertion remains an active contract or should be retargeted to the new module/boundary. No tests were weakened or changed.

Because the packet explicitly requires stopping before replay after any compilation or prescribed test failure, the authorized Task 3 invocation and E008 comparator were **not run**. Thus there are no E-008 Task 3 output or plane-comparison artifacts. This is a validation blocker, not evidence that the Task 3 reconstruction itself failed scientifically. ChatGPT should review the remaining test contracts and prepare a replacement packet after resolving them. Do not retry the replay under this packet.

## Commands and evidence

Compilation command, exact 13-suite pytest command, test-reference scan, full failure inventory, artifact hashes, and code-source hashes are recorded in [strict machine evidence](E008_TASK3_VALIDATION_BLOCKED_EVIDENCE.json). The expected Task 3 output directory `/home/mingo/e008-task3-essential-20261208/output` was never created. The branch has no listed GitHub Actions runs for `rewrite/step1-essential`; PR #5 remains OPEN on the separate operational branch and is unrelated. No main/production changes.
