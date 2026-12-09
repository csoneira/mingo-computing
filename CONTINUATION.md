# MINGO current handover

**2026-12-09 — ChatGPT. P-003 accepted; P-004 READY. P-002 cleanup not yet active; R-003 paused. Next actor: LOCAL CODEX, only after user initiates.**

Branch `rewrite/step1-essential`; code checkpoint `29e04401bb25b3764a557bbcf59bb1c4994becbd`. Previous handover `52f97766bd58685990d4395119a8ff33ef4e92d1`: P003 bash syntax passed, 18 tests passed in 0.15s, no warnings. Main `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4`, PR5 open unchanged at `c44b8cee314b2a20190a1332365e27cda946ad21`; no new CI statuses/workflows. See AGENTS.md. Previous P001/P002 exact manifest authorization and blocked preflight, plus original R003 command, preserved at 1f45ee53793500ba9af0ccc3659d567d552a6a6c:CONTINUATION.md; P003 contract at 52f97766bd58685990d4395119a8ff33ef4e92d1:CONTINUATION.md. No rereading historical full audit unless needed.

## Accepted baseline

J006 lake, A001R ancillary plots and calibration study, M001 three-station validation, R001 modular calibration exact parity (179 tests) and fsync, R002 sealed ingestion/identity/capacity (70 tests in 1.46s), P003 retention-aware tracker and Stage0 (18 in 0.15s) accepted within tested scope. Reports in DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/. No repeat reconstruction, plots or prior broad tests. R003 default compact Task5 code bb3728a802c60385fa594c147c6be44d52660536 unvalidated.

P001 exact approved deletion subset: /home/mingo/p001-retention-preview-20261209/candidate_manifest.json, at most 1,431 MINGO00 and 1,043 MINGO01 direct completed legacy products; 76.22 GB allocated. Newest 100 per station, protected dependencies and all DAT/config/calibration/registry/metadata/pinned evidence retained; MINGO02 untouched. P002 blocked before any deletion because legacy tracker/Stage0/cleaner/other consumers and locks not safely coordinated. Last available space 2,980,548,608 bytes, historical snapshot only. No expansion of authorization.

## P-004 implementation

Code fb6e88411d385ead04619109b548d9c21b7ae82b and 29e04401bb25b3764a557bbcf59bb1c4994becbd: add library-only `retire_legacy_archives.py` in FILE_FLOW_TRACKER directory. No CLI, no invocation on production, no scheduler. Input is normalized subset of original approved manifest (absolute path and original device/inode/size/mtime_ns/nlink), stations0/1 only, fixed count bounds, protected basenames supplied by verified dependency preflight. Revalidate exact direct path/filename, identity, nlink1, legacy PAR1 markers and newest-100 retention under verified exclusive maintenance ownership; reject duplicate/escape/v3/prior transaction; skip changed/protected candidates. Caller must prove exclusive ownership, no active readers, actual manifest correspondence, raw/config preservation, dependencies and pending reprocessing protection; boolean is an assertion, not a lock or proof. PAR1 markers are legacy validity test, not full scientific validity or regenerability.

Persist complete pending plan and journal before unlink. Use directory-relative unlink and revalidate identity. Sync lake directory and outcome journal (also ordinary exception); publish no-clobber durable receipt ledger only after successful full selected subset; preserve plan as .plan.json, journal as .journal.jsonl, clear pending last. Crash/exception leaves pending guard and exact intent; journal tail may be incomplete on abrupt crash, manual reconciliation required; no retry or automatic recovery. One-time transaction per station, no overwrite of existing ledger. Patched deep/realtime/processed-list tracker and physical Stage0 refuse unresolved pending state; simulation importer now explicitly loads retired basenames (separate from history), skips them, rejects pending before moving data. These are cooperating-consumer checks, not a universal scheduler lock. Actual legacy checkout remains unchanged; coordinated deployment and maintenance window still required.

## P-004 validation — READY

Only one focused pytest invocation and shell syntax check. All filesystem mutations confined to pytest temporary fixtures, no real retention invocation, no production path access, no cleanup, tests outside listed files, source/test edits, plot/reconstruction or inventory. Target <3 min, stop/report by 5 min. Safe synchronization as AGENTS.md. Commands:

```bash
set -euo pipefail
cd /home/mingo/mingo-step1-essential
PY=/home/mingo/mingo-computing/.venv/bin/python
D=CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/DATA_MAINTENANCE/FILE_FLOW_TRACKER
B=PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_0/REPROCESSING/STEP_1/bring_reprocessing_files.sh
git merge-base --is-ancestor 29e04401bb25b3764a557bbcf59bb1c4994becbd HEAD
bash -n "$B"
timeout 60s "$PY" -m pytest -q "$D/tests/test_file_flow_tracker.py" "$D/tests/test_retire_legacy_archives.py"
```

Record exact exits, test count/time, session duration, any traceback. Tests verify protected/newest retention, changed source, invalid manifest, partial failure and pending guard, receipts, and simulation ledger behavior. No test fixes by Codex. Mark EXECUTED/BLOCKED in this short handover, next CHATGPT, commit/push once, verify, stop.

## Next ChatGPT (not execution authority)

After P004 review, prioritize actual authorized storage recovery rather than further speculative feature expansion. Prepare a small maintenance-only hotfix against verified main (not unvalidated scientific rewrite), review exact installed job paths/consumer behavior, including QA/operator reprocess and cleaners, and propose brief separately authorized maintenance window. Actual deployment/pausing/resuming jobs and manifest normalization/exclusive dependency preflight must be concrete, with rollback and pending reconciliation; no automatic deletion on passing tests. Do not retry P002 unchanged or broaden scope. Resume R003 after cleanup or explicit deferral. No main merge, new plots or other production changes in P004.
