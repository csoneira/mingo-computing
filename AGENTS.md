# MINGO agent instructions

Read [current handover](DOCUMENTATION/AUDIT/CONTINUATION.md) from fetched `origin/develop` (including when validating a frozen `test` candidate; its older handover is historical) and [short protocol](DOCUMENTATION/AUDIT/AGENT_PROTOCOL.md). Read [workspace rules](DOCUMENTATION/AUDIT/CLEAN_AUDIT_LIFECYCLE.md) when running tests or changing source. Do not read historical handovers by default.

- ChatGPT owns scientific design, source changes, regression tests and remote review. Local Codex executes the one authorized packet, reports, and stops. Never edit concurrently. Use the repository handover, not chat memory, as the authoritative exchange; consult its exact revision and return compact evidence.
- One active objective; target 3 minutes of agent work, review/stop by 5 minutes. Long scientific jobs are separate from agent sessions. Never terminate a writer to meet the budget.
- Follow the [development and release workflow](DOCUMENTATION/AUDIT/DEVELOPMENT_WORKFLOW.md): source changes in `develop`, validation candidates in `test`, accepted tagged releases in `main`. Fetch remote main and the authorized branch in the existing independent checkout. Preserve dirty work, local commits and stashes. No force/reset/clean, branch retirement, merge into main, production edits, job activation or deletion without explicit authorization.
- Preserve DAT format, physical hash, CSV history, historical data, scientific algorithms and existing interfaces. No plots unless requested.
- Both agents publish their handover and one append-only exchange record to develop; the user need only say continue after Codex finishes. Use the report-only procedure in AGENT_PROTOCOL.md when testing a frozen candidate. Never append historical packets to CONTINUATION.md.
- Use focused software tests and independent model-based reference tests. Prefer simple single-purpose functions, clear configuration and a maintained practical user guide. Reuse exact-revision evidence; avoid unnecessary audits, duplicate code and documentation.

If the task is blocked or interrupted, preserve state and report the exact blocker. The current handover controls execution; older packets are not authority.
