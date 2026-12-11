# Correct post-merge handover discovery

## Metadata
- Recorded: 2026-12-11T20:11:44+02:00 (Europe/Bucharest)
- Agent: ChatGPT
- Branch: main and fully merged maintenance/local-workspace-consolidation
- Starting main: d88759a3a989ebdf97cb60af6d7638057e93176e
- Starting maintenance: b98380187f1585f283c4f999e42ecbf6d88b8b07
- Packet: L006

## User prompt
Reported Codex saying no READY packet exists despite the final retirement dispatch.

## Agent response
Confirmed the mismatch: L006 READY is on main, while maintenance branch still carries the obsolete no-READY handover. Codex fetched only its maintenance branch and correctly did not execute stale instructions. ChatGPT's dispatch was not visible from that checkout. Fixed the permanent bootstrap in AGENTS.md, AGENT_PROTOCOL.md and CODEX.md; corrected L006 to use the exact verified live maintenance SHA for its deletion lease, allowing the bootstrap fast-forward. Publish documentation-only main commit and fast-forward the fully merged maintenance ref to that identical commit, with expected-head protection. No new unique topic history, no tests, no production changes.

## Decisions and authorizations
Existing user authorization for safe retirement applies. No forced updates, unrelated ref changes or scientific/data deletion. Preserve any unique local commits. Main handover takes precedence for retirement only when topic is already merged. Continue remains the sole user instruction.

## Implementation and verification
Initial main and maintenance heads and their handovers verified. Codex's reported no-op execution was appropriate for the old branch; this entry records the reported outcome without claiming direct host access. Final dispatch requires verified clean independent checkout, exact ancestry and compare-delete lease.

## Problems and limitations
Connector cannot directly delete branch references or change local checkout. Actual retirement still requires Codex. No further historical audit or scientific validation necessary.

## Next action
Codex: continue once, execute L006 from synchronized handover, leave only main, publish final report and stop.
