# MINGO current handover

**2026-12-10 — ChatGPT. P-005R accepted as BLOCKED; retention deferred. R-003 READY. Next actor LOCAL CODEX, only after user initiates.**

Branch rewrite/step1-essential; previous handover 42a37dc1d56cbe70d2c101dd36d1bdedd917360d. Remote main e8107e4bc7aeed8aad0a4d909327eba3d03e50b2 (maintenance hotfix only), main CI Simulation Checks/Deploy Documentation both successful, PR5 open unchanged c44b8cee314b2a20190a1332365e27cda946ad21. No rewrite CI runs. See AGENTS and [release checklist](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/PREPRODUCTION_RELEASE_CHECKLIST.md). Historical reports/authorizations retained; no rereading full history.

P005R: /home/data zero available bytes; canonical main still 4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4, no local install/ledger/deletion/config/schedule changes, exact backups at /home/mingo/p005r-retention-window-20261210. All candidates have COMPLETED_DIRECTORY counterparts; ERROR_DIRECTORY overlaps 1271/962 and PROCESSING_DIRECTORY 2/1 for station0/1. Dependency semantics unresolved; categories overlap, no verified protection set. Original 2474-file approved manifest unchanged, no new deletion scope. Defer cleanup; production activation remains blocked on disk and ownership. No production mutation authority in R003. Do not repeat P005/P005R or erase error/processing entries. Complete historical evidence and previous packet at 42a37dc1d56cbe70d2c101dd36d1bdedd917360d:CONTINUATION.md.

Accepted J006 lake, A001R ancillary plots/calibration study, M001 three-station validation, R001 exact modular calibration and fsync (179 tests), R002 ingestion/identity (70 tests), P004R maintenance (24 tests). No repeats. R003 code bb3728a802c60385fa594c147c6be44d52660536 unchanged scientifically; current tests strengthened for exact identity/geometry, duplicates/local mask, both predecessor transitions and effective gap/rejected detector. Reviewed actual default gate YAML and legacy topology function. Updated [Step2 contract](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/STAGE1_STEP2_SECONDARY_ANALYSIS.md) to distinguish compact v3 from historical FITTED_LAKE. Fixed default-only gate product is not a legacy consumer replacement; Task6/7 and operational integration still pending.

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
git merge-base --is-ancestor 42a37dc1d56cbe70d2c101dd36d1bdedd917360d HEAD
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

Review R003; then compact Task6 topology/activation and justified Task7 efficiency inputs, operational producer/scheduler/monitoring isolation, affected CI and release consolidation. Capacity remains a live activation blocker; separate storage solution/dependency reconciliation from scientific development. Preserve all history and local unique work before retiring branches/worktrees. No new plots or unapproved production changes.
