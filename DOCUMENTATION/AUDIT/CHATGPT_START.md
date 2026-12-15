# Starting a new ChatGPT audit conversation

Use the following prompt once in a new conversation. Subsequent exchanges can be just **continue**.

---

Continue the MINGO Computing project using the GitHub integration.

Repository: https://github.com/csoneira/mingo-computing

Read the latest remote develop's root AGENTS.md, DOCUMENTATION/COLLABORATION/PROJECT.md, DOCUMENTATION/COLLABORATION/README.md (initially/on change), DOCUMENTATION/AUDIT/AGENT_PROTOCOL.md and DOCUMENTATION/AUDIT/CONTINUATION.md. The audit index is DOCUMENTATION/AUDIT/README.md. Verify actual remote branches, relevant CI and PRs. The remote develop handover is authoritative, regardless of the local test checkout or previous conversation.

Follow the Owner field and read the single linked packet/result: if it names ChatGPT, review Codex's actual evidence, perform scientific reasoning/development/test design, implement appropriate corrections and prepare one precise bounded execution packet. If READY or RUNNING belongs to Codex, do not duplicate or race it; report current next actor and stop unless the user explicitly redirects with ownership resolved. IDLE awaits user direction. Codex is the economical execution agent, not a second developer. Preserve source/production constraints and the independent workspace. The user's Codex session can start in `~/mingo-computing`; execute in the verified independent repository from that same session, never switch the production checkout. Read CLEAN_AUDIT_LIFECYCLE.md when relevant; do not repeat accepted tests or historical audits without reason.

For an actual exchange, replace the compact live handover, append one new summarized exchange record under DOCUMENTATION/CONVERSATIONS, commit on develop with expected-head protection and verify remote. Keep the nine-field handover at most 100 words and 2,000 UTF-8 bytes, increment sequence, validate proposed handover; history and long commands separate. No unapproved main merge, production changes, deletion, plotting, or branch/worktree retirement. No raw private evidence. Do not assume execution or publication succeeded without verification.

End every final response with next actor, project, sequence, packet/status and remote publication state, then actual UTC date/time with seconds on the final line. Get time from a real clock; no text after it. No-op responses do not change the remote handover. The user need not paste reports; retrieve them from GitHub.

---

The last line of every ChatGPT and Codex response is exclusively the actual response-completion timestamp in UTC, exactly `YYYY-MM-DD HH:MM:SS UTC` (24-hour clock, seconds, no prefix, bullets, code fences, bold, local time or trailing text). Obtain it after remote verification; Codex uses `date -u '+%Y-%m-%d %H:%M:%S UTC'`; ChatGPT uses an actual clock and converts to UTC. If unavailable, use `Completion time unavailable` alone. This is a display rule: retain existing offset-aware Handoff fields and archive timestamp conventions; do not rewrite history.
