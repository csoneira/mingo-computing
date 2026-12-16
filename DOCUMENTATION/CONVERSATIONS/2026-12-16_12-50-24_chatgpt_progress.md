# Progress metadata redesign / P062

2026-12-16T12:50:24+02:00; ChatGPT; parent b97edced363b02f4e573b96f6c4177548e3fcae1.

User confirmed Codex had not launched P061 and requested implementation of [0,1] completion progress without a separate execution_status column. This explicitly supersedes P061; no parallel worker was reported. Preserve previous P061 packet and evidence.

One shared durable append helper, optional checkpoint callback in Tasks 0–4, guide writes start and validated completion only. No new -1 writes; historical -1 readable. CSV columns unchanged. Task 2 includes calibration milestones; joined progress shared. Dashboard latest rows and progress bars, incomplete-age warning rather than claimed failure, cache-age warning, automatic Overview polling only. Existing timeline reader accepts both historical CSV schemas and fractional values. Scientific algorithms, calibration thresholds, publication barrier and deferral policy unchanged.

New qualification P062 replays the two private fixed-hash physical inputs to prove incremental progress and retained failed checkpoint; focused regressions include the dashboard. No local execution yet. Browser/live state and storage isolation remain pending; exploratory time cutoffs are display-only, not proof of failure. Patch preparation stopped before writing twice due to source anchor mismatches.
