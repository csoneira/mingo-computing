# Reusable ChatGPT + Codex collaboration protocol

Version 1.0, adopted 2026-12-15. Repository-based, sequential collaboration for research and software development. Adapt the repository-specific paths, constraints and authorization rules; do not copy another project's scientific instructions, credentials or data. No particular model or subscription is required.

## Roles and cost

ChatGPT is the reasoning and development agent: understand the user's intent, inspect actual source/results, design and implement changes/tests, review scientific validity and prepare exact local commands. Codex is the economical execution agent: synchronize the authorized revision, execute bounded commands, preserve evidence and report actual observations. Choose the lowest-cost reliable Codex model/effort available; the user controls that choice. Escalate only if execution capability is insufficient. Neither agent changes model settings or assumes pricing. Avoid asking Codex to rediscover context or design algorithms. Reuse tested scripts, exact-version CI evidence and existing data. Prefer a runnable committed test over a large handwritten local harness. For mechanical scratch errors, permit a specifically bounded correction/retry in the packet, never silent relaxation of a scientific test.

## One word, one shared state

The user can say **continue** in either interface once the agent knows the repository. Both agents first read the latest remote control branch's AGENTS.md, common protocol and single CONTINUATION.md. Do not rely on local branch instructions, old conversation memory or historical packets. Configure the control branch explicitly in AGENTS.md. A new conversation needs the repository URL once, not a pasted transcript.

The live handover begins with `Packet: ... | Status: ... | Published by: ... | Next: ...` and ends with `Handoff time: <ISO 8601 timestamp with UTC offset>`. Use exact source/base revisions, one objective, explicit inputs/commands/output paths, acceptance and stop conditions, and links to previous evidence. Target 200–500 words; **under 800 words**. Move long commands/scripts and detailed results to referenced committed files or authorized private evidence. Never append an accumulating history. The next actor is a dispatch field, not an instruction to both agents.

| State | Next actor | Allowed action |
|---|---|---|
| READY | Codex | Execute the one authorized packet. |
| EXECUTED / BLOCKED / INTERRUPTED | ChatGPT | Review evidence; correct or prepare the next packet. |
| RUNNING | Codex | Check the same durable job once when requested; never start another. |
| IDLE | User | No pending action; await user direction. |
| SUPERSEDED | ChatGPT | Review replacement authority; never execute the superseded packet. |

If the user addresses the wrong agent, report the verified current next actor, packet and status, then stop. No unnecessary commit or new handoff for a no-op. No claim of background progress without a real authorized process. A user can explicitly redirect the project; preserve active work and coordinate ownership first.

## Publication and concurrency

One writer at a time. Both agents publish to the control branch: replace CONTINUATION.md and append a separate small exchange record with actual time, source revision, commands/results or changes, failures, limits, and next actor. Preserve detailed logs privately. Publish once using the expected remote parent and non-forced update; verify the new remote head. Do not overwrite another agent's result. A frozen test checkout can publish a documentation-only child commit via integration or isolated Git index without switching branches. Use repository-specific procedure. A failed publication is not a successful handoff: preserve the report/commit locally, show a short blocker, do not repeat the computation. Read remote state again before any retry authorized by the user. No credentials or raw sensitive inputs in reports.

Each packet has one bounded objective; default agent-work target 3 minutes, review/stop by 5. Separate command runtime from agent overhead. A long job needs explicit workload bound, durable log, cooperative lock and identity; do not terminate a writer merely to meet an agent budget. If still running, publish RUNNING and stop; only a later requested check can finalize. No unapproved irreversible operations, production changes, release, destructive Git commands or concurrent writers.

## Visible response convention

At the end of **every** final response, including blockers and wrong-agent/no-op responses, put the next actor, packet/status, and whether a new remote handoff was verified, followed by the actual current date and time as the final line. Example:

```text
Next actor: Codex | P042 READY | Remote handoff verified: <short SHA>
2026-12-15 12:45:34 (Europe/Bucharest, UTC+02:00)
```

This example is illustrative, never reuse its time. Both agents use the same configured timezone (MINGO: Europe/Bucharest); obtain real clock time, including seconds and UTC offset. Record the handoff's actual preparation time immediately before commit, and the final response time after verifying publication. If the clock is unavailable say so, never invent a timestamp. Timestamps help the user choose a screen; the latest verified remote commit and next-actor field, not wall-clock order, determine authority. A newer no-op response must say "No new handoff". On publication failure say "Handoff NOT published" and identify the recovery owner. No text after the time line.

## Adoption by other repositories

Copy this directory into the destination repository (keep this README as the portable core). Adapt [AGENTS.template.md](AGENTS.template.md) into root AGENTS.md and [CONTINUATION.template.md](CONTINUATION.template.md) into the one live handover. Add a short project-specific protocol defining branches, allowed actions, test commands, workspace, data/privacy constraints, and report-only Git procedure. Initialize IDLE or one genuine READY packet, commit, and give both agents the repository URL. Ask them to follow the same core; subsequent prompts can be just "continue". Review the destination's permissions and model choice; no access, data, release or authority transfers automatically. Use the existing repository's license and access controls. This directory contains no live project state or private paths.
