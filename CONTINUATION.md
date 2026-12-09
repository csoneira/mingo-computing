# MINGO current handover

**2026-12-09 — Local Codex. P-002 BLOCKED before deletion; R-003 remains paused. Next actor: CHATGPT for review and safe coordination design.**

Branch `rewrite/step1-essential`; code checkpoint `bb3728a802c60385fa594c147c6be44d52660536`. Previous Codex handover `8c6951a02c40da88409fd5b9c6994078327a868b`. Main `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4`, PR5 open unchanged at `c44b8cee314b2a20190a1332365e27cda946ad21`. No new rewrite CI runs/statuses. Prior full history is in Git at `8c6951a02c40da88409fd5b9c6994078327a868b` (CONTINUATION.md, AGENTS.md); do not reread or append it. See [AGENTS.md](AGENTS.md) for compact binding policy.

## Accepted results and new findings

- J006 validated task lake; A001R ancillary plots and calibration pooling study; M001 station0/1/2 and 35 ancillary tests; R001 179 tests, exact byte parity of modular calibration/full Station1 replay, fsync barriers. All prior reports remain in `DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/`. No repetition.
- [R002 report](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/R002_VALIDATION_REPORT.md), [JSON](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/R002_VALIDATION_EVIDENCE.json): 70 tests passed (20 known deprecation warnings) in 1.46s; same-device ingress 0.64s, reserve refusal, cross-device opaque copy, exact all-three Station0 Task0 byte parity. Accept within tested scope; same-device report compares original pinned DAT inode with disposable copy destination, not disposable pre-link inode (unit tests and trace support link behavior). No power-loss guarantee.
- [Authorized retention cleanup](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/R001_DATA_CLEANUP_20261209.md): 338 old legacy Parquets removed, 9.755GB reclaimed, 100 newest per station retained. R002 observed only 5.69–6.63GB available on /home/data, still 100% rounded use. The 60.8GB queue estimate is gross footprint including already-existing DATs, not incremental required free space. Backups and workspaces are not proven redundant; only the exact P-002 legacy Parquet subset is newly authorized. All ten checked worktree candidates contain ignored/untracked content and stash entries; remain blocked. No more inventories this packet.
- Physical unpacker drains before and after unpack under old locks; no explicit ready/identity contract. Simulation STEP_FINAL already stages/syncs and publishes DAT last; ingester basename-only history still needs ownership reconciliation. Old producers not connected to new ingress. Step2 compact consumers and operational cutover remain pending.
- Added compact Task5 default gate kernel, standalone script and focused tests at `bb3728a802c60385fa594c147c6be44d52660536`. Reads Task2/3/4 identity/geometry/local masks from completed acquisition, exact join, checks PRE transitions; derives effective strip support and six existing YAML gate bits without using track acceptance or charge-based occupancy. Output only four identity fields + uint64 gate_mask, all rows. No custom gate profiles, legacy consumer replacement, Step6/7 or production integration claimed. New code not locally executed.
- User reports 25-minute Codex sessions. Previous root AGENTS/CONTINUATION had 44,254/511,733 characters. Now compact; archive is immutable Git history, all reports retained. One small packet only; no plots, full replay, broad searches, duplicate JSON or elaborate reporting.

## P-001 — production results retention preview

**EXECUTED, read-only.** Starting revision `4c008742cdafb052cba917d43d68291946399bbb`; code checkpoint `bb3728a802c60385fa594c147c6be44d52660536`. Candidate preview retained the newest 100 direct completed legacy products per station regardless of age. Nothing was deleted; the preview is capacity evidence, not deletion authorization.

One metadata-only directory listing of the actual previously verified legacy backing store `/home/data/mingo/PARQUET_LAKES`, direct MINGO00/01/02 directories only (previous cleanup report above). No recursive production scan, no opening scientific file contents, no other root, no plots/tests, no process changes. Use 30-second command timeout, no retry or expanded investigation. Reuse earlier report: 1,523/1,141/2 remaining files at prior snapshot, 82.23GB allocated in later du. Current counts may differ.

Compute a read-only candidate manifest under a fresh local scratch directory `/home/mingo/p001-retention-preview-20261209` (never inside production). Verify actual resolved backing store/directories, reject symlinks or unexpected device/mount, classify only direct regular completed legacy .parquet outputs with confirmed final product naming convention. Do not include hidden/temp/unrecognized files, any v3 task-partitioned lake, hard-linked products (nlink != 1), or queues. Sort completed products per station descending by (mtime_ns, name), retaining at least the newest 100, including any protected files. For older eligible files record absolute path, dev/inode, size, allocated bytes (st_blocks*512), mtime_ns, nlink. Keep manifest local, not Git. Record counts, logical/allocated candidate bytes per station and current df available bytes. If final product naming or directory ownership is uncertain, report BLOCKED, no guessed candidates. The manifest is a capacity estimate, not proof of regenerability or permission to delete. Before any later approved deletion, require actual dependency/consumer and open-file checks, revalidate candidate identity and current retention, account for concurrent writers, and verify any required historical information/raw/config sources remain protected. Metadata records are preserved; intentional retention gaps must be recognized by legacy checkers, not repaired by fake metadata. No source or test edits.

| Station | Completed products | Retain newest | Candidate files | Candidate logical bytes | Candidate allocated bytes |
|---|---:|---:|---:|---:|---:|
| MINGO00 | 1,531 | 100 | 1,431 | 44,877,699,663 | 44,881,698,816 |
| MINGO01 | 1,143 | 100 | 1,043 | 31,335,805,586 | 31,338,016,768 |
| MINGO02 | 2 | 2 | 0 | 0 | 0 |
| **Total** | **2,676** | **202** | **2,474** | **76,213,505,249** | **76,219,715,584** |

Manifest: `/home/mingo/p001-retention-preview-20261209/candidate_manifest.json`. Actual enumeration elapsed: 0.027 s; overall session approximately 2 minutes. `/home/data` had 2,149,249,024 available bytes at the scan. Limitations: this is metadata-only candidate capacity; it does not establish regenerability, downstream references, or permission to delete. Prior retention was age plus newest-100; this preview drops the age test but still retains newest 100. No tests, source changes, queue scans, production writes, or deletions. Exact root/device and Station 0–2 backing symlink targets were checked; only direct regular `postprocessed_mi0<acquisition>.parquet` files with link count 1 were candidates. No hard-linked older products or unrecognized direct entries were found.

P-001 is EXECUTED; next actor CHATGPT to review the preview and obtain any required explicit retention authorization. Commit/push this handover once, verify, stop. No R003 tests in this session. No changes to cron, main, production data or existing backups. No automatic follow-on cleanup.

## P-002 — one-time production retention cleanup

**BLOCKED 2026-12-09 before any deletion.** User approval on 2026-12-09 covered up to 2,474 historical legacy Parquets, newest 100 per station, with dependencies preserved. The bounded preflight did not establish safe exclusive ownership or safe downstream behavior. No candidate was unlinked; no metadata, production configuration, jobs, or schedules were changed. Starting revision `c3b8040c693aced0a16e8762906ed9bc6c5b9911`; final documentation revision to be recorded by commit. R-003 remains paused. Next actor: CHATGPT.

**Evidence (all read-only, 2026-12-09 18:23 UTC):** After `git fetch origin`, branch `rewrite/step1-essential` was clean and already matched `origin/rewrite/step1-essential` at `c3b8040c693aced0a16e8762906ed9bc6c5b9911`; `git merge --ff-only origin/rewrite/step1-essential` returned “Already up to date.” The authorized manifest remains `/home/mingo/p001-retention-preview-20261209/candidate_manifest.json`, rooted at `/home/data/mingo/PARQUET_LAKES`, recorded device 2049. Current direct legacy product counts are MINGO00=1,534, MINGO01=1,144, MINGO02=2. All 2,474 manifest candidate files still exist with their recorded device/inode/size/mtime/nlink identities, remain outside each station's newest 100, and no manifest candidate is now retained. Current `/home/data` available space was 2,980,548,608 bytes (`df -B1`).

The production crontab schedules `clean_dataflow.sh --apply --force --compact` hourly, `file_flow_tracker.py --apply` daily, and `file_flow_realtime.py` every ten minutes. The cleaner uses `/tmp/dataflow_clean_dataflow.lock`; it does not share the tracker's `file_flow_tracker.lock` or per-station `guide_raw_to_corrected_sN.lock`. No candidate-level lock shared by cleaner and readers was established. The tracker explicitly classifies a missing archive with metadata as `metadata_only_missing_archive` (after staleness) and can clear metadata/acquisition guards; recoverable intermediates can be requeued and metadata pruned when an archive is missing. Therefore deleting these outputs could interfere with scheduled maintenance, cause unexpected reprocessing, or alter metadata state. The P-002 conditions prohibit stopping jobs or changing schedules, and transient absence of open descriptors would not provide the required exclusive ownership. This is the concrete blocker; no deletion was attempted.

Actual commands/evidence: `git status --short --branch`; `git fetch origin`; `git rev-parse HEAD`; `git rev-parse origin/rewrite/step1-essential`; `git merge --ff-only origin/rewrite/step1-essential`; read `AGENTS.md` and `CONTINUATION.md`; `/home/mingo/mingo-computing/.venv/bin/python` read-only manifest/current-directory identity check; `df -B1 /home/data`; `crontab -l` filtered for cleaner/tracker schedules; targeted `rg` and `sed` reads of `/home/mingo/mingo-computing/CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/MAINTENANCE/CLEANERS/clean_dataflow.py`, `.../DATA_MAINTENANCE/FILE_FLOW_TRACKER/file_flow_tracker.py`, and `.../file_flow_realtime.py`. All commands completed successfully (exit 0); no tests or scientific reconstruction were run. No outputs or logs were created; no deletion journal was needed. No scientific comparison was performed. Limitation: this preflight did not establish a safe production maintenance window or coordinated lock protocol.

P-002 is BLOCKED, not READY. Any future attempt requires ChatGPT to resolve the shared-lock/consumer coordination and then issue a new explicitly scoped packet. Retain the manifest unchanged; do not broaden candidates or retry deletion automatically.

- Use existing local manifest `/home/mingo/p001-retention-preview-20261209/candidate_manifest.json`; no newly eligible files, no widened scan. At most 1,431 MINGO00 and 1,043 MINGO01 entries. Only direct completed legacy postprocessed_*.parquet products in actual verified `/home/data/mingo/PARQUET_LAKES/MINGO00` and `MINGO01` backing directories. Retain at least newest 100 per station by (mtime_ns,name), plus every protected product. MINGO02 untouched. No original DAT, input queues, config/calibration/registry, metadata, pinned scientific references, backup roots, v3 lake, symlinks, multiply-linked files, other stations, or files outside manifest. No recurring deletion policy.
- Short preflight: verify manifest count/scope and actual backing device/parents, current retention, dependency/consumer and existing maintenance behavior (including any automatic requeue of missing products), and coordinate existing locks so no concurrent reader/writer can touch candidates. Preserve unique scientific records and required raw/config sources. Use existing P001/R001/R002 evidence plus narrowly targeted checks only; a transient absence of open descriptors alone is not exclusive ownership. No stopping services, changing schedules, altering metadata or source, or assuming that every result is reproducible. If safe ownership/consumer behavior or preservation cannot be established within the short budget, BLOCKED before deleting anything. If individual entries are protected or changed, skip them; no replacement candidates.
- Before any unlink, revalidate the direct regular file against the original manifest device/inode/size/mtime/nlink=1, current retention and no open handles under established exclusive access. Use exact paths, no glob deletion or recursive rm. Write durable local planned subset and deletion journal outside production before mutations; record each intent and outcome, fsync journal and affected directories. Preserve all original metadata; intentional gaps must not initiate automatic reprocessing. Do not repair by fake metadata. If interrupted, preserve ledger and report actual partial completion; no blind retry.
- Keep this session bounded (target 3 minutes, stop/report by 5 minutes; preflight commands max 30s each). Do not run R003, plots, reconstruction, tests, broad inventories, backup cleanup or new source changes. Do not start a mutation that cannot be safely stopped and accounted for. Measure df -B1 before/after, actual removed and skipped counts and allocated bytes by station, remaining newest-product counts, exact local ledger path and any blocker. No promised savings. Report compactly in CONTINUATION, mark EXECUTED (including any explicit skipped subset) or BLOCKED, next CHATGPT, commit/push once and verify, stop. Main, production configurations and installed schedules unchanged.

## R-003 — compact default Task5 gate validation

**PAUSED (not execution authority):** resume only after ChatGPT reviews P-001 and user decides retention. Original packet follows.

 One objective, one focused test and one existing-data smoke. Use exact commands below after safe fetch/fast-forward in isolated worktree. No edits to source/tests/config. No production writes, plot calls, full reconstruction, repeated previous tests or inventory. Stop if unexpected error; no extra investigation. Aim for <3 minutes, stop/report by 5 minutes if exceeded. Command timeouts 60s. Keep log locally only if useful.

```bash
set -euo pipefail
cd /home/mingo/mingo-step1-essential
PY=/home/mingo/mingo-computing/.venv/bin/python
S=PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE
T=PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_2/TASK_5
ROOT=/home/mingo/j006-task-local-lake-20261209/independent/station1
A=mi0126317171353
OUT=/home/mingo/r003-compact-gates-20261209
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
git merge-base --is-ancestor bb3728a802c60385fa594c147c6be44d52660536 HEAD
timeout 60s "$PY" -m pytest -q "$S/tests/test_essential_task5_gates.py"
time timeout 60s "$PY" "$T/script_5_compact_gates.py" --root "$ROOT" --acquisition "$A" --output-dir "$OUT"
"$PY" - "$ROOT" "$OUT" "$A" <<'PY'
import sys
from pathlib import Path
import numpy as np
import pandas as pd
root,out,a=map(Path,sys.argv[1:])
g=pd.read_parquet(out/f"gated_{a}.parquet")
f=pd.read_parquet(root/"lake/PARQUET_LAKE/TASK_4"/f"fitted_{a}.parquet",columns=["event_id","datetime","acquisition_type","param_hash","activity_1bit_pos"])
pd.testing.assert_frame_equal(g.iloc[:,:4],f.iloc[:,:4],check_exact=True)
m=g.gate_mask.to_numpy()
assert len(g)==12137 and g.shape[1]==5 and m.dtype==np.uint64
assert np.all((m&1)==1) and np.all(m<64)
assert np.all(m[f.activity_1bit_pos.to_numpy()==0]==1)
print("rows",len(g),"gate_counts",[int(((m>>i)&1).sum()) for i in range(6)])
PY
```

Unit test compares all 65,536 strip patterns to actual default YAML, includes rejected event/plane and join errors. Real smoke uses existing Station1 only. Record pytest count, exit, duration, gate counts, output path, approximate overall time, any failure. Edit this short CONTINUATION to EXECUTED or BLOCKED and next CHATGPT; no separate report/JSON needed. Commit/push once and verify remote, then stop.

## ChatGPT next queue (not Codex authorization)

Review R003 gates, then integrate compact downstream/producer interfaces and safe legacy isolation, and consolidate release. No manual plots, no further deletion/inventory without explicit need. Production activation remains blocked on capacity, ownership and maintenance compatibility. Preserve complete history and evidence.
