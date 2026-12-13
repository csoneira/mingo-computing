# H001 CAEN station migration preflight exchange

- Recorded: 2026-12-13T21:40:26.113246+02:00
- Agent: Codex
- Branch: `integration/step1-canonical`
- Starting and exact validated revision: `d000ecb45b22fbe1b4ced78a3424560a42e7f448`
- Packet: H001, blocked at real station prerequisites

The user said “continue”. I safely synchronized the independent checkout, read the current H001 packet, verified exact Git renames/modes, shell/cron syntax and Python AST, ran the focused station-sync exclusion regression (1 passed), and checked both exact-source CI workflows (successful). A single strict read-only SSH attempt per station reached mingo01, mingo02 and mingo04; mingo03 was unreachable. Only mingo01 has an installed CAEN controller/config and enabled monitor cron. Its installed controller hash differs from the reviewed moved source. The scheduled central production sync still serves an older source tree without the new CAEN subtree and uses `rsync --delete`; it would conflict with a staged path. Stations 2 and 4 have no observed CAEN installation. No station transfer, cron edit, controller execution, hardware command, broad sync, production checkout modification or main merge occurred. I recorded per-station evidence and both independent blockers in `DOCUMENTATION/AUDIT/CONTINUATION.md`. Next actor: ChatGPT to review the controller difference and source ownership/rollback prerequisites before a new packet. No READY packet remains.
