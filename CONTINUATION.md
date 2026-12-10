# MINGO current handover

**2026-12-10 — ChatGPT. R-003 READY on isolated NVMe evidence; user-directed emergency Parquet deletion is running independently. Next actor LOCAL CODEX, only after user initiates.**

Branch rewrite/step1-essential; previous handover 42a37dc1d56cbe70d2c101dd36d1bdedd917360d. Remote main e8107e4bc7aeed8aad0a4d909327eba3d03e50b2 (maintenance hotfix only), main CI Simulation Checks/Deploy Documentation both successful, PR5 open unchanged c44b8cee314b2a20190a1332365e27cda946ad21. No rewrite CI runs. See AGENTS and [release checklist](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/PREPRODUCTION_RELEASE_CHECKLIST.md). Historical reports/authorizations retained; no rereading full history.

P005R: /home/data zero available bytes; canonical main still 4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4, no local install/ledger/deletion/config/schedule changes, exact backups at /home/mingo/p005r-retention-window-20261210. All candidates have COMPLETED_DIRECTORY counterparts; ERROR_DIRECTORY overlaps 1271/962 and PROCESSING_DIRECTORY 2/1 for station0/1. Dependency semantics unresolved; categories overlap, no verified protection set. Original 2474-file approved manifest unchanged, no new deletion scope. Defer cleanup; production activation remains blocked on disk and ownership. No production mutation authority in R003. Do not repeat P005/P005R or erase error/processing entries. Complete historical evidence and previous packet at 42a37dc1d56cbe70d2c101dd36d1bdedd917360d:CONTINUATION.md.

Accepted J006 lake, A001R ancillary plots/calibration study, M001 three-station validation, R001 exact modular calibration and fsync (179 tests), R002 ingestion/identity (70 tests), P004R maintenance (24 tests). No repeats. R003 code bb3728a802c60385fa594c147c6be44d52660536 unchanged scientifically; current tests strengthened for exact identity/geometry, duplicates/local mask, both predecessor transitions and effective gap/rejected detector. Reviewed actual default gate YAML and legacy topology function. Updated [Step2 contract](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/STAGE1_STEP2_SECONDARY_ANALYSIS.md) to distinguish compact v3 from historical FITTED_LAKE. Fixed default-only gate product is not a legacy consumer replacement; Task6/7 and operational integration still pending.

## Independent emergency cleanup boundary

User reports an independently running emergency deletion of Parquets under /home/data older than 2h, preserving metadata; reported plan 42,577 files, not a verified final count. This is separate from the previous 2,474-file retention proposal. Do not monitor, wait for, stop, restart, duplicate or extend that process in R003. No assumption about completed deletion, retained products, disk capacity, metadata integrity or safe production recovery. No old P005 retry. The user explicitly permits isolated Codex scientific work while the deletion process runs. Sequential ChatGPT/Codex source-editing protocol remains binding.

R003 may use only the previously accepted independent J006 evidence under /home/mingo and the isolated rewrite checkout, with temporary/output data on NVMe. Verify actual resolved paths and filesystem separation before pytest/smoke; a path named /home/mingo is not itself proof. Do not scan/read production Parquets or run tracker, cleaner, ingestion, scheduler, reconstruction or any production recovery. If scratch evidence, interpreter or output resolves to /home/data, or is missing, BLOCKED; no replacement from production. Keep one thread per BLAS/OpenMP setting and no parallel test workers. Ordinary contention from the external deletion is possible; timeout means report, not rerun.

## R-003 — compact default Task5 gate validation

**READY.** One focused test invocation and one existing-data smoke. No source/test/config edits, production writes, plotting, reconstruction, calibration, inventory or deletion. Safe fetch/fast-forward per AGENTS. Target <3 min, stop/report by 5 min, command timeouts 60s. Use fresh external output, fail if exists; no guessed alternate input.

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
git merge-base --is-ancestor e73819a2a1b6713892d044f5f6c547f604535efa HEAD
# Read-only preflight: resolve actual paths, require a different device from /home/data.
timeout 15s "$PY" - "$ROOT" "$OUT" "$PY" <<'PY'
import os
import sys
from pathlib import Path
root, out, interpreter = map(Path, sys.argv[1:])
production = Path("/home/data").resolve(strict=True)
device = production.stat().st_dev
for original in (Path.cwd(), root, out.parent, interpreter):
    resolved = original.resolve(strict=True)
    if resolved == production or production in resolved.parents or resolved.stat().st_dev == device:
        raise SystemExit(f"Not isolated from production filesystem: {resolved}")
    print("isolated", resolved)
if out.exists() or out.is_symlink():
    raise SystemExit(f"Output already exists: {out}")
# Only direct expected J006 files, no recursive inventory. The completed
# reader validates archive/lake identity and refuses internal symlinks.
for directory in (root/"lake", root/"completed"):
    resolved = directory.resolve(strict=True)
    if resolved.stat().st_dev == device or production in resolved.parents:
        raise SystemExit(f"Evidence is not isolated: {resolved}")
    if not resolved.is_relative_to(root.resolve(strict=True)):
        raise SystemExit(f"Unexpected evidence root: {resolved}")
PY
# Place pytest temporary files on the same verified external scratch device.
export TMPDIR=/home/mingo
timeout 60s "$PY" -m pytest -q "$S/tests/test_essential_task5_gates.py"
time timeout 60s "$PY" "$T/script_5_compact_gates.py" --root "$ROOT" --acquisition "$A" --output-dir "$OUT"
timeout 60s "$PY" - "$ROOT" "$OUT" "$A" <<'PY'
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import yaml
root,out,a=map(Path,sys.argv[1:])
g=pd.read_parquet(out/f"gated_{a}.parquet")
lake=root/"lake/PARQUET_LAKE"
identity=["event_id","datetime","acquisition_type","param_hash"]
f=pd.read_parquet(lake/"TASK_4"/f"fitted_{a}.parquet",columns=identity+["activity_1bit_pos"])
pd.testing.assert_frame_equal(g[identity],f[identity],check_exact=True)
assert g.columns.tolist()==identity+["gate_mask"]
m=g.gate_mask.to_numpy()
assert len(g)==12137 and m.dtype==np.uint64
assert np.all((m&1)==1) and np.all(m<64)
events=f.activity_1bit_pos.to_numpy()
assert int(events.sum())==12055
assert np.all(m[events==0]==1)
def aligned(task,prefix,col):
    v=pd.read_parquet(lake/f"TASK_{task}"/f"{prefix}_{a}.parquet",columns=["event_id",col])
    assert len(v)==len(f) and v.event_id.is_unique
    return v.set_index("event_id").loc[f.event_id,col].to_numpy()
strips=aligned(2,"calibrated","activity_16bit_pos")
planes=aligned(3,"listed","activity_4bit_pos")
# Independent explicit strip-index enumeration, using actual source masks.
counts=[]; contiguous=[]
for strip,plane in zip(strips,planes):
    clusters=[[j for j in range(4) if (int(strip)>>(4*p+j))&1] if (int(plane)>>p)&1 else [] for p in range(4)]
    counts.append(max(map(len,clusters)))
    contiguous.append(all(not c or c==list(range(c[0],c[-1]+1)) for c in clusters))
reference=pd.DataFrame({"event_id":f.event_id.to_numpy(),"pos_event_activity":events,
    "task5_gate_max_strips_per_plane":counts,"task5_gate_all_planes_adjacent":contiguous,
    "task5_gate_any_plane_nonadjacent":np.logical_not(contiguous)})
config=Path("PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_2/TASK_5/config_gates_task_5.yaml")
expected=np.zeros(len(f),dtype=np.uint64)
for gate in yaml.safe_load(config.read_text())["gates"].values():
    expected[reference.eval(gate["expression"],engine="python").to_numpy()]|=np.uint64(1<<gate["bit"])
np.testing.assert_array_equal(m,expected)
print("rows",len(g),"detector accepted",int(events.sum()),"gate counts",[int(((m>>i)&1).sum()) for i in range(6)],"exact YAML membership parity")
PY
```

Record actual pytest count, exit, duration, gate counts, exact parity, output path, approximate overall time, any failure. Edit this short CONTINUATION to EXECUTED/BLOCKED and next CHATGPT; no separate report/JSON. Commit/push once, verify, stop. No extra tasks.

## Next ChatGPT (not execution authority)

Review R003; then compact Task6 topology/activation and justified Task7 efficiency inputs, operational producer/scheduler/monitoring isolation, affected CI and release consolidation. Continue independent scratch work even if emergency cleanup still running. Once user reports deletion finished, use actual final exit status, deletion manifest/outcome log, before/after df, preserved metadata evidence and affected product classes to prepare a separate bounded reconciliation packet. No new inventory until necessary; no fabricated receipts, no automatic requeue, no old P005 manifest reuse as proof of this operation. Explicitly distinguish completed legacy products, intermediate/queued Parquets, backup/evidence and any v3 products; protect DAT/config/calibration/registry and metadata. Current validated hotfix handles only confirmed legacy retirement receipts; canonical installation and safe resume still need verification. Capacity and queue/consumer compatibility remain live activation blockers until evidenced. Preserve all history and local unique work before retiring branches/worktrees. No new plots or unapproved production changes.
