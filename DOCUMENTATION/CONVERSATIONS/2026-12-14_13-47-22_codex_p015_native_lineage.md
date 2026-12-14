# P015 native simulation lineage execution

- Timestamp: 2026-12-14T13:47:22+02:00 (Europe/Bucharest)
- Agent: Codex
- Branch: `main`
- Starting revision: `0fb834071042abd1d129dedee4374df096e49eeb`
- Packet: P015

## User request

The user said “continue,” resuming the current READY packet. P015 authorizes installing merged PR #11, auditing actual native simulation lineage, and narrowly repairing or running only if its evidence gates pass. Preserve data and the independent retrieval schedule; do not activate the legacy runtime or roll back canonical source.

## Execution and result

Fetched and read the latest remote main handover. Fast-forwarded the clean development checkout to `e08e305f9bde7b5acc320098abd5e7f44b92a8f0`. Production had no affected dispatcher/writer, was clean at P014 `56de2e9`, and retained the exact 17-active/33-held schedule. Checked all 14 added production paths for untracked/ignored collisions; none existed. Fast-forwarded production to `e08e305f9bde7b5acc320098abd5e7f44b92a8f0`, clean on `main`. Deleted merged topic `fix/canonical-lineage-step2` only after verifying exact remote tip `be4f5396dce06d3d5de7573ba352f2c0037dec07` was an ancestor of main and using an expected-tip lease. Remote heads now contain only main. Stashes and the inactive legacy runtime were left untouched.

Ran the committed read-only lineage guard with the production pinned Python on the real INTERSTEPS and `/home/data/mingo/SIMULATION_INTERSTEPS/STEP_0_TO_1/param_mesh.csv`. It reported five issues, 13 warnings, two affected pending rows and proposals 011/012. Rows 0 and 1 are both unfinished with empty `param_set_id` and `param_date`, but both are affected, so the exact one-row recovery precondition fails. Both have a STEP_1 flux metadata mismatch; row 0 also has STEP_3 efficiency mismatched/unavailable; both show parent realization mismatches. Mesh `n_tracks` is 11,250,000 for both, while the STEP_1 realization metadata does not record effective `n_tracks`, so the actual count cannot be verified from that field alone. Row 0 has IDs `001/005/001/001/001/001/001/001/001/001`, flux 1.5300665980375252, z 55/106/270/460, triggers 12/23/34/13, and efficiencies 0.768169654247625/0.792236794703859/0.7464833848175355/0.7828182414210962. Row 1 has IDs `002/008/002/001/001/001/001/001/002/001`, flux 2.171161820654806, z 0/145/290/435, the same triggers, and efficiencies 0.6490935182435258/0.6573119038430986/0.6174528460348454/0.6367261237444158. Neither proposal was installed.

The native STEP_9_TO_10 area has no realization directories. The existing STEP_FINAL read-only snapshot reports 20 pending, all 20 unprocessed, zero processing or simulation DAT, with configured threshold 20. No generation, mesh/history/registry mutation, publication, queue promotion, canonical owner/profile initialization, or analysis/simulation schedule change occurred. `/home/data` has 212,556,410,880 bytes free. Production remains clean at `e08e305`; the exact independent schedule SHA-256 remains `e5bfbe3221d1bfa8776a1d41472c32ad41e1a80ccdca5872d4e3ce7e078bcfaa`. No tests were run.

The lineage JSON remains private under `/home/mingo/mingo-workspace/development/scratch/P015/private`. This report and its handover update are the only repository changes in this exchange. Next actor: ChatGPT to resolve both lineage conflicts and establish effective track-count provenance before issuing another READY packet.
