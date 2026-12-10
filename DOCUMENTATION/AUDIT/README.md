# MINGO Computing audit

This directory is the central entry point for the scientific, numerical, architectural and release audit. It is repository documentation, not a production pipeline or a new data directory.

## Start here

| File | Purpose |
| --- | --- |
| [Agent protocol](AGENT_PROTOCOL.md) | Binding common workflow, authorization boundaries and frozen scientific contracts. |
| [Codex guide](CODEX.md) | Short local execution and reporting instructions. |
| [ChatGPT starting message](CHATGPT_START.md) | Copy into a fresh ChatGPT conversation to recover the actual project state. |
| [Active handover](../../CONTINUATION.md) | The sole current READY/EXECUTED/BLOCKED packet. |
| [Evidence and history index](EVIDENCE.md) | Accepted scientific evidence, historical checkpoints, and links to the original reports. |
| [Release checklist](../REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/PREPRODUCTION_RELEASE_CHECKLIST.md) | Current release gates and branch/worktree disposition. |

Root [AGENTS.md](../../AGENTS.md) is a small bootstrap for agent discovery. The current R-004 handover stays at the established root path to avoid breaking an in-flight packet or local Codex reporting. After R-004 is completed, move the single live handover into this directory if desired, update root pointers in one reviewed commit, and keep only a forwarding pointer at the old location. Do not create two writable handovers.

## Documentation policy

Keep durable scientific methods, numerical contracts and component manuals in the existing [REFERENCE tree](../REFERENCE/README.md); link them from this audit index rather than duplicating or moving them without a reference review. Keep measured audit reports and their structured evidence at their original paths; Git preserves old versions and precise source checkpoints. Store important decisions and validated conclusions, not repeated conversations, terminal output, or thousands of lines of obsolete packets. Historical instructions are evidence only, not current permissions. Keep a single active handover short.

Local raw acquisitions, calibration inputs, Parquets, private logs, credentials, stashes and experimental outputs are not automatically safe to commit or erase. Preserve reproducibility evidence and unique work in a verified private archive; do not merge binary diagnostic branches indiscriminately. Source consolidation into main is distinct from live activation and local directory retirement.

## Current release boundary

The immediate release is Stage 1 Step 1, Tasks 0–4, ending at the compact ungated Task 4 fitted primary (36 columns) and separate science sidecar (25 columns by default). Tasks 5–7 and live operational integration are deferred. Consult the current handover for the exact revision and next action, not this stable index.
