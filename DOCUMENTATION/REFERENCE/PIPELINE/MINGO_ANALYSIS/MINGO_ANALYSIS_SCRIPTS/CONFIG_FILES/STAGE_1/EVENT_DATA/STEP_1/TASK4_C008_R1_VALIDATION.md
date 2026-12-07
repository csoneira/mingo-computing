# Task 4 C-008-R1 paired real-acquisition validation

**Status: EXECUTED. Next actor: ChatGPT.** Local Codex ran the committed replay helper and completed the self-trigger population through its documented manual recovery path. No reconstruction source, test, station configuration, or production artifact was modified.

## Revisions and commands

- Audit worktree: `/home/mingo/mingo-task2-contract`; starting HEAD `abadcdcdb035c06d1de72084018aa62b65638865` after fast-forward from `0c87dbf3717e641d695f31946c74eea4a21ac51f`; final documentation commit recorded in the continuation entry.
- Active branch: `fix/task2-calibration-contract`; no substantive code commit was found beyond the packet's candidate `07278ced5edfcd8a1205ea5ddf88bddcdcdff645`.
- `git fetch origin && git merge --ff-only origin/fix/task2-calibration-contract`: exit 0.
- `/home/mingo/mingo-computing/.venv/bin/python -m py_compile DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/run_c008_r1.py`: exit 0 (the chained driver began).
- `/home/mingo/mingo-computing/.venv/bin/python -u DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/run_c008_r1.py`: exit 1 after successful coincidence runs because its self-trigger marker lookup searched only `/home/mingo/c007-self` and raised `RuntimeError: Missing genuine matching C-007 marker under /home/mingo/c007-self/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01`.
- Following C-008-R1's recovery instructions, a matching genuine ready marker was located at `/home/mingo/mingo-c002-normal-current/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_0/OUTPUT_FILES/selftrigger_state_mi0126317171353.json`. Its generation `b1817969cf6548339156ce2435f20e3c` exactly matches Stage 0 provenance in the C-007 self-trigger input. No marker or provenance was fabricated or edited.
- Two remaining actual Task 4 runs were executed using the same preflight, isolated detached worktrees, copied C-007 configuration/input bytes, shared interpreter, single BLAS/OMP thread, and matched marker. Each actual Task 4 command used station `1` and `--input-file` pointing to its absolute copied input. Both exited 0.

The paired checkpoints were baseline `159bb0914134295336416347a4d1fda8941ee6e4` and candidate `07278ced5edfcd8a1205ea5ddf88bddcdcdff645`. Effective Task 4 configuration SHA-256 was `a0c0d62ed50a217f6edd7f9c9b6e8487dc36c7e5d84681c81b255c080872d28b` in all four runs.

## Coincidence population

- Input: `/home/mingo/c007-coin/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_3/OUTPUT_FILES/listed_mi0126317171353.parquet`; 12,137 × 490; SHA-256 `4c3b3ba29c061d56ef8ada976be64c33c247fb57da08af5ace786137531419ad`.
- Input has Stage 0–3 provenance and Task 3 commit `49e1c990bfe7099962d9eeb3d6e0247c3ed0c9b8`.
- Baseline output: `/home/mingo/c008-r1-run-n9ke1i3k/coin-before/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_4/OUTPUT_FILES/fitted_mi0126317171353.parquet`; log `/home/mingo/c008-r1-run-n9ke1i3k/coin-before.log`.
- Candidate output: `/home/mingo/c008-r1-run-n9ke1i3k/coin-after/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_4/OUTPUT_FILES/fitted_mi0126317171353.parquet`; log `/home/mingo/c008-r1-run-n9ke1i3k/coin-after.log`.
- Both commands exited 0. Output tables are exactly equal including values, ordered columns, dtypes, index and attrs after excluding only documented run-specific Task 4 provenance. Shapes are 12,137 × 745. All 8,560 eligible events were attempted, successful, accepted and TimTrack-converged in both. All 3,284 compared stable metadata fields match; maximum absolute numeric difference 0.0.

## Self-trigger population

- Input: `/home/mingo/c007-self/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_3/OUTPUT_FILES/listed_selftrigger_mi0126317171353.parquet`; 54,347 × 406. Input SHA-256 and provenance are in the evidence JSON.
- Marker: `/home/mingo/mingo-c002-normal-current/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_0/OUTPUT_FILES/selftrigger_state_mi0126317171353.json`, ready state and exact Stage 0 generation as above.
- Baseline output: `/home/mingo/c008-r1-run-n9ke1i3k/self-before/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_4/OUTPUT_FILES/fitted_selftrigger_mi0126317171353.parquet`; log `/home/mingo/c008-r1-run-n9ke1i3k/self-before.log`.
- Candidate output: `/home/mingo/c008-r1-run-n9ke1i3k/self-after/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_4/OUTPUT_FILES/fitted_selftrigger_mi0126317171353.parquet`; log `/home/mingo/c008-r1-run-n9ke1i3k/self-after.log`.
- Both commands exited 0. Output tables are exactly equal including values, ordered columns, dtypes, index and stable attrs. Shapes are 54,347 × 661. All 774 eligible events were attempted, successful, accepted and TimTrack-converged in both. All 3,234 compared stable metadata fields match; maximum absolute numeric difference 0.0.

## Evidence and limits

Full machine-readable results, input provenance, hashes, commands, exit codes, stage-4 provenance, event lifecycle counts and metadata comparisons: `/home/mingo/c008-r1-run-n9ke1i3k/evidence.json`. The helper's initial incomplete evidence has been augmented with the independently completed self-trigger result; `/home/mingo/c008-r1-run-n9ke1i3k/self-evidence.json` retains the self-population record separately. Scratch worktrees, outputs and logs remain intact for review.

No numerical discrepancy was observed in these paired Task 4 reconstructions. This validates the two recorded MINGO01 acquisitions and effective configuration only. LOO counts were not exposed under the helper's selected `tim_ext_res_` column prefix (both reported empty); this is a limitation of the summary field selection, not evidence that no LOO values exist. The initial helper failure was a marker search-path assumption; the exact-generation marker recovery enabled the authorized replay without changing the code or bypassing the guard. Prior reported compilation, focused tests and CI were not rerun.
