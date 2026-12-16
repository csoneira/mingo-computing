# MINGO collaboration protocol

**MINGO control branch: remote `main`, exclusively.** Always obtain current instructions and handover from `origin/main`, never from an installed or stale checkout. On the central host fetch `refs/heads/main:refs/remotes/origin/main` nonforced using the existing independent checkout and read pinned files with `git show origin/main:AGENTS.md` and the linked paths. This overrides the shared kit's three-branch defaults. `develop` and `test` are retired; do not recreate or fetch them for routine work.

The [portable kit](../COLLABORATION/README.md) supplies roles, compact nine-field schema, ownership, append-only evidence and expected-parent publication. The [MINGO adapter](../COLLABORATION/PROJECT.md) overrides its branch defaults. Read actual remote main head, AGENTS, adapter, handover, linked packet/result. READY → Codex; EXECUTED/PARTIAL/BLOCKED/INTERRUPTED/SUPERSEDED → ChatGPT; RUNNING → Codex status of same job only; IDLE → user. Wrong actor no-op read-only. Preserve sequence and history. No concurrent writers.

## Normal workflow

Diagnose actual operational evidence (existing Error Finder consolidated reports first, targeted log context only); ChatGPT implements focused code/tests and classifies version impact; Codex validates exact main SHA in existing independent checkout with permanent P022 interpreter and isolated scratch; report and review; controlled deployment only if authorized. Small source fixes can go directly on remote main, larger changes may use temporary branches without independent running environments. No automatic sync of operational checkout. One objective, one focused invocation, at most one targeted smoke check; reuse accepted evidence. Agent effort target 3 minutes, review/stop by 5; do not interrupt scientific writers. Preserve local work and existing data. For operational incident inspection use actual installed revision and logs, not validation checkout paths. [Workflow](DEVELOPMENT_WORKFLOW.md) and [versioning](../../VERSIONING.md) govern acceptance.

## Codex execution and report

Use the existing independent checkout /home/mingo/mingo-workspace/development/repository for validation, not a second operational installation. Fetch main nonforced, verify exact packet revision and clean workspace before switching/fast-forwarding only if authorized. Preserve divergent branches, stashes, untracked work; stop on conflicts. Do not run live jobs or modify production files without explicit operational packet. Report tested SHA, command/exit, numerical results, elapsed, blockers, limitations and state changes. No independent redesign or weakened tests; one explicitly allowed mechanical retry only.

After actual execution, use:
```bash
python -B DOCUMENTATION/AUDIT/tools/publish_codex_report.py --base "$base" --status EXECUTED --report "$run/report.md"
```
Report-only temporary index, expected main parent, exact two paths (live handover and new exchange), validate sequence/links and push once without force. No dependency on develop/test; their integrated histories remain reachable from main. Use EXECUTED/PARTIAL/BLOCKED/INTERRUPTED honestly. For long authorized jobs RUNNING identifies same PID/start/log; don't launch another job. On failed publication preserve evidence, report short blocker and verify remote, never rerun just to publish. No stale handovers.

## Scientific and operational contracts

Essential Tasks0–4 universal DAT reconstruction, accepted masks, geometry, calibration provenance, eight products/group barrier. QA observational; Step 2 reads completed products, study gating independent. Preserve units, interfaces, scientific history and raw inputs. No automatic data deletion, legacy restart, QAR, branch retirement, live update or plotting. One operational configuration and products root; migration preserves old paths until verified. No uncontrolled edits during active processing.

## Exchange record

One new Markdown exchange in DOCUMENTATION/CONVERSATIONS per substantive handoff, actual Bucharest timestamp, exact tested and published SHAs, user request, decisions, tests, limitations, SemVer impact and next actor. No raw secrets/private inputs. Compact nine ordered fields, 100 words/2000 bytes, sequence increment and expected head; never append historical packets to handover. Report-only commits need no version bump. Historical refs are evidence, not execution authority.

Every final repository-related response ends with next actor / project / sequence / packet / status / verified remote publication state, then actual completion time with seconds in Europe/Bucharest and UTC offset, per the user's explicit preference. No text after the time. Use an actual clock after verification; never copy a previous timestamp.
