# Local Codex execution guide

The authoritative common instructions are [AGENT_PROTOCOL.md](AGENT_PROTOCOL.md). Read them and root [AGENTS.md](../../AGENTS.md) and follow the single handover it identifies. This guide adds no execution authority.

## Starting or resuming

In the authorized development checkout, the user may simply say:

> Continue the current READY packet. Read AGENTS.md and the audit protocol, synchronize the authorized branch safely, execute only the active handover, record the actual results, commit/push the handover, verify the remote revision and stop.

The current checkout is `/home/mingo/mingo-step1-essential` until H005 relocation is verified, then `/home/mingo/mingo-development/worktrees/mingo-step1-essential` (resolve through the live handover; never recreate the old checkout), branch `rewrite/step1-essential`, and shared interpreter `/home/mingo/mingo-computing/.venv/bin/python`. Verify actual paths and branch. Do not switch production or operate in a dirty/diverged tree; preserve existing local work. No reset, forced update, stash manipulation or automatic cleanup.

## Execution

Use the exact commands, inputs, outputs, timeouts and permissions in the active packet. One objective, one focused test invocation and at most one existing-data smoke when authorized. Aim for 3 minutes, review/stop by 5 minutes unless the packet expressly provides a different bounded procedure. No repeated inventory, plot generation, extra numerical replay or autonomous code repair. The current release work concerns Step 1 source consolidation, not new reconstruction.

If the packet is EXECUTED, BLOCKED or SUPERSEDED, or there is no READY packet, return control to ChatGPT. Never re-execute old commands from Git history.

## Reporting template

Update only the single active handover (DOCUMENTATION/AUDIT/CONTINUATION.md; root CONTINUATION.md is a pointer, never a second active file). Keep the existing scope, exact source revision and necessary accepted baseline; replace the execution section with the actual outcome. Record:

- Packet ID, EXECUTED/BLOCKED, date, starting and tested revision.
- Exact commands/exits, test count, actual durations, outputs/paths and comparisons.
- Relevant limitations, failures, production isolation and whether source/data were changed.
- Next actor: CHATGPT. Commit/push once and verify.

Do not infer success from a command that has not run. Do not repair a failing test or invent missing evidence. If a local file cannot be accessed, report the exact blocker. The audit history is preserved by Git; do not append every earlier report to the active handover.
