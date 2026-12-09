# MINGO current handover

**2026-12-09 — ChatGPT. R-002 accepted; R-003 READY. Next actor: LOCAL CODEX, only after user initiates.**

Branch `rewrite/step1-essential`; code checkpoint `bb3728a802c60385fa594c147c6be44d52660536`. Previous Codex handover `8c6951a02c40da88409fd5b9c6994078327a868b`. Main `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4`, PR5 open unchanged at `c44b8cee314b2a20190a1332365e27cda946ad21`. No new rewrite CI runs/statuses. Prior full history is in Git at `8c6951a02c40da88409fd5b9c6994078327a868b` (CONTINUATION.md, AGENTS.md); do not reread or append it. See [AGENTS.md](AGENTS.md) for compact binding policy.

## Accepted results and new findings

- J006 validated task lake; A001R ancillary plots and calibration pooling study; M001 station0/1/2 and 35 ancillary tests; R001 179 tests, exact byte parity of modular calibration/full Station1 replay, fsync barriers. All prior reports remain in `DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/`. No repetition.
- [R002 report](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/R002_VALIDATION_REPORT.md), [JSON](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/R002_VALIDATION_EVIDENCE.json): 70 tests passed (20 known deprecation warnings) in 1.46s; same-device ingress 0.64s, reserve refusal, cross-device opaque copy, exact all-three Station0 Task0 byte parity. Accept within tested scope; same-device report compares original pinned DAT inode with disposable copy destination, not disposable pre-link inode (unit tests and trace support link behavior). No power-loss guarantee.
- [Authorized retention cleanup](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/R001_DATA_CLEANUP_20261209.md): 338 old legacy Parquets removed, 9.755GB reclaimed, 100 newest per station retained. R002 observed only 5.69–6.63GB available on /home/data, still 100% rounded use. The 60.8GB queue estimate is gross footprint including already-existing DATs, not incremental required free space. Backups and workspaces are not proven redundant; no further deletion authorized. All ten checked worktree candidates contain ignored/untracked content and stash entries; remain blocked. No more inventories this packet.
- Physical unpacker drains before and after unpack under old locks; no explicit ready/identity contract. Simulation STEP_FINAL already stages/syncs and publishes DAT last; ingester basename-only history still needs ownership reconciliation. Old producers not connected to new ingress. Step2 compact consumers and operational cutover remain pending.
- Added compact Task5 default gate kernel, standalone script and focused tests at `bb3728a802c60385fa594c147c6be44d52660536`. Reads Task2/3/4 identity/geometry/local masks from completed acquisition, exact join, checks PRE transitions; derives effective strip support and six existing YAML gate bits without using track acceptance or charge-based occupancy. Output only four identity fields + uint64 gate_mask, all rows. No custom gate profiles, legacy consumer replacement, Step6/7 or production integration claimed. New code not locally executed.
- User reports 25-minute Codex sessions. Previous root AGENTS/CONTINUATION had 44,254/511,733 characters. Now compact; archive is immutable Git history, all reports retained. One small packet only; no plots, full replay, broad searches, duplicate JSON or elaborate reporting.

## R-003 — compact default Task5 gate validation

**READY.** One objective, one focused test and one existing-data smoke. Use exact commands below after safe fetch/fast-forward in isolated worktree. No edits to source/tests/config. No production writes, plot calls, full reconstruction, repeated previous tests or inventory. Stop if unexpected error; no extra investigation. Aim for <3 minutes, stop/report by 5 minutes if exceeded. Command timeouts 60s. Keep log locally only if useful.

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
