# MINGO current handover

**2026-12-10 — ChatGPT. User narrowed release to Step1 Tasks0–4 only. R003 accepted and Step2 deferred. R-004 READY: final Step1 source-release boundary review. Next actor LOCAL CODEX, only after user initiates.**

Branch rewrite/step1-essential, accepted Codex handover e74c1d150343b432cf93893f1731c3060ae47397. Remote main e8107e4bc7aeed8aad0a4d909327eba3d03e50b2 (maintenance hotfix only; CI Simulation Checks/Deploy Documentation success), PR5 open unchanged c44b8cee314b2a20190a1332365e27cda946ad21. Rewrite was 471 ahead/0 behind at handover, GitHub comparison displayed only 300 paths; full local diff needed for release review. No rewrite CI. See AGENTS and [release checklist](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/PREPRODUCTION_RELEASE_CHECKLIST.md). New immediate target: clean pre-production source consolidation ending at Task4; no Task5/6/7, downstream/scheduler integration or live producer cutover required for this scoped release. Source merge and live activation separate; no main merge yet. Do not add columns or features to accommodate future analyses.

Accepted J006/M001 3-station exact identity/masks/quality/lake, R001 179 tests, exact eight-product Station1 and four Task2 parity, R002 70 tests/ingress, P004R maintenance 24 tests. R003 **11 passed 0.76s**, 12,137 rows, smoke 0.472s, detector12055, gates [12137,11031,11943,11956,11956,99], exact YAML per-row parity; accepted and frozen, no more Step2 work. Detailed historical handover e74c1d150343b432cf93893f1731c3060ae47397:CONTINUATION.md. No plots, no repeat reconstruction/calibration, no broad test replay.

Emergency cleanup separate: first attempt exit143; 8591/42577 planned paths absent,33982 still matching,4 changed,103142047744 available bytes at snapshot only. Plan /home/mingo/parquet-age-cleanup-20261210/plan.jsonl, partial outcomes.jsonl; manual script /home/mingo/cleanup_old_parquets.py user-controlled. Final state unknown. No production access beyond stat device of /home/data, no cleanup, receipts, metadata pruning, installation, schedule changes or recovery. Original P005/P005R blocked, deferred. User permits independent NVMe scientific work while cleanup proceeds. Historical scope/authorization and exact results preserved at e74c1d150343b432cf93893f1731c3060ae47397:CONTINUATION.md. Do not reuse P001 as proof.

## R-004 — READY: final Step1 boundary and complete release diff

One bounded, non-mutating release-readiness check on isolated rewrite and accepted R001 evidence (no new science). Target <3 min, stop/report by 5 min, commands max60s. No tests/reconstruction/plots or production data reads; earlier numerical tests accepted. No source changes, no main merge, no branch deletion, no new worktree. Preserve exact historical output. Safe fetch/fast-forward per AGENTS. Use prior R001 Station1 replay, not rerun. Create fresh private output directory only on NVMe for local Git diff record, do not commit machine-local logs or raw data.

```bash
set -euo pipefail
cd /home/mingo/mingo-step1-essential
PY=/home/mingo/mingo-computing/.venv/bin/python
ROOT=/home/mingo/r001-release-preflight-20261209/station1_attempt3
A=mi0126317171353
OUT=/home/mingo/r004-step1-release-20261210
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
git merge-base --is-ancestor e74c1d150343b432cf93893f1731c3060ae47397 HEAD
test "$(git rev-parse origin/main)" = e8107e4bc7aeed8aad0a4d909327eba3d03e50b2
timeout 60s "$PY" - "$ROOT" "$A" "$OUT" "$PY" <<'PY'
import os,sys
from pathlib import Path
import numpy as np
import pandas as pd
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.STEP_1.ANCILLARY.completed import CompletedAcquisition
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_columns import output_columns,science_columns
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_fitted_lake import validate_row_fitted
root,a,out,interpreter=Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]),Path(sys.argv[4])
prod=Path("/home/data").resolve(strict=True)
device=prod.stat().st_dev
def isolated(p):
    p=p.resolve(strict=True)
    assert p.stat().st_dev!=device and p!=prod and prod not in p.parents, p
    return p
root=isolated(root)
for p in (Path.cwd(),interpreter,out.parent):
    isolated(p)
assert not out.exists() and not out.is_symlink()
view=CompletedAcquisition(root,a)
# Verify actual all-eight archive/lake paths before content reads.
for p in view.signatures:
    assert isolated(p).is_relative_to(root)
f=pd.read_parquet(view.paths["fitted"])
l=pd.read_parquet(view.paths["listed"])
s=pd.read_parquet(view.paths["fitted_science"])
assert tuple(f.columns)==output_columns(4) and tuple(s.columns)==science_columns()
assert f.shape==(12137,36) and l.shape==(12137,27) and s.shape==(12137,25)
assert f.event_id.equals(l.event_id) and f.event_id.equals(s.event_id)
assert "gate_mask" not in f and not f.attrs
z=validate_row_fitted(f,a,listed=l,science=s)
assert int(f.activity_1bit_pos.sum())==12055
assert int(f.track_fit_accepted.sum())==8560
assert np.all(~f.track_fit_accepted.to_numpy() | (f.activity_1bit_pos.to_numpy()==1))
view.verify_unchanged()
assert len(view.paths)==8 and len(view.signatures)==16
assert not any((root/"working").iterdir())
print("Step1 closed",a,"fitted",f.shape,"science",s.shape,"z_mm",z.tolist(),"detector",int(f.activity_1bit_pos.sum()),"tracks",int(f.track_fit_accepted.sum()),"eight archive/lake pairs unchanged")
out.mkdir(mode=0o700,exist_ok=False)
PY
# Full tracked diff only, no filesystem data scan. Record actual complete path list
# (GitHub connector returns at most 300 files). Use rename detection and exact refs.
timeout 30s git diff --name-status -M origin/main HEAD > "$OUT/main_to_step1.name-status"
timeout 30s git diff --stat origin/main HEAD > "$OUT/main_to_step1.stat"
timeout 30s git diff --name-status -M ac51c4edce6447d354692f209f08bbe136f296cf HEAD > "$OUT/since_r002.name-status"
git rev-list --left-right --count origin/main...HEAD
wc -l "$OUT/"*.name-status
```

Record actual exit/output/time and compact diff classification: total paths; source/test/docs/config/operations/simulation changes; paths under .github, CONTEXTUAL/CONFIG or installed legacy entrypoints changed/deleted/renamed; any unexpected Task0–4 kernel/config changes after R002 checkpoint (do not assume absence, note exact paths). Use recorded Git diff only, no broad worktree inventory. Existing main-to-rewrite history contains much more than Step1; report any obvious unrelated/unsafe changes for ChatGPT release review. If evidence missing/validation fails, BLOCKED with exact error, no alternate data. No repeat prior tests; no edits to source or output data. Keep compact CONTINUATION report only, EXECUTED/BLOCKED and next CHATGPT, commit/push once, verify, stop.

## Next ChatGPT (not execution authority)

Review R004 and full diff classification; prepare narrowly scoped Step1 source release with preserved ancestry and reviewed non-plot validation, resolve actual release blockers only. Existing Simulation Checks PR workflow runs broad suites including potential plot tests; do not trigger plot-producing tests without explicit authorization, choose appropriate scoped CI/release checks. Preserve unique PR5 history and archive refs, later verified local archive/retirement (no force cleanup). Do not require Task5–7, live producer wiring, scheduler/monitoring or emergency deletion reconciliation for the isolated source release. No claim of whole-system readiness; operational activation remains separately gated. User wants tidy main after validation; do not merge unrelated superseded branches blindly.
