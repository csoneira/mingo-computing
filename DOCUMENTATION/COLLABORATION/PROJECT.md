# MINGO Computing — project adapter

- Project number: 1. Repository: csoneira/mingo-computing.
- Protocol: 2.0.1; control branch: develop; validation: test; release: main.
- Root bootstrap: AGENTS.md; root CONTINUATION.md is a pointer.
- Sole live handover: DOCUMENTATION/AUDIT/CONTINUATION.md.
- Packets: DOCUMENTATION/AUDIT/packets/; exchange records: DOCUMENTATION/CONVERSATIONS/.
- Start: DOCUMENTATION/AUDIT/CHATGPT_START.md; executor guide: DOCUMENTATION/AUDIT/CODEX.md.
- Project rules and report-only Git procedure: DOCUMENTATION/AUDIT/AGENT_PROTOCOL.md; lifecycle: DOCUMENTATION/AUDIT/CLEAN_AUDIT_LIFECYCLE.md; release: DOCUMENTATION/AUDIT/DEVELOPMENT_WORKFLOW.md.
- Codex entry point: `~/mingo-computing` (principal/production checkout); use explicit working directory commands in the same session for the independent execution checkout. Do not modify the principal checkout or activate jobs.
- Independent checkout: /home/mingo/mingo-workspace/development/repository; permanent P022 venv under development/environment/venv; scratch/evidence under development/ and archive per lifecycle. Production separate and read-only only if specifically authorized.
- Handoff/archive timezone: Europe/Bucharest; final response timestamp: UTC. Scientific contracts: preserve DAT 71-column format, physical hash and CSV history, Essential Tasks0–4, immutable input/evidence; no automatic production changes or plots without request.
- Validator: DOCUMENTATION/COLLABORATION/check_handoff.py; exact nine fields, 100 words/2000 bytes, increment on each actual handoff. Run with explicit handover path and proposed tree where report-only. No second active handover.

The last line of every ChatGPT and Codex response is exclusively the actual response-completion timestamp in UTC, exactly `YYYY-MM-DD HH:MM:SS UTC` (24-hour clock, seconds, no prefix, bullets, code fences, bold, local time or trailing text). Obtain it after remote verification; Codex uses `date -u '+%Y-%m-%d %H:%M:%S UTC'`; ChatGPT uses an actual clock and converts to UTC. If unavailable, use `Completion time unavailable` alone. This is a display rule: retain existing offset-aware Handoff fields and archive timestamp conventions; do not rewrite history.
