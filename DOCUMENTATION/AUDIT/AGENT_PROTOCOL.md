# MINGO collaboration protocol

## Execution

Current [CONTINUATION.md](CONTINUATION.md) is the sole live packet. READY means execute; EXECUTED, BLOCKED, INTERRUPTED and SUPERSEDED mean return control unless a new READY packet follows. The user's latest explicit authorization governs. Fetch remote main and the authorized branch; check its tip and ancestry. The permanent [release workflow](DEVELOPMENT_WORKFLOW.md) is develop → test → main. Fix failures in develop, never independently in test. Promote coherent milestones via reviewed pull requests; no automatic release or deployment. Never revive retired topics or stale packets. Preserve divergence, stashes and local work; stop on conflicts. No concurrent agent writes.

ChatGPT designs and implements substantive code/tests, verifies remote CI and prepares executable instructions. Codex executes locally, measures results, reports and stops. Codex does not redesign, repair unexpected failures or broaden scope. One objective, one focused test invocation and at most one existing-data smoke check when necessary. Use exact commands where practical. Agent-work target 3 minutes, review/stop by 5; no repeated polling. Long computations may run independently only with an authorized durable process, lock, bounded workload and log; record PID/start identity and log. Never interrupt a writer or abandon a partially committed transaction to meet the budget. Report agent overhead, command/runtime waiting and elapsed time separately; unknown timing stays unknown.

## Contracts

Essential belongs to MINGO_ANALYSIS. Tasks 0–4 are one universal DAT reconstruction path, with accepted compact masks, geometry, calibration provenance, eight products and group publication barrier. QA is observational, not a reconstruction gate. Step 2 reads completed products without mutation; study gating is independent of efficiency estimation. Preserve scientific populations, algorithms, units, DAT/hash/CSV interfaces and historical data. No fabricated context, production mutations, legacy restart, cleanup, automatic QAR, plots, branch retirement or merges without separate authorization. Task 7 and simulation architecture changes are independent of immediate operational recovery.

For specific frozen scientific contracts or unusual operations, consult the relevant reference section only: [previous detailed protocol at immutable revision](https://github.com/csoneira/mingo-computing/blob/4663655fe618ccc4a6bfd42ccaab60e7e9ce538c/DOCUMENTATION/AUDIT/AGENT_PROTOCOL.md), [audit index](README.md), [workspace rules](CLEAN_AUDIT_LIFECYCLE.md). Historical packets do not authorize actions.

## Exchange record

One new Markdown file in [CONVERSATIONS](../CONVERSATIONS/README.md) per exchange, with actual Europe/Bucharest ISO timestamp and filename YYYY-MM-DD_HH-MM-SS_agent_subject.md; unique suffix if needed. Include agent, branch, starting revision, packet, request, outcome, decisions, tests, limitations and next actor. No private evidence or invented timing. Defer logs during concurrent execution and label retrospective records. Commit handover and log once, expected-head guard, verify remote. Keep handover under 800 words, current task only; link history by immutable revision instead of copying it. No unnecessary reports.
