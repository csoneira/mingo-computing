# Contextual operations script usage audit

This is an evidence-based inventory for deciding which scripts should remain
in the active operations tree. “No in-repository caller found” does not mean
“unused”: interactive and emergency tools may be invoked manually, and this
repository does not contain shell history for those calls.

## Evidence checked

- Active (non-commented) command paths in
  `CONTEXTUAL/CONFIG/CONTENTS/cron/analysis_pc.crontab`.
- Calls between scripts, shell startup helpers, setup/recovery code, and
  tracked documentation.
- The local ignored cron logs present during this audit. Several scheduled
  Contextual jobs had logs updated on 2026-11-10. This confirms recent use on
  this checkout, but the logs are runtime state and are not repository source.
- Git history only as a maintenance signal. Recent commits mostly reflect the
  November repository reorganization, so commit dates alone do not establish
  that a script was executed.

## Active scheduled or scheduled-through-a-helper

These are named in the active cron template, or are called by something that
is. Keep them in the live tree unless the cron workflow is intentionally
changed.

| Script | Evidence |
| --- | --- |
| `DATA_MAINTENANCE/FILE_FLOW_TRACKER/file_flow_realtime.py` | Active cron entry; local runtime log updated Nov 10. |
| `DATA_MAINTENANCE/FILE_FLOW_TRACKER/file_flow_tracker.py` | Active cron entry; local runtime log updated Nov 10. |
| `DATA_MAINTENANCE/FIX_METADATA_FILES/fix_event_metadata_files.py` | Active cron entry; local runtime log updated Nov 10. |
| `DATA_MAINTENANCE/FLUSH_FROM_UNPROCESSED/flush_from_unprocessed.sh` | Active cron entry; local runtime log updated Nov 10. |
| `DATA_MAINTENANCE/REMOTE_LOG_BACKUP/run_log_backup.sh` | Active cron entry; local runtime log updated Nov 10; calls the history-pruning helper below. |
| `DATA_MAINTENANCE/REMOTE_SYNC/sync_station_scripts.sh` | Active station-specific cron entries; local logs updated Nov 10. |
| `MAINTENANCE/AUTO_CLEAR_SWAP/auto_clear_swap_if_idle.sh` | Active cron entry; local runtime log updated Nov 10. |
| `MAINTENANCE/CLEANERS/clean_dataflow.sh` | Active cron entry; wrapper for `clean_dataflow.py`; local runtime log updated Nov 10. |
| `MAINTENANCE/ERASE_ALL_CRON_LOGS/erase_cron_logs.sh` | Active nightly cron entry; local runtime log updated Nov 9. |
| `NOTIFICATIONS/TELEGRAM_BOT/persistent_telegram_bot_check.sh` | Active cron watchdog; starts `mingo_analysis_bot.py`; local logs exist. |
| `NOTIFICATIONS/TELEGRAM_BOT/mingo_analysis_bot.py` | Started by the active bot watchdog; local bot log updated Nov 10. |
| `OBSERVABILITY/FOLLOW_COLUMNS/generate_columns_review.py` | Active hourly cron entry; local runtime log updated Nov 10. |
| `OBSERVABILITY/SEARCH_FOR_ERRORS/error_finder.py` | Active cron entry; local runtime log updated Nov 10. |
| `OBSERVABILITY/VERSION_CONTROL/snapshot_config.py` | Active hourly cron entry; local runtime log updated Nov 10. |
| `ORCHESTRATION/CRON_RUN_LOGGED/cron_run_logged.sh` | Shared launcher used by many active cron entries. |
| `ORCHESTRATION/RESOURCE_GATE/resource_gate.sh` | Wraps many active pipeline cron entries. |
| `ORCHESTRATION/SOLVE_STALE_LOCKS/solve_stale_locks.py` | Active cron entry; local runtime log updated Nov 10. |
| `ORCHESTRATION/WATCHDOG_PROCESS_COUNTS/watchdog_process_counts.sh` | Active cron entry; local runtime log updated Nov 10. |

## Required helpers and documented manual tools

These are not all direct cron targets, but have a clear caller or documented
interactive purpose.

| Script(s) | Evidence / relationship |
| --- | --- |
| `DATA_MAINTENANCE/FILE_FLOW_TRACKER/watch_file_flow.sh`, `watch_file_flow_engine.sh` | `watch_file_flow` is installed as a shell helper and used by the tmux monitor; the wrapper delegates to the engine. This is a frontend/engine pair, not a duplicate. |
| `DATA_MAINTENANCE/REMOTE_LOG_BACKUP/prune_log_backup_history.py` | Called by `run_log_backup.sh`; has its own unit tests. |
| `MAINTENANCE/CLEANERS/clean_dataflow.py`, `check_parquet_lake_consistency.sh` | The shell launcher calls the Python cleaner; the cleaner invokes the consistency checker. |
| `OBSERVABILITY/AUDIT_PIPELINE_STATES/run_audit_pipeline_states.sh`, `audit_pipeline_states.py` | Shell launcher for the Python audit tool. Keep together if the audit tool remains. |
| `DATA_MAINTENANCE/OFFLOAD_PARQUET_LAKE/offload_parquet_lake.py` | Has maintained operator documentation and an explicit `--apply` path. |
| `DATA_MAINTENANCE/OFFLOAD_SIM_INTERSTEPS/offload_sim_intersteps.py` | Has maintained operator documentation; relocation is opt-in with `--activate`. |
| `DEVELOPER_TOOLS/standardize_script_headers.py` | Referenced by the essential script-header guide. |
| `DEVELOPER_TOOLS/dirtree.py` | Installed as the `dirtree` shell command; lists files and directories by default, with `--dirs-only` for directory-only trees. |
| `DATA_MAINTENANCE/REMOTE_LOG_BACKUP/tests/*`, `DATA_MAINTENANCE/FILE_FLOW_TRACKER/tests/*`, `MAINTENANCE/CLEANERS/tests/*` | Tests for retained operational tools; keep with their owning code. |

## Manual and emergency tools without cron entries

I found no active cron path or non-self in-repository caller for these during
this pass. Some are potentially valuable manual or emergency tools. The
proposed disposition is deliberately conservative.

| Script(s) | Evidence / proposed decision |
| --- | --- |
| `ORCHESTRATION/KILL_RUNNING_PROCESSES/kill_pipeline_execution_processes.sh` | Manual emergency process tool; retained by operator decision. |
| `OBSERVABILITY/EXECUTION_TOP_OFFENDERS/execution_top_offenders.sh` | Standalone diagnostic with no active cron caller; retained by operator decision. |
| `NOTIFICATIONS/TELEGRAM_BOT/kill_bot_and_restart.sh` | Invoked by the bot’s `/restart_bot` command; stops the polling process and hands startup back to the active watchdog. |
| `MAINTENANCE/CLEANERS/top_large_dirs.sh`, `MISCELLANEOUS_TOOLS/EXPORT_TO_PDF/export_markdown_to_pdf.py` | Standalone operator utilities without tracked callers; retained by operator decision. |
| `NOTIFICATIONS/STATUS_GUI/*.py` | Four standalone status GUIs; retained by operator decision. |

The following tools have been relocated by operator decision:

- `move_completed_to_unprocessed.sh` is under
  `legacy/CONTEXTUAL_OPERATIONS/RETIRED_TOOLS/COMPLETED_TO_UNPROCESSED/`.
- `sync_latest_step1_pdfs.sh` and its dedicated config are under
  `legacy/CONTEXTUAL_OPERATIONS/RETIRED_TOOLS/QUICK_CHECK_PLOTS/`. Its cron
  entry was disabled; the stale command and runtime-directory declarations
  were removed.
- `interstep_simulation_cleaner.sh` is now under
  `PIPELINE/MINGO_DIGITAL_TWIN/ANCILLARY/`, alongside Digital Twin ancillary
  operations.
- `update_execution_csvs.sh` is under
  `legacy/CONTEXTUAL_OPERATIONS/RETIRED_TOOLS/UPDATE_EXECUTION_CSVS/`.

Only the `update_execution_csvs.sh` wrapper moved: the neighboring
`UPDATE_EXECUTION_CSVS/OUTPUT_FILES/` directory remains live because the file
flow tracker, reprocessing code, and unprocessed-file cleaner still use those
CSVs.

`NOTIFICATIONS/TELEGRAM_BOT/build_mingo01_telegram_recent.py` also has no
cron reference or tracked caller found. I have not classified it as obsolete;
it appears to be a manual message-building utility and needs operator review.

## Current proposal

For the remaining review candidates, decide whether they belong in the active tree as
documented manual tools or in
`legacy/CONTEXTUAL_OPERATIONS/` as preserved inactive code. Do not remove
runtime logs or state as part of source cleanup; those are locally ignored
operational data with their own retention needs.

The unreferenced `build_mingo01_telegram_recent.py` plot builder was moved to `legacy/CONTEXTUAL_OPERATIONS/RETIRED_TOOLS/TELEGRAM_BOT/` by operator decision. The active bot and watchdog remain in place.

The unreferenced `ensure_cron_log_paths.sh` helper was moved to `legacy/CONTEXTUAL_OPERATIONS/RETIRED_TOOLS/CRON_LOG_PATHS/` by operator decision. Cron log directories are created lazily by `cron_run_logged.sh` when a job emits output or fails.

The unreferenced, read-only `rank_parquet_lake_candidates.py` helper was moved to `legacy/CONTEXTUAL_OPERATIONS/RETIRED_TOOLS/CLEANERS/` by operator decision. It emitted ranked Parquet paths but did not delete files and was not called by `clean_dataflow.py`.

`vscode_server_audit.sh` was moved to `legacy/CONTEXTUAL_OPERATIONS/RETIRED_TOOLS/OBSERVABILITY/` by operator decision. The now-empty source directory was removed.


## O001 exact-topic inventory, 2026-12-13

Inventory from complete Git tree at `1a9e968aa5b47be24b5565e66c5007046559b811`: 56 tracked files in OPERATIONS_SCRIPTS, 39 non-test .sh/.py scripts and 8 test files. All 17 direct source cron script paths are present. This is a source inventory, not evidence that the actual installed crontab invokes them. Earlier operator decisions and runtime observations above remain historical evidence. Current exact-topic classification (preliminary, to be verified against full references and host evidence):

| Script | Initial disposition |
| --- | --- |
| `DATA_MAINTENANCE/FILE_FLOW_TRACKER/file_flow_realtime.py` | direct enabled source cron |
| `DATA_MAINTENANCE/FILE_FLOW_TRACKER/file_flow_tracker.py` | direct enabled source cron |
| `DATA_MAINTENANCE/FILE_FLOW_TRACKER/retire_legacy_archives.py` | restricted historical maintenance library, no CLI; blocked execution |
| `DATA_MAINTENANCE/FILE_FLOW_TRACKER/watch_file_flow.sh` | indirect caller/operator interface |
| `DATA_MAINTENANCE/FILE_FLOW_TRACKER/watch_file_flow_engine.sh` | indirect caller/operator interface |
| `DATA_MAINTENANCE/FIX_METADATA_FILES/fix_event_metadata_files.py` | direct enabled source cron |
| `DATA_MAINTENANCE/FLUSH_FROM_UNPROCESSED/flush_from_unprocessed.sh` | direct enabled source cron |
| `DATA_MAINTENANCE/OFFLOAD_PARQUET_LAKE/offload_parquet_lake.py` | documented manual/operator/developer tool |
| `DATA_MAINTENANCE/OFFLOAD_SIM_INTERSTEPS/offload_sim_intersteps.py` | documented manual/operator/developer tool |
| `DATA_MAINTENANCE/REMOTE_LOG_BACKUP/prune_log_backup_history.py` | indirect caller/operator interface |
| `DATA_MAINTENANCE/REMOTE_LOG_BACKUP/run_log_backup.sh` | direct enabled source cron |
| `DATA_MAINTENANCE/REMOTE_SYNC/sync_station_scripts.sh` | direct enabled source cron |
| `DEVELOPER_TOOLS/dirtree.py` | documented manual/operator/developer tool |
| `DEVELOPER_TOOLS/standardize_script_headers.py` | documented manual/operator/developer tool |
| `MAINTENANCE/AUTO_CLEAR_SWAP/auto_clear_swap_if_idle.sh` | direct enabled source cron |
| `MAINTENANCE/CLEANERS/check_parquet_lake_consistency.sh` | indirect caller/operator interface |
| `MAINTENANCE/CLEANERS/clean_dataflow.py` | indirect caller/operator interface |
| `MAINTENANCE/CLEANERS/clean_dataflow.sh` | direct enabled source cron |
| `MAINTENANCE/CLEANERS/top_large_dirs.sh` | documented manual/operator/developer tool |
| `MAINTENANCE/ERASE_ALL_CRON_LOGS/erase_cron_logs.sh` | direct enabled source cron |
| `MISCELLANEOUS_TOOLS/EXPORT_TO_PDF/export_markdown_to_pdf.py` | documented manual/operator/developer tool |
| `NOTIFICATIONS/STATUS_GUI/csv_column_timeline_gui.py` | documented manual/operator/developer tool |
| `NOTIFICATIONS/STATUS_GUI/simulation_status_timeline_gui.py` | documented manual/operator/developer tool |
| `NOTIFICATIONS/STATUS_GUI/step1_status_timeline_gui.py` | documented manual/operator/developer tool |
| `NOTIFICATIONS/STATUS_GUI/task2_calibration_timeline_gui.py` | documented manual/operator/developer tool |
| `NOTIFICATIONS/TELEGRAM_BOT/kill_bot_and_restart.sh` | indirect caller/operator interface |
| `NOTIFICATIONS/TELEGRAM_BOT/mingo_analysis_bot.py` | indirect caller/operator interface |
| `NOTIFICATIONS/TELEGRAM_BOT/persistent_telegram_bot_check.sh` | direct enabled source cron |
| `OBSERVABILITY/AUDIT_PIPELINE_STATES/audit_pipeline_states.py` | documented manual audit/helper pair |
| `OBSERVABILITY/AUDIT_PIPELINE_STATES/run_audit_pipeline_states.sh` | documented manual audit/helper pair |
| `OBSERVABILITY/EXECUTION_TOP_OFFENDERS/execution_top_offenders.sh` | documented manual/operator/developer tool |
| `OBSERVABILITY/FOLLOW_COLUMNS/generate_columns_review.py` | direct enabled source cron |
| `OBSERVABILITY/SEARCH_FOR_ERRORS/error_finder.py` | direct enabled source cron |
| `OBSERVABILITY/VERSION_CONTROL/snapshot_config.py` | direct enabled source cron |
| `ORCHESTRATION/CRON_RUN_LOGGED/cron_run_logged.sh` | direct enabled source cron |
| `ORCHESTRATION/KILL_RUNNING_PROCESSES/kill_pipeline_execution_processes.sh` | documented manual/operator/developer tool |
| `ORCHESTRATION/RESOURCE_GATE/resource_gate.sh` | direct enabled source cron |
| `ORCHESTRATION/SOLVE_STALE_LOCKS/solve_stale_locks.py` | direct enabled source cron |
| `ORCHESTRATION/WATCHDOG_PROCESS_COUNTS/watchdog_process_counts.sh` | direct enabled source cron |

The already retired scripts remain under legacy/CONTEXTUAL_OPERATIONS/RETIRED_TOOLS. The restricted archive retirement library and its tests are not execution authority; preserve existing receipts/dependencies and do not execute it.

## O001 completed classification and installed evidence, 2026-12-13

The 39-script table above is the final source disposition for this bounded audit: 17 direct scheduled scripts are **keep**, and the other 22 are **keep** as indirect helpers, manual/emergency/developer utilities, GUI tools, or the restricted historical maintenance library. No tracked active-tree script met a defensible unused criterion, so **zero new source moves** were made. This is a conservative evidence decision, not a claim that every tool remains ideal. Tests, configs, templates, paused station functions and prior retired code remain in place.

Read-only `crontab -l` on the analysis PC showed 50 enabled installed entries versus 45 in the source analysis-PC template. The same 17 direct operations script paths occur in both; none is absent from the topic tree or installed production checkout. The installed schedule still names `generate_columns_review.py` hourly. Its output `columns_review.md` was updated 2026-12-13 11:00 UTC and its latest bounded status is exit 0. No tracked consumer of that Markdown was found, but installed use and a current operator-readable report preclude calling it unused. It stays in the source cron and active tree. Paused/disabled station and Essential entries are preserved; their absence from enabled counts is not evidence of disuse.

The installed production checkout was read only at `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4`, older than this topic. Exact bytes of 11 of the 17 direct operations scripts match the pre-execution topic; six differ: `file_flow_realtime.py`, `file_flow_tracker.py`, `erase_cron_logs.sh`, `resource_gate.sh`, `solve_stale_locks.py`, and `watchdog_process_counts.sh`. The last three include newly reviewed or incoming source changes; no installed runtime was updated. At the bounded status snapshot, the installed watchdog and stale-lock jobs had exit 0 at 11:50 UTC, the column reviewer exit 0 at 11:00 UTC, and cron-log eraser exit 0 at 23:00 UTC the previous day. No matching worker process was active at the one instant inspected; this does not prove idle schedules. The 5-entry installed/source schedule difference needs a separate exact deployment review; no crontab change was authorized here.

The watchdog's historical `IFS= read` failed to split `ps` rows at all. Its substring grouping also counted outer wrappers as workers. The source now splits rows and matches only the directly executed interpreter script; a synthetic inventory with two real workers and three wrappers selects only the younger duplicate, with dry-run and mocked signal paths. The old stale-lock remover inferred ownership from age and unknown root lock names. The current tracked writers do not establish an ownership protocol for those names, and the old `/tmp` run-step directory is not the current Digital Twin lock location. The source entrypoint now reports and retains candidates, including when invoked with the installed force/kill options. Its former removal/signal logic remains recoverable from Git history, not in the active code. A distinct owner-specific recovery design would be required before automatic stale-lock cleanup can return. The installed old version remains operational until separately deployed; this source audit did not disable or repair it live.

The cron-log eraser's incoming dry-run fix passed an isolated private-file apply/dry-run regression. The existing cleaner uses explicit apply/force, exclusion paths, no-follow descriptor traversal and lock checks; the offloader has inventory-default plus verified copy/activation gates; remote backup checks rsync exit and has history-pruning tests. Focused tests passed for these existing contracts. This review did not execute destructive commands, prove production retention correctness, inspect all possible runtime dependencies, or qualify legacy tracker/fixer/flusher/GUI/bot paths as Essential-compatible. They remain historical operations. See [cron review](../CRON_REVIEW.md) and the O001 handover for remaining decisions.


### Independent review: functional necessity, not just invocation

O001 establishes installed invocation, but not the necessity of every scheduled report. O002 is a bounded final reconciliation of the installed/source five-entry difference and the two identified retirement candidates (legacy column report and now-observational stale-lock solver). Retain a required historical or manual function; archive a redundant obsolete source function only with its precise caller/consumer assessment and an explicit documented installation transition. The watchdog is retained as a monitoring tool; default automatic signals disabled in candidate source pending separate qualification. The prior 39-script inventory is the O001 starting classification, not a requirement to keep all 39 forever.

## O002 final source dispositions

O001's table above is historical. The candidate now has **37** active-tree non-test operations scripts, including **15** direct source-cron targets. Two source reports were retired without deleting files or changing the installed crontab:

| Original source path | Preserved legacy path | Reason and installed transition |
| --- | --- | --- |
| `OBSERVABILITY/FOLLOW_COLUMNS/generate_columns_review.py` | `legacy/CONTEXTUAL_OPERATIONS/RETIRED_TOOLS/FOLLOW_COLUMNS/generate_columns_review.py` | Hourly output enumerated historical Task0–5 input columns; exact-topic search found no nonhistorical reader of `columns_review.md`, only the source cron writer. Installed output and status were current, so this is an intentional **candidate-source retirement**, not a claim of installed disuse. A separate installed-cron update must stop its hourly call before deployment of this tree. Existing runtime report/log remain untouched. |
| `ORCHESTRATION/SOLVE_STALE_LOCKS/solve_stale_locks.py` and its dedicated `tests/test_solve_stale_locks.py` | `legacy/CONTEXTUAL_OPERATIONS/RETIRED_TOOLS/SOLVE_STALE_LOCKS/` | After O001 safety correction the entrypoint only reported unverified anchors and could not safely recover a lock. Its sole tracked non-cron reader was a Digital Twin diagnostic that checked the **freshness of this cron log**, not its findings; that stale-log health line was removed with the source schedule. Installed `--force-age-minutes 15 --kill-stale-processes` still invokes the **older destructive version** and needs a separately approved cron transition before this candidate tree is deployed. The historical code/test and existing runtime logs are preserved. |

No dedicated config or additional test existed for the column report. The remaining 37 include documented manual/emergency tools and historical flat-lake consumers; their installed use and/or distinct purpose remain. Zero runtime files were moved or removed. The source cron has 43 enabled entries after these two retirements; see the exact five-entry installed/source reconciliation in [CRON_REVIEW.md](../CRON_REVIEW.md).
