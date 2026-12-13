# Cron consolidation review

This is a review of the repository cron source templates, not a claim about
the installed crontab or archived runtime snapshots. Updated 2026-12-13 for
the Essential integration topic; the previously installed production schedule
must be assessed separately. No cron entry was changed in this initial pass.

## Scope and counts

- `CONFIG/CONTENTS/cron/analysis_pc.crontab`: 45 enabled entries, including
  boot entries; all 45 use `cron_run_logged.sh`, 13 also use
  `resource_gate.sh`, and 11 explicitly invoke `flock` (counts overlap).
  17 distinct operations scripts are directly named. The setup renderer
  additionally inserts `run-job.sh` before each enabled command.
- Essential reconstruction and QAR entries are inactive; see the separate
  inactive canonical template. Legacy maintenance and other pipeline services
  remain present. Do not infer that this template is installed.
- Station-host schedule is a separate source template; historical count was
  24, not revalidated in this initial pass.

Commented and explicitly disabled entries are not counted as active.

## Keep as separate responsibilities

- The `@reboot` and five-minute `start-dataflow-tmux` entries start the monitor
  at boot and then recover it if it stops.
- `file_flow_tracker.py --processed-lists-only` runs four times per hour,
  the full `--apply` reconciliation runs daily at 03:07, and
  `file_flow_realtime.py` runs every ten minutes. Their existing implementations
  depend on historical queues, metadata and the flat lake; do not point them
  at Essential roots.
- Stage 0 reprocessing prepare, bring, and unpack jobs are staggered. Their
  schedule expresses the pipeline order, and their locks and logs are
  independent.
- `cron_run_logged.sh`, `resource_gate.sh`, and `flock` have distinct jobs:
  output/status capture, resource admission, and mutual exclusion. Their
  nesting is repetitive in the crontab but not currently duplicate behavior.
- Station-specific sync, Copernicus, and data-processing invocations pass
  different station IDs and have separate schedules/logs. A common script is
  already reused; combining the cron lines would reduce text but couple their
  failures and logging.

## Candidates for simplification review

### 1. Two simulation process guards

`watchdog_process_counts.sh` runs every five minutes and kills processes above
per-command/per-station limits. `MINGO_DIGITAL_TWIN/ORCHESTRATOR/maintenance/stop_execution.sh`
runs every two minutes and can stop Digital Twin work when total matching
processes, duplicates, or system load exceed thresholds. Both inspect process
trees and can terminate simulation jobs. The overlap is specifically around
`run_step.sh`, Step 0 setup, and STEP_FINAL; the watchdog caps each at one active
process by default.

**Recommendation:** keep both scheduled guards separate for now. The watchdog
also caps Stage 0, reprocessing, and Copernicus groups. `stop_execution.sh`
provides the distinct system-load/total-count emergency stop and cleans the
Digital Twin run-step lock after it terminates work. The narrower duplicate
trigger in `stop_execution.sh` (default `DUP_THRESHOLD=5`) appears redundant
with the watchdog's per-command cap of one. If simplifying this area, first
remove or disable only that duplicate trigger, then retain the load/total-count
stop and lock cleanup. Do not combine the two scheduled jobs until their
different recovery behavior is covered by one explicit policy.

### 2. Repeated station parameterizations

`sync_station_scripts.sh` is scheduled four times with station IDs 1–4 at
01:00–04:00. Other stage scripts are also called with station-specific
arguments. The implementations are already shared; the repetition is in the
cron declarations. A batch runner could reduce lines, but would need to retain
per-station logs, locks, schedules, and failure isolation. This is a modest
readability improvement, not yet a clear reduction in system complexity.

### 3. Reprocessing inbox cron entry — resolved

The Stage 0 petition worker now uses `$DATAFLOW_ROOT`, `$MASTER_STAGE_ROOT`,
and `$PYTHON_BIN`, and runs through `cron_run_logged.sh`. Its output and exit
status follow the shared cron logging path. The worker's own nonblocking inbox
lock remains in place.

### 4. Station DCS startup and periodic schedule

The station crontab starts `dcs_om.sh` once after reboot from
`/media/externalDisk/gate/bin/`, then periodically from
`/home/rpcuser/gate/bin/` with `RPCSYSTEM` and `RPCRUNMODE` set. These may be
intentional startup and periodic modes, but the different executable paths and
environments deserve confirmation before any consolidation.

## Areas not suitable for line-count-only merging

The CAEN controller source now belongs to
`FOR_MINGO_SYSTEMS/station_automation_scripts/hv_analysis/CAEN/` and is included
in candidate station synchronization. The historical installed path
`/home/rpcuser/CAEN/monitor.py` remains a fallback until the station-specific
path transition has been verified. Local connection settings are excluded from
synchronization. The hourly backup,
log cleanup, file-flow, and notification jobs also have separate inputs and
retention rules. Combining them solely to shorten the cron file would reduce
traceability.

## Suggested order for decisions

1. Decide ownership and boundary between the two simulation process guards.
2. Correct the reprocessing inbox command's root/logging consistency.
3. Confirm whether the station DCS reboot and periodic commands intentionally
   use different paths/modes.
4. Consider a station-batch runner only if separate logs and failure isolation
   can be preserved without adding more configuration.


## O001 initial findings (2026-12-13)

- `erase_cron_logs.sh`: confirmed dry-run mutation of its wrapper-owned log before the main loop; corrected the conditional, synthetic regression pending. Normal retention unchanged. Review failure status, concurrent log writes and symlink boundaries separately, without running against production logs.
- `watchdog_process_counts.sh`: substring matching against complete ps command lines can classify cron/run-job/logging/resource/flock wrappers as workers and terminate multiple processes belonging to the same job. Reproduce with synthetic process inventory; verify actual executable/argv/ancestry and existing owner locks before changing termination policy. No real signals in tests.
- `solve_stale_locks.py`: unknown root-level *.lock can be removed based on age. Advisory flock files are persistent inode anchors, not stale ownership markers; their age is not proof of stale ownership. Map actual lock creators/semantics before any removal logic. Never touch live locks. Existing legacy guide also removes its argument lock path after unlock; document scope and fix only concrete operations contract defects, no reconstruction rewrite.
- `generate_columns_review.py`: hourly legacy schema report samples old Task0–5 paths and uses event batches to list columns. No tracked consumer found in initial default-branch search for columns_review; report can still be manually read. Candidate for removing obsolete scheduled report and moving source to legacy after full branch/host consumer review, not an established unused script yet.
- Historical tracker, metadata fixer, flusher, cleaner, flat-lake offloader and historical status GUIs/bot metadata commands are not general Essential-compatible. Preserve legitimate existing historical dependencies and operator functions; label scope, do not silently adapt or invoke against Essential roots. No automatic deletion of accepted Essential products.
- Existing source has two simulation process guards with overlapping duplicate-count checks and distinct emergency semantics. Do not merge solely to shorten cron. Review with mock inventories.

## O001 source audit result

The installed analysis-PC crontab has 50 enabled entries; the source template has 45. Both name the same 17 direct operations scripts. This count difference is outside those 17 paths and requires an exact installed/source reconciliation before any deployment. No schedule was installed or changed. The hourly column review remains installed and produced a current report and successful status on 2026-12-13; no source retirement was justified. Source moves in O001: **zero**.

The watchdog source now uses correctly split `ps` fields and exact immediate script argv matching. Synthetic wrappers do not count as extra workers; dry-run and mocked signal tests select only a duplicate actual worker. The source stale-lock entrypoint now reports and retains all unknown root lock candidates even with the installed `--force-age-minutes 15 --kill-stale-processes` invocation. Age is not evidence that an advisory flock anchor may be unlinked, and current tracked writers do not provide the old root lock name ownership contract. This is a safe source correction, **not an installed runtime repair**. The production checkout still runs its older code. The existing Digital Twin run-step lock uses a different runtime path than the retired `/tmp` PID directory assumption. Any later cleanup needs owner-specific evidence and a separately reviewed deployment plan.

Incoming `erase_cron_logs.sh` dry-run correction passed its private-file test. The actual installed job most recently reported exit 0 before this source correction; that status alone does not certify dry-run safety. Historical flat-lake tracker, cleaner, offloader, backup, bot and manual GUIs retain their established responsibilities and are not automatically repointed to Essential. Process-guard overlap with Digital Twin's separate emergency stop remains a policy question, not a basis for changing its load/total thresholds in O001.


## O001 independent review / O002 bounded closeout

Both workflows at O001 source and report are green. Fixing the original IFS parsing defect restores previously ineffective automatic termination, so the change is not behaviorally neutral. The new immediate-script matcher improves wrapper filtering but still parses flattened ps text, matches by basename rather than checkout/owner, can count same-script child shells, and sends signals by numeric PID without identity revalidation. A mock signal sink is not live qualification. The watchdog now defaults to observation only (WATCHDOG_DRY_RUN=1); invalid settings fail closed, and explicit 0 retains the historical manual interface but is **not qualified for automatic activation**. The unchanged cron declaration inherits the observational default in the candidate source. No installed version changed. No changes to the separate simulation emergency stop.

The stale-lock entrypoint no longer solves locks; it reports unknown persistent anchors, while cron still supplies misleading historical force/kill options. The column reviewer is a functioning scheduled legacy report with no tracked consumer identified, not demonstrated necessary for Essential. Scheduled execution alone is not proof of functional necessity. O002 will reconcile the five-entry difference by actual normalized command/station and decide source retirement of redundant reports where evidence supports it. Keep prior manual tools and historical dependencies if genuinely needed; no live changes or redesign.

## O002 exact managed-cron reconciliation and source retirement

The installed crontab has one intact managed block and **zero unrelated enabled entries**. Normalize `recovery.render_cron()` and the installed block by replacing only the checkout root and collapsing whitespace: before O002, all **45** enabled source commands matched installed commands exactly; the **five installed-only** commands were:

| Installed schedule | Installed-only job identity and arguments | Candidate source status |
| --- | --- | --- |
| Every minute | Legacy `guide_raw_to_corrected.sh -s 0`, lock `guide_raw_to_corrected_s0.lock` | Excluded from Essential source schedule pending separate cutover. |
| Every minute | Legacy `guide_raw_to_corrected.sh -s 1`, lock `guide_raw_to_corrected_s1.lock` | Same. |
| Every minute | Legacy `guide_raw_to_corrected.sh -s 3`, lock `guide_raw_to_corrected_s3.lock` | Same; no station 3 parity claim. |
| Every minute | Legacy `guide_raw_to_corrected.sh --self-trigger --station 0,1 --task 1,2`, dedicated self-trigger lock | Deferred legacy route; not silently restored. |
| Minute 10 hourly | Legacy `run_quality_assurance_cron.sh often`, resource gate `qa_often`, global heavy-task lock | Legacy QA route explicitly excluded until separately authorized migration. |

Each installed command retains the same `run-job.sh` and `cron_run_logged.sh` wrapper nesting as the rendered candidate command shape. There were **no source-only commands and no changed matched schedules/arguments**. These five installed extras explain the exact original 50-versus-45 count; none was copied into the candidate.

O002 intentionally removed two additional candidate-source entries: the hourly historical column review and five-minute report-only stale-lock solver. The candidate now renders **43** enabled commands, with no dangling active operations script paths. Installed cron remains at 50, so its difference from the final candidate is **seven** entries: the five legacy jobs above plus these two still-installed retired source reports. The installed column report currently succeeds but has no tracked nonhistorical consumer; its archived source and existing runtime output/log are preserved. The solver's only tracked non-cron consumer was a Digital Twin diagnostic that checked the freshness of the solver log, not actual lock ownership or recovery; the now-misleading health line was removed. Its source, dedicated test and historical behavior remain in the legacy tree/Git history. **Do not deploy the candidate checkout without an explicit installed-cron reconciliation and reviewed rollback:** installed cron still invokes both old paths, including the older destructive solver. No installed schedule, process, runtime data or production checkout was modified in O002.
