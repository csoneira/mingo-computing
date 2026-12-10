# MINGO pre-production release checklist

2026-12-09. Current user direction: complete a clean, documented, modular, reproducible pre-production baseline, preserve all useful historical work, then consolidate main and retire redundant working directories/branches only after verified preservation. No manual plots until explicitly requested. Do not mistake source integration for operational activation. Root CONTINUATION is the only active execution packet.

## Verified source state and architecture

- Maintenance-only hotfix e8107e4bc7aeed8aad0a4d909327eba3d03e50b2 is now main (non-forced fast-forward from 4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4), exactly seven maintenance/test paths, all blob identities matched tested rewrite. Previous main preserved by archive/main-pre-retention-20261209. P004R: 24 tests in 0.16s. Main GitHub Actions Simulation Checks run 48409074878 and Deploy Documentation run 48409074961 both completed successfully. No claim these are full rewrite CI. The hotfix is not yet locally deployed or deletion executed at this checkpoint.
- Rewrite at a8cd54ea9e1908844bf63e70f279b44463c1c9c9 before this main ancestry integration: 464 commits ahead of old main. Current merge adopts the hotfix as an ancestor without changing scientific sources (the seven changed paths were already byte-identical). PR5 c44b8cee314b2a20190a1332365e27cda946ad21 remains open and separate; earlier comparison established three unique historical Task3 exposure-metadata commits relative to rewrite. Review each for legacy compatibility or documented supersession; do not blindly merge removed metadata. Preserve all history.
- Verified current principal scripts: Task0 script_0_acq_to_raw.py 156 lines, Task1 script_1_raw_to_clean.py 113, Task2 script_2_clean_to_cal.py 317, Task3 script_3_cal_to_list.py 102, Task4 script_4_list_to_fit.py 154. These are separate task entry points with shared scientific kernels, not five copies of the same machinery. guide_essential.py 428 lines, with independent claim, capacity, lock, validation, publication and task execution functions. This is structural inspection, not proof of total absence of defects.
- Task2 essential_calibration_steps.py (91 lines) exposes six separate functions calibrate_pedestals, calibrate_tdif, calibrate_qfb, calibrate_qtdif, calibrate_tsum, calibrate_slewing. Individual estimation and timing algorithms live in essential_strip_calibration.py/essential_strip_timing.py. Task2 orchestration owns ordering/provenance, shares saved-calibration application. Do not split further solely to reduce line count. R001 exact numerical and byte parity accepted.
- Task5 script_5_compact_gates.py (36 lines) and essential_task5_gates.py (93) are distinct default-gate candidate, not integrated operational Step2. R003 validation still pending. Task6 topology/Task7 efficiency and legacy downstream compatibility must be explicitly resolved; no fabricated exposure or inherited scientific columns.
- Existing five independent ancillary plot entry points, shared plot utilities, prior actual PNG evidence retained; no plot execution or new plotting features. Evidence branch review/diagnostic-pngs-20261209 stays separate, linked in documentation; never merge binary diagnostics indiscriminately.
- All nine documentation links in current AGENTS verified to resolve on rewrite. Existing reports retain actual numerical validation and provenance. Root AGENTS/CONTINUATION stay compact; historical versions in Git, not appended repeatedly.

## P-005R update (2026-12-10)

P005 blocked before local install/deletion at 0b0362f1ea9650a4bb9117a8c658a997e969182d. Temporary 15-line cron pause restored byte-identically; persistent legacy guides had run ~six days and did not exit. Actual main guide source reloads the two run matrices; enabled:false bypasses matrix, enabled:true whitelist with empty default/stations yields no task pairs and outer sleep. P005R uses temporary reversible empty whitelist on both flows and requires positive idle-branch/drain evidence for each existing guide, not process killing. Original config/schedule preserved/restored exactly if safe. All original dependency, manifest and receipt safeguards remain binding. No storage recovered yet; no tests repeated. See active CONTINUATION. If cooperative parking fails, defer cleanup and resume downstream validation rather than repeat the same attempt.

## P-005R outcome and release priority (2026-12-10)

P005R blocked read-only at 42a37dc1d56cbe70d2c101dd36d1bdedd917360d, no local install, configuration/schedule change or deletion. Production /home/data reported zero available bytes. All 2474 candidates have completed-directory counterparts; error-directory overlaps 1271/962 and processing overlaps 2/1 for stations0/1 (categories overlap, not proven pending work). No verified dependency protection set. The queue scan took 5.4s. The hotfix remains remotely merged and CI passed, not installed. Preserve the authorized manifest; no repeated cleanup attempts without a concrete reconciliation rule for error/manual-review/processing and retained source evidence. Do not interpret stale error entries as proof of safety or delete them. Capacity still blocks production activation, not isolated downstream validation on NVMe. Resume R003 only, no plots or reconstruction replay.

## Independent emergency storage recovery (user report, 2026-12-10)

User reports an independently running deletion of all Parquets older than 2h under /home/data, preserving metadata, with 42,577 planned files. Final outcome not yet available. This scope differs from P001/P005; do not interpret older candidate manifests as actual deletion receipts. R003 is explicitly allowed to run in parallel on isolated /home/mingo NVMe evidence after resolved path/device checks. No production scans, new deletion, reprocessing, maintenance or deployment during R003. When user reports completion, reconcile actual deletion log and final capacity by product class before any operational activation. No fabricated receipt, metadata pruning or recovery claim. The earlier capacity and queue dependency findings are historical until new evidence.

## Release gates (actual status, not promises)

| Gate | Status and next requirement |
|---|---|
| Scientific Tasks0–4 | ACCEPTED within measured single-acquisition station0/1/2 scope, J006/M001; no truth-matched simulation claim or universal station/era coverage |
| Task2 modularization | ACCEPTED R001 179 tests and exact independent/pooled/calibration parity; no further numerical replay absent changed science |
| Lake/ingress durability | ACCEPTED within tests and observed fsync/real transfer evidence R001/R002 (70 tests); no power-loss or global atomicity claim |
| Diagnostic plots | ACCEPTED existing M001 evidence; suspended per user |
| Legacy retention | PATCH MERGED, local install/cleanup BLOCKED and deferred after P005R |
| Compact Task5 | CODE, R003 untested; then connect actual consumer contract |
| Task6/7 | PENDING compatibility, scientific denominator and unavailable exposure handling |
| Operational Stage0 handoff | PENDING explicit producer/queue ownership, registry and duplicate reconciliation; safe ingress library exists, not wired |
| Operational scheduler/monitoring/cleaner | PENDING separate v3 activation; existing legacy owner remains active; do not point existing cleaner at v3 |
| Capacity and retention | BLOCKED production disk zero available at P005R; approved cleanup deferred pending queue/dependency reconciliation and safe window; incremental expansion budget and operating reserve still needed |
| Release CI | PENDING full affected rewrite CI (not the successful maintenance-only CI); run appropriate non-plot tests; existing plot evidence accepted, no manual rendering |
| Consolidated main | PENDING normal reviewed integration after gates, preserve ancestry and pre-merge rollback; separate release from operational activation |
| Local archive and worktrees | PENDING local verification/preservation; previous R001 snapshot 83 worktrees including 39 dirty, no independent archive destination; ten R002 candidates blocked by ignored/untracked/stash/dependency uncertainty |
| Final operational smoke and rollback | PENDING explicitly scoped per-station isolated activation, verify queues, schema, recovery, storage and monitoring; no blanket production switch |

R001/R002 storage and installed job inventory remains historical evidence, not current local measurement. P001 approved 2,474 derived legacy files (76.22 GB allocated) with newest 100/dependency exclusions; P002 blocked before unlink. P005 user-authorized maintenance window now handles the same subset. Do not add old 338 previously removed archives to new receipt ledger without evidence. Current legacy consistency report is read-only except its CSV and may flag intentional absences; verify no recovery consumes these warnings before retirement. Patched tracker separates retirement from physical validity. Source updates do not prove local install or disk recovery.

## History and branch disposition

Remote branch enumeration at this review returned 31 branch names (second page empty). No retirement or branch deletion authorized here. Retain all until ancestry/content disposition and local work are verified; Git history already stores committed work, but not uncommitted changes or untracked/ignored files.

- Canonical: main, rewrite/step1-essential (active until release), fix/task2-calibration-contract (PR5 historical review), archive/main-pre-retention-20261209 (rollback).
- Retention: review/legacy-retention-hotfix (now ancestor of main; preserve reference until final consolidation).
- Evidence: review/diagnostic-pngs-20261209 (preserve independently).
- Review candidates: review/a001-scope-fix, review/ancillary-diagnostics, review/correlation-diagnostics, review/multistation-diagnostics, review/release-consolidation, review/task-partitioned-lake. Functionality integrated where previously recorded; verify actual tip/unique commits before retiring.
- Earlier staging: staging/essential-raw-activation, staging/essential-task2-strip, staging/essential-task3-plane, staging/essential-task4-event, staging/essential-y-geometry, staging/lean-fitted-alias-projection, staging/simulation-timing-truth, staging/slowness-histograms, staging/step1-closure-parity, staging/step1-dead-code-and-source-map, staging/step1-linear-reconstruction, staging/step1-release-readiness, staging/task2-visible-calibration.
- Other historical/preparation: audit/task2-slewing-next, docs/hierarchical-activity-contract, docs/notebook-2026-11-11-angular-generation, prep/retire-task2-pair-event-slewing, prep/stage1-step2-plots, prep/stage1-step2-task-chain. Do not assume all superseded or all should be merged.

At final release, perform one bounded ancestry/patch equivalence review of actual tips, classify integrated/unique relevant/unique historical/independent evidence. Preserve unique historic tips by durable archive refs and verified local bundle; merge only compatible needed changes, document supersession. No force pushes, squash of scientific history, wholesale legacy deletion or uncontrolled Git cleanup. Close superseded PR5 only after consolidated release with history preserved. Do not delete branches merely to make list shorter. A preliminary complete tip-by-tip fetch exceeded connector batch limit; exact heads/unique dispositions for all branches remain pending, no claims of complete integration.

Local: keep canonical production checkout and shared venv, at most one clean development worktree after release. Preserve dirty/stashed/untracked work and unique scientific/config evidence in private archive, manifest and verify restore (including hardlinks); no raw/secrets in Git. Inspect and retire only exact inactive, clean, reconstructible worktrees with no unique ignored/untracked material or dependencies; use git worktree remove without force. No git clean -xfd, reset --hard, reflog pruning or recursive wildcard deletion. Independent archive space remains a blocker for bulk local cleanup. Previous reports and original historical Git commits remain authoritative. See [release consolidation](ESSENTIAL_RELEASE_CONSOLIDATION.md).

## Next sequence

R003 compact gate validation now; P005 operational retention deferred pending dependency reconciliation (reuse exact historical command, no full reconstruction). Resolve only necessary compact downstream and producer/maintenance integration; no new scientific feature expansion. Review full actual local diff, final affected CI/non-plot tests, release PR with preserved history, separate approved cutover and verified cleanup. User wants a clean pre-production baseline; that label is not justified until remaining gates are closed or explicit scoped limitations approved. Keep each Codex packet short, one objective, no redundant experiments or plots.
