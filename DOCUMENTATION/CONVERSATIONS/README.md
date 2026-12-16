# Conversation history

Append-only summarized MINGO project exchanges from ChatGPT and Codex, one Markdown file per substantive user/agent exchange (no pure wrong-agent/no-op writes). See [binding protocol](../AUDIT/AGENT_PROTOCOL.md). Filenames use Europe/Bucharest recording time, YYYY-MM-DD_HH-MM-SS_<agent>_<subject>.md. ISO timestamp with offset inside; retrospective entries explicitly labeled. Earlier conversations before logging began are not a complete transcript; immutable audit history remains available in Git. These summaries are not execution authority. No secret/private raw data or hidden reasoning. Do not overwrite or combine records; sort by filename to browse.

For each exchange, record the starting SHA, branch, packet/status, requested objective, actual changes or commands, exact validation evidence, unresolved limitations and next actor. A validation result must identify the frozen test revision; record it on develop rather than mutate the candidate. Record the portable next-actor/status convention and actual ISO timestamp. Keep records short; do not copy the live handover or full transcripts.

From P024 onward both agents publish their compact outcome via the live handover and a new exchange record on develop. Detailed local evidence stays private. See the report-only procedure in the binding protocol; routine user copying of reports is no longer required.

The final visible response ends with the next actor, project, sequence, packet/status, publication state and actual Europe/Bucharest time on the final line. See [portable core and copyable templates](../COLLABORATION/README.md). A no-op has no new handoff or exchange commit.
