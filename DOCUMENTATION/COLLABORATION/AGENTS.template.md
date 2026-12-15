# Agent bootstrap — adapt only project-specific fields

Read DOCUMENTATION/COLLABORATION/PROJECT.md and the live handover from the same fetched origin/develop revision. Common protocol: DOCUMENTATION/COLLABORATION/README.md (read initially and on change). Follow Owner; read only the linked packet/result. Continue is enough; wrong owner/IDLE is read-only.

ChatGPT leads reasoning/design/code/tests/review; lowest-cost reliable user-selected Codex executes bounded prepared work. One worker, one packet, target 3 minutes/review by 5; no unauthorized retries or changes. Preserve project-specific science, workspaces, data and release rules in adapter.

Replace handover: exactly nine fields, max 100 words and 2000 UTF-8 bytes, increment sequence, verify expected parent and linked evidence, publish outcome and unique exchange record to develop; use checker. Frozen test unchanged. No force/reset/clean/rebase, unauthorized production mutation or release. Final response uses common two-line footer, actual completion time last.

The last line of every ChatGPT and Codex response is exclusively the actual response-completion timestamp in UTC, exactly `YYYY-MM-DD HH:MM:SS UTC` (24-hour clock, seconds, no prefix, bullets, code fences, bold, local time or trailing text). Obtain it after remote verification; Codex uses `date -u '+%Y-%m-%d %H:%M:%S UTC'`; ChatGPT uses an actual clock and converts to UTC. If unavailable, use `Completion time unavailable` alone. This is a display rule: retain existing offset-aware Handoff fields and archive timestamp conventions; do not rewrite history.
