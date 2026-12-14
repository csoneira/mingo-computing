# P014 production installation execution

- Timestamp: 2026-12-14T13:34:30+02:00 (Europe/Bucharest)
- Agent: Codex
- Branch: `main`
- Starting revision: `56de2e938c7caa3a03f89868ebc9e14b321f6f82`
- Packet: P014

## User request

Execute P014 from latest remote main. P013 was accepted and must not be repeated. The user accepts analysis/simulation downtime and explicitly authorized stopping dispatchers, draining active writers, physically installing canonical main in `/home/mingo/mingo-computing`, and publishing the actual execution result. Do not start the legacy compatibility runtime or roll back because simulation is not ready. The user confirmed the other Codex session at `pts/4` was idle.

## Execution result

Fetched and verified remote main at `56de2e938c7caa3a03f89868ebc9e14b321f6f82`. Held all repository cron entries, stopped only four identity-verified guide launcher shells (PIDs 1850920, 1864141, 1864144, 1864159), let active writer descendants finish, then terminated those shells with targeted TERM/CONT. Confirmed no affected writer, simulation process, dispatcher or lock owner remained before switching source. Did not signal data writers, DAQ, hardware or remote acquisition processes.

Reconciled the known four tracked CAEN path changes against private verified copies and privately preserved the known untracked CAEN controller. Production fast-forwarded from detached `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4` to `56de2e938c7caa3a03f89868ebc9e14b321f6f82`. Production is clean on `main`; canonical guide, ingester and Tasks 0–4 blobs/modes match the accepted release. The Step 1 config matches the new main blob and differs from the old revision as expected. P013 stashes and data/config/lock inodes remain preserved. Seven CLI checks reuse accepted matching P010R evidence; tests were not repeated.

Installed only the independent schedule: 17 repository jobs active, 33 held; exact installed SHA-256 `e5bfbe3221d1bfa8776a1d41472c32ad41e1a80ccdca5872d4e3ce7e078bcfaa`. No legacy compatibility runtime or reconstruction dispatcher was enabled. At 11:30, Station 1 and Station 3 `bring_data_and_config_files` logs advanced, as did Station 3 independent Stage 1 log retrieval. `/home/data` had 212,556,410,880 bytes available at final check. No queue promotion, data deletion or simulation-owner creation occurred. Simulation and Task7 readiness are outstanding; they were not treated as a reason to roll back canonical main.

Private raw operational evidence remains outside Git under `/home/mingo/mingo-workspace/development/scratch/P014/private`. No tests were run. The report-only handover and this exchange record are the only repository changes in this exchange. Next actor: ChatGPT to review remaining source/Step 2 readiness and issue a new operational packet before any analysis/simulation restart.
