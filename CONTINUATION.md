# MINGO current handover

**2026-12-09 — ChatGPT. P-004 test fixture corrected; P-004R READY. P-002 cleanup not active; R-003 paused. Next actor: LOCAL CODEX, only after user initiates.**

Branch `rewrite/step1-essential`; code checkpoint `29e04401bb25b3764a557bbcf59bb1c4994becbd`. Previous handover `52f97766bd58685990d4395119a8ff33ef4e92d1`: P003 bash syntax passed, 18 tests passed in 0.15s, no warnings. Main `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4`, PR5 open unchanged at `c44b8cee314b2a20190a1332365e27cda946ad21`; no new CI statuses/workflows. See AGENTS.md. Previous P001/P002 exact manifest authorization and blocked preflight, plus original R003 command, preserved at 1f45ee53793500ba9af0ccc3659d567d552a6a6c:CONTINUATION.md; P003 contract at 52f97766bd58685990d4395119a8ff33ef4e92d1:CONTINUATION.md. No rereading historical full audit unless needed.

## Accepted baseline

J006 lake, A001R ancillary plots and calibration study, M001 three-station validation, R001 modular calibration exact parity (179 tests) and fsync, R002 sealed ingestion/identity/capacity (70 tests in 1.46s), P003 retention-aware tracker and Stage0 (18 in 0.15s) accepted within tested scope. Reports in DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/. No repeat reconstruction, plots or prior broad tests. R003 default compact Task5 code bb3728a802c60385fa594c147c6be44d52660536 unvalidated.

P001 exact approved deletion subset: /home/mingo/p001-retention-preview-20261209/candidate_manifest.json, at most 1,431 MINGO00 and 1,043 MINGO01 direct completed legacy products; 76.22 GB allocated. Newest 100 per station, protected dependencies and all DAT/config/calibration/registry/metadata/pinned evidence retained; MINGO02 untouched. P002 blocked before any deletion because legacy tracker/Stage0/cleaner/other consumers and locks not safely coordinated. Last available space 2,980,548,608 bytes, historical snapshot only. No expansion of authorization.

## P-004 implementation

Code fb6e88411d385ead04619109b548d9c21b7ae82b and 29e04401bb25b3764a557bbcf59bb1c4994becbd: add library-only `retire_legacy_archives.py` in FILE_FLOW_TRACKER directory. No CLI, no invocation on production, no scheduler. Input is normalized subset of original approved manifest (absolute path and original device/inode/size/mtime_ns/nlink), stations0/1 only, fixed count bounds, protected basenames supplied by verified dependency preflight. Revalidate exact direct path/filename, identity, nlink1, legacy PAR1 markers and newest-100 retention under verified exclusive maintenance ownership; reject duplicate/escape/v3/prior transaction; skip changed/protected candidates. Caller must prove exclusive ownership, no active readers, actual manifest correspondence, raw/config preservation, dependencies and pending reprocessing protection; boolean is an assertion, not a lock or proof. PAR1 markers are legacy validity test, not full scientific validity or regenerability.

Persist complete pending plan and journal before unlink. Use directory-relative unlink and revalidate identity. Sync lake directory and outcome journal (also ordinary exception); publish no-clobber durable receipt ledger only after successful full selected subset; preserve plan as .plan.json, journal as .journal.jsonl, clear pending last. Crash/exception leaves pending guard and exact intent; journal tail may be incomplete on abrupt crash, manual reconciliation required; no retry or automatic recovery. One-time transaction per station, no overwrite of existing ledger. Patched deep/realtime/processed-list tracker and physical Stage0 refuse unresolved pending state; simulation importer now explicitly loads retired basenames (separate from history), skips them, rejects pending before moving data. These are cooperating-consumer checks, not a universal scheduler lock. Actual legacy checkout remains unchanged; coordinated deployment and maintenance window still required.

## P-004 review and isolated production hotfix preparation

Codex handover 64a0e1eac0a83f7931153d3c17550fbb1289b2cc: bash syntax passed; 22 passed, 1 failed in 0.20s. Failure was test_unapproved_or_changed_source_never_removed: writing changed bytes also changed mtime, promoting the fixture into the newest100, so implementation correctly skipped it as retained_or_protected rather than identity_changed_or_missing. No deletion defect demonstrated. Corrected fixture only at 04f52f7e13d6c9066cb340a5e64b97386d828833: parametrize both branches, restore old mtime for changed-size test, explicitly advance mtime for newest-protection test, verify changed bytes preserved. No production implementation edits in this correction. No local rerun claimed.

Prepared separate main-based candidate `review/legacy-retention-hotfix` at e8107e4bc7aeed8aad0a4d909327eba3d03e50b2, one commit ahead of actual main, exactly seven maintenance/test paths (tracker, realtime, retirement library, two test files, physical bring script, simulation ingestion). Verified five existing files identical on main and rewrite before P003. No scientific rewrite or unrelated files copied. This is a review candidate, not deployment authority; tests pending. Main and PR5 unchanged; no CI result on rewrite. No new worktree required. Do not execute or switch production checkout.

## P-004R — READY

Rerun the same single focused pytest invocation on the isolated rewrite with the corrected fixture; no plot, reconstruction, storage scan, new worktree, code changes or production access. Target <3 min, stop/report by 5 min. Safe synchronization as AGENTS. Commands:

```bash
set -euo pipefail
cd /home/mingo/mingo-step1-essential
PY=/home/mingo/mingo-computing/.venv/bin/python
D=CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/DATA_MAINTENANCE/FILE_FLOW_TRACKER
git merge-base --is-ancestor 04f52f7e13d6c9066cb340a5e64b97386d828833 HEAD
timeout 60s "$PY" -m pytest -q "$D/tests/test_file_flow_tracker.py" "$D/tests/test_retire_legacy_archives.py"
```

Expected 24 tests (one additional parametrization); report actual exit/count/time, warnings, overall session duration and any failure. Prior shell syntax passed and no shell changes since. Verify hotfix candidate file blob IDs match the tested seven files using git diff --name-only and git ls-tree at the two commits if remote candidate fetched; no second test run. Mark EXECUTED/BLOCKED, next CHATGPT, commit/push once, verify, stop.

## Next ChatGPT (not execution authority)

After P004R acceptance, prioritize actual authorized storage recovery. Main-based hotfix candidate already prepared. Need explicit user authorization for a short maintenance window including installation of only the reviewed maintenance files and temporary suspension of competing jobs (not all unrelated services), with exact saved schedules, drain, exclusion, rollback and safe resume. Before deletion: verify all actual consumers, including QA/operator reprocess and cleaners, protect active/pending dependencies, confirm raw/config preservation, normalize only original manifest and establish exclusive ownership. No old consumer may run against new retention state. No false receipt/reprocessing, no arbitrary kill or unsafe restoration after partial deletion. If unable to establish prerequisites, stop before mutations. No automatic deletion on passing tests, no repeat broad inventory, no speculative expansion. R003 resumes after cleanup or explicit deferral. No main merge or operational changes in P004R.
