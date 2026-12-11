# MINGO repository agent instructions

The authoritative audit and collaboration instructions are maintained in [DOCUMENTATION/AUDIT/AGENT_PROTOCOL.md](DOCUMENTATION/AUDIT/AGENT_PROTOCOL.md).

**Before doing any work:** read that protocol and the single active [DOCUMENTATION/AUDIT/CONTINUATION.md](DOCUMENTATION/AUDIT/CONTINUATION.md). Follow the latest user authorization, actual repository state and handover status. Before deciding no READY packet exists, check the fetched remote main handover as well as the current topic handover; the main handover governs retirement of a fully merged topic (see protocol). Do not rely on old chat context or historical packets.

- Development baseline: remote `main`. For new work, use one explicitly authorized topic branch and the existing independent checkout at `/home/mingo/mingo-workspace/development/repository`. The current authorized branch and packet, if any, are identified by the handover. Never infer authority from a historical branch name. Verify actual branch and remote before changes. ChatGPT leads scientific/architectural work; local Codex executes the one READY packet. Work sequentially, not on competing source edits.
- Accepted source baseline: Stage 1 Step 1, Tasks 0–4 only; compact ungated Task 4 fitted product plus science sidecar. QA and Step 2 are deferred unless explicitly resumed.
- No production checkout changes, live activation, deletion, branch retirement, main merge, manual plotting or plot-producing tests without explicit active authorization. Independent emergency storage recovery is user-controlled; scientific packets must remain isolated.
- After synchronizing, update DOCUMENTATION/AUDIT/CONTINUATION.md (root CONTINUATION.md is a pointer) and create one append-only per-exchange record under DOCUMENTATION/CONVERSATIONS/ as specified in the protocol. Execute only the current READY packet; preserve unique work and evidence. Report exact results/blockers, commit/push once, verify and stop.

Follow [clean audit and test lifecycle](DOCUMENTATION/AUDIT/CLEAN_AUDIT_LIFECYCLE.md) for all new audit/testing work; no new production-linked or experiment-specific worktrees. Migration verified. Workspace guard required before and after each new audit; resolve ignored output without automatic deletion.

See [audit index](DOCUMENTATION/AUDIT/README.md) for role guides, the reusable ChatGPT prompt, scientific documentation and evidence history.
