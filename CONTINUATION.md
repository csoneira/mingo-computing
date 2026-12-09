# MINGO current handover

**2026-12-09 — ChatGPT. P-001 accepted. P-002 AWAITING EXPLICIT USER APPROVAL; R-003 paused. No READY Codex packet.**

Branch `rewrite/step1-essential`; code checkpoint `bb3728a802c60385fa594c147c6be44d52660536`. Previous Codex handover `8c6951a02c40da88409fd5b9c6994078327a868b`. Main `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4`, PR5 open unchanged at `c44b8cee314b2a20190a1332365e27cda946ad21`. No new rewrite CI runs/statuses. Prior full history is in Git at `8c6951a02c40da88409fd5b9c6994078327a868b` (CONTINUATION.md, AGENTS.md); do not reread or append it. See [AGENTS.md](AGENTS.md) for compact binding policy.

## Accepted results and new findings

- J006 validated task lake; A001R ancillary plots and calibration pooling study; M001 station0/1/2 and 35 ancillary tests; R001 179 tests, exact byte parity of modular calibration/full Station1 replay, fsync barriers. All prior reports remain in `DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/`. No repetition.
- [R002 report](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/R002_VALIDATION_REPORT.md), [JSON](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/R002_VALIDATION_EVIDENCE.json): 70 tests passed (20 known deprecation warnings) in 1.46s; same-device ingress 0.64s, reserve refusal, cross-device opaque copy, exact all-three Station0 Task0 byte parity. Accept within tested scope; same-device report compares original pinned DAT inode with disposable copy destination, not disposable pre-link inode (unit tests and trace support link behavior). No power-loss guarantee.
- [Authorized retention cleanup](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/R001_DATA_CLEANUP_20261209.md): 338 old legacy Parquets removed, 9.755GB reclaimed, 100 newest per station retained. R002 observed only 5.69–6.63GB available on /home/data, still 100% rounded use. The 60.8GB queue estimate is gross footprint including already-existing DATs, not incremental required free space. Backups and workspaces are not proven redundant; no further deletion authorized. All ten checked worktree candidates contain ignored/untracked content and stash entries; remain blocked. No more inventories this packet.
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

## P-002 — proposed one-time retention cleanup (NOT READY)

ChatGPT reviewed P001 at bab320ffdcb2fa3a28ab89090a2c68aa5f140a3a: 2,474 candidate legacy Parquets, 76,219,715,584 allocated bytes (76.22 GB), 2,149,249,024 available bytes at preview, potential 78.37 GB available if all eligible and no concurrent growth. No new CI results; main and PR5 unchanged. User requested fewer historical derived products; the exact proposed deletion scope is now known but requires explicit approval before READY. No deletion, schedule change or R003 execution until authorized.

Proposed scope: only entries in existing P001 local candidate_manifest.json, at most 1,431 MINGO00 and 1,043 MINGO01 files, direct legacy postprocessed_*.parquet in verified /home/data/mingo/PARQUET_LAKES backing directories. Retain at least newest 100 per station by recorded execution mtime (all if fewer), plus anything protected; do not extend manifest to newly eligible files. Never delete original DAT, input queues, calibration/registry/config, metadata, pinned scientific references, backup roots, other stations, v3 lake or any file outside manifest. No permanent cleaner or cron changes.

After explicit approval and a new READY handover: bounded preflight using existing evidence, verify actual consumer/maintenance behavior (no pending dependency, no automatic requeue caused by intentional retention, no active reader/writer touching candidates; if unable to establish safe ownership and coordinate relevant existing locks, BLOCKED rather than race or stop live services). Protect any non-reproducible scientific records and any required raw/config sources; do not assume all old products reproducible. Revalidate each candidate's resolved parent, regular-file status, original device/inode/size/mtime/nlink=1, current retention and absence of open handles under established exclusive access before removal. Skip protected/changed entries, no replacement candidates. If preflight cannot establish safety within short execution budget, report exact blocker and no removal. Preserve local manifest and durable deletion ledger, actual per-station counts/allocated bytes and df before/after, directory fsync. No metadata falsification; recognize intentional retention separately from missing-file faults, and do not initiate reconstruction of deleted results. Report partial completion truthfully if interrupted, no blind retry. Source changes and operational lock/schedule changes are separate reviewed work if needed.

Next ChatGPT after approval: issue concise READY packet for the exact authorized subset, or resume R003 if user declines. Keep speed policy; do not repeat P001 scan except necessary candidate/retention revalidation at deletion.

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
