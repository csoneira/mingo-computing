# Shared ChatGPT–Codex collaboration standard

**Protocol version 2.0.1 (2026-12-15).** Independent of model, repository and scientific domain. Copy the common kit unchanged; customize only the project adapter and live files. Developed by combining the MINGO Computing, RPC-EQS and RPC Avalanche Physics workflows.

**MINGO-specific override:** the MINGO [adapter](PROJECT.md) explicitly supersedes the three-branch defaults below after the user-approved single-main migration. Other projects retain their own adopted authority. Do not copy the MINGO adapter as a common rule.

## Common architecture

Three permanent branches: **develop** (development and sole coordination authority), **test** (frozen reviewed candidate), **main** (accepted releases). Scientific source changes belong in develop; use reviewed PRs for promotion. Main release/tag/deployment requires user authorization. Coordination-only commits never move a frozen candidate. Existing branch protection and scientific contracts remain binding.

Root AGENTS.md is the bootstrap. Root CONTINUATION.md is the single live handover or an explicit pointer to it, never a competing handover. The shared directory DOCUMENTATION/COLLABORATION contains this versioned common kit, PROJECT.md adapter, templates, checker and master prompt. The adapter names actual project paths: authoritative branch, handover, packets, logs, workspace, evidence, environment, scientific/production constraints and test/release policy. Physical paths may differ; roles, schema, ownership, publication and footer are identical. No cross-repository runtime dependency: copy a pinned version, do not fetch changing common instructions each turn.

## Roles and economy

ChatGPT leads scientific/technical judgment, design, code/tests, remote CI review, evidence acceptance and authorized promotions. Codex uses the least expensive reliable user-selected model and reasoning setting, executes prepared commands, collects results and reports; no autonomous redesign or source repair. Model selection is a client/runtime setting, not a Markdown capability. Prefer committed reusable executable drivers over locally invented scripts. Reuse accepted exact-source CI/evidence. One objective, one focused invocation and at most one existing-data smoke check where necessary. Target three minutes agent work, review/stop by five. Measure command runtime separately from agent overhead/approval waits; unknown is unknown. A packet may explicitly permit one bounded mechanical scratch launcher/reporting correction and retry, never scientific changes or silent weakened criteria. Long jobs need finite workload, resource bounds, cooperative lock, durable log and PID/start identity; never terminate a writer merely to meet an agent budget. A RUNNING update allows a later user-requested check, not a new job.

## Dispatch and compact state

After initial repository identification the user only types **continue** in either interface. Both agents pin fetched remote develop, read its concise AGENTS/bootstrap, adapter and CONTINUATION from the same commit, then only the linked active packet or result. Read the full shared core when initially adopting or its version changes, and targeted references as needed. Do not routinely load old reports or entire repositories. The live handover is replaced, never appended: maximum **100 whitespace-separated words AND 2,000 UTF-8 bytes**, including metadata. Store long commands, quantitative findings and evidence in separate packet/report files. The [template](CONTINUATION.template.md) defines exactly nine ordered fields, with Sequence increasing by one per verified handoff, Status, Owner (dispatch authority), Packet, Base (reviewed remote parent SHA, not self-referential new commit), Evidence, Summary, Next (one action), and Handoff (actual ISO time and author/recipient). Packet and Evidence are single relative Markdown file links, resolved relative to the live handover location; IDLE uses Packet: NONE. Exact tested source/candidate SHA belongs in the packet/result. Sequence begins at 1 on explicit protocol migration. Never reset it afterwards.

| Status | Publishing agent | Owner (next actor) |
|---|---|---|
| READY | CHATGPT | CODEX |
| RUNNING | CODEX | CODEX (same job only) |
| EXECUTED / PARTIAL / BLOCKED / INTERRUPTED | CODEX | CHATGPT |
| SUPERSEDED | CHATGPT | CHATGPT (replacement review only) |
| IDLE | CHATGPT | USER |

A wrong-owner or idle continuation is read-only: report actual owner and state, no new handoff or commit. READY is authorization, not a distributed lock: human alternation and one worker per project are required. No overlapping sessions even of the same role. While Codex owns an active packet, ChatGPT is read-only unless the user explicitly pauses coordination and confirms no worker/writer is active; then a documentation migration can preserve the task without changing its scientific scope. Do not invent further work when IDLE. Automated concurrency requires a separate atomic claim/lease design; expected-head publication alone does not prevent duplicate execution.

## Safe publication

Replace handover, append one unique compact exchange record and any explicitly authorized packet/report/source changes in one expected-parent, nonforced commit. Verify permitted paths, previous owner and sequence, target branch, and new remote head and actual handover content. Use [check_handoff.py](check_handoff.py) to validate the proposed handover before publishing, including previous sequence and expected parent and relative links in the proposed Git tree; ChatGPT using a remote API may perform equivalent checks against its proposed tree. Reports name exact executed source/environment, command/exit, quantitative results, failures, actual timing, output identity/location and limitations. Preserve raw/private evidence outside Git, including failed attempts. Do not copy secrets, hidden reasoning or raw sensitive inputs. No force/reset/clean/rebase, unapproved production mutations, new releases or loss of local work. Frozen candidates can report via a documentation-only child of develop using a temporary Git index or integration; follow adapter. Always attempt publication of partial/blocked outcomes if safe, but do not transfer ownership while a writer remains active. Failed publication: preserve report and commit identity, state NOT published and request remote verification/recovery; never rerun completed computation just to publish. Do not send another agent into stale READY instructions. Substantive exchanges are individually archived with actual timestamps. Pure no-ops do not write; defer any necessary interaction record during another worker's ownership.

## Identical final response footer

Every repository-related final response ends with these **two lines**, no text after the time. Substitute real values; bold formatting optional.

```text
Next actor: Codex | MINGO Computing | Handoff #17 | P042 READY | Remote handoff verified: <short SHA>
2026-12-15 10:45:34 UTC
```

Project name, sequence, packet, status and verified short commit identify the actual remote handoff. The final time is **actual response-completion clock time**, not copied from an older handover, in UTC with seconds. Record Handoff ISO time before commit; retain the actual verified handover commit metadata as a stable identity/time reference. Do not equate any of these with exact network publication latency. For no-op, use the same remote sequence/packet/SHA and replace the publication phrase with "No new handoff; remote: <SHA>"; the final observation time is fresh. For failed/unverified publication use "Next actor: Verify remote" and "Handoff NOT published" or "Remote unverified"; identify known last remote state, do not invent SHA/time/owner. If the clock is unavailable say "Completion time unavailable". Actual remote owner, sequence and verified commit override wall clocks and stale screens. No text follows the time line.

The last line of every ChatGPT and Codex response is exclusively the actual response-completion timestamp in UTC, exactly `YYYY-MM-DD HH:MM:SS UTC` (24-hour clock, seconds, no prefix, bullets, code fences, bold, local time or trailing text). Obtain it after remote verification; Codex uses `date -u '+%Y-%m-%d %H:%M:%S UTC'`; ChatGPT uses an actual clock and converts to UTC. If unavailable, use `Completion time unavailable` alone. This is a display rule: retain existing offset-aware Handoff fields and archive timestamp conventions; do not rewrite history.

## Adoption

Copy the common files in this directory byte-for-byte from a reviewed pinned source revision, except PROJECT.md (local adapter). Adapt root AGENTS and existing startup/coordination guides to the same authority and schema; preserve scientific/operational contracts and all historical logs. Use the same develop control branch after an explicit safe migration; if previously main, carry the exact active packet/report into develop without changing scientific content or merging unrelated source into main. Verify no active worker and stop if remote head moves; never expose two active authorities. Preserve legacy handover as historical/pointer and update both bootstraps together. Initialize sequence 1 on migration (or continue an existing v2 sequence); validate proposed handover; verify remote. A harmless dry run should cover successful and blocked report transport, wrong-owner no-op and unchanged candidate/workspace. Adoption is not a release or permission to run science. See [master prompt](MASTER_PROMPT.md), [adoption instructions](ADOPT.md) and [packet template](EXECUTION_PACKET.template.md). Future changes to the common core require a versioned revision and deliberate migration in each repository, not a silently changing central dependency.
