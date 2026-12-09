# MINGO current handover

**2026-12-09 — ChatGPT. P-002 blocker accepted; P-003 READY. R-003 paused. Next actor: LOCAL CODEX, only after user initiates.**

Branch `rewrite/step1-essential`, new code checkpoint `e698a9c370754ac411286e23bba56cf8a892924d`. Previous Codex handover `1f45ee53793500ba9af0ccc3659d567d552a6a6c`. Main `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4`, PR5 open unchanged at `c44b8cee314b2a20190a1332365e27cda946ad21`. No new rewrite CI runs/statuses. Previous exact R003 packet and P001/P002 evidence/authorization preserved at `1f45ee53793500ba9af0ccc3659d567d552a6a6c:CONTINUATION.md`; retrieve only when needed. Full earlier history at 8c6951a02c40da88409fd5b9c6994078327a868b. See AGENTS.md; keep this handover compact.

## Accepted status

J006 task-local lake, A001R ancillary plotting, M001 three-station validation, R001 modular calibration exact parity (179 tests) and fsync, R002 sealed ingress/capacity/identity (70 tests in 1.46s) accepted within tested scope. Reports in DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/. No repeat reconstruction, plots or prior tests. R003 compact Task5 code bb3728a802c60385fa594c147c6be44d52660536 unvalidated, paused.

P001: 2,474 manifest entries, 76.22 GB allocated. User explicitly approved exact deletion of up to 1,431 MINGO00 and 1,043 MINGO01 historical legacy postprocessed Parquets, newest 100 per station and dependencies protected; MINGO02 untouched. Manifest /home/mingo/p001-retention-preview-20261209/candidate_manifest.json. P002 BLOCKED before deletion: all candidate identities unchanged, current counts 1534/1144/2, 2,980,548,608 available bytes. Existing tracker --apply can prune metadata/guards and requeue when archive missing; cleaner, realtime, processed-list updater and station guide locks differ. No safe exclusive maintenance window established. No deletion, schedule or production modification. Authorization remains limited to original eligible manifest subset, not a live change or widened deletion. Earlier exact P002 safeguards remain binding.

## P-003 — intentional retention semantics

Implemented on development branch only: 4ca4a86a7e1ce74e9e82524b010d85e3a8edff1d (tracker/realtime), 6e91b4262c24dc1053c1310af723fd94e87c77ea (separate physical processed lists and Stage0 protection), e698a9c370754ac411286e23bba56cf8a892924d (isolated shell regression). Existing tracker and realtime files were identical on main and rewrite before changes. No local execution claimed.

New optional explicit ledger `<runtime_root>/RETENTION/MINGOxx.json`, version1, integer station, lake_root exact resolved legacy backing path, archives list of confirmed retired records: filename canonical postprocessed_mi...parquet, positive device/inode/size/mtime_ns, status retired, retired_at_utc timezone-aware not earlier than file mtime. Reject malformed, duplicate or wrong station/root ledger. No ledger = old behavior. Reader only, no ledger writer/deletion utility in this packet. Deep tracker reports `retired_by_policy` with archive_present/valid false, no repair or metadata prune; actual valid archive remains authoritative; invalid archive, active reprocessing, live queue or newer generation evidence conflicting with receipt = retention_conflict/wait, no repair. Realtime now refreshes physical archive flags from live scan, not stale cache, and loads receipts independently. Existing processed-basenames CSV remains physical-only (used by destructive flush); no extra deep scans in its fast path. Physical Stage0 bring script independently excludes receipt basenames in all selection modes including explicit force/QA/operator requests until deliberate receipt revocation. CLI --retired-basenames-only --stations N reads one station, no writes. No change when ledger absent. Explicit reprocessing requires coordinated receipt revocation before new generation; never hide later accidental loss behind old receipt. No automatic revocation, writer, or activation yet.

## P-003 validation — READY

One focused non-plot test invocation and bash syntax check, scratch fixtures only. No live tracker/producer invocation, production path access, source/test edits, deletion, inventory, plots, or other tests. No R003. Safe synchronization as AGENTS. Target <3 min, stop/report by 5 min. Commands:

```bash
set -euo pipefail
cd /home/mingo/mingo-step1-essential
PY=/home/mingo/mingo-computing/.venv/bin/python
D=CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/DATA_MAINTENANCE/FILE_FLOW_TRACKER
B=PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_0/REPROCESSING/STEP_1/bring_reprocessing_files.sh
git merge-base --is-ancestor e698a9c370754ac411286e23bba56cf8a892924d HEAD
bash -n "$B"
timeout 60s "$PY" -m pytest -q "$D/tests/test_file_flow_tracker.py"
```

Record exact exits, count, warnings, elapsed test/session duration, any traceback. Existing tracker tests and new receipt/metadata, actual archive conflict, malformed ledger, realtime stale cache, generation conflict and isolated shell guard tests must pass. Do not repair or weaken assertions. Update this short file to EXECUTED/BLOCKED and next CHATGPT; commit/push once, verify, stop.

## ChatGPT next queue (not Codex authority)

Review P003. Before actual P002 cleanup, resolve installed main maintenance deployment (small reviewed patch or approved cutover, not merge unvalidated rewrite), verify simulation ingestion/history, QA/reprocess and other actual consumers honor retired records, establish explicit maintenance window and coordinated exclusion of all relevant scheduled/live jobs, implement durable receipt writer/intent recovery and validate against synthetic fixtures. A receipt must refer only to a previously verified archive actually removed, with preserved original metadata; no invented completion or stale receipt reuse. Preserve durable ledger and rollback/reconciliation procedure. No production modification or deletion until these gates met and operational changes separately authorized. Do not repeatedly rescan manifest or rerun P002 unchanged. User-approved removal subset unchanged. Resume R003 after retention issue resolved or explicitly deferred. No new plots; no main merge yet.
