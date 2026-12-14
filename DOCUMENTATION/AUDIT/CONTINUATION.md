# Current handover

**P018 READY — qualify one direct station DAT source, read-only.** Authorized development topic: `fix/step1-operational-validation`; base main a8b792a79dfcc56e63bebb4030127a2102d893b7. Fetch main and this exact topic explicitly, then read the topic handover. No merge or deployment. P017 accepted: rows 0/1 recovered, one simulated acquisition (50,000 events) reconstructed, pending 19, no native batch or incomplete transaction. All three CI passed at P017 main. Production last reported clean at 4663655, 17 active/33 held. [P017 record](https://github.com/csoneira/mingo-computing/blob/a8b792a79dfcc56e63bebb4030127a2102d893b7/DOCUMENTATION/AUDIT/CONTINUATION.md).

Current goal: operational Tasks 0–4; no Task 5–7 work. Topic adds independent diagnostics selectors and an inactive split cron template; Its original CI passed. An isolated Digital Twin planning prototype and tests are also on this topic; not connected to production. No local plot or test run requested in this packet.

## Codex: one bounded check of the NEW_FILES producer

Target 3 minutes, review/stop by 5. No scientific computation, production change, source install, queue move, process signal, schedule change or plot. Preserve all data. Do not repeat P017.

1. Fetch exact refs/heads/main and refs/heads/fix/step1-operational-validation into corresponding remote-tracking refs; check independent checkout clean and no unique/divergent work before switching to the explicitly authorized topic. If not clean, return status; no reset. Production is read-only.
2. Station 1 only: inspect actual retrieval log and the station's published DAT path via bounded read-only checks. Identify one recent existing DAT in local STAGE_0_TO_1 and its corresponding upstream producer evidence. Determine whether the writer supplies a positive close/atomic publication acknowledgement (or an already closed, immutable source archive) and whether rsync completed successfully for that basename. File age, stable size, mere existence and retrieval CSV membership alone are not closure proof. No remote broad scans, no waiting for unavailable network. Record exact station path/producer evidence or the precise missing prerequisite. Verify the actual run-configuration CSV path and whether the same acquisition already has a legacy or canonical reconstructed product, using known basename paths only. No attempt to migrate it.
3. Return a compact report with candidate basename, closure/transfer evidence, history/configuration status, next actionable blocker and elapsed time. If clean/synchronized, commit report-only update of this handover and one exchange log to topic, verify remote; otherwise report in chat. Stop. No source fixes.

Next ChatGPT: use this evidence to prepare one safe producer handoff or simplify closure interface; separately validate existing Station 0 plots/QAR and fresh simulation. Do not reopen mesh repair or rewrite reconstruction.
