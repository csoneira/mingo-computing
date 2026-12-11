# Local Codex execution guide

The authoritative common instructions are [AGENT_PROTOCOL.md](AGENT_PROTOCOL.md). Read them and root [AGENTS.md](../../AGENTS.md) and follow the single handover it identifies. This guide adds no execution authority.

## Starting or resuming

In the authorized development checkout, the user may simply say:

> Continue the current READY packet. Read AGENTS.md and the audit protocol, synchronize the authorized branch safely, execute only the active handover, record the actual results, commit/push the handover and your own exchange record, verify the remote revision and stop.

Use the independent checkout `/home/mingo/mingo-workspace/development/repository`. Use a packet-authorized interpreter read-only (existing shared interpreter `/home/mingo/mingo-computing/.venv/bin/python` only until independent environment is ready; never install into production). If no READY packet or topic branch is identified, do not create or switch branches on your own. Verify actual paths and branch. Do not switch production or operate in a dirty/diverged tree; preserve existing local work. No reset, forced update, stash manipulation or automatic cleanup.

**Post-merge handover discovery:** Before declaring that no READY packet exists, fetch the exact remote main ref and the current authorized topic ref (if it still exists), without prune. Read the main handover with `git show refs/remotes/origin/main:DOCUMENTATION/AUDIT/CONTINUATION.md`. If the topic tip is already an ancestor of remote main, the main handover governs its retirement and checkout transition, even if the topic's own handover is stale. If the topic is not merged, read its live handover and honor the authorized branch/packet; stop on conflicting active packets. Fetches must explicitly map remote heads to the correct remote-tracking refs if the clone has a restricted fetch refspec. Do not switch a dirty checkout or discard unique local commits. No production checkout access. A user saying `continue` is sufficient; do not rely on the current checkout's stale instructions alone.

## Execution

Follow [CLEAN_AUDIT_LIFECYCLE.md](CLEAN_AUDIT_LIFECYCLE.md): one independent development checkout, external scratch/evidence, exact committed source/config identity, preflight and postflight even on failure. No new experiment-specific worktrees. Final-path guard is mandatory after verified migration. Invoke Python with -B and use the shared Step 1 runner after validation.

Use the exact commands, inputs, outputs, timeouts and permissions in the active packet. One objective, one focused test invocation and at most one existing-data smoke when authorized. Aim for 3 minutes, review/stop by 5 minutes unless the packet expressly provides a different bounded procedure. No repeated inventory, plot generation, extra numerical replay or autonomous code repair. Preserve the accepted Step 1 baseline; perform new scientific work only within the authorized packet.

If the packet is EXECUTED, BLOCKED or SUPERSEDED, or there is no READY packet, return control to ChatGPT. Never re-execute old commands from Git history.

## Reporting template

Update the single active handover (DOCUMENTATION/AUDIT/CONTINUATION.md; root CONTINUATION.md is a pointer, never a second active file). Create one new summarized prompt-response file under DOCUMENTATION/CONVERSATIONS/ using the binding timestamp and privacy rules in AGENT_PROTOCOL.md, including for blocked/no-op responses. Commit it alongside the handover, not as a second handover. Keep the existing scope, exact source revision and necessary accepted baseline; replace the execution section with the actual outcome. Record:

- Packet ID, EXECUTED/BLOCKED, date, starting and tested revision.
- Exact commands/exits, test count, actual durations, outputs/paths and comparisons.
- Relevant limitations, failures, production isolation and whether source/data were changed.
- Next actor: CHATGPT. Commit/push once and verify.

Do not infer success from a command that has not run. Do not repair a failing test or invent missing evidence. If a local file cannot be accessed, report the exact blocker. The audit history is preserved by Git; do not append every earlier report to the active handover.
