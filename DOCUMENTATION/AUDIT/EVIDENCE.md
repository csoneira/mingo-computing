# Audit evidence and history

This is an index, not an additional active task list. Current permissions and execution state are in [the agent protocol](AGENT_PROTOCOL.md) and the [live handover](CONTINUATION.md). The latest validated release scope and limitations are in the [release checklist](../REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/PREPRODUCTION_RELEASE_CHECKLIST.md).

## Scientific and architectural references

| Subject | Authoritative reference |
| --- | --- |
| Reconstruction design | [Essential Step 1 rewrite](../REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/ESSENTIAL_STEP1_REWRITE.md) |
| Published schema and activity ownership | [Task-partitioned lake design](../REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/ESSENTIAL_TASK_LAKE_DESIGN.md) |
| Task execution boundaries | [Linear reconstruction execution](../REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/LINEAR_RECONSTRUCTION_EXECUTION.md) |
| Diagnostic method and measured evidence | [Ancillary diagnostics](../REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/ESSENTIAL_ANCILLARY_DIAGNOSTICS.md), [correlation diagnostics](../REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/ESSENTIAL_CORRELATION_DIAGNOSTICS.md), [multistation diagnostics](../REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/ESSENTIAL_MULTISTATION_DIAGNOSTICS.md) |
| Safe isolated ingress | [Operational ingress](../REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/ESSENTIAL_OPERATIONAL_INGRESS.md) |
| Release and preservation policy | [Release consolidation](../REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/ESSENTIAL_RELEASE_CONSOLIDATION.md) |
| Deferred secondary analysis | [Step 2 contract](../REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/STAGE1_STEP2_SECONDARY_ANALYSIS.md) |

## Accepted validation evidence

These statements summarize the cited reports, not a fresh run or guarantee outside tested scope. Preserve the actual reports, local evidence paths and historical source versions.

| Packet | Accepted result | Evidence |
| --- | --- | --- |
| J006 / M001 | Task-local schemas, exact identity/masks, three-station quality, all eight links per acquisition; measured coincidence populations 49,700/12,137/15,518 and accepted tracks 24,800/8,560/6,415 | [M001 report](../REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/M001_VALIDATION_REPORT.md), [lake design](../REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/ESSENTIAL_TASK_LAKE_DESIGN.md) |
| R001 | 179 non-plot tests passed; all eight decoded products and Parquet bytes exact on independent Station 1 replay; four direct Task2 calibration parity cases; observed fsync ordering | [R001 report](../REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/R001_VALIDATION_REPORT.md), [structured evidence](../REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/R001_VALIDATION_EVIDENCE.json) |
| R002 | 70 focused tests passed; same/cross-filesystem sealed ingress, explicit reserve refusal, simulation registry identity; no live producer routing or power-loss claim | [R002 report](../REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/R002_VALIDATION_REPORT.md) |
| P003 / P004R | 18 then 24 maintenance regression tests passed; isolated seven-file hotfix merged at e8107e4bc7aeed8aad0a4d909327eba3d03e50b2; main CI successful | [release checklist](../REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/PREPRODUCTION_RELEASE_CHECKLIST.md), Git handover 30def55a758d4b2fe9dc28b8524ac1023414eb8b:CONTINUATION.md |
| R003 (deferred Step2) | 11 tests passed, exact gate membership across 12,137 real events; no further Step2 release dependency | Git handover e74c1d150343b432cf93893f1731c3060ae47397:CONTINUATION.md |
| R004 | Accepted: exact final schema and identities, 12,137 events, 12,055 detector accepted, 8,560 tracks, eight archive/lake pairs unchanged; complete tracked diff 415 records exposes release-scope conflicts | [R004 handover](https://github.com/csoneira/mingo-computing/blob/9756a9ffaa4ce2b48cfff483d02aaf5ea013b03d/CONTINUATION.md) |

Prior PNG evidence is preserved separately at review/diagnostic-pngs-20261209, checkpoint 938fac798b4bae9b88bd05517980a65e1ed3bdb0; no new plot work without user request.

## Operational and historical boundaries

The production cleanup is distinct from this scientific release. Earlier authorized retention operations and the independently initiated emergency deletion must not be conflated. See [R001 cleanup report](../REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/R001_DATA_CLEANUP_20261209.md), the actual blocked dependency evidence at 42a37dc1d56cbe70d2c101dd36d1bdedd917360d:CONTINUATION.md and the interrupted emergency-operation snapshot at e74c1d150343b432cf93893f1731c3060ae47397:CONTINUATION.md. No assertion of final deletion count, current capacity, preserved metadata or live recovery without new evidence. No fabricated receipts or automated requeue. The hotfix being merged remotely does not establish local deployment.

The old full audit history and prior agent instructions remain retrievable at immutable ancestor 8c6951a02c40da88409fd5b9c6994078327a868b. Read individual relevant sections only:

```bash
git show 8c6951a02c40da88409fd5b9c6994078327a868b:AGENTS.md
git show 8c6951a02c40da88409fd5b9c6994078327a868b:CONTINUATION.md
git show e74c1d150343b432cf93893f1731c3060ae47397:CONTINUATION.md
git show f103d68d38c4c46848913c45866f10d4abbb54d5:AGENTS.md
git show f103d68d38c4c46848913c45866f10d4abbb54d5:CONTINUATION.md
```

These revisions preserve the original long-form protocols, reports and authorization history. Do not execute historical packets. See release checklist for branch/worktree preservation and actual outstanding blockers; neither committed source nor an audit index guarantees preservation of untracked or ignored local evidence.
