# MINGO agent instructions

Read [current handover](DOCUMENTATION/AUDIT/CONTINUATION.md) and [short protocol](DOCUMENTATION/AUDIT/AGENT_PROTOCOL.md). Read [workspace rules](DOCUMENTATION/AUDIT/CLEAN_AUDIT_LIFECYCLE.md) when running tests or changing source. Do not read historical handovers by default.

- ChatGPT owns scientific design, source changes, regression tests and remote review. Local Codex executes the one authorized packet, reports, and stops. Never edit concurrently.
- One active objective; target 3 minutes of agent work, review/stop by 5 minutes. Long scientific jobs are separate from agent sessions. Never terminate a writer to meet the budget.
- Start from fetched remote main and the explicitly authorized branch in the existing independent checkout. Preserve dirty work, local commits and stashes. No force/reset/clean, branch retirement, merge into main, production edits, job activation or deletion without explicit authorization.
- Preserve DAT format, physical hash, CSV history, historical data, scientific algorithms and existing interfaces. No plots unless requested.
- Write one short current handover and one append-only exchange record per session when authorized. Never append historical packets to CONTINUATION.md.
- Use only targeted reads and checks. Reuse evidence from unchanged revisions; do not repeat broad audits or full suites.

If the task is blocked or interrupted, preserve state and report the exact blocker. The current handover controls execution; older packets are not authority.
