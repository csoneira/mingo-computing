# Dashboard monitoring and control plan

Status: plan, 2026-12-19. No operational configuration, remote file, schedule, or scientific product is changed by this document.

## Current sources and boundaries

- The live dashboard is a loopback reader with a separate minute refresh worker. Its execution, calibration and histogram views read canonical Step 1 products. The Stage 1 Metadata Plots tab reads the separate, sometimes older CSVs used by PDF plotters. Every view must show source and observation time.
- Stage 0's active inventory configuration is `/home/data/mingo/ESSENTIAL_STEP1_V3/.database-inventory/config_database_delivery.yaml`; it currently uses `selection_mode: random` and supports one inclusive UTC `date_range`. The checked-in template has the same schema. The inventory is a complete, timestamped backup listing, not a live remote directory read per browser request. Its records contain relative path, byte size and backup modification time. The acquisition name supplies a different, analysis-time date.
- Stage 0 delivery currently enables stations 2 and 4 through `operations.yaml`. A range editor must not silently enable another station or bypass an interrupted-work guard.
- Task filter CSVs contain default and station-specific values plus `source_task` links. Effective settings also depend on task YAML and parameter CSVs. The dashboard must use the same resolver as reconstruction and display the resolved value, source layer and configuration identity.
- The current QAR implementation reads task execution CSVs and calibration JSON, writes observational execution and calibration tables, and has no numerical quality cuts active in its default configuration. A dashboard judgment must never imply an unconfigured pass.

## Screen 1 — Stage 0 inventory and calendar

Show each station's latest complete snapshot time, age, file count and remote route label. Provide paged, server-filtered file rows with acquisition name, decoded acquisition UTC time, backup path, size, backup mtime and selected variant. Keep acquisition time and backup mtime as separate columns. Show local state separately: unseen, inbox, working, deferred, completed and published. Clearly mark stale or unavailable snapshots. The browser reads a bounded cached index; only the existing inventory job contacts the remote backup.

Add a range preview panel. A range is a station, inclusive UTC start/end and optional label. Permit multiple disjoint ranges, with an explicit overlap policy and deterministic ordering. Preview counts by range and station, eligible acquisitions, duplicate variants, already delivered/completed acquisitions, and reasons excluded by age, size, compatibility or current work state. Preview the exact first N files and byte estimate before any admission. Preserve the current single-range/random behavior until the multi-range selector is separately qualified and activated.

## Screen 2 — Configuration and filter plots

Start with read-only, allowlisted views of Stage 0 inventory/delivery settings, Task 0–4 YAML, parameter CSVs, filter CSVs and QAR criteria. Show raw value, effective station/task value, inherited source, validation status, revision/hash and last edit. Do not expose arbitrary filesystem paths or private SSH settings.

For every filter parameter, maintain an explicit mapping to a histogram observable, unit, station, task, product and population. Draw lower/upper cuts as vertical lines and one-sided thresholds as one line; shade the rejected side only where the filter direction is known. Display numerical values and their source next to the plot. Distinguish event-selection cuts from display limits. Use the configuration snapshot recorded for a historical acquisition when available; label current settings as a comparison rather than claiming they governed an old file. A parameter with no verified observable/unit mapping gets a table value and no line.

Editing is a second step: form-based edits to named fields only, using the reconstruction loaders for type/range/cross-field validation. Show the old/new effective values, affected stations/tasks, histogram preview and a canonical diff. Save a draft first. Apply only after a separate review of the exact diff, expected file hash, active-writer state and rollback copy. Use atomic replacement under a local lock, record actor/time/revision, and make the result visible on the next dashboard refresh. No task restart, replay or reprocessing follows a filter edit automatically.

## Screen 3 — Metadata QA

Display QAR execution states, calibration comparison tables, reference group count, rule, value, limit and assessment status by station/acquisition/family. Add timelines and distributions of deviations, with QA thresholds drawn on those plots when configured. Distinguish `pass`, `fail`, `not assessed`, missing/incomplete source and unavailable history. Provide a drilldown to the source calibration record and task attempt. The QAR computation remains an independent read-only cache job, never a request-time scan or automatic retry. Show its criteria revision and generation time. Keep historical legacy QA metadata in a separately labelled section.

## Screen 4 — Stage 0 admission

After the inventory and range preview are accepted, add a versioned per-station multi-range selection manifest and extend the existing Stage 0 selector to consume it. Reuse its parsing, backup-age, size, compatibility, excluded-state and duplicate checks. Make the selection deterministic and idempotent. The dashboard offers draft, preview and reviewed apply; scheduled delivery reads only an approved manifest. Admission is not remote deletion and does not override the durable interrupted-work guard. Display subsequent selection, transfer, decode, deferral and Step 1 outcomes against the approved range revision.

The current dashboard is loopback-only but has no write authentication. Before any write endpoint, add operator authentication, request forgery protection, strict allowlists, audit records and separation between preview and apply. A failed validation or changed source hash leaves the installed configuration untouched. Live activation and scientific data movement require explicit operator authorization for the reviewed operation.

## Delivery order and acceptance

1. **Read-only inventory and effective-config views.** Prove the snapshot/file-date mapping against representative stations and the existing Stage 0 selector. Verify pagination, freshness, empty/offline stations and no browser-triggered SSH.
2. **Filter overlays and QA views.** Verify every displayed cut against the effective task resolver and its recorded source; test units, populations, historical configuration changes and unavailable QA references. Browser-test lines, distributions and drilldowns.
3. **Draft/preview editing.** Add validated drafts and exact diffs without a live apply endpoint. Test invalid values, simultaneous edits, stale hashes and rollback construction.
4. **Reviewed local apply.** After authentication and an approved operational update, apply allowlisted configuration fields atomically; verify audit, rollback, unchanged cron and no task activation.
5. **Multi-range Stage 0 admission.** Qualify selector behavior and dry-run counts on existing complete snapshots, then separately approve activation for named stations/ranges. Verify each admitted acquisition against the preview and stop on unexpected source or writer state.

Each milestone updates the existing dashboard and remains lazy loaded. Acceptance includes source-level checks, isolated synthetic and real-data checks, browser rendering, a live read-only smoke check, and explicit verification of the deployed revision. Existing GUIs and PDF reports remain available until their required information and controls have a verified dashboard equivalent.
