# MINGO current handover

**2026-12-11 — Codex. C006 EXECUTED: atomically retired the 31 verified historical remote branches. Remote retains main and rewrite/step1-essential; all 31 archival tags and all local preservation state remain intact. Next actor CHATGPT for C006 review and C007 preparation. QA deferred; production untouched.**

Read [AGENT_PROTOCOL.md](AGENT_PROTOCOL.md). Active rewrite/step1-essential; R005 handover e465d68a2c1f989ecefdf54ee7be9a518187417d. Remote main e8107e4bc7aeed8aad0a4d909327eba3d03e50b2, maintenance CI passed, PR5 open unchanged c44b8cee314b2a20190a1332365e27cda946ad21. No rewrite CI. Scope Step1 Tasks0–4, 36-column fitted +25 science, R004 accepted; prior results [evidence index](EVIDENCE.md). No Step2, plots, production changes, deletion or main merge. Emergency cleanup final state unknown, separate user process; no production access except stat device of /home/data for isolation. Preserve all history.

## R005 review and actual corrections

48 static local runtime dependencies:43 additions,1 modified config_loader.py,4 unchanged. Full 415-record comparison and exact paths [manifest](STEP1_RELEASE_MANIFEST.md). Reviewed main/rewrite config_loader.py: only added branch handles references from STEP_2 to STEP_1; main loader is identical on the selected Step1 config path. Keep main version, no duplicate loader. All installed legacy scripts, configs, cron, setup, shared helpers, QA, monitoring, simulation and downstream stay at main byte-for-byte. Avoid full rewrite merge. Source release is additive, not operational replacement.

Implementation checkpoint 5b93ec7ace1a5772f3a11eb1bf34036fa50a0517: seven default path changes (guide, geometry, five task scripts), two test fixture default path adjustments. Isolate essential default config under SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/ESSENTIAL with 15 copied blobs byte-identical to reviewed rewrite (TASK_1 parameters needed by Task2 CSV refs; optional plot CSV absent). Preserve old config paths on main, no new numerical settings. Extract compact read-only validator into essential_fitted_validation.py with exact existing _align_acquisition and validate_row_fitted bodies; old essential_fitted_lake re-exports for historical compatibility. Candidate does NOT include legacy 276-column publication machinery. No Task0–4 numerical kernel change. Existing ancillary scripts retained but no plots run. New defaults/extraction not yet locally tested.

## R006 — BLOCKED: main-based additive candidate validation

Executed after user resumed the READY packet. Work remained in `/home/mingo/mingo-step1-essential`; no source/test edits, production checkout changes, main merge, or candidate remote push. Starting/final rewrite source HEAD: `559982b21622dc54083bb14e236b1e59bfe8806c`; origin/rewrite agrees and the rewrite worktree is clean/restored. `origin/main` remained `e8107e4bc7aeed8aad0a4d909327eba3d03e50b2`; implementation checkpoint `5b93ec7ace1a5772f3a11eb1bf34036fa50a0517` is an ancestor. Candidate local branch `release/step1-preproduction` remains at `7a3d19492d94a18238878229aa3821c74b1e6abe` (tree `bc3eaa5ad1b3c34599e4059e72c73b6d70129511`, parent main); no remote candidate ref exists.

Candidate assembly used the selection JSON exactly: 58 source, 16 configuration, 21 test, and 27 documentation paths. Private-index delta against main: 120 additions, 2 documentation modifications, zero deletions/renames; no unselected paths. All 15 numerical/default config copies matched the corresponding checkpoint blobs byte-for-byte. The first index attempt failed because the private index had not been seeded with `git read-tree <base>`; it produced no candidate commit. The retry used a fresh private index and passed the exact-delta checks. Private assembly/evidence files are under `/home/mingo/r006-step1-release-20261210/retry-1/`.

Plot inspection found four renderer tests in selected `SUPPORT/SHARED_CODE/tests/test_reconstruction_activity.py`; they were excluded by pytest `-k` (no test files were changed). One initial pytest attempt ran from the wrong inherited working directory (`/home/mingo/mingo-computing`), collected zero and exited 4 with “file or directory not found”; it did not switch or modify that checkout. The bounded invocation was then run from the isolated candidate worktree using `/home/mingo/mingo-computing/.venv/bin/python`, `TMPDIR=/home/mingo`, single BLAS/OMP threads, timeout 60 seconds. Result: 220 collected, 4 renderer tests deselected, 216 selected, two collection errors, exit 2 in 2.585 s. Both errors trace to `empty_acquisition.py` importing absent `SUPPORT/SHARED_CODE/task2_calibration_metadata.py`; the import failure occurs while collecting `test_essential_task3_boundary.py` and cascades into `test_essential_task4.py`. That module is not in the authorized source selection. No tests completed; this is a demonstrated dependency-closure blocker, not a numerical result.

The candidate was restored to `rewrite/step1-essential` in the shell EXIT trap. No expansion or repair was performed. Candidate validation logs/status: `/home/mingo/r006-step1-release-20261210/retry-1/pytest.log` (wrong-directory attempt), `pytest-corrected.log`, and `pytest-corrected.status`; candidate metadata: `candidate.txt`, `candidate.tree`, `selection_counts.txt`. No reconstruction or plots were run. Commit only this handover on rewrite, push rewrite once, verify local/remote HEAD and clean worktree. Next responsible agent: CHATGPT to decide whether to update the selected dependency closure and issue a replacement packet. Do not push the blocked candidate, run Tasks 3–4 against real acquisitions, or merge/install it. All excluded rewrite/PR5 history remains preserved.

## R006R — BLOCKED: revised additive candidate test failures

Executed after user resumed the corrected READY packet. Worktree `/home/mingo/mingo-step1-essential`; starting and final rewrite source HEAD `05e4ed966c70fae52de2dc1726fac64709ab64d0`, local and origin agree, clean and restored. Main remained `e8107e4bc7aeed8aad0a4d909327eba3d03e50b2`; code checkpoint `5b93ec7ace1a5772f3a11eb1bf34036fa50a0517` is an ancestor. No production checkout changes, source edits, test edits, real-data run, plot, or main merge.

Candidate assembled from selection v2 exactly and remains local at `release/step1-preproduction-r1` SHA `e41d0a90d5d74a7a5b337da81b3e9f309b92bfd5`, tree `c90bce426792079c8d9f74784d3b9dde2b5b241b`, parent main. It contains 119 additions and 2 documentation modifications, zero removals/renames; all 15 configuration copies matched their checkpoint blobs. No remote candidate ref exists. Candidate stays local and must not be pushed unless a later packet specifically authorizes it.

Pre-test review confirmed the only changes to selected test modules vs implementation checkpoint were the 3 expected test files. The selected tests had no renderer/plot creation matches; the four known renderer tests are outside the selected split. The single bounded pytest invocation used all 21 v2 paths, no exclusions, the existing `/home/mingo/mingo-computing/.venv/bin/python`, `TMPDIR=/home/mingo`, one BLAS/OMP/MKL thread, and 60 s timeout, from the isolated candidate worktree. Outcome: 221 collected, 218 passed, 3 failed, 27 warnings, exit 1 in 9.070 s.

Exact failures:
1. `tests/test_essential_geometry.py::test_transverse_geometry_changes_active_timing_residual` supplied `fit_topology.plane_combination=[12]`; current `four_bit_pattern_code` raises `ValueError: Expected quoted four-bit pattern, got 12` because it requires a four-character binary string.
2. `tests/test_reconstruction_activity.py::test_task4_materializes_accepted_values_without_raw_aliases` and
3. `tests/test_reconstruction_activity.py::test_task4_rejects_missing_accepted_value_even_with_raw_alias` both raise `NameError: _task5_activity_frame is not defined` through `_task4_handoff_frame`; that helper was moved to the unselected legacy test file during the test split.

Warnings: 25 NumPy timedelta deprecations from `essential_join_policy.py`, plus 2 SciPy curve-fit covariance warnings in the known-offset Task2 flow regression. No scientific values or acceptance criteria were changed. Per packet, no repair or expanded selection was made. Candidate checkout was restored in the EXIT trap. Test log/status: `/home/mingo/r006r-step1-release-20261210/pytest.log`, `/home/mingo/r006r-step1-release-20261210/pytest.status`; assembly evidence is in the same directory. Commit only this handover on rewrite, push once, verify remote/local HEAD and clean worktree, then stop. Next responsible agent: CHATGPT to review the geometry fixture contract and test-split helper ownership and issue any replacement packet. No candidate push, Task 3–4 real acquisition run, or integration is authorized by R006R.

## R006R2 — EXECUTED: corrected additive candidate validated

Completed after user resumed the READY packet. Worktree `/home/mingo/mingo-step1-essential`; starting and final rewrite source HEAD `10a177e64c60554ad634e3f803aebdebc560fc38`, local and origin agreed before the handover commit. Main remained `e8107e4bc7aeed8aad0a4d909327eba3d03e50b2`; implementation checkpoint `5b93ec7ace1a5772f3a11eb1bf34036fa50a0517` is an ancestor. No production checkout changes, real-data run, plots, source edits, main merge, or installation.

Candidate assembled from selection v3 exactly: 57 source + 16 configuration/readme + 21 test + 27 documentation paths = 121; delta against main was 119 additions, 2 documentation modifications, zero removals/renames. All 15 numerical/default config blobs are identical to the checkpoint originals. Selected tests differ from implementation checkpoint in exactly four modules; relative to R006R dispatch only the two reviewed fixture modules differ. Static scan found no plot creation in selected test paths.

Candidate SHA `06dece7617446dc88ab352a524125e5dca0e7ef8`, tree `d7676cc5118efc0dd7147ae9a16666a88289e3cc`, parent main. It was pushed non-forced to `release/step1-preproduction-r2`; local and remote candidate SHA agree. The two earlier blocked candidate refs remain preserved locally and were not pushed or modified. No PR was created.

Executed exactly one pytest invocation from the isolated candidate worktree using `/home/mingo/mingo-computing/.venv/bin/python`, all 21 selected paths, `TMPDIR=/home/mingo`, OMP/OpenBLAS/MKL/NumExpr thread counts set to 1, timeout 60 s, no exclusions. Result: 221 passed, 0 failed/errors/skips, 27 warnings, exit 0 in 7.39 s (wall-clock command measurement 8.068 s). Warnings: 25 NumPy generic-timedelta deprecations from `essential_join_policy.py`, 2 SciPy covariance warnings from the existing Task2 known-offset/slewing fixture; warnings were not suppressed or modified. No plots were generated.

Test log/status and assembly evidence: `/home/mingo/r006r2-step1-release-20261210/pytest.log`, `pytest.status`, `candidate.txt`, `candidate.tree`, `counts.txt`. Candidate checkout was restored to rewrite via EXIT trap. Rewrite worktree was clean after testing. Commit only this handover, push rewrite once, verify local/remote HEAD and clean status, then stop. Next responsible agent: CHATGPT to review the candidate tree and test evidence. This packet authorizes no real-acquisition replay, PR creation, main merge, source integration, live activation, or production-data change.

## R006R2 independent acceptance (ChatGPT)

Fetched complete untruncated remote Git trees of main, candidate, dispatch and implementation. Exact selected path/mode/blob matches 121/121; exact delta 119 additions and only README.md, DOCUMENTATION/README.md modified; zero deletion or unselected delta. All 15 configuration copies match original checkpoint blobs. Four changed test modules as expected. Candidate parent exclusively e8107e4bc7aeed8aad0a4d909327eba3d03e50b2 and tree d7676cc5118efc0dd7147ae9a16666a88289e3cc independently confirmed via commit endpoint. Candidate ref 06dece7617446dc88ab352a524125e5dca0e7ef8; 221/221 passed per Codex handover, 27 recorded warnings, no skips/deselections. Local logs not directly accessible to ChatGPT. Accept source assembly/local regression only. Main checks still success; PR5 unchanged open, simulation success/security neutral; no rewrite/candidate GitHub checks. No workflow changes or PR yet.

## R007 — BLOCKED: Station 1 equivalence smoke preflight/ingress

Executed after user resumed the READY packet. Worktree `/home/mingo/mingo-step1-essential`; starting/final rewrite source HEAD before handover commit `b112ed75aa482a713647e1daf096393cb7bf5b13`, local and origin agree, clean and restored. Candidate `release/step1-preproduction-r2` is `06dece7617446dc88ab352a524125e5dca0e7ef8`; main remains `e8107e4bc7aeed8aad0a4d909327eba3d03e50b2`. No production checkout changes, source edits, tests, real reconstruction beyond initialization/ingress, plots or main merge.

Preflight succeeded: exact DAT `/home/mingo/j006-task-local-lake-20261209/independent/station1/completed/mi0126317171353/mi0126317171353.dat` SHA256 `d3def52ce35e9416510ccf2ca8eb66e6d173531541654d1827f210c716218e6a`; exact dictionary `/home/mingo/mingo-c003-normal-current/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY/STATION_1/input_file_mingo01.csv` SHA256 `044074d5a45f3c9ad891ec154f1298f40ee9b5dd48028ccdf7cd1dceb9d87a23`. Available `/home/mingo` space exceeded 1 GiB; work/input/reference/temp devices were 66306, distinct from `/home/data` device 2049 (device stat only). R001's eight listed lake product files and calibration JSON were verified against `independent_A_comparison.json` hashes before execution; all 8 products and the calibration JSON remained unchanged after the attempt.

Created evidence root `/home/mingo/r007-step1-equivalence-20261210`; copied only the DAT and dictionary there and verified the copy hashes. Detached candidate was restored by EXIT trap. Initialize command completed exit 0. Ingress exited 1 before consuming the disposable DAT, with exact error `ValueError: Sealed source must be in a separate directory tree`, from `ingest_essential.py:112`. The disposable input copy was placed at the evidence directory root while `station1` was a child, so it was not in a separate tree from the configured station root. The candidate guide's `--max-files 1` replay was not run; no calibration or product comparison was produced. Logs/status: `/home/mingo/r007-step1-equivalence-20261210/initialize.log`, `initialize.status`, `ingest.log`, `ingest.status`; preflight record at `preflight.txt`. Evidence is retained, no cleanup/retry/repair performed as required by R007. Next responsible agent: CHATGPT to issue a corrected packet specifying a source-copy tree separate from the station root. No Tasks 3–4 real replay, candidate changes, PR creation, main merge, or production data access is authorized by this blocked packet.

## R007 independent review (ChatGPT)

Confirmed actual candidate ingress guard at line 112: source==root or root in source.parents or source.parent in root.parents. The original packet put the DAT in the destination station root's parent; guard rejection is correct and occurred before source consumption or any reconstruction. Candidate test_ingest_essential.py uses sibling sealed/ and station/ trees; adopt that exact arrangement. Retain all safety guards and source/config/test blobs unchanged. The earlier packet layout was ChatGPT's specification error. Prior hashes/device checks passed per Codex; no numerical comparison yet. Main/candidate/PR5 refs unchanged, main CI success, PR5 simulation success/security neutral, no candidate/rewrite checks. Reuse earlier accepted regression results; no reason to rerun pytest.

## R007R — EXECUTED: exact Station 1 release equivalence

Completed on isolated rewrite worktree. Starting/final rewrite source HEAD before this handover commit: `273ed062cb937136d8c5bf030ce9179e74e0dbef`; candidate branch/ref remained `release/step1-preproduction-r2` at `06dece7617446dc88ab352a524125e5dca0e7ef8`; main remained `e8107e4bc7aeed8aad0a4d909327eba3d03e50b2`. Rewrite was restored by EXIT trap and is clean. No source/test changes, pytest rerun, plots, PR, main merge, production change or cleanup. The failed R007 evidence root `/home/mingo/r007-step1-equivalence-20261210` was left untouched.

Preflight confirmed pinned DAT SHA256 `d3def52ce35e9416510ccf2ca8eb66e6d173531541654d1827f210c716218e6a`, dictionary SHA256 `044074d5a45f3c9ad891ec154f1298f40ee9b5dd48028ccdf7cd1dceb9d87a23`, candidate and main refs, reference product/calibration hashes, ≥1 GiB available space, same NVMe device 66306 for checkout/input/reference/temp/output/interpreter, and `/home/data` device 2049 only via `stat`. Used a fresh evidence root with sibling `sealed/` and `station1/`; the resolved-path guard passed before initialize and after initialize. The disposable copied DAT was regular, nonempty, `nlink=1`; copy hashes matched. Inbox and working were empty after initialization before ingress.

Commands were executed from the isolated detached candidate with clean environment (`HOME=/home/mingo`, `PATH=/usr/bin:/bin`, `TMPDIR=/home/mingo`, numeric thread counts 1): initialize exit 0 in 0.508 s; sealed ingress exit 0 in 0.505 s; one guide replay with actual ESSENTIAL defaults, Tasks 0–4, exit 0 in 9.664 s. Total initialize/ingress/replay elapsed 10.712 s. Exact argv are in `commands.txt`; logs and statuses are retained under `/home/mingo/r007r-step1-equivalence-20261210/`.

All eight output lake DataFrames compared with `assert_frame_equal(check_exact=True, check_dtype=True, check_like=False)` to the accepted R001 Station 1 artifacts with exact equality; dimensions were raw 12137×71, selftrigger 54347×71, auxiliary 0×71, cleaned 12137×71, calibrated 12137×75, listed 12137×27, fitted 12137×36, science 12137×25. All eight Parquet byte hashes also matched (diagnostic). Parsed calibration JSON matched exactly with zero differing fields and identical bytes. `validate_row_fitted(fitted,basename,listed=listed,science=science)` passed; z positions `[0,90,190,420]` mm, detector POS 12055, accepted tracks 8560, event IDs unique and matched listed, no `gate_mask`. `validate_completed_lake(root,"1")` passed; eight archive/lake pairs share device/inode; archived DAT hash matched; inbox/working empty and `.publishing` absent. Original DAT/dictionary and all eight R001 product hashes plus calibration hash were unchanged after replay. No scientific discrepancies.

Structured results: `/home/mingo/r007r-step1-equivalence-20261210/comparison.json`; preflight: `preflight.json`; exact commands: `commands.txt`; stage logs/statuses: `initialize.log/.status`, `ingest.log/.status`, `guide.log/.status`, `comparison.log/.status`, and `replay.elapsed`. Output root: `/home/mingo/r007r-step1-equivalence-20261210/station1`. Candidate validation used only the one pinned acquisition. Commit only this handover on rewrite, push once, verify remote/local HEAD and clean worktree, then stop. Next responsible agent: CHATGPT to review R007R evidence and accept or qualify the candidate smoke result. No further real data, PR creation, integration, or activation is authorized by R007R.

## R007R independent acceptance (ChatGPT)

Reviewed actual committed handover be5c42625c4febc99f3101c069df16ffeb09bdf1 against accepted R001 reference and R004 counts. All eight decoded products and bytes, calibration JSON and bytes, event identity, detector/track counts and geometry exactly match. All operational lifecycle checks passed; pinned original and reference hashes unchanged per local execution report. Accept equivalence within one pinned Station1 acquisition and prior measured multi-station scope. Logs/comparison.json are local and not directly accessible through GitHub. No new science or numerical tolerance needed.

## R008 — CI DISPATCHED: dedicated exact non-plot release validation

Candidate branch advanced from scientifically accepted 06dece7617446dc88ab352a524125e5dca0e7ef8 to 76d118700797af07fdbb731a93a1b1009cc6e8a1 (parent accepted candidate). Verified exact three-path delta: added .github/workflows/essential-step1-checks.yml, added three lines to .github/workflows/simulation-checks.yml, replaced stale candidate audit CONTINUATION.md with release-only status and link to live rewrite (no execution authority on release). No source, configuration, selected tests, manifest, deployment, setup or schedule changes. Dedicated job uses Python 3.12 and existing pinned lock, contents:read, no persisted checkout credentials, one numeric thread, 10-minute job timeout and 60-second pytest timeout; validates version3, 21 unique tracked existing test modules and invokes exact nonplot_test_paths without exclusions. Both guide and ingress included. Trigger on exact release branch push and same-repository release PR targeting main. Ordinary PRs (including forks) and main pushes retain legacy Simulation Checks behavior; only exact same-repository release PR skips the broad legacy job to avoid unauthorized plotting. The main-push general workflow and Pages deployment would still run after a main merge; do not merge without explicit integration authorization that resolves these triggers. No PR yet. Dedicated CI run 48518266237 observed in_progress at handover preparation; [run](https://github.com/csoneira/mingo-computing/actions/runs/48518266237). Do not claim CI success until actual conclusion and job logs verified. If CI fails review concrete failure, no automatic broadening/weakening or local rerun. Main e8107e4bc7aeed8aad0a4d909327eba3d03e50b2 unchanged, main CI success, PR5 c44b8cee314b2a20190a1332365e27cda946ad21 open unchanged, simulation success/security neutral.

## Next ChatGPT (not execution authority)

R008 CI and candidate diff review are recorded below. Complete any independent release review and seek explicit user authorization before creating a release PR or integrating the candidate. Main-push general CI and Pages deployment still run on integration; do not merge, deploy, retire branches/worktrees or activate production without separate approval. Preserve earlier blocked local candidates, PR5 and all history. No additional local tests or real-data replay are needed. No active READY packet for Codex.

## R008 — EXECUTED: dedicated CI and candidate review

Codex resumed the handover in `/home/mingo/mingo-step1-essential` on `rewrite/step1-essential`. `git fetch origin` exited 0; `git merge --ff-only origin/rewrite/step1-essential` exited 0 (`Already up to date`). Starting rewrite HEAD was `1c98745ffdf2c1131c630cd1dd27f41cf1685a8b`; origin matched. Remote refs were checked with `git ls-remote origin refs/heads/release/step1-preproduction-r2 refs/heads/main refs/heads/rewrite/step1-essential` (exit 0): candidate `76d118700797af07fdbb731a93a1b1009cc6e8a1`, main `e8107e4bc7aeed8aad0a4d909327eba3d03e50b2`, rewrite `1c98745ffdf2c1131c630cd1dd27f41cf1685a8b`. No changes were made to source, tests, configuration or production data.

GitHub Actions run [48518266237](https://github.com/csoneira/mingo-computing/actions/runs/48518266237), for candidate SHA `76d118700797af07fdbb731a93a1b1009cc6e8a1`, completed with conclusion `success`. Exactly one job (`essential-step1-checks`) ran and succeeded; there were no unexpected jobs. Its selection guard validated version 3 and exactly 21 unique tracked test paths, including guide and ingress tests; it executed the reviewed selection without exclusions using Python 3.12 and the pinned dependency lock. Result: **221 passed, 0 failed, 0 errors, 0 skipped, 27 warnings**, pytest duration 8.63 s. Warnings were 25 NumPy `timedelta` deprecations in `essential_join_policy.py` and 2 SciPy covariance `OptimizeWarning`s in the existing known-offset Task2 flow regression. The workflow log also reports the upstream Node 20 deprecation notice; the job passed. No local pytest or reconstruction was run in this handover turn. The run URL is the durable log location; no local copy of its logs was created.

Reviewed candidate changes against main: 120 additions, 3 modifications, no deletions or renames. The incremental R008 delta from the accepted candidate is exactly `.github/workflows/essential-step1-checks.yml` (added), `.github/workflows/simulation-checks.yml` (modified) and root `CONTINUATION.md` (modified). No source, configuration, selected tests, manifest, deployment, setup or schedule changes are present in that increment. The dedicated workflow is restricted to read-only repository permission, disables persisted checkout credentials, installs the pinned lock, checks the exact 21-path selection, and has bounded job/test timeouts. Its release-PR condition is limited to the exact same-repository release branch; regular PRs/forks and main pushes retain the previous Simulation Checks behavior. The pre-existing main-push general workflow and Pages deployment still trigger on integration, so this evidence does not authorize merge or deployment.

No release PR was created and no merge, deployment, activation, real-data replay or production change occurred. PR5 and prior accepted evidence were not modified. The candidate CI result validates the bounded regression selection; it does not add experimental timing-resolution evidence beyond the accepted R007R equivalence scope. **R008 status: EXECUTED.** Next responsible agent: CHATGPT to complete release review and request explicit user authorization before creating a release PR or integrating the candidate. No local READY packet remains.

## R009 — final source review ACCEPTED; integration approval pending (ChatGPT)

Independently fetched GitHub Actions run 48518266237 for candidate 76d118700797af07fdbb731a93a1b1009cc6e8a1: completed success, 09:47:52–09:48:51 UTC. Exactly one successful job 149053946275; retrieved actual job logs, verified explicit guide/ingress paths, reviewed selection guard and 221 passed, 27 warnings in 8.63s. Warnings as reported (25 NumPy generic-timedelta, 2 SciPy covariance); Actions Node20 deprecation separately recorded, no warning suppression. Local R007R evidence remains locally reported, not directly re-executed. Accept scoped release scientific and regression gates.

Independently compared complete nontruncated Git trees main, scientific candidate 06dece7617446dc88ab352a524125e5dca0e7ef8 and final candidate: 120 additions, 3 modifications, no deletions, 123 unique expected paths (v3 selection + two workflow paths), zero missing/unexpected. Existing modified files are exactly .github/workflows/simulation-checks.yml, README.md, DOCUMENTATION/README.md. Increment since scientific candidate is new dedicated workflow, narrow generic workflow condition and DOCUMENTATION/AUDIT/CONTINUATION.md (not root CONTINUATION.md as misstated in Codex R008 paragraph). All selected scientific source/config/test path modes and blobs unchanged. Main and PR5 unchanged, main checks success, PR5 simulation success/security neutral. Archive/main-pre-retention-20261209 retains old main; current main remains ancestor of candidate and is protected. Branch protection detail endpoint denied 403 and rules endpoint unavailable to integration; cannot assert required reviews/checks or merge permission. No protection changes or bypass.

Release decision: approve candidate for reviewed draft PR to main, only after explicit user authorization. Proposed PR pins head 76d118700797af07fdbb731a93a1b1009cc6e8a1, base e8107e4bc7aeed8aad0a4d909327eba3d03e50b2, describes additive Step1 scope and exact validation, preserves PR5 and all history; verify refs before opening, then check actual PR mergeability/protection and dedicated PR check results. No merge in PR-opening packet. Current workflow routes only exact same-repository release PR to dedicated nonplot suite. Main-push generic discovery would select 94 modules on this candidate, including test_debug_plots.py (checks PNG outputs); Pages build/deploy also triggers automatically. Do not merge until user explicitly authorizes these effects or agrees a separately reviewed CI/deployment policy change. The release-specific CI is not a permanent general main/PR Step1 gate; future CI policy should include guide/ingress and avoid duplicate discovery, not silently disable legacy tests. Preserve current workflow scope until authorized. No new reconstruction, production operations, branch retirement, force push, or cleanup. Source release separate from production activation; unresolved capacity, routing, legacy consumers, untracked worktree preservation are operational blockers, not Step1 scientific blockers. No active Codex packet. Next: explicit user authorization for opening draft release PR; then independently review PR checks before separate integration decision.

## R010 — authorized draft release PR opened

User explicitly authorized opening the proposed draft PR without merging. Created [PR #6](https://github.com/csoneira/mingo-computing/pull/6), title Release essential Stage 1 Step 1 reconstruction, head release/step1-preproduction-r2 76d118700797af07fdbb731a93a1b1009cc6e8a1, base main e8107e4bc7aeed8aad0a4d909327eba3d03e50b2. Re-read PR metadata: open, draft, unmerged, auto_merge=null, mergeable=true, mergeable_state=unstable at time of verification while checks are pending, 123 changed files. GitHub temporary test merge SHA 2e5024d4daa9b9ed06445da715b5805ff48bd05d is not an integration into main. Candidate push CI remains successful (run 48518266237). PR-triggered Essential Step 1 Checks run 48521284340 and Simulation Checks run 48521284255 initially in progress; inspect job outcomes to confirm dedicated suite passes and general broad job is skipped as designed. No assumption of final PR checks or policy approval. PR #5 remains open/unmerged at c44b8cee314b2a20190a1332365e27cda946ad21; main and candidate refs unchanged. No source/config/test changes, no merge, auto-merge, deployment, production activation, cleanup or retirement. Next ChatGPT: review actual PR jobs and final mergeability/protection; main-push broad tests and Pages deployment still require explicit user approval or separately reviewed policy change before integration. No local READY packet.

## R011 — authorized source integration completed; post-merge CI pending

User requested proceeding after disclosure of separate main integration and automatic broad CI/Pages triggers. Interpreted as authorization for source merge and its existing automatic workflows only, not production installation, activation, deletion or branch retirement. Verified PR #6 actual CI run 48521284340 job 149064368182 logs: 221 passed, 27 warnings, 6.45s, guide/ingress included; general job 149064371687 skipped as intended; GitGuardian success. PR mergeable=true, mergeable_state=clean, exact head 76d118700797af07fdbb731a93a1b1009cc6e8a1, base e8107e4bc7aeed8aad0a4d909327eba3d03e50b2. Temporary merge tree exactly equals candidate tree 380ba2c52f91262c83364a32701c08c961fe71d9. Repository delete_branch_on_merge=false, merge commits allowed. Marked ready, reverified unchanged head/base/refs and completed acceptable checks; ordinary GitHub merge method=merge with expected head SHA succeeded, no branch-protection changes or bypass. PR #6 closed/merged at 2026-12-10T10:10:31Z; new main 99767170d6f8a111c33cff456a3e642fa7a06db6 independently verified, exact two parents (previous main and candidate), tree 380ba2c52f91262c83364a32701c08c961fe71d9 identical to validated candidate. Candidate ref preserved, PR #5 open/unmerged unchanged c44b8cee314b2a20190a1332365e27cda946ad21; archive/main-pre-retention-20261209 unchanged. Main remains protected. Automatic main push runs [Simulation Checks 48522228837](https://github.com/csoneira/mingo-computing/actions/runs/48522228837) and [Deploy Documentation 48522228588](https://github.com/csoneira/mingo-computing/actions/runs/48522228588) registered in progress. No final conclusion claimed. Broader workflow may execute existing plot tests; authorized as disclosed automatic integration consequence, no manual plots. No production checkout or data change, no scheduler/consumer cutover, no local tests or reconstruction, no deletion or retirement. Next ChatGPT: review actual main run conclusions/logs and verify refs, address only demonstrated integration defects; never revert/force-push or deploy production without separate approval. Historical branch/worktree consolidation remains separately gated, preserve all local untracked evidence. No active local READY packet.

## R011 independent post-merge acceptance (ChatGPT)

Remote main still 99767170d6f8a111c33cff456a3e642fa7a06db6; PR #6 merged, candidate and PR5 unchanged. Directly retrieved main Simulation Checks job 149067661504/run 48522228837: success, 730 passed, 13 skipped, 375 warnings in 55.75s; setup.sh --dry-run step success. Documentation run 48522228588 build/deploy both success. Scoped scientific release and source integration accepted; no operational activation. No further scientific test/replay needed. User supplied /home/mingo listing showing many audit folders; next goal reduce clutter without losing unique source/data or interfering with independent production maintenance.

## H001 — EXECUTED: bounded read-only home consolidation inventory

Objective: prepare exact reversible consolidation plan for the listed historical audit paths, not execute cleanup. Stay on clean isolated rewrite /home/mingo/mingo-step1-essential, fetch origin and ff-only, verify pinned origin/main 99767170d6f8a111c33cff456a3e642fa7a06db6 and candidate 76d118700797af07fdbb731a93a1b1009cc6e8a1. No production checkout modification or git fetch there; read-only Git metadata/status via GIT_OPTIONAL_LOCKS=0 git -C /home/mingo/mingo-computing where needed, do not inspect its data or venv. If branch/status unexpected stop. Only stat /home/data device, never enumerate /home/data or follow /home/mingo/data symlink. No touch to independent maintenance or cleanup processes.

Inventory only explicit audit-named top-level entries from user's listing: mingo-pr4-*, mingo-pr5-*, mingo-dec6-*, mingo-zero-*, mingo-serial-*, mingo-station2-*, mingo-final-zero-*, mingo-second-followup.*, mingo-inactive-followup.*, mingo-projection-followup.*, mingo-c002-*, mingo-c003-*, mingo-task2-contract, mingo-step1-essential; c005-* through c026-*; e001-* through e009-*; s002-* through s005-*; l001-* through l004-*; o001-* through o004-*; j001-* through j006-*; a001-*, a001r-*, m001-*, r001-* through r007r-*; p001-*, p005-*, p005r-*, parquet-age-cleanup-*, parquet_cleanup_*, cleanup_old_parquets.py, codex-continuation-note-fd3b96.diff, pytest-of-mingo. Treat any unexpected name as KEEP/unknown, never use broad wildcards for mutation. Keep snap, Desktop, personal directories, data symlink, dotfiles and mingo-computing unchanged. One bounded inventory command or script, timeout 120s, stop/review within 5min. Use top-level lstat, no symlink following; determine device, apparent/allocated usage only for safe same-device audit directories (du -x -P, one bounded invocation, note hard-link accounting and incomplete results); no recursion into production paths, foreign mounts, .venv or unknown trees. Registered worktrees from git worktree list --porcelain, classify standalone repositories too; for each recognized checkout collect HEAD/branch, clean/dirty status including untracked (no optional locks), local-only branches/commits relative to verified remote refs, stashes, linked worktree state, ignored-file presence (bounded, do not traverse .venv). Report uncertain or timeout entries KEEP. Identify active audit processes by bounded ps listing and cwd/path references where readable; do not kill or signal. Preserve any active/unknown entry. Never move a registered worktree via plain mv; future use git worktree move/remove only if verified supported/clean/authorized; standalone repositories may have unique ignored or untracked data.

Propose exact per-path classification KEEP, ARCHIVE_NON_GIT, ARCHIVE_GIT_WORKTREE, ARCHIVE_STANDALONE_REPO, DISPOSABLE_CANDIDATE or UNKNOWN/BLOCKED, with byte usage, current refs, evidence reason and proposed destination under /home/mingo/mingo-audit-archive (same device, no actual mkdir there in H001). Distinguish small logs/pointers from replay datasets; protect R001/R007R/J006 pinned DAT and C003 dictionary, calibration evidence, P005 and cleanup logs, old candidate commits, PR5 and all unpushed/stashed/dirty/ignored content. Note absolute path references in known audit handover/evidence; future archive manifest must map original to new path, keep hard links via same-device rename and verify source paths before any moves, update active references only by explicit approval. Do not copy raw data, hash entire trees, compress, move, delete, prune, clean, reset, change services, touch /home/data, run pytest/reconstruction or retire branches. No source modifications. Report aggregate sizes (not claimed reclaimable), candidate exact path list and blockers in compact handover; full read-only inventory may be saved as one private manifest /home/mingo/h001-consolidation-inventory-20261210.json only if new/nonexistent; no overwriting. Commit handover only, push once, verify remote/clean status, stop. Next ChatGPT reviews inventory and obtains explicit authorization for reversible archive moves and/or deletion separately. No production installation authorized.

## H001 execution record — inventory results

Executed in `/home/mingo/mingo-step1-essential` on `rewrite/step1-essential`. Starting HEAD `502003e94ea9da929d043032d5a4ba0c968642c3`; `git fetch origin` exited 0 and `git merge --ff-only origin/rewrite/step1-essential` exited 0, advancing to `009ef6f07baed712f5f425b9f37aad49b8727ced`. Verified `origin/main=99767170d6f8a111c33cff456a3e642fa7a06db6`, candidate `origin/release/step1-preproduction-r2=76d118700797af07fdbb731a93a1b1009cc6e8a1`, correct branch and clean rewrite status. All matched H001 pins.

The single bounded inventory script was run as `timeout 120s /usr/bin/python3 -` (exit 0; 14.582 s). It used `lstat` for explicit H001 top-level names, measured same-device matched directories with `du -sx -B1 --one-file-system` excluding `.venv`, and queried registered-worktree Git metadata/status using `GIT_OPTIONAL_LOCKS=0`. It did not enumerate `/home/data`; only `lstat` device metadata was read (device 2049; `/home/mingo` device 66306). No source files, datasets, processes, branches or worktrees were changed by inventory. Full path-by-path result: `/home/mingo/h001-consolidation-inventory-20261210.json` (created exclusively, 261,636 bytes; not committed). It contains exact target paths, per-directory allocated bytes, worktree heads/branches/status/stashes/ignored-path listings and a bounded process snapshot.

Inventory scope contained 144 explicitly named top-level entries: 131 directories and 13 regular files; no symlinks. The sum of per-directory allocated usage was 21,451,743,232 bytes (about 19.98 GiB), with no `du` errors on directories. This is a per-path aggregate, **not reclaimable space**: repeated worktree data and hard-linked files can be counted more than once; excluded `.venv` and foreign devices were not measured. Largest entries: `/home/mingo/c026-linear-replay-20261207` (1,323,753,472 B), `/home/mingo/s003-two-arm-20261208` (914,173,952 B), `/home/mingo/c008-r1-run-n9ke1i3k` (697,901,056 B).

`git worktree list --porcelain` found 83 registered worktrees (81 under `/home/mingo`, two under `/tmp/c009-task2-901rztim`). All 49 matched audit-root Git checkout directories are registered worktrees; no standalone repository was identified in the matched set. There were 17 dirty worktree roots, all preserved and blocked from any move pending review: `/home/mingo/c005-make-topology`, `c005-make-tsum`, `c005-null-control`, `c005-null-list-tsum`, `c005-null-scalar-topology`; `/home/mingo/c006-null-A`, `c006-null-B`, `c006-null-C`; `/home/mingo/mingo-c002-stage2-pair`; `/home/mingo/mingo-dec6-full.M0kxtT`, `mingo-dec6-full.VOpp6H`, `mingo-dec6-joined-false.JTKGBW`, `mingo-dec6-joined-true.R8i3Po`, `mingo-dec6-task4-compact-after.tCDFaq`, `mingo-dec6-task4-compact-before.6S6SQ9`; `/home/mingo/mingo-zero-replay.oUMVzV`, `mingo-zero-self-replay.zfTkuv`. These contain 1–10 tracked modifications each; exact changed paths are in the private manifest. No nonignored untracked paths appeared in recorded status outputs. Ignored paths appeared in 48 of the 49 matched Git worktrees (1,018 entries across per-worktree reports), including runtime, online dictionary, generated cache and other ignored content; preserve these with their worktrees until their contents and references are reviewed.

The shared Git repository has one stash (`stash@{0}: On main: preserve unrelated workspace changes during docs push`) and two local-only commits not reachable from the fetched remote refs: `7a3d19492d94a18238878229aa3821c74b1e6abe` and `e41d0a90d5d74a7a5b337da81b3e9f309b92bfd5` (preserved earlier Step1 candidate commits). Keep both refs and the stash. `/home/mingo/mingo-task2-contract` is clean at `6aae60c071fdeeef80882ca8a766b11fa6f398f4`, but its displayed `origin/fix/task2-calibration-contract` tracking ref is three commits ahead of its local branch; that worktree was not fetched or updated. The production checkout was queried only for Git metadata with optional locks disabled: `/home/mingo/mingo-computing` is clean at `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4`, branch `main`, and reports four commits behind its existing `origin/main` tracking ref. It was not fetched; no data or virtual environment was inspected.

Proposed classifications (no action taken): retain `/home/mingo/mingo-computing`, `/home/mingo/mingo-step1-essential`, `/home/mingo/mingo-task2-contract`, all 17 dirty worktrees, pinned replay/evidence roots including `c007-coin`, `c007-self`, `j006-task-local-lake-20261209`, `r001-release-preflight-20261209`, `r007r-step1-equivalence-20261210`, P005/P005R records, cleanup logs/scripts, both local-only commits and the stash. Clean historical registered worktrees are `ARCHIVE_GIT_WORKTREE` candidates under `/home/mingo/mingo-audit-archive/<basename>` using Git worktree-aware same-device moves only, after mapping absolute references and preserving ignored data intact. Historical non-Git audit result directories are `ARCHIVE_NON_GIT` candidates at the same relative archive destination; preserve full contents and hard links. Repeated-source families such as `c005-*`, `c006-*`, `mingo-c002-*`, `mingo-c003-*` and `mingo-dec6-*` are **not verified duplicate datasets**: same HEAD or similar byte totals do not establish equal acquisitions or evidence, and no content hashes were run. Keep these `UNKNOWN/BLOCKED` for deduplication pending a narrower metadata/manifest comparison. `/home/mingo/pytest-of-mingo` (11,366,400 B) is the sole `DISPOSABLE_CANDIDATE`, pending age/reference verification. Path pointers, `codex-continuation-note-fd3b96.diff`, `cleanup_old_parquets.py`, P005/cleanup logs, replay outputs and calibration/evidence artifacts are not disposable candidates. Exact non-Git audit root names and measurements are in the private inventory file.

One bounded `ps` snapshot found only the inventory shell itself matching the named audit roots; no independent matching process was identified. This does not establish that processes without a visible audit path in their command/cwd are inactive; no process was interrupted or signaled. No archive directory was created. No production data was accessed or changed; nothing was moved/deleted, and no branch/worktree was retired. H001 status: **EXECUTED**. Next responsible agent: CHATGPT to review the inventory and prepare any separately authorized reversible archive plan. No production changes are authorized.

## H001 independent review (ChatGPT)

Remote main 99767170d6f8a111c33cff456a3e642fa7a06db6 unchanged; main CI/deploy success, PR5 open unchanged, candidate preserved. Accept local inventory summary: 144 scoped entries, 131 dirs/13 files, 21,451,743,232 allocated bytes (~19.98 GiB; not reclaimable), 49 inspected linked worktree directories including 17 dirty and 48 with ignored files. 83 registrations (81 home, 2 /tmp) imply additional registered paths beyond the inspected subset; do not infer existence/cleanliness or prune stale registrations. All dirty and ignored data, stash and both local-only candidate commits preserved. No standalone repos found in inspected set. Local canonical main still at 4e9a1d0, not updated; do not activate or synchronize production without separate operational authority. Private manifest /home/mingo/h001-consolidation-inventory-20261210.json (261636 B) not accessible via GitHub; independent per-path validation and actual reclaimable bytes unavailable. The only nominated disposable candidate is pytest-of-mingo (~10.84 MiB), still unverified and not authorized for deletion. Do not equate equal Git heads with equal scientific datasets. Accept the inventory for conservative archive planning only.

## H002 — BLOCKED: first reversible non-Git archival pass

User explicitly authorized H002. Goal: consolidate historical non-Git audit result directories without deletion, copying, compression, git worktree mutation, service change or production access. Archive destination /home/mingo/mingo-audit-archive/<original-basename> on same home device; flat namespace for first pass to preserve relative sibling relationships where possible. No blanket prefix move. Use H001 exact per-path manifest, restrict to entries explicitly classified ARCHIVE_NON_GIT, safe historical directories only (not regular-file pointers, maintenance scripts/logs, pytest scratch, Git repositories/worktrees, unknown/blocked or KEEP entries). Exclude protected reference roots c007-coin, c007-self, j006-task-local-lake-20261209, mingo-c003-normal-current, r001-release-preflight-20261209, r007r-step1-equivalence-20261210 and all P005/P005R/cleanup-related paths, all active/uncertain paths and all registered worktrees including dirty or missing entries. If manifest does not supply explicit per-path classification, stop and report rather than infer. Keep all original data and internal hard-link identity; no symlink substitution at old paths. Preserve path map for historical absolute references; do not move a path with unresolved live dependency or external relative symlink semantics. Before any move, revalidate exact source basename, lstat directory/inode/device, no symlink, mount or nested mount, no Git metadata or registered worktree within source, no observed active process or known live references, destination absent; only inspect scoped home metadata, never follow data symlink or enumerate production. Keep anything uncertain. Limit one bounded archival pass; prepare exact source/dest plan and durable append-only journal including before dev/inode, planned path, completion and after dev/inode, original H001 manifest location; journal fsync before/after each rename; no-clobber atomic same-device rename (renameat2 RENAME_NOREPLACE or fail closed), no copy fallback. Verify each moved directory's device/inode unchanged and old name absent. Stop on first unexpected failure; report partial progress and exact reverse mapping, no automated rollback or cleanup. Retain all other source paths unchanged. Future H003 separate Git-aware worktree consolidation including preservation of dirty/ignored data, local-only refs and stash; H004 separately authorized deletion only after actual redundancy/retention proof. Execution authority is limited to this H002 READY packet. Start on clean rewrite worktree, fetch origin and fast-forward only; verify origin/main 99767170d6f8a111c33cff456a3e642fa7a06db6 and origin/release/step1-preproduction-r2 76d118700797af07fdbb731a93a1b1009cc6e8a1. Require the exact H001 manifest to exist as a regular non-symlink file. Prepare all eligible paths and exclusions before first move; use one bounded script (timeout 120s; stop by 5 min including handover). Require archive root either newly created exclusively with mode 0700 or pre-existing real directory on same device owned by current user, with no symlink or mount and no destination collisions; never overwrite. Store exclusive H002 journal in archive root, fsync journal and source/destination parent directories after each rename. Exclude directories with any unresolved relative symlink escaping the moved root; do not resolve links into production. Recheck active process/path references immediately before moving; inability to establish safety means retain. No raw-data copy or broad scans. If no eligible directories, report zero and stop without creating unnecessary archive. Report exact moved basenames, skipped paths/reasons or compact grouped exclusions, count, H001 allocated-byte estimate moved (not freed), journal path, inode verification and elapsed time. Preserve original H001 manifest and all worktree metadata. Commit only this handover, push once, verify remote and clean rewrite; return control. No automatic H003/H004 execution.

## H002 execution record — BLOCKED before archive mutation

Synced in `/home/mingo/mingo-step1-essential` on `rewrite/step1-essential`. Starting HEAD `5f56d8992f7f98475696ed3205f88c36b725a012`; `git fetch origin` exited 0 and `git merge --ff-only origin/rewrite/step1-essential` exited 0, advancing to `0df7401523aaf008313affb1ede4ad635f7d4847`. Verified local and remote refs agree: main `99767170d6f8a111c33cff456a3e642fa7a06db6`, candidate `76d118700797af07fdbb731a93a1b1009cc6e8a1`; rewrite remote matched the synchronized HEAD.

Read-only H002 preflight exited 0. The required `/home/mingo/h001-consolidation-inventory-20261210.json` exists as a regular non-symlink file (261,636 bytes, device 66306), but its 144 records all have classification `KEEP/UNKNOWN pending review`; **zero** records are explicitly `ARCHIVE_NON_GIT`. H002 directs Codex to stop rather than infer classifications. Therefore no source paths qualified; zero paths were planned or moved. `/home/mingo/mingo-audit-archive` did not exist and was left absent. No journal was created. Per the fail-closed packet, no active-process/path scan or per-source move validation was attempted after the missing classification prerequisite was established.

No scientific evidence, files, hard links, data, production checkout, Git worktrees, branches, services or processes were touched. No deletions, copies, moves or subsequent packet execution occurred. H002 status: **BLOCKED** until ChatGPT supplies explicit per-path `ARCHIVE_NON_GIT` classifications in a verified manifest and issues a replacement READY packet. Next responsible agent: CHATGPT. No H003/H004 authority is active.

## H002 independent review (ChatGPT)

Confirmed remote handover e1c9176300843c01847a3ca0ec8bde103ea0380f changed only this file. H002 correctly failed closed: all 144 manifest entries carry the default KEEP/UNKNOWN pending review, so no relocation or archive creation occurred. The mismatch is ChatGPT's packet prerequisite, not a local move failure. Main/candidate/PR5 refs and main CI unchanged. Local manifest contents still not directly accessible through GitHub. User's previous H002 authorization permits a corrected equivalent archival pass; it does not permit Git worktree moves or deletion.

## H002R — EXECUTED: corrected explicit historical directory selection

Replace H002's impossible requirement for pre-existing ARCHIVE_NON_GIT classification with the following explicit per-basename ChatGPT classification authorization: each of the 73 names below is an ARCHIVE_NON_GIT candidate **only if** its exact /home/mingo/<basename> entry appears in the original H001 manifest as a same-device directory and current preflight confirms all H002 safeguards. This is a fixed allowlist taken from the user's directory listing, not a claim that every entry is a non-Git directory. A Git root, registered worktree (including nested registration), mount, symlink, active or uncertain path always overrides this conditional classification to KEEP. Unknown/absent/duplicate or malformed manifest record is excluded; never add a name by prefix, glob or inference. All nonlisted entries KEEP. This explicitly supersedes only the classification prerequisite of H002; no other safety requirement is relaxed. In particular retain all original H002 protected reference roots, maintenance records, Git checkouts, regular-file pointers and pytest scratch. R004, R006 series, R007 failed evidence, M001 and other historical scientific results are eligible for preservation by archive, never deletion; historical absolute path references must remain interpretable via journal. If a current live pointer or operational dependency refers to any candidate, KEEP it (historical pointer files may be retained and their archived target mapping recorded; do not rewrite pointers).

Exact allowlist (one basename per line):

```text
mingo-pr4-operations-bs4dbm0f
mingo-pr4-operations-9dw8df_9
mingo-pr4-operations-uybcderz
mingo-pr4-audit-resources-kz295iqi
mingo-pr5-baseline-replay.sTf1ze
mingo-pr5-replay-preserved.vrVbg2
mingo-pr5-replay-preserved.Xc3eUS
c005-evidence
c006-evidence
c007-evidence
c008-r1-run-n9ke1i3k
c010-candidate-nd1lg87z
c011-tdif-20261207T103732Z
c012-application-20261207T112722Z
c013-task2-20261207T120344Z
c014-task4-20261207T122515Z
c015-run-20261207T
c016-stage1-step2-20261207TULu1ag
c017-stage1-chain-20261207Tyd8QMV
c018-step2-reference-20261207T911475a
c020-task2-pair-event-20261207T150402Z
c021-task2-calibrated-source-20261207T
c023-task2-strip-local-20261207T154112Z
c024-r1-replay-u93xheax
c025-task2-9t2af2gv
c026-linear-replay-20261207
e001-task0-replay-20261207
e002-task1-replay-20261207
e003-forward-activity-20261207
e004-task2-essential-20261207
e005-task2-visible-calibration-20261207
e006-g-y-geometry-20261208
e007-h-timing-holdout-20261208
e008-task3-essential-20261208
e009-s001-20261208
e009-r-task4-essential-20261208
e009-task4-essential-20261208
s002-rounded-slewing-20261208
l001-fitted-lake-20261208
s003-generation-validation-20261208
s003-generation-retry-validation-20261208
s003-generation-retry2-validation-20261208
s003-two-arm-20261208
s003-final-reconstruction-validation-20261208
s003-geometry-truth-20261208
s004-slew-identification-20261208
s004-slew-identification-retry-20261208
l002-direct-lake-validation-20261208
l003-append-lake-validation-20261208
l004-fitted-reader-validation-20261208
s005-lake-slowness-20261208
s005-histogram-validation-20261208
o001-essential-guide-20261208
o002-essential-provenance-20261209
o003-essential-dependencies-20261209
o004-essential-batch-20261209
j001-central-join-policy-20261209
j002-joint-calibration-20261209
j003-essential-row-contract-20261209
j004-compact-schema-20261209
j005-cartesian-residuals-20261209
a001-ancillary-20261209
a001-fix-rerun-20261209
a001r-png-evidence
a001-real-data-20261209
m001-multistation-20261209
r002-ingress-preflight-20261209
r003-compact-gates-20261209
r004-step1-release-20261210
r006-step1-release-20261210
r006r-step1-release-20261210
r006r2-step1-release-20261210
r007-step1-equivalence-20261210
```

Start on clean rewrite, fetch/ff-only, verify pins as in H002. Read original H001 manifest without editing; create an exclusive derived per-path classification/plan for this pass only, recording original manifest SHA256 (small JSON only), original record identifier, full path, H001 usage, current dev/inode, explicit allowlist status, preflight findings, final decision and destination. Use the actual manifest schema; do not require a classification value already in H001. Preflight all candidates before first rename; retain all uncertain paths. Treat a historical path mentioned in an accepted report as provenance, not automatically a live dependency; preserve the mapping, but unresolved active dependencies still block moves. Check known path-pointer files for targets, current worktree registrations, mount metadata, scoped directory trees for nested Git metadata and escaping relative symlinks, and bounded process/path checks. No dereferencing links into production, no inspecting /home/data except device stat, no content hashing of datasets. Use H002 exclusive archive root, atomic same-device no-clobber rename, fsynced write-ahead journal and per-move inode verification. Derived plan and journal may be stored in archive root once nonempty eligible set verified; no archive creation if zero. One bounded script timeout 120s; if validation cannot finish, stop before moves, or stop at first unexpected execution failure with durable journal and exact moved/remaining list. No automatic rollback or further pass. Report counts for allowlisted, manifest-matched, eligible, moved and skipped by reason, exact moved basenames, H001 allocated bytes moved (not freed), journal/plan location, elapsed time. Commit only this handover, push once, verify remote and clean rewrite; return control. No Git worktree relocation, deletion, production update or H003/H004 execution.

## H002R execution record — completed same-device archival pass

Synced on `/home/mingo/mingo-step1-essential`, branch `rewrite/step1-essential`. Starting HEAD `e1c9176300843c01847a3ca0ec8bde103ea0380f`; `git fetch origin` and `git merge --ff-only origin/rewrite/step1-essential` both exited 0, advancing to `aa16d4d4468c16060c79c0aefdc3322f524f7ad3`. Verified clean rewrite tree and pinned refs: remote/local `main=99767170d6f8a111c33cff456a3e642fa7a06db6`, candidate `76d118700797af07fdbb731a93a1b1009cc6e8a1`. The allowlist parsed as 73 unique basenames; 73 exact entries matched the original H001 manifest, whose SHA256 was `e81bc51e8ad6d1ab17498c74eae39bba2e45fcf3da8ad79d8eb396a53f9cce35`.

One bounded script (`timeout 120s /usr/bin/python3 -`) completed in 2.21 s with exit 0. Preflight checked current real-directory type, H001 device, destination absence, all current Git worktree registrations, mount metadata, nested `.git` metadata, scoped symlinks, current path-pointer contents, and a bounded process/cwd snapshot. No dataset content hashes were taken. Fifty-five paths passed every check and were moved; 18 were kept. The archive `/home/mingo/mingo-audit-archive` was created mode `0700` on device 66306; exclusive plan and append-only journal files are mode `0600`. The plan records all 73 candidates and their decisions at `/home/mingo/mingo-audit-archive/H002R-plan.json`. The fsynced write-ahead journal is `/home/mingo/mingo-audit-archive/H002R-journal.jsonl` (111 records: start, 55 before-rename, 55 verified-move).

All 55 moves used Linux `renameat2(RENAME_NOREPLACE)` on the same filesystem; there was no copy fallback or overwrite. For each, the journal records the original and archived paths, device and inode. Post-move verification confirmed all 55 destinations remain directories with the original device/inode and every old source path is absent. The candidate trees contained no symlinks; internal file contents and hard links were preserved by the same-filesystem rename. H001 allocated-byte estimate represented by moved directories: **2,864,222,208 bytes** (not freed; data remains on the same filesystem).

Moved basenames (each from `/home/mingo/` to `/home/mingo/mingo-audit-archive/`):

```text
mingo-pr4-operations-bs4dbm0f
mingo-pr4-operations-9dw8df_9
mingo-pr4-operations-uybcderz
mingo-pr4-audit-resources-kz295iqi
mingo-pr5-replay-preserved.vrVbg2
mingo-pr5-replay-preserved.Xc3eUS
c005-evidence
c006-evidence
c007-evidence
e001-task0-replay-20261207
e002-task1-replay-20261207
e003-forward-activity-20261207
e004-task2-essential-20261207
e005-task2-visible-calibration-20261207
e006-g-y-geometry-20261208
e007-h-timing-holdout-20261208
e008-task3-essential-20261208
e009-s001-20261208
e009-r-task4-essential-20261208
e009-task4-essential-20261208
s002-rounded-slewing-20261208
l001-fitted-lake-20261208
s003-generation-validation-20261208
s003-generation-retry-validation-20261208
s003-generation-retry2-validation-20261208
s003-two-arm-20261208
s003-final-reconstruction-validation-20261208
s003-geometry-truth-20261208
s004-slew-identification-20261208
s004-slew-identification-retry-20261208
l002-direct-lake-validation-20261208
l003-append-lake-validation-20261208
l004-fitted-reader-validation-20261208
s005-lake-slowness-20261208
s005-histogram-validation-20261208
o001-essential-guide-20261208
o002-essential-provenance-20261209
o003-essential-dependencies-20261209
o004-essential-batch-20261209
j001-central-join-policy-20261209
j002-joint-calibration-20261209
j003-essential-row-contract-20261209
j004-compact-schema-20261209
j005-cartesian-residuals-20261209
a001-ancillary-20261209
a001-fix-rerun-20261209
a001-real-data-20261209
m001-multistation-20261209
r002-ingress-preflight-20261209
r003-compact-gates-20261209
r004-step1-release-20261210
r006-step1-release-20261210
r006r-step1-release-20261210
r006r2-step1-release-20261210
r007-step1-equivalence-20261210
```

The 18 skipped entries and reasons are recorded individually in the plan. `mingo-pr5-baseline-replay.sTf1ze` and `a001r-png-evidence` are registered worktrees. `c008-r1-run-n9ke1i3k`, `c010-candidate-nd1lg87z`, `c011-tdif-20261207T103732Z`, `c012-application-20261207T112722Z`, `c013-task2-20261207T120344Z`, `c014-task4-20261207T122515Z`, `c015-run-20261207T`, `c016-stage1-step2-20261207TULu1ag`, `c017-stage1-chain-20261207Tyd8QMV`, `c018-step2-reference-20261207T911475a`, `c020-task2-pair-event-20261207T150402Z`, `c021-task2-calibrated-source-20261207T`, `c023-task2-strip-local-20261207T154112Z`, `c024-r1-replay-u93xheax`, `c025-task2-9t2af2gv` and `c026-linear-replay-20261207` contain registered worktrees/nested Git metadata. Eight among those also have current path-pointer references. Every skipped source remains at its original path; no pointers were rewritten.

No production path or `/home/data` contents were accessed. No file or dataset was deleted, copied, compressed or hashed; no Git worktree or branch was modified; no H003/H004 work was done. H002R status: **EXECUTED**. Next responsible agent: CHATGPT. Stop here.


## H002R independent acceptance (ChatGPT)

Reviewed actual committed report 88d2b751bb7c650a8e92d473334776301e95de61 and independently compared the 73 authorized names to the 55 reported unique moved names: all 55 in allowlist, exact 18-name complement matches exclusions, no extra names. Reported 2,864,222,208 B (~2.67 GiB) relocated, not freed, 55 same-device/inode verifications, no symlinks, no copies/deletions, all protected roots retained. 2.21s exit0. Original H001 manifest preserved; SHA256 and 111-record journal reported. Local H002R-plan.json and H002R-journal.jsonl not directly accessible through GitHub; accept reported outcome, do not claim independent local inode/hash verification. Main 99767170d6f8a111c33cff456a3e642fa7a06db6 unchanged, main CI/deploy success, candidate and PR5 unchanged. Historical path mappings recorded in handover and private journal. No further non-Git pass authorized.

## H003A — EXECUTED: first reversible clean historical linked-worktree consolidation

User explicitly authorized H003A and requested expediting consolidation. Goal: reduce top-level Git checkout clutter by moving only eligible clean, inactive, top-level historical linked worktrees into /home/mingo/mingo-audit-archive/worktrees/<original-basename>. This is preservation by relocation, not worktree retirement or disk reclamation. Unlike H002R, Git's shared worktree registration metadata will necessarily change, potentially under /home/mingo/mingo-computing/.git; authorization must cover that metadata only, never the canonical checked-out files, index, HEAD, config, services or production data. No branch deletion, force, prune, clean, reset, stash manipulation, submodule changes, content copying/compression, or production synchronization.

Selection: exact top-level /home/mingo/<basename> directory records in original H001 manifest intersect current git worktree list --porcelain -z, excluding canonical/main, active rewrite, task2 contract, protected c007-coin/c007-self, mingo-c003-normal-current, j006/R001/R007R reference roots, all 17 historically dirty roots and any newly dirty root, locked/prunable/missing registrations, any root with nested checkout/Git metadata, submodules, mounts, active process or unresolved live pointer/dependency, foreign device or escaping relative symlink. Non-Git and unknown entries remain untouched. Include only exact manifest path matches, not new paths inferred from prefixes or default H001 classification; use a derived explicit decision list. Nested worktree parents (16 excluded in H002R) and /tmp registrations are out of scope. H001's 49 inspected linked roots imply at most 32 historically clean roots before all exclusions, not a confirmed eligible count.

Preflight from clean isolated rewrite; fetch origin and ff-only, pin main and candidate as in H002R. Read original H001 manifest and H002R journal without modifying them. Verify current worktree registry and common Git dir, current branch/HEAD, all local branch refs including both local-only release commits, stash SHA, canonical checkout HEAD and status read-only (GIT_OPTIONAL_LOCKS=0), all current worktree status including untracked files for candidate roots. Preserve ignored files intact: record bounded ignored-path listing and root dev/inode before and after, no deletion or content hashing of datasets. Exclude candidates with submodules, nested .git (other than expected root .git link file), unexpected registration/HEAD, lock, prunable flag, dirty/untracked status, or external relative links that would change semantics. Ignore historical absolute path mentions only if clearly provenance and map them; never move live dependencies or rewrite existing pointers. Do not follow symlinks or enumerate production files or data. Check process cwd/command and readable open-file path references immediately before moves; uncertainty means KEEP. Preflight all candidates before any move, derive exact non-colliding destinations in existing verified private archive, create worktrees subdir only if nonempty eligible set; all same-device, real dirs, owned by current user, no symlinks/mounts. Use Git's ordinary git worktree move <exact-source> <exact-destination> (no --force, no plain mv, no remove) from isolated rewrite, only where destination absent and no concurrent Git operation; if git rejects stop, do not repair. Write exclusive fsynced H003A plan and append-only journal before/after each move with source/destination, original device/inode, branch/detached HEAD, expected Git metadata, status and ignored-path evidence. Verify old path absent, original inode/device, destination registered at same HEAD/branch, clean status and unchanged ignored-path listing; ensure other registrations, local refs, stash, canonical checkout HEAD/status and remote pins unchanged. Record reverse operation git worktree move <destination> <source>, no automated rollback. Bound execution to 120s and session 5min; stop on first unexpected failure or timeout and report actual partial state, no retries. No new archive if no eligible paths. Report exact moved/skipped names, reasons, H001 usage moved (not freed), journal, elapsed time, verified registration counts and preservation results. Commit only live handover once, verify remote/clean rewrite. H003B nested/dirty worktree treatment and eventual retirement/deletion require separate reviewed preservation plans and approval. Execution authority is limited to this H003A READY packet. To expedite, process the entire eligible batch in one bounded invocation, reusing H001/H002R evidence and checking only safety-critical current state. Do not repeat already accepted inventories or scientific tests. Report a compact exact moved/skipped list and the remaining obstacles to final consolidation; do not extend to dirty/nested worktrees, retirement, deletion or production updates without separate authority. If time budget expires, retain partial journal and stop. No unnecessary intermediate handovers.


## H003A execution record — clean linked-worktree relocation

Synced on `/home/mingo/mingo-step1-essential`, branch `rewrite/step1-essential`. Starting HEAD `e1c9176300843c01847a3ca0ec8bde103ea0380f`; `git fetch origin` and `git merge --ff-only origin/rewrite/step1-essential` exited 0, advancing to packet-start HEAD `1dccccfe938c4cd695cfdfdaf252d73b9719ad53`. Verified `origin/main=99767170d6f8a111c33cff456a3e642fa7a06db6`, candidate `76d118700797af07fdbb731a93a1b1009cc6e8a1`, correct branch and clean rewrite tree.

The single bounded operation `timeout 120s /usr/bin/python3 -` exited 0 in 6.694 s. It reused the H001 inventory and confirmed H002R’s 55 verified moves from its journal. The 49 exact top-level H001 Git worktree roots were rechecked for current registration, clean tracked/untracked status, ignored-path listing, nested Git metadata/submodules, mounts/devices, symlink semantics, live path pointers and process cwd/command/readable open-file references. Twenty-seven were eligible; 22 were retained. All current per-worktree ignored-path listings were captured and remained unchanged across each move.

Moved via `git worktree move` to `/home/mingo/mingo-audit-archive/worktrees/<basename>` (all on device 66306):

```text
a001r-png-evidence
c005-normal
c006-normal
mingo-c002-empty-coin.fisPgD
mingo-c002-empty-self.wBCwFZ
mingo-c002-normal-current
mingo-c002-zero-coin.3bW44v
mingo-c002-zero-self.dpslRY
mingo-c003-empty-coin
mingo-c003-empty-self
mingo-c003-inactive-coin
mingo-c003-inactive-self
mingo-dec6-baseline.dLedta
mingo-dec6-empty.31DBAQ
mingo-dec6-normal.aEynYW
mingo-dec6-second-after.wxnATa
mingo-dec6-second-before.PNbI9J
mingo-final-zero-coin.RaLJ9O
mingo-final-zero-self.fr9Deq
mingo-inactive-followup.CcAmfP
mingo-pr5-baseline-replay.sTf1ze
mingo-projection-followup.NuMTfE
mingo-second-followup.um5emr
mingo-serial-after.GsaG9T
mingo-serial-before.l7jFOF
mingo-station2-after.We2wJc
mingo-station2-before.lglxC4
```

All 27 source paths are absent; all destinations are registered at their original HEAD/branch and have the same root device/inode, clean status and unchanged ignored-path listing. The H003A plan is `/home/mingo/mingo-audit-archive/worktrees/H003A-plan.json`; the fsynced journal is `/home/mingo/mingo-audit-archive/worktrees/H003A-journal.jsonl`. The journal has 55 records (start plus 27 before/verified pairs). The moved paths represent **7,974,785,024 bytes** of H001 allocated usage, not freed; relocation remains on the same filesystem. Directory contents were not copied or hashed, so tracked, ignored and hard-linked content stays intact.

Skipped top-level H001 roots (all remain in place): dirty/untracked and historically dirty—`c005-make-topology`, `c005-make-tsum`, `c005-null-control`, `c005-null-list-tsum`, `c005-null-scalar-topology`, `c006-null-A`, `c006-null-B`, `c006-null-C`, `mingo-c002-stage2-pair`, `mingo-dec6-full.M0kxtT`, `mingo-dec6-full.VOpp6H`, `mingo-dec6-joined-false.JTKGBW`, `mingo-dec6-joined-true.R8i3Po`, `mingo-dec6-task4-compact-after.tCDFaq`, `mingo-dec6-task4-compact-before.6S6SQ9`, `mingo-zero-replay.oUMVzV`, `mingo-zero-self-replay.zfTkuv`; protected—`c007-coin`, `c007-self`, `mingo-c003-normal-current`, active `mingo-step1-essential`, and `mingo-task2-contract`. Full per-root status, ignored paths, refs and reasons are preserved in the plan.

Post-move checks confirmed 83 worktree registrations before/after, all branch refs unchanged, stash SHA `7bee1b87122c6f031136bf6ace5188a7ec722efa` unchanged, and canonical `/home/mingo/mingo-computing` still on `main` at `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4` with unchanged clean status. The only H001-versus-current registry HEAD difference is the expected `mingo-step1-essential` rewrite advancement from earlier audit commits; there were no extra registrations. Git necessarily updated linked-worktree registration metadata in the shared `/home/mingo/mingo-computing/.git`; the production checkout files, index, HEAD, config and data were not modified. No deletion, branch retirement, H003B/H004 work or production synchronization occurred.

Remaining consolidation obstacles: 17 dirty worktrees and five protected top-level worktrees listed above; 16 nested-worktree parent roots retained by H002R (their child worktrees remain registered in place); and two `/tmp/c009-task2-901rztim` worktree registrations outside this H003A scope. The canonical production main checkout also remains separate and unchanged. H003A status: **EXECUTED**. Next responsible agent: CHATGPT. Stop without running later packets.

## H003A independent acceptance (ChatGPT)

Reviewed committed report b33e999224bc6205f3309fb02bbf1bd1a6a3f65f; exact 27 unique moved names, 22 exclusions = 49 inspected top-level linked roots. Local journal/plan not directly accessible; accept reported inode/device, HEAD/branch, clean status and ignored-list checks; 83 registrations, stash 7bee1b87122c6f031136bf6ace5188a7ec722efa and branch refs unchanged. Canonical checkout still 4e9a1d0; origin/main 99767170d6f8a111c33cff456a3e642fa7a06db6, candidate 76d1187, PR5 unchanged; main CI/deploy success. Across H002R/H003A 82 top-level directories relocated, 10,839,007,232 B (~10.09 GiB) H001 allocated estimate, not freed. No further clean-worktree pass needed.

## H003B — BLOCKED/PARTIAL: final reversible historical workspace consolidation

User explicitly authorized the entire remaining archival scope below and emphasized removing the excessive top-level directory count. Execute this final archival pass, not deletion or production synchronization. Retain canonical /home/mingo/mingo-computing (checked-out contents/index/HEAD/config/services untouched), active /home/mingo/mingo-step1-essential, /home/mingo/data, all maintenance/cleanup scripts and records, H001 inventory, personal directories, dotfiles, pytest scratch, /tmp registrations and unknown paths. Existing archive and prior journals remain intact. Necessary shared Git worktree registration updates only. No force, remove, prune, clean, reset, stash manipulation, branch deletion, commit/push of dirty historical files, submodule change, production access, dataset copying/compression/hashing or new reconstruction. No later deletion stage required merely to tidy HOME; disk reclamation separately authorized if desired.

Authorized candidate scope: (1) exact 17 dirty top-level basenames and four historical protected linked roots c007-coin, c007-self, mingo-c003-normal-current, mingo-task2-contract from H003A report (active rewrite excluded); (2) exact 16 nested-worktree parent basenames excluded by H002R, intersect registered child paths and original manifest, no other nested path groups; (3) three remaining pinned historical non-Git reference roots j006-task-local-lake-20261209, r001-release-preflight-20261209, r007r-step1-equivalence-20261210, only if not Git roots/nested and no live dependency; (4) historical regular audit pointer/evidence files present in exact H001 records, c011/c012/c013/c014 latest-path, c016/c017/c018/c020 current-path, c013_agents_readback.txt, c019-monitoring-results.txt, c019-monitoring-evidence.json, codex-continuation-note-fd3b96.diff, only if inactive, not maintenance, and target mappings known. No wildcard mutation. Historical protected references may be relocated only if original and new paths are journaled, pinned DAT/dictionary/reference artifacts remain intact by inode and same-device moves, no active dependency; if unsure retain. Preserve PR5 branch and history regardless of relocation.

Use prior H001/H002R/H003A data; no full repeat inventory. Preflight exact source records and fresh registration/HEAD/status/ignored listings, mount/device/symlink/open-file/process checks and existing pointers as in H003A. Historical pointers are provenance only if verified; do not rewrite them, map their original targets, retain if active/unclear. For dirty worktrees preserve entire directory with ordinary git worktree move only, no --force; record before/after status --porcelain=v1 -z --untracked-files=all, SHA256 of binary full-index git diff (unstaged) and git diff --cached (staged), index checksum if feasible without changing index, ignored and untracked path listings and root dev/inode, HEAD and branch/detached registration; compare exact before/after and stop on unexpected differences. No copying or hashing full datasets. Git may reject moves of some roots: fail closed, journal partial progress, no repair/force. For 16 nested groups, preflight all registered children before moving any in that group; exclude submodules, nested children within other registered children, missing/locked/prunable roots, live dependencies or uncertain relative-link semantics. Move child worktrees individually through git worktree move to archive/worktrees/nested/<original-parent>/<relative-child-path> (preserve relative hierarchy among children), then verify no registered or unregistered Git metadata remains beneath parent; only then atomic rename the residual parent to archive/<parent-basename>. Map child original path to its separate archived location using longest-prefix mapping, parent to residual archive location. Do not plain-move any parent containing registered Git metadata; do not move a group if splitting it changes live/relative path semantics. Skip unsafe groups intact. Top-level linked roots use archive/worktrees/<basename>. Non-Git reference roots and regular historical files use archive/<basename>. All destinations must be absent, same device, no mounts/symlinks, owned by current user, no overwrite. Use H002R renameat2(RENAME_NOREPLACE) for non-Git paths and H003A Git-aware moves for linked roots. Preflight all planned groups before mutation; one exclusive H003B-plan.json and fsynced journal under archive with source/dest, dev/inode, git verification, reverse operation, known pointer mapping; fsync parents. Preserve exact registration count, all local refs including two earlier local-only candidate commits, stash SHA, canonical checkout state; compare before/after. One bounded script timeout 120s, stop/review within 5min; safe partial completion acceptable, report exact skipped reasons and remaining top-level audit paths. No automatic rollback or retries after unexpected failure. Commit only handover, verify rewrite and remote refs, stop. Execute this READY packet only. Prioritize removal of eligible top-level clutter; process every independently safe group within the bounded invocation, not merely one example. Before the first mutation distinguish ordinary preflight exclusions from unexpected execution errors: skip the former and process the remaining eligible groups; stop on the latter. At end provide an exact current top-level directory listing (names only, no recursive scan, no symlink traversal), counts of removed top-level entries and remaining audit-related directories with specific reasons, and count of registrations. No additional inventory or intermediate packet needed. After completion, review remaining genuinely active/protected paths and close organizational consolidation without additional cleanup stages unless user explicitly requests disk-space recovery or production synchronization.


## H003B execution record — partial relocation; stopped on driver exception

Synced in `/home/mingo/mingo-step1-essential` on `rewrite/step1-essential`. Starting local revision before fetch/fast-forward: `b33e999224bc6205f3309fb02bbf1bd1a6a3f65f`; `git fetch origin` exited 0 and `git merge --ff-only origin/rewrite/step1-essential` exited 0, reaching packet-start revision `7f9f7ab93acf5228968bce3baaf7e7e1a77e95e8`. At packet start the worktree was clean and local rewrite matched origin. Final handover revision is this commit; its exact object ID is verified in the final response and remote check.

The bounded execution was `timeout 120s /usr/bin/python3 -` (inline H003B archival driver), exit **1** after about **5.7 s**. It wrote the exclusive plan and append-only journal before relocating anything. Plan: `/home/mingo/mingo-audit-archive/H003B-plan.json`; journal: `/home/mingo/mingo-audit-archive/H003B-journal.jsonl`. The plan contains 17 eligible `MOVE` actions and 35 normal `KEEP` preflight exclusions. The driver completed and verified four top-level worktree moves and four nested C008 child moves. It then raised `AttributeError: 'dict' object has no attribute 'startswith'` while testing for registered descendants beneath `/home/mingo/c008-r1-run-n9ke1i3k`; the code iterated registration records as strings. Per packet, this unexpected error ends mutation; no retry, repair, rollback or further move was attempted.

Verified moves (same device 66306, source absent, original device/inode retained at destination; all eight have `MOVED_VERIFIED` journal records):

| Source | Destination | Inode |
| --- | --- | ---: |
| `/home/mingo/c007-coin` | `/home/mingo/mingo-audit-archive/worktrees/c007-coin` | 6846827 |
| `/home/mingo/c007-self` | `/home/mingo/mingo-audit-archive/worktrees/c007-self` | 6852957 |
| `/home/mingo/mingo-c003-normal-current` | `/home/mingo/mingo-audit-archive/worktrees/mingo-c003-normal-current` | 6426235 |
| `/home/mingo/mingo-task2-contract` | `/home/mingo/mingo-audit-archive/worktrees/mingo-task2-contract` | 5383531 |
| `/home/mingo/c008-r1-run-n9ke1i3k/coin-after` | `/home/mingo/mingo-audit-archive/worktrees/nested/c008-r1-run-n9ke1i3k/coin-after` | 6947461 |
| `/home/mingo/c008-r1-run-n9ke1i3k/coin-before` | `/home/mingo/mingo-audit-archive/worktrees/nested/c008-r1-run-n9ke1i3k/coin-before` | 6855109 |
| `/home/mingo/c008-r1-run-n9ke1i3k/self-after` | `/home/mingo/mingo-audit-archive/worktrees/nested/c008-r1-run-n9ke1i3k/self-after` | 6951562 |
| `/home/mingo/c008-r1-run-n9ke1i3k/self-before` | `/home/mingo/mingo-audit-archive/worktrees/nested/c008-r1-run-n9ke1i3k/self-before` | 6856533 |

Post-stop read-only verification: 8/8 journaled destinations retain recorded device/inode and all source paths are absent; Git reports 83 worktree registrations, equal to plan baseline; all seven pinned branch refs equal their pre-run values; stash remains `7bee1b87122c6f031136bf6ace5188a7ec722efa`; canonical `/home/mingo/mingo-computing` remains at `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4` with empty porcelain status. No scientific source, production checkout content, production data, or Git branch refs were changed. Git worktree registration metadata was necessarily updated for the eight moved worktrees.

The 35 normal preflight exclusions remained untouched: 17 dirty top-level worktrees (dirty/untracked state is explicitly permitted by H003B only when fingerprinted and moved); 12 nested groups with dirty/nonignored untracked children; and six path-pointer files whose target had no approved archive mapping. After the exception, the following planned actions were not run: residual C008 parent and nested groups C010, C012, C014; three pinned non-Git reference directories `j006-task-local-lake-20261209`, `r001-release-preflight-20261209`, `r007r-step1-equivalence-20261210`; and six eligible regular evidence files `c012-latest-path`, `c014-latest-path`, `c013_agents_readback.txt`, `c019-monitoring-results.txt`, `c019-monitoring-evidence.json`, `codex-continuation-note-fd3b96.diff`. The C008 parent remains under `/home/mingo` after its four child worktrees moved. No eligible path was deleted or copied. H003B is **BLOCKED/PARTIAL**, not complete. Next responsible agent: **CHATGPT** to review this actual failure and decide whether to prepare a corrected, explicitly resumed packet. No later packet executed.

At the end of the run there were four fewer top-level home entries, all four historical linked worktrees listed above. The exact top-level `/home/mingo` entry listing after the partial execution (names only):

```text
.MINGO_ANALYSIS_STATIONS.preoffload-2026-11-05
.Xauthority
.bash_history
.bash_logout
.bashrc
.cache
.cdsapirc
.codex
.config
.copilot
.dotnet
.gitconfig
.lesshst
.local
.npm
.profile
.python_history
.safe-mingo-computing
.ssh
.sudo_as_admin_successful
.vscode-server
.w3m
.wget-hsts
.xsession-errors
Desktop
STRATOS_XY_DIRECTORY
TIDPAN_2026
c005-make-topology
c005-make-tsum
c005-null-control
c005-null-list-tsum
c005-null-scalar-topology
c006-null-A
c006-null-B
c006-null-C
c008-r1-run-n9ke1i3k
c010-candidate-nd1lg87z
c011-latest-path
c011-tdif-20261207T103732Z
c012-application-20261207T112722Z
c012-latest-path
c013-latest-path
c013-task2-20261207T120344Z
c013_agents_readback.txt
c014-latest-path
c014-task4-20261207T122515Z
c015-run-20261207T
c016-current-path
c016-stage1-step2-20261207TULu1ag
c017-current-path
c017-stage1-chain-20261207Tyd8QMV
c018-current-path
c018-step2-reference-20261207T911475a
c019-monitoring-evidence.json
c019-monitoring-results.txt
c020-current-path
c020-task2-pair-event-20261207T150402Z
c021-task2-calibrated-source-20261207T
c023-task2-strip-local-20261207T154112Z
c024-r1-replay-u93xheax
c025-task2-9t2af2gv
c026-linear-replay-20261207
cleanup_old_parquets.py
codex-continuation-note-fd3b96.diff
data
h001-consolidation-inventory-20261210.json
j006-task-local-lake-20261209
mingo-audit-archive
mingo-c002-stage2-pair
mingo-computing
mingo-dec6-full.M0kxtT
mingo-dec6-full.VOpp6H
mingo-dec6-joined-false.JTKGBW
mingo-dec6-joined-true.R8i3Po
mingo-dec6-task4-compact-after.tCDFaq
mingo-dec6-task4-compact-before.6S6SQ9
mingo-step1-essential
mingo-zero-replay.oUMVzV
mingo-zero-self-replay.zfTkuv
p001-retention-preview-20261209
p005-retention-window-20261209
p005r-retention-window-20261210
parquet-age-cleanup-20261210
parquet_cleanup_20261210T072559Z_2838902
parquet_cleanup_20261210T072722Z_2852821
parquet_cleanup_20261210T075523Z_2987466
pytest-of-mingo
r001-release-preflight-20261209
r007r-step1-equivalence-20261210
snap
```

## H003B independent review and H003BR — BLOCKED: preflight driver schema error

Reviewed committed report 5dc1498c345f6da7bf24591e96747c1cb4b17964 (only this handover changed). Accept eight verified moves, four top-level and four C008 children, not entire H003B. Cumulative 86 historical top-level directories relocated; no storage reclamation claimed. Main/candidate/PR5 refs and main CI/deploy unchanged. Actual local plan/journal not directly accessible; use them locally and retain unchanged. H003B was stopped correctly after driver AttributeError, but its dirty-state preflight also contradicted the explicitly approved packet by treating dirty/untracked status alone as exclusion. Neither issue warrants additional user approval. Resume only this existing authorized archival scope; H003B is superseded by H003BR, with all original preservation and isolation constraints retained except the corrected driver/classification logic below.

1. Start clean rewrite, fetch/ff-only, verify pins as in H003B. Read original H001, H002R/H003A records and H003B plan/journal read-only. Reconcile each of eight MOVED_VERIFIED entries with current registry, old source absent, dest dev/inode, HEAD/branch and recorded status/fingerprints. Verify unchanged other registrations, canonical checkout state, local refs including two local-only candidates and stash. If reconciliation fails stop before mutation. Never replay a completed move. C008 residual parent is explicitly eligible for review without requiring its four children to still exist there; after checking archived children and zero remaining registered/unregistered Git metadata, mount, symlink, process and dependency safety, archive residual parent using original destination. Keep the four top-level archived roots in place; no repeated move or rollback.

2. Correct registration parser before any filesystem mutation. Parse git worktree list --porcelain -z into typed records containing absolute worktree path, HEAD, optional branch, detached/locked/prunable flags; normalize paths explicitly to pathlib.Path (or strings) from actual record path field, not whole dict. Descendant check uses path equality or parent in child.parents, not string startswith (which also misclassifies sibling prefix paths). Exercise this exact helper on a synthetic dictionary record, sibling-prefix path, exact match, nested child and empty descendants; also run against actual C008 registry and confirm zero source descendants. No source/repo test modifications or pytest; local driver sanity assertions only. If parser shape ambiguous stop before mutation. Use this same normalized registry for preflight, per-move verification and final post-check.

3. Rebuild remaining candidate decisions from exact H003B authorization list and H001 manifest, not H003B's erroneous KEEP labels. Remaining directory candidates: exact 17 dirty top-level roots and 16 original nested parent groups (C008 residual plus 15 others), plus three pinned non-Git reference roots; four previously moved historical top-level worktrees excluded as complete. No new names. Dirty/staged/unstaged/untracked status by itself is **not** a reason to exclude either top-level or nested worktree under this packet. Git worktree move ordinarily supports dirty linked worktrees without --force. Fingerprint before/after: HEAD/branch, porcelain -z status including untracked, binary full-index unstaged and cached diff SHA256 with --no-ext-diff --no-textconv, ignored and untracked path listings, root inode/device, index checksum if feasible without changing index. For untracked/ignored files preserve full tree by same-device move; no content hashing of whole datasets. Use read-only git options/no optional locks; verify exact dirty fingerprints after relocation. If fingerprint can't be computed within bounds or actual other safety criterion fails retain specific path/group. Do not blanket-exclude historical dirty states, and never invoke --force or alter tracked files to facilitate move. Preflight every child of each nested parent including dirty children; preserve topology and check residual parent only after all children safely relocated. Use existing H003B destination layout and longest-prefix historical mapping, not a new layout. No group splitting if live/relative path semantics cannot be preserved. Confirm old pointers are historical vs active; plan prospective mappings for groups eligible to move, then archive only pointer/evidence files whose targets are confirmed mapped after all directory moves. Six previously excluded pointer files may qualify if their targets move in this pass. If mapping not established retain. No pointer rewriting or symlink substitute. Retain active rewrite, canonical production, maintenance, unknown entries, H001 inventory, personal directories, pytest scratch, /tmp registrations. Existing scope is up to 36 remaining top-level directories and 12 historical regular files, not a mandate to move unsafe entries.

4. Preflight exact plan and destination conflicts, prior completed moves, parser/fingerprint checks before first mutation; ordinary exclusions are not execution errors. Process every independently safe group in one bounded invocation, not just first example. Use new exclusive H003BR-plan.json and H003BR-journal.jsonl, never overwrite H003B files. Journal fsync before/after each operation, same-device Git-aware moves and non-Git renameat2(RENAME_NOREPLACE) only; preserve inodes, refs, stash, registration count, canonical HEAD/status. Verify all recorded completed and newly moved paths; stop on first unexpected execution failure, no auto retry or rollback, report partial state. Original 120s bounded command and 5min session; no scientific tests or new inventory beyond safety checks and final top-level names. Report exact newly moved top-level dirs, nested child moves, regular files, retained dirs with specific safety reasons, total original dirs removed, actual final visible top-level directory listing (no hidden entries needed), and final registration count. Commit only handover, push once, verify remote/clean rewrite. Close organizational consolidation after this batch unless concrete remaining safety issue requires user decision; no extra cleanup stages or production updates. No deletion authorized.


## H003BR execution record — blocked before mutation

Synced in `/home/mingo/mingo-step1-essential`, branch `rewrite/step1-essential`. `git fetch origin` exited 0; `git merge --ff-only origin/rewrite/step1-essential` exited 0, advancing from `5dc1498c345f6da7bf24591e96747c1cb4b17964` to packet-start revision `5492a1cf1e2cbeed2d3496d5ed43dcea2c73412a`. The checkout was clean and local/remote HEAD matched before work.

Read-only H003BR reconciliation verified that all eight H003B `MOVED_VERIFIED` entries remain at their recorded destinations and inodes, with their original sources absent and registrations preserved. The Git worktree count remains 83. The first bounded invocation, `timeout 120s /usr/bin/python3 -u /tmp/h003br_driver.py`, exited **1** before creating an H003BR plan or journal and before any archival mutation. Python traceback: `KeyError: 'HEAD'` at `/tmp/h003br_driver.py`, when reading `old['canonical_main_before']['HEAD']`. The actual H003B plan schema stores `canonical_main_before` keys `branch`, lowercase `head`, and `status_b64`; the preflight driver incorrectly assumed uppercase `HEAD` and `status_hex`. Confirmed read-only afterward: `/home/mingo/mingo-audit-archive/H003BR-plan.json` and `H003BR-journal.jsonl` do not exist; registration count is still 83; visible `/home/mingo` listing is unchanged. No H003BR directory or file was moved. No production, scientific source, branch refs, or data were modified.

H003BR directs stopping on the first unexpected execution failure. Therefore I did not edit or rerun the temporary driver, create a replacement plan, or retry any operation. This is a driver/preflight blocker rather than a safety-based exclusion: none of the remaining eligible candidates was evaluated to completion or moved. The 17 dirty worktrees, 16 nested parents, three non-Git reference directories and 12 historical files remain in place, except the eight prior relocations already recorded under H003B. Next responsible agent: **CHATGPT** to correct the schema handling and issue the next authorized execution packet. H003BR status: **BLOCKED**.

Current visible `/home/mingo` entry listing (names only; hidden entries omitted as authorized):

```text
Desktop
STRATOS_XY_DIRECTORY
TIDPAN_2026
c005-make-topology
c005-make-tsum
c005-null-control
c005-null-list-tsum
c005-null-scalar-topology
c006-null-A
c006-null-B
c006-null-C
c008-r1-run-n9ke1i3k
c010-candidate-nd1lg87z
c011-latest-path
c011-tdif-20261207T103732Z
c012-application-20261207T112722Z
c012-latest-path
c013-latest-path
c013-task2-20261207T120344Z
c013_agents_readback.txt
c014-latest-path
c014-task4-20261207T122515Z
c015-run-20261207T
c016-current-path
c016-stage1-step2-20261207TULu1ag
c017-current-path
c017-stage1-chain-20261207Tyd8QMV
c018-current-path
c018-step2-reference-20261207T911475a
c019-monitoring-evidence.json
c019-monitoring-results.txt
c020-current-path
c020-task2-pair-event-20261207T150402Z
c021-task2-calibrated-source-20261207T
c023-task2-strip-local-20261207T154112Z
c024-r1-replay-u93xheax
c025-task2-9t2af2gv
c026-linear-replay-20261207
cleanup_old_parquets.py
codex-continuation-note-fd3b96.diff
data
h001-consolidation-inventory-20261210.json
j006-task-local-lake-20261209
mingo-audit-archive
mingo-c002-stage2-pair
mingo-computing
mingo-dec6-full.M0kxtT
mingo-dec6-full.VOpp6H
mingo-dec6-joined-false.JTKGBW
mingo-dec6-joined-true.R8i3Po
mingo-dec6-task4-compact-after.tCDFaq
mingo-dec6-task4-compact-before.6S6SQ9
mingo-step1-essential
mingo-zero-replay.oUMVzV
mingo-zero-self-replay.zfTkuv
p001-retention-preview-20261209
p005-retention-window-20261209
p005r-retention-window-20261210
parquet-age-cleanup-20261210
parquet_cleanup_20261210T072559Z_2838902
parquet_cleanup_20261210T072722Z_2852821
parquet_cleanup_20261210T075523Z_2987466
pytest-of-mingo
r001-release-preflight-20261209
r007r-step1-equivalence-20261210
snap
```

## H003BR2 — EXECUTED: final authorized historical archival batch

H003BR report at 2c36369c1988113a7b86059b62b8f97a44c532aa confirms eight prior H003B moves reconciled, no new mutation; blocked by KeyError 'HEAD' in temporary /tmp/h003br_driver.py. Actual H003B plan canonical_main_before has branch, head, status_b64, not HEAD/status_hex. Main/candidate/PR5 and successful main checks unchanged. Accept factual blocker; prior H003BR superseded. No need for user reauthorization. User repeatedly requested completing home consolidation, not repeated micro-handoffs.

Retain exact H003B/H003BR authorized path scope, destination mapping, all preservation/isolation requirements, eight already-completed moves and existing immutable journals. Up to 36 remaining historical top-level directories and 12 regular files, never new paths, deletion or production checkout/data updates. Correct canonical snapshot using actual keys branch/head/status_b64, strictly decode base64 (validate=True) to original bytes and compare to current raw porcelain status bytes with matching Git flags; compare exact branch/head separately. Inspect actual local JSON keys/types for all consumed manifest, plan, journal and fingerprint records before accessing them; explicitly validate schema and required values, never substitute a guessed default or skip a preservation check. Do not edit historical records. Normalize worktree records/path comparisons as in H003BR; dirty status alone is not exclusion. Verify all branch refs and stash, canonical status, registrations and completed moves, with source/destination identity. If actual evidence differs stop or retain affected group as originally specified.

**Explicit local driver debugging exception to ordinary one-invocation/no-repair policy:** for this packet only, Codex may edit or replace the temporary archival driver in /tmp, inspect local small JSON schemas, run synthetic helper assertions, and rerun strictly read-only preflight to correct programming/schema/serialization errors before any archival mutation. No repository source/test edits. Separate preflight from apply structurally: preflight must not invoke git worktree move, rename, mkdir in source/archive trees, write live journal, or change Git/worktree metadata; may produce a private temporary plan in /tmp. Exercise real H001/H003A/H003B schemas and all code paths (including dirty fingerprints, nested descendant detection, pointer mappings, no-clobber checks, JSON serialization) using read-only actual state or synthetic fixtures; verify an exact complete plan, with normal unsafe exclusions, before apply. Fix ordinary driver bugs locally and rerun preflight within a maximum 5 minute overall debugging/archival budget, rather than stop for each KeyError/AttributeError. Do not relax safeguards, invent values, or bypass a real safety blocker. If unable to finish within budget report exact remaining issue. This explicit packet exception overrides previous stop-on-first-error rule only during nonmutating preflight; after first archival mutation, strict stop-on-unexpected-error applies, no retry/rollback. Apply once with a 120s bounded command and remaining overall budget; revalidate safety-critical state immediately before moves. Reuse prior evidence and avoid full inventory. Write new exclusive H003BR2-plan.json and H003BR2-journal.jsonl, fsync as specified; preserve all prior records. Complete all safe groups and report exact remaining visible top-level directory names, actual removed entries and reasons for any exclusions. Commit only handover once, verify remote and clean rewrite; return control. No scientific tests, new cleanup stages, branch retirement, deletion or production synchronization. If all eligible work completed, mark EXECUTED and recommend closure.


## H003BR2 execution record — completed reversible consolidation

Synced on `/home/mingo/mingo-step1-essential`, branch `rewrite/step1-essential`. Starting revision before sync: `2c36369c1988113a7b86059b62b8f97a44c532aa`; `git fetch origin` and `git merge --ff-only origin/rewrite/step1-essential` both exited 0, reaching packet-start revision `805a0b130a201feddb0bdff8357fc183e5fb371c`, clean and equal to origin. This handover is the final revision for the packet; its exact commit and remote match are included in the final response.

Validated actual H001, H003B plan, H003B journal and fingerprint field schemas before apply. Corrected only `/tmp/h003br_driver.py`; no repository source/test edits. Two read-only preflight programming assumptions were corrected under H003BR2 authority: the production snapshot schema uses `branch/head/status_b64`, and the rewrite ref had advanced through committed handovers after the H003B snapshot. The final read-only preflight (`H003BR2_PREFLIGHT_ONLY=1 timeout 120s /usr/bin/python3 -u /tmp/h003br_driver.py`) exited 0: parser/descendant helper assertions passed, eight earlier moves reconciled without replay, 17 dirty worktrees, 16 nested parent groups (27 remaining child worktrees), 3 non-Git reference roots and 12 files were eligible; no candidates were skipped. It confirmed zero registered descendants beneath the residual C008 parent and no readable process cwd/root/fd path references to candidates.

The apply command `timeout 120s /usr/bin/python3 -u /tmp/h003br_driver.py` exited 0 in **16.99 s**. New exclusive plan and fsynced journal: `/home/mingo/mingo-audit-archive/H003BR2-plan.json` and `/home/mingo/mingo-audit-archive/H003BR2-journal.jsonl`. The journal records 44 before/verified Git worktree moves, 16 before/verified nested-parent renames, 3 reference-directory renames and 12 regular-file renames; all 75 operations verified. All use same-device moves with original directory/file device and inode preserved, and all old source paths are absent. Dirty modifications were preserved: HEAD/branch, porcelain status including untracked files, unstaged/cached binary diff hashes, ignored/untracked path listings, index hash/inode and root inode/device matched before and after. No full dataset content was hashed or copied; same-filesystem renames preserve file contents and hard links.

**36 top-level directories relocated in this packet (no exclusions):**

Dirty linked worktrees (17):

```text
c005-make-topology
c005-make-tsum
c005-null-control
c005-null-list-tsum
c005-null-scalar-topology
c006-null-A
c006-null-B
c006-null-C
mingo-c002-stage2-pair
mingo-dec6-full.M0kxtT
mingo-dec6-full.VOpp6H
mingo-dec6-joined-false.JTKGBW
mingo-dec6-joined-true.R8i3Po
mingo-dec6-task4-compact-after.tCDFaq
mingo-dec6-task4-compact-before.6S6SQ9
mingo-zero-replay.oUMVzV
mingo-zero-self-replay.zfTkuv
```

Nested-worktree parent directories (16):

```text
c008-r1-run-n9ke1i3k
c010-candidate-nd1lg87z
c012-application-20261207T112722Z
c014-task4-20261207T122515Z
c011-tdif-20261207T103732Z
c013-task2-20261207T120344Z
c015-run-20261207T
c016-stage1-step2-20261207TULu1ag
c017-stage1-chain-20261207Tyd8QMV
c018-step2-reference-20261207T911475a
c020-task2-pair-event-20261207T150402Z
c021-task2-calibrated-source-20261207T
c023-task2-strip-local-20261207T154112Z
c024-r1-replay-u93xheax
c025-task2-9t2af2gv
c026-linear-replay-20261207
```

Pinned non-Git reference directories (3):

```text
j006-task-local-lake-20261209
r001-release-preflight-20261209
r007r-step1-equivalence-20261210
```

The 27 newly moved nested worktrees, each mapped to `/home/mingo/mingo-audit-archive/worktrees/nested/<parent>/<relative-path>`:

```text
/home/mingo/c010-candidate-nd1lg87z/worktree -> /home/mingo/mingo-audit-archive/worktrees/nested/c010-candidate-nd1lg87z/worktree
/home/mingo/c012-application-20261207T112722Z/worktree -> /home/mingo/mingo-audit-archive/worktrees/nested/c012-application-20261207T112722Z/worktree
/home/mingo/c014-task4-20261207T122515Z/coin -> /home/mingo/mingo-audit-archive/worktrees/nested/c014-task4-20261207T122515Z/coin
/home/mingo/c014-task4-20261207T122515Z/self -> /home/mingo/mingo-audit-archive/worktrees/nested/c014-task4-20261207T122515Z/self
/home/mingo/c011-tdif-20261207T103732Z/insufficient-make/worktree -> /home/mingo/mingo-audit-archive/worktrees/nested/c011-tdif-20261207T103732Z/insufficient-make/worktree
/home/mingo/c011-tdif-20261207T103732Z/invalid-file/worktree -> /home/mingo/mingo-audit-archive/worktrees/nested/c011-tdif-20261207T103732Z/invalid-file/worktree
/home/mingo/c011-tdif-20261207T103732Z/normal/worktree -> /home/mingo/mingo-audit-archive/worktrees/nested/c011-tdif-20261207T103732Z/normal/worktree
/home/mingo/c013-task2-20261207T120344Z/invalid -> /home/mingo/mingo-audit-archive/worktrees/nested/c013-task2-20261207T120344Z/invalid
/home/mingo/c013-task2-20261207T120344Z/normal -> /home/mingo/mingo-audit-archive/worktrees/nested/c013-task2-20261207T120344Z/normal
/home/mingo/c015-run-20261207T/run -> /home/mingo/mingo-audit-archive/worktrees/nested/c015-run-20261207T/run
/home/mingo/c016-stage1-step2-20261207TULu1ag/run -> /home/mingo/mingo-audit-archive/worktrees/nested/c016-stage1-step2-20261207TULu1ag/run
/home/mingo/c017-stage1-chain-20261207Tyd8QMV/run -> /home/mingo/mingo-audit-archive/worktrees/nested/c017-stage1-chain-20261207Tyd8QMV/run
/home/mingo/c018-step2-reference-20261207T911475a/run -> /home/mingo/mingo-audit-archive/worktrees/nested/c018-step2-reference-20261207T911475a/run
/home/mingo/c020-task2-pair-event-20261207T150402Z/baseline/run -> /home/mingo/mingo-audit-archive/worktrees/nested/c020-task2-pair-event-20261207T150402Z/baseline/run
/home/mingo/c020-task2-pair-event-20261207T150402Z/candidate/run -> /home/mingo/mingo-audit-archive/worktrees/nested/c020-task2-pair-event-20261207T150402Z/candidate/run
/home/mingo/c021-task2-calibrated-source-20261207T/run -> /home/mingo/mingo-audit-archive/worktrees/nested/c021-task2-calibrated-source-20261207T/run
/home/mingo/c023-task2-strip-local-20261207T154112Z/run -> /home/mingo/mingo-audit-archive/worktrees/nested/c023-task2-strip-local-20261207T154112Z/run
/home/mingo/c024-r1-replay-u93xheax/task2 -> /home/mingo/mingo-audit-archive/worktrees/nested/c024-r1-replay-u93xheax/task2
/home/mingo/c024-r1-replay-u93xheax/task3 -> /home/mingo/mingo-audit-archive/worktrees/nested/c024-r1-replay-u93xheax/task3
/home/mingo/c024-r1-replay-u93xheax/task4 -> /home/mingo/mingo-audit-archive/worktrees/nested/c024-r1-replay-u93xheax/task4
/home/mingo/c025-task2-9t2af2gv/coincidence -> /home/mingo/mingo-audit-archive/worktrees/nested/c025-task2-9t2af2gv/coincidence
/home/mingo/c025-task2-9t2af2gv/selftrigger -> /home/mingo/mingo-audit-archive/worktrees/nested/c025-task2-9t2af2gv/selftrigger
/home/mingo/c026-linear-replay-20261207/task1_coin_code -> /home/mingo/mingo-audit-archive/worktrees/nested/c026-linear-replay-20261207/task1_coin_code
/home/mingo/c026-linear-replay-20261207/task1_self_code -> /home/mingo/mingo-audit-archive/worktrees/nested/c026-linear-replay-20261207/task1_self_code
/home/mingo/c026-linear-replay-20261207/task2_coin_code -> /home/mingo/mingo-audit-archive/worktrees/nested/c026-linear-replay-20261207/task2_coin_code
/home/mingo/c026-linear-replay-20261207/task3_coin_code -> /home/mingo/mingo-audit-archive/worktrees/nested/c026-linear-replay-20261207/task3_coin_code
/home/mingo/c026-linear-replay-20261207/task4_coin_code -> /home/mingo/mingo-audit-archive/worktrees/nested/c026-linear-replay-20261207/task4_coin_code
```

The 12 historical regular files moved without rewriting their contents:

```text
c012-latest-path
c014-latest-path
c013_agents_readback.txt
c019-monitoring-results.txt
c019-monitoring-evidence.json
codex-continuation-note-fd3b96.diff
c011-latest-path
c013-latest-path
c016-current-path
c017-current-path
c018-current-path
c020-current-path
```

The eight earlier H003B relocations remain at their verified destinations and were not replayed. Cumulative H002R/H003A/H003B/H003BR2 directory relocations: **122 original top-level directories**. These are relocations, not reclaimed storage.

Post-apply read-only checks: 83 Git worktree registrations before/after; 44 moved Git worktrees registered at their new locations; all refs unchanged during the packet; stash remains `7bee1b87122c6f031136bf6ace5188a7ec722efa`; canonical `/home/mingo/mingo-computing` remains at `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4` with empty status. The production checkout/data were not modified. No deletion, copy, source/test change, branch retirement, main merge or later cleanup stage occurred.

Process scan found no readable cwd/root/fd path under a candidate. `/proc` denied fd-directory access for 270 PIDs during the apply-time preflight (the earlier inventory likewise recorded inaccessible process descriptors); this limits direct observation of those descriptors but produced no evidence of a candidate reference. No archival candidate was excluded on that basis. H003BR2 status: **EXECUTED**. No authorized H003BR2 candidate remains; only protected/unknown entries remain. Next responsible agent: **CHATGPT** for closure review.

Final visible `/home/mingo` entry listing (names only; hidden entries omitted per packet):

```text
Desktop
STRATOS_XY_DIRECTORY
TIDPAN_2026
cleanup_old_parquets.py
data
h001-consolidation-inventory-20261210.json
mingo-audit-archive
mingo-computing
mingo-step1-essential
p001-retention-preview-20261209
p005-retention-window-20261209
p005r-retention-window-20261210
parquet-age-cleanup-20261210
parquet_cleanup_20261210T072559Z_2838902
parquet_cleanup_20261210T072722Z_2852821
parquet_cleanup_20261210T075523Z_2987466
pytest-of-mingo
snap
```

## H003BR2 independent acceptance and closure (ChatGPT)

Reviewed committed execution report 49752e42304c334551d5307d5c6d468ffda3f8af, only this handover modified. Independently counted unique reported moved lists: 17 dirty top-level linked roots match H003A dirty exclusions, 16 nested parents match H002R nested exclusions, 3 authorized reference roots, 27 remaining nested child worktrees, 12 historical files; 18 final visible entries. 44 Git-aware moves + 16 residual parent renames + 3 reference renames + 12 file renames = 75 verified operations; cumulative 55+27+4+36=122 historical top-level directories and 12 regular files, 134/144 original H001 entries (~93.1%) relocated, not deleted or freed. All 79 historical linked worktrees relocated (27+8+44), 83 registrations retained (canonical, active rewrite and two /tmp registrations not moved). Local Codex reports exact dirty fingerprints, inode/device preservation, prior eight moves reconciled, refs and stash 7bee1b87122c6f031136bf6ace5188a7ec722efa preserved, canonical main 4e9a1d0 unchanged/clean. Apply exit0 in 16.99s. Local plan/journal not directly accessible via GitHub; acceptance relies on committed local report, not independent filesystem verification. Process fd access denied for 270 PIDs; no readable candidate reference found, but cannot certify absence of references from inaccessible descriptors. This limitation recorded; no further mutation needed. Remote main 99767170d6f8a111c33cff456a3e642fa7a06db6 unchanged and build/deploy/simulation checks success; candidate 76d1187 and PR5 c44b8ce unchanged. Organizational consolidation CLOSED, no additional H packets, no deletion or production synchronization requested. Remaining maintenance logs/script, H001 manifest, pytest scratch, personal paths, two /tmp registrations and active/canonical checkouts deliberately retained. Archive is same filesystem, not a backup or reclaimed capacity. Historical absolute paths resolved by longest-prefix mappings across immutable H002R, H003A, H003B and H003BR2 journals; do not silently reuse old paths. For future authorized scientific packets, require a single controlled private scratch/evidence root (e.g. /home/mingo/mingo-development/{scratch,evidence,worktrees}) rather than new top-level per-run directories; retain unique evidence, record exact artifact paths and explicit retention decisions, no automatic deletion. No new workspace created in this closure. Stage1 Step1 source release complete, local production still old, Step2 deferred per protocol. Await user's next explicit objective; no active READY packet.


## H005 — EXECUTED: final permanent home organization

User explicitly authorized the proposed organization of the remaining entries, not deletion or production changes. Single final batch; preserve all H003BR2 archive contents and historical journals. Stage1 Step1 source release accepted, no scientific tests. Main 99767170d6f8a111c33cff456a3e642fa7a06db6, release candidate 76d118700797af07fdbb731a93a1b1009cc6e8a1, PR5 c44b8cee314b2a20190a1332365e27cda946ad21 unchanged. The prior P001 manifest is an original approved historical candidate list, P005/P005R contain cron/config recovery backups and are blocked/deferred, parquet-age-cleanup contains a plan/partial journal and separate manual cleanup final state remains unverified. These are valuable evidence, not permission to execute retention. Leave all personal paths, data symlink, dotfiles, canonical /home/mingo/mingo-computing, /tmp registrations and unknown paths untouched. Existing archive historical worktrees/results need no further reshuffle. No inspection of production data, service changes, cron edits, script execution, signals, deletion, copies, compression, force, prune, clean, reset, branch retirement or new production operations.

Exact authorized source -> destination mapping (all relative to /home/mingo; no wildcard mutation):
- p001-retention-preview-20261209 -> mingo-audit-archive/maintenance/retention/p001-retention-preview-20261209
- p005-retention-window-20261209 -> mingo-audit-archive/maintenance/retention/p005-retention-window-20261209
- p005r-retention-window-20261210 -> mingo-audit-archive/maintenance/retention/p005r-retention-window-20261210
- parquet-age-cleanup-20261210 -> mingo-audit-archive/maintenance/cleanup/parquet-age-cleanup-20261210
- parquet_cleanup_20261210T072559Z_2838902 -> mingo-audit-archive/maintenance/cleanup/parquet_cleanup_20261210T072559Z_2838902
- parquet_cleanup_20261210T072722Z_2852821 -> mingo-audit-archive/maintenance/cleanup/parquet_cleanup_20261210T072722Z_2852821
- parquet_cleanup_20261210T075523Z_2987466 -> mingo-audit-archive/maintenance/cleanup/parquet_cleanup_20261210T075523Z_2987466
- cleanup_old_parquets.py -> mingo-maintenance/scripts/cleanup_old_parquets.py
- h001-consolidation-inventory-20261210.json -> mingo-audit-archive/manifests/h001-consolidation-inventory-20261210.json
- pytest-of-mingo -> mingo-development/scratch/pytest-of-mingo
- mingo-step1-essential -> mingo-development/worktrees/mingo-step1-essential

Create missing real private directories (mode0700) in mingo-development/{worktrees,scratch,evidence}, mingo-maintenance/scripts and mingo-audit-archive/{maintenance/retention,maintenance/cleanup,manifests} only after preflight. Existing destination parents must be same device, current-user owned, real nonmount directories, no symlinks. Preflight exact H001 records and current lstat, Git registrations, mount boundaries, nested Git, relative-link semantics, live references and process status; no broad inventory or production data access. For maintenance script/logs, specifically verify the independent deletion is no longer using any affected paths: bounded single read-only process/command/cwd/fd check and current user schedule/known local launch references (read only; do not interact with job); inspect script text without executing to identify path-dependent behavior. Unknown status, inaccessible relevant process descriptors, ongoing writer, pending recovery usage or unresolved scheduled path means keep affected source(s), not terminate or retry cleanup. Historical absolute paths are provenance and can be mapped, but actual live references block relocation. Do not edit the cleanup script, crontab, backups, logs or historical manifests. For pytest scratch require no active test/cwd/fd dependency. All non-Git moves use renameat2(RENAME_NOREPLACE), same device, verify original dev/inode, mode and source absence. Preserve permissions, hard links and data. For small original manifest, verify unchanged bytes via SHA256 and record new location (historical journals may still cite old path). Keep old journals in place; new immutable H005-plan.json/H005-journal.jsonl in existing archive, fsynced before/after each move and parent fsyncs, exact reverse mappings. Future lookups follow old-to-new mappings, never silently reuse stale source paths.

Active worktree relocation LAST. Begin from clean old rewrite checkout, fetch/ff-only, verify pinned refs, existing common Git dir, 83 registrations, stash and all local refs; canonical checked-out content/index/HEAD/config and data unchanged. Read-only preflight checks other processes, active editors, shell sessions, nested repositories/submodules, mounts and relative/external link semantics. The current authorized Codex session may coordinate its own move only if it can change working directory for every subsequent command, leaving the old root before invoking git worktree move. Use an explicit safe cwd /home/mingo (outside source) and git -C <old-worktree> worktree move <old-worktree> <new-worktree> (no --force); only required Git registration metadata changes permitted. Ensure no other live user/process dependency; if the session/runtime cannot reliably rebind its working directory, retain the old worktree and report, do not break agent operation. After successful move all future commands use explicit new path/cwd, verify HEAD/branch, clean status, ignored/untracked listing, root dev/inode, registration count and unchanged other refs/stash/canonical state. Verify old path absent; no compatibility symlink or duplicate checkout. Do not move active checkout if any relevant preflight uncertainty. AGENTS.md, AGENT_PROTOCOL.md and CODEX.md have explicit transitional old/new paths; after verified report ChatGPT will finalize them to actual path, not assume success. Codex edits only this handover, committing from the verified current worktree path. No main modifications.

Reuse H003BR2 exception for bounded read-only preflight debugging: temporary driver can be corrected locally in /tmp, validate actual schemas and dry plan before mutation, no new repository source/tests. Apply once, 120s bounded command within overall 5min budget; skip normal unsafe exclusions, stop on unexpected mutation-phase error with journal, no automated rollback/retry. Report exact moved/skipped names, reasons, verified active path and final visible HOME listing; nine visible entries expected only if all eleven moves succeed. Confirm path mapping and preserved branch/stash/registration state. Commit only live handover once, verify remote/clean current checkout and stop. No extra cleanup packets or production synchronization requested. Future experiments use mingo-development/scratch and evidence; never create per-run top-level home directories.


## H005 execution record — completed permanent organization

Synced on branch `rewrite/step1-essential` in `/home/mingo/mingo-step1-essential`; starting checkout was clean at `138ce14c4528b4f75548ef32ed254be906c224b6`, equal to origin after successful fetch and ff-only sync. H005 destination hierarchy created with ten missing directories, each owned by the current user, mode `0700`, on device 66306. Execution began from `/home/mingo` so the final active worktree move did not strand the executing session in its old cwd.

All 11 exact H005 sources were atomically relocated to the authorized destinations, preserving device, inode, mode, permissions and hard links:

- `/home/mingo/p001-retention-preview-20261209` → `/home/mingo/mingo-audit-archive/maintenance/retention/p001-retention-preview-20261209`
- `/home/mingo/p005-retention-window-20261209` → `/home/mingo/mingo-audit-archive/maintenance/retention/p005-retention-window-20261209`
- `/home/mingo/p005r-retention-window-20261210` → `/home/mingo/mingo-audit-archive/maintenance/retention/p005r-retention-window-20261210`
- `/home/mingo/parquet-age-cleanup-20261210` → `/home/mingo/mingo-audit-archive/maintenance/cleanup/parquet-age-cleanup-20261210`
- `/home/mingo/parquet_cleanup_20261210T072559Z_2838902` → `/home/mingo/mingo-audit-archive/maintenance/cleanup/parquet_cleanup_20261210T072559Z_2838902`
- `/home/mingo/parquet_cleanup_20261210T072722Z_2852821` → `/home/mingo/mingo-audit-archive/maintenance/cleanup/parquet_cleanup_20261210T072722Z_2852821`
- `/home/mingo/parquet_cleanup_20261210T075523Z_2987466` → `/home/mingo/mingo-audit-archive/maintenance/cleanup/parquet_cleanup_20261210T075523Z_2987466`
- `/home/mingo/cleanup_old_parquets.py` → `/home/mingo/mingo-maintenance/scripts/cleanup_old_parquets.py`
- `/home/mingo/h001-consolidation-inventory-20261210.json` → `/home/mingo/mingo-audit-archive/manifests/h001-consolidation-inventory-20261210.json`
- `/home/mingo/pytest-of-mingo` → `/home/mingo/mingo-development/scratch/pytest-of-mingo`
- `/home/mingo/mingo-step1-essential` → `/home/mingo/mingo-development/worktrees/mingo-step1-essential`

The cleanup script was inspected as text only (SHA256 `12637b0b78c6b3ee7b27307344089df4c6a787513d76b2bb2ead9c0d9c77c501`); it was not run or edited. It uses `/home/data` as its default root and `/home/mingo` for scratch output, so its own moved location does not affect its paths. Before maintenance moves, the bounded process/command/cwd/fd check found no matching process, readable FD, cwd, or relevant inaccessible descriptor; the current user's crontab had no matching line, user timers and known local launch locations had no matching references. `at` is unavailable. The active-worktree/editor/shell check also found no external dependency. The preflight recorded 269 globally unreadable `/proc/*/fd` directories, but none belonged to a process whose command or cwd referenced an affected path. The apply-time rechecks passed before maintenance moves and before the active-worktree transition. No scheduled cleanup was launched, stopped or changed.

H001 manifest bytes were verified unchanged at the new location, SHA256 `e81bc51e8ad6d1ab17498c74eae39bba2e45fcf3da8ad79d8eb396a53f9cce35`. All eleven original paths are absent and destination device/inode/mode identities match the plan. No historical manifest, cleanup script, log, production data or Git source content was edited, copied or deleted.

The active checkout moved last from `/home/mingo/mingo-step1-essential` to `/home/mingo/mingo-development/worktrees/mingo-step1-essential` through ordinary `git worktree move` (no force). The command returned success. The driver then exited **1** because its post-move equality check changed the registry dictionary key but left the embedded expected record `worktree` field at the old path. No retry or rollback was performed. Read-only verification confirmed this was a comparator defect: the actual 83 registrations exactly match the pre-move set after changing only that expected path; the moved checkout is clean on `rewrite/step1-essential` at `138ce14c4528b4f75548ef32ed254be906c224b6`, root device/inode 66306/6857099, common Git dir `/home/mingo/mingo-computing/.git`. The exact confirmation is in the append-only `GIT_WORKTREE_MOVED_VERIFIED_READONLY` and `H005_COMPLETE` journal records. All 45 refs and stash `7bee1b87122c6f031136bf6ace5188a7ec722efa` match the preflight snapshot. Canonical `/home/mingo/mingo-computing` remains clean on `main` at `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4`, with index and config hashes/inodes unchanged. `/home/mingo/data` symlink identity and target are unchanged; no production data contents were accessed.

H005 status: **EXECUTED**. All eleven authorized moves succeeded; no candidate was excluded. The initial read-only preflight needed one temporary-driver correction for parsing the registry path field; no repository source/test files were changed. Plan: `/home/mingo/mingo-audit-archive/H005-plan.json`; fsynced append-only journal: `/home/mingo/mingo-audit-archive/H005-journal.jsonl`. No other packet or cleanup stage is authorized. Next responsible agent: **CHATGPT** to update the transitional old/new paths in `AGENTS.md`, `AGENT_PROTOCOL.md`, and `CODEX.md`, and close the organization audit.

Final visible `/home/mingo` listing (names only; hidden entries omitted per H005):

```text
Desktop
STRATOS_XY_DIRECTORY
TIDPAN_2026
data
mingo-audit-archive
mingo-computing
mingo-development
mingo-maintenance
snap
```

## H005 independent acceptance and final closure (ChatGPT)

Reviewed committed report b20ea044640acddf60c37e468129370a302f371b; independently compared all 11 reported source/destination pairs against authorized mapping and counted nine unique visible HOME entries. All match, no exclusions. Local driver exit1 occurred after successful final git worktree move because expected registry dictionary retained the old embedded worktree path; Codex performed read-only reconciliation (not rerun or rollback) confirming exact 83-registration equivalence with only the intended path change, all 45 refs and stash preserved, canonical main 4e9a1d0 clean and index/config identities unchanged, data symlink unchanged. Accept completed relocations on committed local evidence; raw local journal not accessible through GitHub. Process scan had 269 globally unreadable fd directories but no relevant process references detected; at unavailable; no claim of independently verified final emergency deletion outcome or data recovery. H001 manifest hash unchanged, new manifest path recorded; cleanup script unchanged, still defaults scratch to HOME, no execution authority. No data copied/deleted. Main 99767170d6f8a111c33cff456a3e642fa7a06db6, candidate 76d1187 and PR5 c44b8ce unchanged, main CI/deploy successful. Finalize AGENTS.md, AGENT_PROTOCOL.md and CODEX.md to verified new active checkout and permanent scratch/evidence/worktree paths. Preserve immutable historical reports and H005-plan/journal. No compatibility symlink, no recreation of old checkout. No additional H packet. Future Codex launches must start at new checkout and synchronize safely. Organizational objective closed; remaining production synchronization and Step2 are distinct deferred objectives, await new explicit user direction.


## Q001 — BLOCKED/PARTIAL: essential reconstruction and new metadata QA verification

User requested verify new Tasks 0–4, correct metadata CSV generation, QA consumption, and clean consolidated main/branches. Remote main 99767170d6f8a111c33cff456a3e642fa7a06db6, candidate 76d118700797af07fdbb731a93a1b1009cc6e8a1, PR5 c44b8cee314b2a20190a1332365e27cda946ad21. Main CI 730 passed/13 skipped from accepted release; this does not prove QA integration. Remote 32 branches including main, 31 non-main: 3 ancestry-merged (archive/main-pre-retention-20261209, release/step1-preproduction-r2, review/legacy-retention-hotfix), 28 divergent. PR5 still open, 274 commits/198 files, mergeable false/dirty; do not merge wholesale. PR5 and PNG review have three commits not ancestral to rewrite respectively; docs/notebook-2026-11-11-angular-generation has one divergent commit with six notebook/index files. Selective review and preservation of all unique commits, local archived worktrees/stash, and explicit retirement plan required before branch cleanup. No deletion, branch retirement, PR closure or main merge in Q001.

Source review: main guide records metadata/task_0.csv..task_4.csv with acquisition,execution_date,completion_fraction (start 0, success 1, failure -1, same start timestamp), Task2 calibration_<name>.json. Legacy QA orchestrator reads legacy STAGE_1/.../TASK_n/METADATA/task_n_metadata_*.csv gated by postprocessed_*.parquet, status QA config Tasks1–5, not new external root. All five essential task scripts, guide, essential_io/columns/fitted_validation/geometry/join_policy/reconstruction, reconstruction_artifact/activity and raw_activation are exact main/rewrite blob matches; legacy QA runner differs, orchestrator identical before this patch. Added explicit nonplot essential QA mode in existing orchestrator, new qa_core/essential_step1.py, nonplot regression tests and ESSENTIAL_STEP1.md. Read-only shared lock, completed archive/lake validation, exact status transitions and population/identity/PRE/POS checks, calibration matrix/group observations, compact fitted validation. Fresh external CSV reports and final manifest, no legacy publisher, statistical quality classification or reprocessing authority. This is first interface correction, not full statistical QA; remaining calibration fit provenance/thresholds/rates/efficiencies need explicit scientific contract (no invented exposure). Do not alter guide/task numerics or existing legacy QA.

Local Q001 one focused test invocation and one existing-data smoke. Start clean new active checkout /home/mingo/mingo-development/worktrees/mingo-step1-essential; fetch/ff-only, verify remote main and candidate pins, correct branch. Fresh private /home/mingo/mingo-development/scratch/q001-essential-qa-20261210 (must not exist; mode0700; all paths same home device, not production, only stat /home/data device if needed). Existing /home/mingo/mingo-computing/.venv/bin/python; PYTHONNOUSERSITE=1, single OMP/OPENBLAS/MKL/NUMEXPR/BLAS threads, TMPDIR under fresh scratch, explicit cwd rewrite, no production access. Read DOCUMENTATION/AUDIT/STEP1_RELEASE_SELECTION.json from rewrite (verify it exists and exact 21 nonplot_test_paths; if missing read pinned origin/release/step1-preproduction-r2 manifest via git show); run one timeout 90s pytest -q -ra --basetemp <fresh>/pytest on those 21 exact tracked paths plus PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/QUALITY_ASSURANCE/tests/test_essential_step1_qa.py. No plot tests. Report exact count, failures and elapsed; stop on test failure, no test weakening.

If tests pass, one fresh real Station1 replay with accepted archived inputs. Exact original DAT now /home/mingo/mingo-audit-archive/j006-task-local-lake-20261209/independent/station1/completed/mi0126317171353/mi0126317171353.dat SHA256 d3def52ce35e9416510ccf2ca8eb66e6d173531541654d1827f210c716218e6a, exact run dictionary /home/mingo/mingo-audit-archive/worktrees/mingo-c003-normal-current/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY/STATION_1/input_file_mingo01.csv SHA256 044074d5a45f3c9ad891ec154f1298f40ee9b5dd48028ccdf7cd1dceb9d87a23. Verify actual regular non-symlink source paths, hashes and same home device; fail closed if relocated path mismatch, use H003B/H003BR2 journals only, no broad search. Copy exact DAT and dictionary into fresh sibling sealed/ (only these isolated copies authorized); station1 root nonexistent sibling, at least 1GiB free, reserve 67108864. Run guide_essential.py --station 1 --root <fresh>/station1 --initialize --minimum-free-bytes 67108864 (timeout10s), ingest_essential.py --station 1 --root <fresh>/station1 --sealed-dat <fresh>/sealed/mi0126317171353.dat --run-config <fresh>/sealed/input_file_mingo01.csv --minimum-free-bytes 67108864 --confirm-exclusive-source (timeout15s), guide_essential.py --station 1 --root <fresh>/station1 --run-config <same dict> --max-files 1 --minimum-free-bytes 67108864 (timeout90s). Use actual default ESSENTIAL configs. Then QA orchestrator --mode often --stations 1 --essential-root <fresh>/station1 --essential-output-dir <fresh>/qa (timeout30s); report 11 CSVs + manifest, five status files exactly two 0/1 rows each for same acquisition/start timestamp, output each one row, QA activity counts and Task2 matrix values/group size, Task4 detector POS/track counts, all eight product dimensions and exact decoded comparisons to archived R007R reference /home/mingo/mingo-audit-archive/r007r-step1-equivalence-20261210/station1 (expected 12137x71,54347x71,0x71,12137x71,12137x75,12137x27,12137x36,12137x25; detector POS12055, tracks8560). Calibration JSON exact vs reference, source hashes preserved; no QA statistical pass or production readiness claim. Source root unchanged by QA, no legacy QA publication or plots. Preserve evidence in scratch, no per-run home dirs. Stop on first unexpected failure; no retry or repair source by Codex. Overall 5min budget; commit only handover once, verify remote/clean rewrite. Next ChatGPT reviews results and selective main integration/branch disposition; no further packets until reviewed.


### Q001 independent branch reachability inventory and QA review

QA source checkpoint 43909ed648c60cbace6bfe5591fe997f47fdc03c (first implementation 91b54f43dfdc43b3a476756a783606889d319982 plus explicit symlink root guard and joined-calibration-group regressions). No runtime tests claimed before local execution. Q001 tests exact new code on rewrite; before main integration assemble a selective candidate based on actual main and revalidate the exact release tree. Permanent CI must explicitly include guide/ingress and new QA tests rather than rely on release-specific branch trigger or legacy test discovery. No automatic production scheduling or QA retry/authority publication. Existing source metadata has only status CSVs and Task2 JSON; new QA derives 11 report CSVs after publication, not task-level exposure or statistical flags. Further actual calibration coefficients/fit availability and scientifically justified QA threshold rules remain a separate required review; no silent legacy substitution.

Independently compared all remote heads against main, then remaining non-main/non-rewrite heads against rewrite at 43909ed. Of 31 non-main branches, three heads already reachable from main (archive/main-pre-retention-20261209, release/step1-preproduction-r2, review/legacy-retention-hotfix); 28 diverged from main including active rewrite. prep/retire-task2-pair-event-slewing is ancestral to rewrite, but not main. The other 26 historical heads are not ancestral to rewrite either. Their ahead-by counts relative to rewrite (not proof of unique scientific content, because cherry-picks/squashes differ in Git identity):
audit/task2-slewing-next 8; docs/hierarchical-activity-contract 1; docs/notebook-2026-11-11-angular-generation 1; fix/task2-calibration-contract 3; prep/stage1-step2-plots 1; prep/stage1-step2-task-chain 8; review/a001-scope-fix 1; review/ancillary-diagnostics 6; review/correlation-diagnostics 2; review/diagnostic-pngs-20261209 3; review/multistation-diagnostics 2; review/release-consolidation 1; review/task-partitioned-lake 3; staging/essential-raw-activation 5; staging/essential-task2-strip 11; staging/essential-task3-plane 2; staging/essential-task4-event 4; staging/essential-y-geometry 6; staging/lean-fitted-alias-projection 3; staging/simulation-timing-truth 8; staging/slowness-histograms 1; staging/step1-closure-parity 1; staging/step1-dead-code-and-source-map 1; staging/step1-linear-reconstruction 1; staging/step1-release-readiness 1; staging/task2-visible-calibration 1. PR5 actual API mergeable=false/dirty (198 files, 274 commits). Independent notebook branch adds notebook and three SVGs plus two index edits; needs selective documentation review, not blanket merge. PNG review preserved as evidence, not automatically merged. No branch closures/deletion performed. After Q001 validation: inventory exact unique commits/trees and classify selected valid source/docs, superseded code, deferred Step2 and preserved evidence; retain all unique history via verified archival refs before any explicitly authorized retirement. A clean main source baseline is not equivalent to deleting all branches. Preserve active collaboration until handover is consolidated and new working branch policy agreed. Local main still last reported 4e9a1d0; synchronization and activation remain separate.


## Q001 execution record — regression and replay passed; QA invocation blocked

Synced in the relocated active checkout `/home/mingo/mingo-development/worktrees/mingo-step1-essential`, branch `rewrite/step1-essential`. Starting revision before sync: `b20ea044640acddf60c37e468129370a302f371b`; `git fetch origin` and ff-only merge exited 0, reaching packet-start revision `945156314c18ddac309ed47caa19ad620cc21bed`, clean and equal to origin. Pinned `origin/main=99767170d6f8a111c33cff456a3e642fa7a06db6` and `origin/release/step1-preproduction-r2=76d118700797af07fdbb731a93a1b1009cc6e8a1` matched the packet. The release selection contained exactly 21 unique tracked non-plot test paths; the new essential QA test path was tracked.

Created private scratch `/home/mingo/mingo-development/scratch/q001-essential-qa-20261210` (mode 0700, device 66306); more than 1 GiB was available. Ran the single authorized pytest invocation with the existing `/home/mingo/mingo-computing/.venv/bin/python`, `PYTHONNOUSERSITE=1`, one numerical-library thread and explicit scratch basetemp. Exit **0**, elapsed **9.179 s**: **233 passed**, 27 warnings, no failures. Warnings: 25 NumPy `Timedelta` generic-unit deprecations in joined Task2 and guide/ingest tests; two SciPy covariance-estimation warnings in the known-offset Task2 flow test. Full log: `/home/mingo/mingo-development/scratch/q001-essential-qa-20261210/q001-pytest.log`.

The archived real acquisition DAT and run dictionary were verified as regular non-symlink files on device 66306 with the packet SHA256 values (`d3def52ce35e9416510ccf2ca8eb66e6d173531541654d1827f210c716218e6a` and `044074d5a45f3c9ad891ec154f1298f40ee9b5dd48028ccdf7cd1dceb9d87a23`). Exact copies were made only under `/home/mingo/mingo-development/scratch/q001-essential-qa-20261210/sealed/`. The isolated guide initialization, ingest and one-file Tasks 0–4 reconstruction all exited **0**. Reconstruction reported Task0 66,484 events, Tasks1–4 12,137 each; lake publication reached `station1/lake/PARQUET_LAKE/TASK_4/fitted_mi0126317171353.parquet`. Logs are under `/home/mingo/mingo-development/scratch/q001-essential-qa-20261210/replay-logs/` (`initialize.log`, `ingest.log`, `reconstruct.log`). Input copies, working/lake output and logs remain in the private scratch root.

The QA orchestrator invocation exited **1** before report publication. I had created `/home/mingo/mingo-development/scratch/q001-essential-qa-20261210/qa` in setup; `publish_metadata()` correctly rejected that pre-existing path through `essential_io.external_output()` with `FileExistsError`. Full trace is in `replay-logs/qa.log`. This was a caller setup error; QA output CSVs and its manifest were **not** generated. Per Q001, execution stopped on the first failure: QA was not rerun, no source changes or workaround were made, and no plots or legacy QA publication occurred.

Therefore exact decoded comparison of the eight replay products and Task2 calibration JSON against `/home/mingo/mingo-audit-archive/r007r-step1-equivalence-20261210/station1` was **not run**. Expected shapes/counts and metadata CSV/manifest correctness remain unverified. The passing pytest suite and successful reconstruction do not establish end-to-end equivalence or QA report correctness. The isolated acquisition artifacts are retained for ChatGPT review; production data, main, candidate and historical branches were not modified. Q001 status: **BLOCKED/PARTIAL**, next responsible agent: **CHATGPT** to review and authorize a fresh continuation if needed.

Commands/status summary: release-selection and input preflight exited 0; `timeout 90s ... pytest ...` exited 0; guide initialize 0; ingest 0; reconstruction 0; QA orchestrator 1. No test rerun, no scientific source edits, no production access, no branch retirement, no main merge. Final handover commit records packet completion status and is verified against origin.


## C001 — EXECUTED: reconstruction equivalence verified; local inventory recorded (QA deferred)

User explicitly reprioritized clean main and selective consolidation; QA integration/statistical policy deferred until after repository baseline is clean. Q001 is closed for execution, not a QA acceptance. Independent remote review at main 99767170d6f8a111c33cff456a3e642fa7a06db6 and rewrite 64a1c3c98d4a3ad160147368e5ee317b1eb1faa3 confirms the committed Q001 result: 233 tests passed, isolated initialization/ingest/Tasks0–4 succeeded, 66484 total raw events and 12137 coincidence events carried through Tasks1–4. QA failed before publication because its output directory already existed (caller setup, no evidence of scientific reconstruction failure). Preserve QA checkpoints and tests on rewrite; do not rerun QA, fix QA, include its changes in a main candidate, or claim QA accepted. Exact replay equality and metadata verification remain open. Main push workflow Simulation Checks 48522228837 and Deploy Documentation 48522228588 succeeded; no push runs for Q001 rewrite head. Remote 32 branches, one open PR5 at c44b8cee314b2a20190a1332365e27cda946ad21, mergeable false, 274 commits/198 files. Three remote heads independently confirmed ancestral to main: archive/main-pre-retention-20261209, release/step1-preproduction-r2, review/legacy-retention-hotfix. Do not remove any refs yet.

Selective-review findings: PR5 has three commits beyond rewrite ancestry (a5661059 legacy Task3 exposure normalization, 279e503 behavior-preserving filter reuse, c44b8ce handover). Preserve and evaluate the rate denominator/undefined-rate semantics for future legacy/QA compatibility; their C027 validation was deferred. Do not blanket merge or port legacy rate fields into compact Tasks0–4. PNG review's three divergent commits include historical evidence; archive, do not automatically add generated images to main. Angular notebook branch adds a distinct generator study and three SVGs; main already has a DIFFERENT 2026_11_11_notebook.md on upstream data/simulation differences. Preserve both; candidate must use distinct filename for generator study, add one navigation entry without overwriting existing index/README, retain existing relative figure paths and explicitly label exploratory assumptions. No notebook edits in this packet. Other divergent branches still require file-level semantic selection; prior ancestry inventory is not proof of content equivalence. QA and Step2 remain deferred. No branch or PR retirement until unique histories are preserved by verified refs and accepted changes are validated.

Bounded local packet: start only after previous Codex session has exited; clean active worktree /home/mingo/mingo-development/worktrees/mingo-step1-essential, fetch origin and fast-forward only on rewrite. Verify origin/main pin above and origin/release/step1-preproduction-r2=76d118700797af07fdbb731a93a1b1009cc6e8a1. Do not change canonical checkout. Reuse existing Q001 scratch station1 and archived R007R reference paths already specified in Q001, verify regular files/no symlink traversal and exact acquisition identity; no new reconstruction, pytest, plot or QA. One bounded read-only Python comparison (timeout90s, existing venv and single numerical-library threads) of all eight corresponding Parquet tables: exact schema, ordered columns, dtypes/nulls, event IDs/order and decoded values (no tolerance; report exact differences and stop rather than repair). Expected shapes in Q001 above. Verify five execution CSVs independently: exact header acquisition,execution_date,completion_fraction; exactly one start 0 and completion 1 for this acquisition, matching start timestamp within each file, valid acquisition/time, no failure row. Compare calibration JSON decoded exact vs accepted R007R, detector POS12055, tracks8560 independently, and archive/lake identity if available using stat, no writes. Report differences explicitly; use existing artifacts, no repetition of guide or ingestion. Read-only Git inventory from active worktree: git worktree list --porcelain; git branch -vv; git for-each-ref --format='%(refname) %(objectname)' refs/heads refs/remotes/origin refs/tags; git stash list; for six local non-main branches reported by user, git rev-list --left-right --count origin/main...<branch>, git merge-base --is-ancestor <branch> origin/main, record registered worktree paths and whether each is clean (git --no-optional-locks -C <path> status --porcelain only for those six branches with worktrees, no historical checkout changes). Record canonical main HEAD and status read-only (no pull, no git reset). Do not prune worktrees, delete branches, create tags, close PRs, touch production, or change source/tests. Preserve existing replay and historical refs. One concise result appended to this live handover, commit/push once, verify remote/clean rewrite and stop; next actor CHATGPT for exact tree/branch selection and preservation plan. No main merge authorized. QA remains outside acceptance of this packet.

## C001 execution record — exact reconstruction parity and inventory completed

Synced on `/home/mingo/mingo-development/worktrees/mingo-step1-essential`, branch `rewrite/step1-essential`. Starting revision was `02aeeb7da53056401183c5db05642732db47e4c3`, already equal to `origin/rewrite/step1-essential`; `git fetch origin` and `git merge --ff-only origin/rewrite/step1-essential` both completed successfully (exit 0; no fast-forward needed). Packet-start worktree was clean. `origin/main` remained `99767170d6f8a111c33cff456a3e642fa7a06db6`; no main or production checkout update was attempted.

Reused the existing replay at `/home/mingo/mingo-development/scratch/q001-essential-qa-20261210/station1` and accepted R007R reference at `/home/mingo/mingo-audit-archive/r007r-step1-equivalence-20261210/station1`. The read-only Python comparison used `/home/mingo/mingo-computing/.venv/bin/python`, one numerical-library thread, and `timeout 90s`; exit **0**. All eight candidate `completed/mi0126317171353` Parquet products exactly matched the corresponding reference decoded tables, including schema metadata, ordered columns and dtypes, nulls and all ordered values/event IDs. There were no numerical differences. Verified shapes: Task0 coincidence raw 12,137×71, self-trigger raw 54,347×71, auxiliary 0×71; Task1 cleaned 12,137×71; Task2 calibrated 12,137×75; Task3 listed 12,137×27; Task4 fitted 12,137×36 and fitted science sidecar 12,137×25. For all eight products, candidate and reference completed files were each the same device/inode as their corresponding lake file (hard-link identity true, device 66306, link count 2).

The candidate calibration JSON `/home/mingo/mingo-development/scratch/q001-essential-qa-20261210/station1/metadata/calibration_mi0126317171353.json` decoded exactly equal to the accepted reference JSON (7 top-level keys). Each of the five `/metadata/task_0.csv` through `task_4.csv` files had exactly the header `acquisition,execution_date,completion_fraction`, exactly two rows for acquisition `mi0126317171353`, one `0.0` and one `1.0`, identical valid ISO timestamps within that file, and no failure row. Independent Task4 counts were detector POS **12,055** and `track_fit_accepted` **8,560**, both equal to the accepted reference expectations. All comparison/metadata checks passed. The QA output directory remains in its Q001 pre-existing state; QA was explicitly deferred and was not run or modified in C001. No reconstruction, tests, plots, source edits, or production data access occurred.

Read-only Git inventory commands executed: `git worktree list --porcelain`, `git branch -vv`, `git for-each-ref --format='%(refname) %(objectname)' refs/heads refs/remotes/origin refs/tags`, `git stash list`, plus per-branch `git rev-list --left-right --count origin/main...<branch>` and `git merge-base --is-ancestor <branch> origin/main`. The repository has **83 registered worktrees**, **7 local heads**, **33 origin refs**, **4 tags**, **1,039 reachable commit objects**, and the existing stash `stash@{0}: On main: preserve unrelated workspace changes during docs push`. Local non-main branch results (`origin/main-only / branch-only`, tip-ancestor-of-origin/main): `fix/task2-calibration-contract` 4/271, no; `release/step1-preproduction` 3/1, no; `release/step1-preproduction-r1` 3/1, no; `release/step1-preproduction-r2` 2/0, yes; `review/diagnostic-pngs-20261209` 4/428, no; `rewrite/step1-essential` 3/518, no. Registered worktrees for `fix/task2-calibration-contract`, `review/diagnostic-pngs-20261209`, and `rewrite/step1-essential` were each clean by `git --no-optional-locks -C <path> status --porcelain`; the other three local non-main branches had no registered worktree. No unique ref, branch, worktree, stash, or commit was removed or altered. The read-only ref-list output contained 44 rows; SHA256 of its exact newline-terminated output was `da65ba6f5640d323d775892f2445e3830c82a94a1b89056447c9d08dc6288362`.

Canonical production checkout `/home/mingo/mingo-computing` was inspected only for branch, HEAD, and status: branch `main`, HEAD `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4`, clean. No production files were read or changed. No technical blocker or scientific discrepancy was found for C001. Remaining limitation: this exact replay proves parity only for this acquisition and does not validate the deferred QA interface/statistical criteria. C001 status: **EXECUTED**. Next responsible agent: **CHATGPT** to review parity evidence and use the read-only local inventory for selective branch/content consolidation decisions. No main merge or branch/worktree cleanup is authorized by this result.


## C001 independent acceptance / C002 selection and implementation (ChatGPT)

Reviewed C001 commit 975eb8b51829b6d6954f388c122a92fd070aa15b and accept measured parity: eight ordered decoded tables including schema metadata, nulls and dtypes exactly equal R007R; shapes 12137x71,54347x71,0x71,12137x71,12137x75,12137x27,12137x36,12137x25; eight archive/lake inode pairs correct in both roots. Five execution CSVs exactly valid header and 0/1 rows, same valid timestamp per file, calibration JSON identical, detector POS12055 and track acceptance8560. Q001 233 passed; no new tests or rerun needed for parity. Acceptance limited to measured acquisition and regression scope, not QA or production. Local canonical main 4e9a1d0 clean, 83 worktrees, 7 local heads, 33 origin refs, 4 tags, 1039 reachable commits, stash preserved. No production change.

Main 99767170d6f8a111c33cff456a3e642fa7a06db6 unchanged; main push Simulation Checks 48522228837 and Deploy Documentation 48522228588 successful. PR5 c44b8cee open/conflicted. Found genuine CI blocker: main's essential-step1-checks.yml push trigger and job guard were exclusive to release/step1-preproduction-r2, ordinary PRs skip the suite including guide/ingress; permanent regression coverage must not depend on historical branch. Main-based candidate release/consolidation-c002 created from exact main. Changed only two workflow files: essential push main and every PR against main, removed branch-specific guard and manifest release_branch equality (kept manifest version3, 21 unique exact tracked test paths, safe path checks and bounded pytest); removed obsolete release-specific simulation job bypass, retained existing simulation discovery and recovery dry run. Existing overlapping coverage is intentional; no test weakening. Recovered exploratory angular generation notebook under DOCUMENTATION/docs/NOTEBOOKS/2026/11_NOVEMBER/2026_11_11_angular_generation_notebook.md (added explicit historical/unvalidated scope note), three original SVGs byte-identical b8341f5f8b1dd720dd298566b6f2db8381ff4bd1, 9108b957f55601f44dfb6e3e50eb7e9b47fe2ee5, 20d3470c307126cc255e73905dd830b9317fa4b3. Existing conflicting notebook blob 56911c271266cc3a359640af097aad3b867d60cc unchanged; one new index link, no README overwrite. Exact API compare shows seven changed paths, seven commits, zero behind main; no source/config/QA change. Candidate dc0e82eadfd1138a7bed2f3146a05f0006054a07, draft PR7 open for CI, not merged.

Reviewed compare changed-path sets for all historical divergent remote branches against rewrite (not two-tip semantic equality). Initial dispositions: archive superseded Task0–4 staging implementations, legacy slewing/pair-event paths, fitted alias/Step2 work (deferred), historical source maps/parity scripts and reports, plots and ancillary test histories unless independent nonplot scientific improvements are proven. Preserve PR5's legacy rate/exposure fix for separate legacy/QA compatibility review; no wholesale merge. Independent simulation-timing-truth branch has different main blobs in Step8 config/implementation, StepFinal publication/validator/tests, and new sim_fee_slewing.py and test_fee_slewing.py absent on main. This is genuinely distinct simulator physics/provenance work; do NOT silently merge or discard. Preserve under archival ref and record as separate scientific candidate, no default simulation changes within this Step1 baseline. Angular notebook selected above. Remaining exact content equivalence vs main and rewrite needs local matrix (API compare is merge-base delta and not complete proof). QA source remains in rewrite only; no QA invocation or integration.

## C002 — EXECUTED: main-based candidate and historical content inventory validated

Start clean relocated rewrite checkout, fetch and fast-forward only on rewrite. Verify origin/main=99767170d6f8a111c33cff456a3e642fa7a06db6, origin/release/consolidation-c002=dc0e82eadfd1138a7bed2f3146a05f0006054a07; stop on mismatch. Use a fresh isolated scratch/evidence directory below /home/mingo/mingo-development (no top-level experiment directory). No canonical checkout update, no production data, no QA, no plots or reconstruction replay. Validate candidate using a fresh detached worktree under /home/mingo/mingo-development/worktrees/c002-consolidation-20261211 (must not exist; preserve registration afterwards, no removal authorized). Confirm git diff --name-status origin/main candidate exactly two workflow files, four notebook/figure additions and one notebook index modification described above, no scientific changes. Verify original notebook and all three SVG blob identities. Parse both workflow YAMLs using BaseLoader or YAML 1.2 so on is not interpreted as bool; verify triggers push main/pull_request main, no release-specific job condition, manifest paths unchanged, all 21 tracked. Execute the candidate's exact embedded Python regression command once, from candidate checkout with existing /home/mingo/mingo-computing/.venv/bin/python, PYTHONNOUSERSITE=1, single BLAS/OMP threads, TMPDIR private scratch, outer timeout90s (inner60s); no plot tests, report counts/time. Validate new notebook relative image links and both index entries by read-only path check. Stop on failure.

If passed, bounded read-only git object comparison, timeout60s, no historical checkout traversal: use refs from git for-each-ref on refs/heads and refs/remotes/origin (exclude symbolic origin/HEAD, main, rewrite and candidate from historical comparison). For each historical head record exact tip SHA, main/rewrite reachability and merge-base against rewrite (if absent flag). For each path in git diff --name-only -z <merge-base> <head>, compare git ls-tree blob/mode of same path in head/main/rewrite; classify exact match to main, exact match to rewrite only, differs both, or absent (distinguish deleted at tip). For old DOCUMENTATION/REFERENCE/CONFIG_FILES paths also check mapped DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES path in main/rewrite. Do not equate blob mismatch with valuable changes. Record distinct non-identical source/test/docs paths and grouped categories, exact branch tips for later archival plan. Include unique local release/r1 heads and all detached registered worktree tip SHAs not already reachable from main/rewrite in a compact machine-readable evidence file under evidence/c002-consolidation-20261211 (no dirty worktree content reads); preserve stash and all refs. No tag creation, branch retirement, worktree removal, PR closure, merge or source fixes. Report evidence path, counts, key non-identical source groups, exact errors and elapsed; append concise result to this live handover on rewrite, commit/push once, verify remote and clean rewrite; next ChatGPT to review candidate CI, choose residual scientific work and plan preservation. Overall 5min budget; do not extend or repeat parity. QA and Step2 remain deferred. 

## C002 execution record — candidate checks passed; historical refs compared and preserved

The active checkout `/home/mingo/mingo-development/worktrees/mingo-step1-essential` was clean on `rewrite/step1-essential` at `975eb8b51829b6d6954f388c122a92fd070aa15b` before synchronization. `git fetch origin` and `git merge --ff-only origin/rewrite/step1-essential` exited 0 and advanced it to `557cf42800d57b64e2c7008627ef5c92ce6d8fbc`, equal to origin. Pins matched: `origin/main=99767170d6f8a111c33cff456a3e642fa7a06db6`; `origin/release/consolidation-c002=dc0e82eadfd1138a7bed2f3146a05f0006054a07`. The canonical main checkout was not updated.

Created and retained detached validation worktree `/home/mingo/mingo-development/worktrees/c002-consolidation-20261211` at the candidate pin, private scratch `/home/mingo/mingo-development/scratch/c002-consolidation-20261211`, and evidence directory `/home/mingo/mingo-development/evidence/c002-consolidation-20261211`. Exact `git diff --name-status origin/main HEAD` in the candidate was seven paths: the two authorized workflow edits, the new notebook, three figure additions, and notebook index edit. No scientific source, configuration, or test path changed. Both workflows parsed with PyYAML BaseLoader; each has `push` to `main` and `pull_request` to `main`, with no release-specific job condition. The v3 selection and release manifest stayed byte-identical to main and the 21 listed non-plot test modules remained unique and tracked. All three SVG blob IDs matched the accepted IDs (`b8341f5f8b1dd720dd298566b6f2db8381ff4bd1`, `9108b957f55601f44dfb6e3e50eb7e9b47fe2ee5`, `20d3470c307126cc255e73905dd830b9317fa4b3`); all three notebook-relative image links resolved. Both November 11 notebook index links resolve, and the existing upstream notebook blob is unchanged.

Ran the candidate's exact embedded Python regression command once from the detached candidate worktree using `/home/mingo/mingo-computing/.venv/bin/python`, `PYTHONNOUSERSITE=1`, one numerical-library thread, private `TMPDIR`, outer `timeout 90s`, and the workflow's inner 60-second pytest timeout. Exit **0**; **221 passed**, 27 warnings, pytest elapsed **7.62 s** and total command elapsed **8.26 s**. Warnings were 25 NumPy generic-timedelta deprecations and two SciPy covariance-estimation warnings. Candidate path/YAML/manifest/notebook validations also passed. The candidate worktree remained clean after tests. No reconstruction, QA, plotting, or algorithm changes occurred.

The bounded read-only object inventory used `git for-each-ref`, `git merge-base`, `git diff --name-only -z`, and recursive `git ls-tree` objects, with a 60-second outer timeout; exit **0**, elapsed **1.789 s**. It compared **35** historical branch refs at **34** unique tips, recording each exact ref/tip, main and rewrite reachability, merge-base and per-path blob/mode disposition. The comparison covers **726 branch/path records** and **153 distinct non-main-matching path names**: 51 source, 28 test, 12 configuration, 36 documentation, 24 figure, and 2 other paths. Repeated branch/path observations account for 237 non-main-matching records (69 source, 42 test, 14 configuration, 62 documentation, 48 figure, 2 other); counts are observations, not unique files. The machine-readable record also preserves mapped-path checks for any old `DOCUMENTATION/REFERENCE/CONFIG_FILES` paths, every local release head, all detached registered worktree tips not reachable from either baseline, the stash list, and a snapshot of all 45 branch/tag refs. No historical checkout content or dirty status was read.

Key groups requiring later disposition include iterative Task0–4 implementation/test branches; legacy Task2 slewing and pair-event work; deferred Task5–7 and Step2 topology/efficiency work; ancillary diagnostics, tests and figures; and the separate `staging/simulation-timing-truth` group. That simulation branch's exact head is `838c40ba2ce30326ba3ff4d4eabed6a19bbfdd74`; changed paths include Step8 physics config/implementation, StepFinal publication/validation and the fee-slewing implementation/tests, alongside timing-channel evidence. These blob differences identify content for scientific review; they are not an automatic merge or value judgment. The three local release heads are preserved at `7a3d19492d94a18238878229aa3821c74b1e6abe`, `e41d0a90d5d74a7a5b337da81b3e9f309b92bfd5`, and `06dece7617446dc88ab352a524125e5dca0e7ef8`. Existing stash `stash@{0}: On main: preserve unrelated workspace changes during docs push` remains. The inventory includes one detached registered tip not reachable from main or rewrite: the newly created candidate worktree at `dc0e82eadfd1138a7bed2f3146a05f0006054a07`.

Full inventory: `/home/mingo/mingo-development/evidence/c002-consolidation-20261211/branch_content_inventory.json`; SHA256 `a030c11e790592428beadc2fdd5963e78218719e2dc6d674fdbe1a25b60a558f`, size 649,904 bytes. All branch/tag refs and the stash were preserved. No branch or worktree was removed, no tag was created, no PR was closed, and no main merge or production checkout/data access occurred. No scientific defect or blocker was inferred from blob differences alone. C002 status: **EXECUTED**. Next responsible agent: **CHATGPT** to review the candidate's passing local regression run and make selective source/documentation and preservation decisions. QA and Step2 remain deferred.


## C002 independent acceptance and durable onboarding correction (ChatGPT)

Reviewed C002 commit 183e4ae0007b4f17e1e053f74bf5117345d1dfcd; local 221 passed (7.62s pytest, 8.26s command), exact seven-path delta and YAML/test manifest/notebook/figure checks accepted. Independently verified PR7 head dc0e82eadfd1138a7bed2f3146a05f0006054a07 had Essential Step 1 Checks 48733818892 and Simulation Checks 48733818884 both success; main 99767170d6f8a111c33cff456a3e642fa7a06db6 unchanged, PR5 c44b8cee open/conflicted. C002 local matrix 35 refs/34 tips, 726 branch/path records, 153 distinct non-main-matching paths (51 source,28 test,12 config,36 docs,24 figure,2 other), one detached tip candidate dc0e82e then not reachable from main/rewrite, stash preserved. Accept inventory counts, not semantic equivalence or retirement approval. Full local JSON inaccessible via GitHub; need compact residual path evidence rather than claim independent file-by-file acceptance.

Additional actual documentation defect: main's AGENTS, protocol, CODEX and CHATGPT_START still hardcode the historical rewrite and old checkout; main CONTINUATION is a stale preproduction pointer that would break after branch retirement. Corrected six documentation files on PR7 (AGENTS.md and DOCUMENTATION/AUDIT/{AGENT_PROTOCOL,CHATGPT_START,CODEX,README,CONTINUATION}.md). Imported verified H005 workspace policy, replaced hardwired old development line with explicitly authorized topic branch/worktree based on remote main, and recorded accepted C001/C002 scope and deferred QA/Step2/simulation timing/legacy exposure work, no active READY on candidate. Historical execution reports linked by immutable commit rather than branch; no production/merge authority. Actual active consolidation continues only on rewrite until explicitly closed. Candidate head 3bb165a98d40f7b23059b333e10423d792033014, seven original paths plus six docs = exactly thirteen paths vs main; six doc-only paths vs accepted dc0e82e. No test/code/config change. New PR7 CI runs 48735660842 and 48735660860 in progress at review; PR7 draft, mergeable, no merge. No repeat scientific replay or local pytest justified by doc-only delta; verify new CI separately.

## C003 — EXECUTED: local preservation refs and residual-content handover

Use clean active rewrite checkout /home/mingo/mingo-development/worktrees/mingo-step1-essential. Fetch origin without prune, ff-only on rewrite, verify main pin 99767170d6f8a111c33cff456a3e642fa7a06db6 and candidate pin 3bb165a98d40f7b23059b333e10423d792033014. No canonical checkout update, no production data, no reconstruction, QA, tests, plots, new worktree or source changes. Validate candidate vs dc0e82e exact six documentation paths above, no scientific paths; via git show verify new guides no hardcoded current historical checkout/branch, accepted scope and no READY in candidate. Do not execute candidate handover.

Reuse C002 evidence file /home/mingo/mingo-development/evidence/c002-consolidation-20261211/branch_content_inventory.json, verify SHA256 a030c11e790592428beadc2fdd5963e78218719e2dc6d674fdbe1a25b60a558f. Compare recorded historical ref tips against current refs (exclude moving active rewrite/candidate; stop on unexpected historical ref change). No repeat full matrix. Produce compact Git-only residual summary in DOCUMENTATION/AUDIT/C003_BRANCH_DISPOSITION.md on rewrite, explicitly authorized in this packet: per historical ref exact SHA and classification counts, grouped distinct non-main-matching source/test/config paths with branch names and whether matches rewrite or neither, docs/figure counts and notable unique reports; old mapped path comparisons; identify actual differences vs mere relocation. Do not include raw source, private stash content, credentials, data or raw JSON. Distinguish exact blob comparisons from scientific judgment. Keep undecided differences labeled for ChatGPT review, do not auto-select or discard. Preserve distinct simulation timing 838c40b, PR5 c44b8ce, deferred QA 43909ed, Step2, historical reports and diagnostic evidence.

Establish NON-DESTRUCTIVE LOCAL preservation only. Fresh private evidence directory /home/mingo/mingo-development/evidence/c003-preservation-20261211 (must not exist). One bounded local script (timeout60s) from active checkout: read existing refs/stash/worktree tip objects, use recorded C002 refs and verify each immutable historical branch tip object. For each historical *origin* branch excluding main, rewrite and active candidate (exclude symbolic origin/HEAD), create a local lightweight archival tag refs/tags/archive/2026-12-11/remote/<original branch name> at its exact tip, no force; if existing identical accept, if differs abort entire preflight. For historical local branch tips including unique local release/r1, preserve separately via local-only refs/archive/2026-12-11/local/heads/<branch>; for stash tip use refs/archive/2026-12-11/local/stash, and any detached tip not reachable from main/rewrite/current candidate use refs/archive/2026-12-11/local/detached/<full SHA>. No stash manipulation, no checkout of archived refs, no worktree status reads. Keep local-only refs outside tags to prevent accidental --tags publication. Use git update-ref --stdin create-only transaction for missing refs (no overwriting/deletion); preflight all targets, validate refnames, exact existing matches and commits; record manifest of source refs/tips and preservation refs, post-check exact equality and unchanged original refs/stash (apart from authorized active handover commit). Existing four tags unchanged. Keep current active rewrite and candidate alive; final tip archival after integration is separate. This does NOT publish tags remotely: no git push --tags, no remote tag push, no branch retirement, PR closure, worktree removal, merge, or production mutation. Later verify remote workflows for possible tag-triggered actions and obtain explicit authority before remote archival publication/retirement. Preserve evidence and report exact counts, any mismatch, exits/timing. Stop on any failure. Commit only compact summary and this handover on rewrite once, push rewrite once, verify remote/clean checkout. Next ChatGPT reviews residual candidates, checks final PR7 CI and prepares final integration/preservation decisions. Overall 5min budget; no additional scientific tests.

## C003 execution record — archival refs preserved locally; disposition report prepared

Started in `/home/mingo/mingo-development/worktrees/mingo-step1-essential` on `rewrite/step1-essential`, clean at `183e4ae0007b4f17e1e053f74bf5117345d1dfcd`. `git fetch origin` and `git merge --ff-only origin/rewrite/step1-essential` exited 0 and advanced to `48a8e3c4fe172ac1026c9dcadaedd372cf3b301b`. Pins matched: `origin/main=99767170d6f8a111c33cff456a3e642fa7a06db6`, candidate `origin/release/consolidation-c002=3bb165a98d40f7b23059b333e10423d792033014`. The C002 inventory file SHA matched `a030c11e790592428beadc2fdd5963e78218719e2dc6d674fdbe1a25b60a558f`. Candidate delta from dc0e82e was exactly the six authorized documentation paths; checks found no hardcoded old checkout/branch, no READY packet in its handover, and accepted scope/deferred work as recorded. Candidate handover was inspected only, not executed.

The create-only `git update-ref --stdin` transaction completed successfully and created **36 local preservation refs**: **30 lightweight tags** under `refs/tags/archive/2026-12-11/remote/` for historical origin branch tips, **5 local-only** refs under `refs/archive/2026-12-11/local/heads/`, and **1 local-only stash** ref at `refs/archive/2026-12-11/local/stash`. Every target resolves to the exact source commit. All original refs from the C002 snapshot were rechecked unchanged except the moving active rewrite and candidate refs; the existing four tags and stash tip `7bee1b87122c6f031136bf6ace5188a7ec722efa` are unchanged. No detached registered worktree tip was outside the ancestry of main, rewrite or the current candidate, so no additional detached ref was required. The C002 candidate worktree remains registered; no worktree status or contents were read. No archival tags were pushed remotely.

Two post-check helper mistakes occurred after the atomic ref transaction: the first verifier's snapshot omitted `refs/archive/2026-12-11/*` and exited **1** on a false missing-ref report; the next read-only verifier also exited **1** because the C002 branch/tag snapshot does not contain the separate `refs/stash` namespace. The transaction was not repeated or rolled back. A corrected read-only check over all refs plus a separate stash check exited **0** and verified the complete expected set. The initial candidate-doc assertion exited **1** only because its expected six paths were ordered differently than Git's sorted output; the corrected exact-set validation exited **0**. No source, branch, stash, existing tag or worktree content was changed by these checks.

Prepared the authorized compact report at `DOCUMENTATION/AUDIT/C003_BRANCH_DISPOSITION.md` from C002 Git object evidence. It records exact historical tips and per-ref path classification counts; groups distinct source/test/config paths with branch names and same-path blob disposition; summarizes docs/figures and notable scientific/evidence groups; and distinguishes exact same-blob legacy path copies from actual blob differences and branch-only paths. It flags `staging/simulation-timing-truth` (`838c40ba2ce30326ba3ff4d4eabed6a19bbfdd74`), PR5 legacy exposure (`c44b8cee314b2a20190a1332365e27cda946ad21`), deferred QA (`43909ed648c60cbace6bfe5591fe997f47fdc03c`), Step2, historical reports and diagnostic evidence for ChatGPT review. No raw source, stash payload, credentials, data or raw C002 JSON was copied into the report; no differences were automatically selected or discarded.

Local preservation manifest: `/home/mingo/mingo-development/evidence/c003-preservation-20261211/preservation_refs.json`, SHA256 `00aa77666047a7d1b6215343fbb738c2d78de2ae742cb74cb0d091475bcb960d`. No reconstruction, QA, tests, plots, source algorithms, production data, main, branches, worktrees, PRs or remote tags were changed. C003 status: **EXECUTED**. Next responsible agent: **CHATGPT** to review the branch disposition, candidate CI and final integration/preservation decisions. No merge or retirement authority follows from this packet.


## C003 independent acceptance and final residual selection (ChatGPT)

Reviewed C003 commit 47aec6b6eb5d80850d3b8f3cdc1ce93b5b5b56c9 and complete C003_BRANCH_DISPOSITION.md. Accept create-only transaction: 30 local archival lightweight tags for historical remote tips, five private local branch refs, one private stash ref (36 total); original refs/existing four tags/stash unchanged. Initial sorted-path assertion and two post-check namespace mistakes were verification-script defects corrected by read-only checks, not ref transaction failures. No additional detached ref needed at C003. Full local manifest not directly accessible; accept exact matches on committed execution record. Remote matching refs tags/archive/2026-12-11/ returned empty. Main unchanged 99767170d6f8a111c33cff456a3e642fa7a06db6; PR5 remains open/conflicted. Active default-branch ruleset 25543087 protects main from deletion and non-fast-forward; no bypass. PR7 at 3bb165a98d40f7b23059b333e10423d792033014 both CI workflows success (48735660842 and 48735660860), mergeable. Three current workflows (deploy docs, essential, simulation) on candidate have main branch push triggers, no tag/create triggers; this is NOT proof that older tagged commits have safe workflow definitions.

Reviewed residual path groups from C003. Archive intermediate Task0–4 implementations, rejected release candidates, superseded fitted projection/legacy pair-event slewing, historical design/evidence reports, PNGs, plotting experiments/renderer tests. Do not claim every historical blob is semantically equivalent. Current source/config selected by R005–R008 and C001; preserve distinct simulator timing 838c40b (separate default-physics/provenance decision), legacy exposure/rate fix c44b8ce (legacy compatibility), deferred QA 43909ed, Step2 and all unique work via archival refs; do not merge wholesale. Angular notebook already selected on PR7. Four old linear script copies exactly match legacy names on rewrite. However direct source review identified one genuinely reusable nonplot historical test module test_linear_reconstruction_conditions.py at 1944e6af655da03371fd68ecf3dc830932d5571a: it exercises current main's still-present component_condition_mask and finalize_component_activity helpers; existing main test_reconstruction_activity.py had no direct component_condition_mask call. Recovered both original functions (three parameterized/ordinary cases) into existing selected test_reconstruction_activity.py, added imports and provenance comment, preserved all original assertions. New test checkpoint e48fa2fb1cd334b05861bfeac7591bef295edcfd. No scientific source, numerical config, or manifest paths changed. Updated candidate CONTINUATION with immutable C003 report link and residual decisions; head b83ee59de4fdd9fbc8f07e1237c5b651fb00c1a4. Exact two-path delta against 3bb165a: only existing test module and candidate handover. Candidate now 14 paths vs main. PR7 draft, mergeable; latest CI runs 48739056907 (essential), 48739056769 (simulation) in progress at review. Expected 224 tests, not yet claimed. This is final planned source selection for the scoped pre-production baseline, not a declaration that all legacy/Step2/QA/simulation research is complete. Do not pursue new scientific features during consolidation.

## C004 — EXECUTED: final candidate validation and archival publication preflight (local only)

Start clean active rewrite checkout; fetch origin without prune, ff-only; verify main and candidate pins above. Reuse existing detached C002 validation checkout /home/mingo/mingo-development/worktrees/c002-consolidation-20261211 only if clean, detached at dc0e82eadfd1138a7bed2f3146a05f0006054a07 and that commit is ancestor of candidate b83ee59. Explicitly permitted git switch --detach to the exact candidate pin in that checkout, no new worktree; preserve all refs and no deletion. If mismatch stop. Fresh private scratch directory /home/mingo/mingo-development/scratch/c004-final-20261211. Verify candidate vs 3bb165a exactly test_reconstruction_activity.py and DOCUMENTATION/AUDIT/CONTINUATION.md, all runtime/config/manifest paths unchanged; check the three recovered cases match historical assertions. Run exact reviewed 21-module embedded CI Python command once in detached candidate with shared venv, single numerical-library threads, PYTHONNOUSERSITE=1, private TMPDIR, outer timeout90s/inner60s. Expected 224 passed; report actual results, warnings and elapsed, stop on failure. No reconstruction/QA/plot or test repair. Optional local documentation build only if existing interpreter already has mkdocs + material dependencies: run python -m mkdocs build --clean --site-dir <fresh>/docs-site from candidate DOCUMENTATION, timeout60s, no install/network/deploy, record success or exact absence/error; no plot hooks (candidate config only search plugin). Do not require new setup if unavailable; documentation deployment after separately authorized merge is distinct. Keep candidate worktree clean; no removal.

Then read-only archival preflight, timeout60s, reuse C003 manifest /home/mingo/mingo-development/evidence/c003-preservation-20261211/preservation_refs.json SHA256 00aa77666047a7d1b6215343fbb738c2d78de2ae742cb74cb0d091475bcb960d. Verify 30 historical remote branch refs still at recorded tip and each local archival tag resolves exactly, five local-only refs and stash preserved. Include planned final active rewrite/candidate tips separately (do NOT create their archive tags yet). Inspect Git workflow definitions at all distinct historical tag target commits and current main/candidate/rewrite via git ls-tree/git show, no checkout of history. Deduplicate workflow blobs and parse YAML with BaseLoader; record push tags/tags-ignore/branch filters, unfiltered push or create, release/workflow_run or other potentially tag-related automation; fail closed on parse uncertainty, report exact refs/workflows with possible trigger rather than assume safety. Verify remote tag namespace with git ls-remote --tags origin 'refs/tags/archive/2026-12-11/*' (read-only), no push. Summarize whether archival publication could invoke any workflows, including old revisions, and recommend safe explicit-tag refspecs and exact remote verification for a future authorized packet; no --tags, --all, --mirror or force. No tag creation/publication, PR closure, remote/local branch deletion, worktree removal, merge, production checkout update or production data access. Record actual test/doc build/preflight status and exact elapsed time; commit handover only on rewrite, push rewrite once, verify remote/clean checkout. Return control to ChatGPT. Next integration requires explicit user authorization because original user instruction forbids main merge. No further scientific development packets unless a real regression is demonstrated. QA deferred.

## C004 execution record — final candidate validated; archival workflow preflight passed

Started in `/home/mingo/mingo-development/worktrees/mingo-step1-essential`, clean on `rewrite/step1-essential` at `47aec6b6eb5d80850d3b8f3cdc1ce93b5b5b56c9`. `git fetch origin` and `git merge --ff-only origin/rewrite/step1-essential` exited 0, reaching `d397ffa5cc44cf5a15e227e236584d3bb2f8fc4b`. Pins matched: `origin/main=99767170d6f8a111c33cff456a3e642fa7a06db6`, final PR7 candidate `origin/release/consolidation-c002=b83ee59de4fdd9fbc8f07e1237c5b651fb00c1a4`. The existing C002 worktree was clean, detached at `dc0e82eadfd1138a7bed2f3146a05f0006054a07`, an ancestor of the candidate. As authorized, it remains registered and is now clean, detached at the exact candidate pin.

The exact candidate delta from `3bb165a98d40f7b23059b333e10423d792033014` contains only `test_reconstruction_activity.py` and the candidate handover. No runtime, configuration, or manifest paths changed. The three recovered cases (two parameterized task cases and one empty-map/reserved-bit case) were compared with historical test `test_linear_reconstruction_conditions.py` at `1944e6af655da03371fd68ecf3dc830932d5571a`; assertions match exactly, with imports and provenance comment added.

One preliminary test invocation was mistakenly run in the detached worktree at the previous `3bb165a` checkpoint: exit **0**, 221 passed, 27 warnings, 7.18 s pytest / 7.90 s command. After detecting that pin mismatch, I switched the clean worktree to the packet's exact `b83ee59` candidate and ran the reviewed 21-module embedded CI Python command there once: exit **0**, **224 passed**, 27 warnings, 6.86 s pytest / 7.50 s command. Warnings were 25 NumPy generic-timedelta deprecations and two SciPy covariance-estimation warnings. The preliminary result is not the final-candidate result. No test was altered or repaired.

The existing interpreter already provided MkDocs and Material, so the optional documentation build ran without installation/network activity: `python -m mkdocs build --clean --site-dir /home/mingo/mingo-development/scratch/c004-final-20261211/docs-site` from the candidate's `DOCUMENTATION` directory, outer timeout 60 s. Exit **0**, build 1.36 s / command 1.68 s. It emitted warnings: Material's MkDocs 2.0 compatibility notice, `NOTEBOOKS/README.md` excluded due to collision with `NOTEBOOKS/index.md`, numerous notebook pages not in navigation, and unresolved links/anchors in existing documentation. No plot hooks were found in the candidate MkDocs config (search plugin only). Generated site files are confined to the private scratch directory.

The C003 preservation manifest SHA matched `00aa77666047a7d1b6215343fbb738c2d78de2ae742cb74cb0d091475bcb960d`. Read-only checks verified all **30** historical remote source refs still match their local archival tags, all **5** local-only branch refs and the stash ref match, the stash remains `7bee1b87122c6f031136bf6ace5188a7ec722efa`, and all four pre-existing tags are unchanged. The final planned active tips are `rewrite=d397ffa5cc44cf5a15e227e236584d3bb2f8fc4b` and `candidate=b83ee59de4fdd9fbc8f07e1237c5b651fb00c1a4`; neither was added to the archival refs. `git ls-remote --tags origin 'refs/tags/archive/2026-12-11/*'` returned no refs before handover publication.

Workflow preflight inspected all **30 distinct historical archive-tag target commits** plus current main, candidate and rewrite (**33 distinct commits** total), using `git ls-tree`/`git cat-file` without checking out history. It completed in **0.805 s**. Seven unique workflow path/blob definitions were parsed with PyYAML `BaseLoader`; parse errors: **0**. `.github/workflows/deploy-documentation.yml` has push branch filter `main` and `workflow_dispatch`; the two historical/current `.github/workflows/essential-step1-checks.yml` definitions filter push to `main` or `release/step1-preproduction-r2`; all four `.github/workflows/simulation-checks.yml` definitions filter push to `main`. None defines `push.tags`, `push.tags-ignore`, `create`, `release`, or `workflow_run`; there is no unfiltered push/create workflow. Therefore publishing the planned archive tags would not match a push/create workflow in the inspected historical or current definitions. `workflow_dispatch` is manual. No workflow parse uncertainty was found. Detailed local scan: `/home/mingo/mingo-development/scratch/c004-final-20261211/tag_workflow_preflight.json`, SHA256 `d24b9999597cdff4a596471cd6feff720a4f9dae23c797fe8a02ad96b975e27c`.

The archive tag namespace on origin remains empty. No archival tags were published. For any separately authorized future publication, use only explicit one-to-one refspecs such as `refs/tags/archive/2026-12-11/remote/<name>:refs/tags/archive/2026-12-11/remote/<name>`, then verify each exact name with `git ls-remote --tags origin refs/tags/archive/2026-12-11/remote/<name>`; do not use `--tags`, `--all`, `--mirror`, or force.

C004 status: **EXECUTED**. No merge, PR closure, branch retirement, worktree removal, reconstruction, QA, production update or production data access occurred. The archive worktree remains registered and clean at the candidate pin. Next responsible agent: **CHATGPT** to review the 224-test final candidate result, documentation warnings, archival workflow preflight, and proceed only within the explicitly authorized controlled PR7 integration scope. QA remains deferred.


## C004 acceptance and authorized integration (ChatGPT)

Reviewed C004 execution at 9df1b438a9a7fbe0beae19e61ca9500c756383f0. Correct final candidate b83ee59de4fdd9fbc8f07e1237c5b651fb00c1a4: 224 passed locally, 27 warnings, 6.86s pytest/7.50s command. Preliminary 221-test invocation was on wrong earlier checkpoint; not counted as final evidence. Independent CI 48739056907 confirmed 224 passed, 27 warnings, 5.52s; Simulation Checks 48739056769 success. Documentation build exit0 1.36s with pre-existing navigation/link/collision and MkDocs compatibility warnings, not warning-free. C003 all 30 historical origin/tag mappings, five private refs, stash, four prior tags verified unchanged. C004 inspected 33 distinct commits and seven unique workflow blobs: no tag/create/unfiltered push triggers or parse errors, archival namespace empty. Accept C004 measured scope. No QA acceptance.

User explicitly authorized controlled PR7 merge on 2026-12-11 (recorded in PR7 description before C004). Reverified exact unchanged base 99767170d6f8a111c33cff456a3e642fa7a06db6, head b83ee59, mergeability and both successful CI runs; marked PR7 ready, then normal merge with expected head SHA. GitHub returned merged=true, new main 1e39d1c14767f2d152c916d3429916522e04308f. Independently fetched main/PR7 and Git commit objects: parents exactly old main and candidate; both candidate and merged main tree SHA 1f6854476f53d057622be1ea01490e14a0f32d64. Compare candidate vs merge has zero changed paths, ahead1/behind0. PR7 closed/merged. This is source integration only; no runtime/physics/config/QA changes or activation. Postmerge runs Essential Step1 48744397656, Simulation Checks 48744397821, Deploy Documentation 48744397622 initially in progress; verify completed conclusions before archival retirement. PR5 c44b8cee remains open and unmerged. All branches/tags/worktrees remain untouched by this merge action except main/PR7 state; do not infer server-side branch-retention settings without checking. Canonical production checkout not updated.

## C005 proposed — PENDING separate archival publication and retirement authorization (not READY)

Do not repeat C004. After postmerge CI success and explicit authorization for historical remote archival publication, use the local C003 manifest and C004 workflow preflight to publish only 30 verified archival lightweight tags plus final active rewrite/candidate remote tips (after final handover pin), with exact one-to-one refspecs, create-only/no force and atomic push when supported. Recheck all current remote tips, tag names, workflow blobs at any new tips, private refs/stash and exact source mappings. Never publish refs/archive, local-only heads, stash, raw evidence, or use --tags/--all/--mirror. Verify every published remote tag SHA with ls-remote; do not delete any branch in the publication packet. Keep active coordination branch until final report has a durable remote home. Separate later retirement packet after verified remote preservation and user authorization; close PR5 without merge only after its exact tip is preserved, document deferred work, use exact expected ref leases for explicitly selected branches only. No local worktree removal or canonical production checkout synchronization under this source-merge authority. QA and Step2 remain deferred. No active READY packet until ChatGPT records the next authorized operation.


## User authorization and independent publication preflight

User explicitly authorized: "I authorize the controlled archival publication and historical branch retirement, provided all unique work is preserved and verified. Do not modify production or remove local worktrees." This authorizes the ordered remote preservation/retirement operation; do not extend it to private local refs or local worktree/branch cleanup. At this turn GitHub API confirms main=1e39d1c14767f2d152c916d3429916522e04308f; PR7 merged at that commit, candidate b83ee59de4fdd9fbc8f07e1237c5b651fb00c1a4, PR5 remains open/unmerged c44b8cee314b2a20190a1332365e27cda946ad21. Independent exact comparison of all 30 historical origin rows in C003_BRANCH_DISPOSITION.md with live GitHub branch list: 30/30 exact, no unknown refs; total 33 branches including main, rewrite, candidate. All non-main branches reported unprotected; main protected. Remote archive namespace empty. Postmerge Essential Step1 48744397656 and Deploy Documentation 48744397622 completed success; Simulation Checks 48744397821 still in progress at review. Require completion success before publication or retirement. User authorization already recorded; no additional approval necessary for subsequent bounded retirement within these conditions, but independent remote tag verification must precede deletion. Connector provides no create-tag/delete-ref operations; Codex executes the local Git operations.

## C005 — EXECUTED: published 31 exact remote archival tags; no retirement

Start in active isolated rewrite checkout /home/mingo/mingo-development/worktrees/mingo-step1-essential, clean; fetch origin without prune, fast-forward only on rewrite. Do not read/change canonical production checkout or other worktree contents; no worktree removal, local branch deletion, tests, plots, QA, new code, reconstruction, deployment or new merge. Verify current origin/main pin above and origin/release/consolidation-c002=b83ee59de4fdd9fbc8f07e1237c5b651fb00c1a4. Verify three main push workflows success on exact 1e39d1c via authenticated read-only GitHub Actions API (e.g. existing gh api if available, no login/setup or credential disclosure): run IDs 48744397656, 48744397821, 48744397622, exact head_sha and completed/success. If status pending/failed or API inaccessible, STOP BEFORE PUSH and report blocker; do not poll or waive. Reuse C003 preservation_refs.json SHA256 00aa77666047a7d1b6215343fbb738c2d78de2ae742cb74cb0d091475bcb960d and C004 tag_workflow_preflight.json SHA256 d24b9999597cdff4a596471cd6feff720a4f9dae23c797fe8a02ad96b975e27c. Verify exact source branch names and tip SHA against C003 report, local 30 archive tags, current git ls-remote --heads origin (expect 33 heads: those 30, main, rewrite, candidate), 5 local-only refs, existing 4 tags and stash unchanged. Any discrepancy or new ref: stop without push. C004 reviewed candidate workflow definitions and all historical targets; verify no workflow tree change at main vs candidate (same tree), and no target changed. No need to rescan all history.

Use fresh private evidence dir /home/mingo/mingo-development/evidence/c005-archive-publication-20261211. Prepare 31 exact tag mappings: 30 existing local historical tags refs/tags/archive/2026-12-11/remote/<name> and one candidate tag refs/tags/archive/2026-12-11/remote/release/consolidation-c002 at exact b83ee59 (create-only using update-ref if missing, existing exact accepted, conflict stop). DO NOT tag rewrite yet under its final archive name: its tip will advance for reporting/retirement. All existing remote historical tips must still be present. Validate git ls-remote --tags origin for all 31 requested names: absent or already identical only, any conflict stop. Preserve four original remote/local tags (do not modify). Make a single bounded atomic Git push (timeout90s) using only explicit one-to-one tag refspecs for missing tags, create-only/no force; use expected-absent lease if supported without overriding create-only semantics; if server rejects atomic, stop and report rather than fall back to partial push. No --tags, --all, --mirror, force, deletion refspec, refs/archive, stash or private local head upload. Use push --no-follow-tags to avoid implicit extra tags. Verify all 31 exact names and SHA via git ls-remote --tags origin, then recheck branch heads, private refs/stash, all original refs unchanged (apart from authorized active handover). Preserve local evidence with exact mappings, exits/time and remote verification; no credentials/private payload. No branch deletion or PR closure in this packet. Report compactly in this handover, commit/push once only on rewrite, verify its new tip and stop. If push error/timeout, record actual remote state with read-only checks; do not retry mutations. Next ChatGPT independently checks all 31 remote tag identities, verifies postmerge CI, closes PR5 without merge only after its exact tip preserved, and prepares C006 to retire only verified remote heads using expected-SHA leases. Keep rewrite until final report committed and its exact final remote archive tag verified; then retire its remote ref last. All local branches/worktrees and private preservation refs remain intact, production untouched. QA deferred.

## C005 execution record — 31 exact archive tags published atomically

Started clean on `/home/mingo/mingo-development/worktrees/mingo-step1-essential`, branch `rewrite/step1-essential`, at `9df1b438a9a7fbe0beae19e61ca9500c756383f0`. `git fetch origin` and `git merge --ff-only origin/rewrite/step1-essential` exited 0, reaching `371044ea742163e8e5194b9c461f2c39d4db0427`. Verified pins before publication: main `1e39d1c14767f2d152c916d3429916522e04308f`; candidate `b83ee59de4fdd9fbc8f07e1237c5b651fb00c1a4`. The required post-merge GitHub Actions runs were independently read by exact run ID; all three are `completed/success` with `head_sha=1e39d1c14767f2d152c916d3429916522e04308f`: Essential Step 1 Checks `48744397656`, Simulation Checks `48744397821`, and Deploy Documentation `48744397622`.

The C003 manifest and C004 workflow preflight SHA256s matched their required values. Preflight cross-checked all **30** historical origin branch names/tips in both the C003 report and local preservation tags; all **5** local-only branch refs, the stash, and **4** original tags remained exact. `git ls-remote --heads origin` contained exactly the expected **33** heads (30 historical, main, rewrite and candidate); no extra/moved historical tip was found. Main and candidate trees matched, and remote archive tag names were absent or exact before push. The candidate worktree remained clean at its pinned commit.

Created the local candidate archive tag `refs/tags/archive/2026-12-11/remote/release/consolidation-c002` at exactly `b83ee59de4fdd9fbc8f07e1237c5b651fb00c1a4` with create-only `git update-ref`. Then issued one atomic push containing only **31 explicit one-to-one tag refspecs**, each with an expected-absent lease, `--no-follow-tags`, and no force. Push exited **0** in **4.047 s**; GitHub reported all 31 as new tags. No branch or other refspec was sent. Read-only `git ls-remote --refs --tags origin` verification confirmed all **31/31** exact names and commit SHAs; the remote archival namespace contains exactly 31 expected tags. Remote branch heads remained unchanged. Existing tags, private local refs and stash were rechecked unchanged. The archive tag for active rewrite was intentionally not created; its final handover tip remains for a later authorized preservation step.

Exact mapping and command/result evidence is in `/home/mingo/mingo-development/evidence/c005-archive-publication-20261211/publication.json`, SHA256 `0ba21bbd20d295c20716123a2aaa3a56c51543f6b75ba74614fc607ad8c34c06`. Two preliminary read-only preflight attempts exited **1** before any mutation: one had a Python syntax error; one parsed `git ls-remote` columns in reverse and falsely reported all branch names missing. The corrected preflight passed before local tag creation or remote push; the failed attempts changed no refs. No branch deletion, PR closure, worktree removal, merge, production update/data access, reconstruction or QA occurred. C005 status: **EXECUTED**. Next responsible agent: **CHATGPT** to independently review the 31 remote tag identities and prepare any separately authorized retirement packet. QA remains deferred.


## C005 acceptance and authorized PR5 closure (ChatGPT)

Reviewed C005 execution commit 0d434f4250b16d73ed3413ff7c433b6b30f44c24 and header-only correction f9595a3cfaa7a66c7d5d210e79c7f80c0e788082. The latter advanced the branch during review, so initial guarded write was withheld; exact one-line status correction independently verified before dispatch. Atomic tag-only publication exit0, 4.047s; 31 exact remote lightweight tags. Preliminary syntax/ls-remote column parsing errors were read-only and corrected before mutation. C005 publication.json SHA256 0ba21bbd20d295c20716123a2aaa3a56c51543f6b75ba74614fc607ad8c34c06. Independent GitHub API comparison of all 30 historical origin rows in C003_BRANCH_DISPOSITION.md plus candidate b83ee59 against live branch heads AND remote archive tag refs: exactly 31/31 same full SHAs, all tags type commit, no extra archive tags, no unexpected or moved branches; 33 heads (main, rewrite, 31 archived). Main remains 1e39d1c14767f2d152c916d3429916522e04308f; all three main push workflows success (48744397656, 48744397821, 48744397622). The sole remaining open PR5 head c44b8cee314b2a20190a1332365e27cda946ad21 matches its exact remote tag; closed PR5 without merge under user authorization, appended disposition note preserving deferred legacy exposure work and other unique historical changes. PR7 remains merged. No runtime, production, local worktree or local branch modification. User authorization quoted above remains sufficient for C006 and final bounded remote retirement subject to safeguards.

## C006 — EXECUTED: exactly 31 historical remote branch refs retired atomically

Started clean and synchronized in `/home/mingo/mingo-development/worktrees/mingo-step1-essential`, branch `rewrite/step1-essential`, HEAD `4d958bc9aaff6ea879da07a6c861a324be496a6f`. `git fetch origin` and `git merge --ff-only origin/rewrite/step1-essential` both completed successfully; no advance was needed. No production checkout or data was accessed, no tests/QA/reconstruction were run, and no local branch, worktree, tag or private ref was changed.

Read-only preflight verified the immutable C003 report at `47aec6b6eb5d80850d3b8f3cdc1ce93b5b5b56c9`, C005 publication evidence SHA256 `0ba21bbd20d295c20716123a2aaa3a56c51543f6b75ba74614fc607ad8c34c06`, and the C003 preservation manifest SHA256 `00aa77666047a7d1b6215343fbb738c2d78de2ae742cb74cb0d091475bcb960d`. The 30 historical origin rows plus `release/consolidation-c002=b83ee59de4fdd9fbc8f07e1237c5b651fb00c1a4` formed exactly 31 unique expected heads. Before mutation, remote contained exactly 33 heads: those 31, main `1e39d1c14767f2d152c916d3429916522e04308f`, and rewrite at the starting HEAD. All 31 heads matched their exact `refs/tags/archive/2026-12-11/remote/<name>` tag SHAs; no extra archival tag existed. Read-only `gh api` checks returned PR5 closed/unmerged at `c44b8cee314b2a20190a1332365e27cda946ad21` and PR7 closed/merged at `b83ee59de4fdd9fbc8f07e1237c5b651fb00c1a4`. The 5 private branch preservation refs, stash `7bee1b87122c6f031136bf6ace5188a7ec722efa`, 7 local branches, 84 worktree registrations and four pre-existing local tags were recorded. Three pre-existing remote tags were present and recorded; the fourth original tag existed locally only, consistent with the C005 record of three remote tags before publication.

Executed one `git push --atomic --no-follow-tags origin` with exactly 31 per-branch `--force-with-lease=refs/heads/<name>:<expected-sha>` compare-and-delete leases and exactly 31 explicit `:refs/heads/<name>` deletion refspecs. No other refspec was sent. Exit status **0**, elapsed **2.048 s**; GitHub reported all 31 refs deleted. This lease guarded deletion only; no ref was force-updated. There was no fallback or retry.

Postflight `git ls-remote` verified exactly two remote heads remain, main and rewrite at their unchanged pre-commit SHAs. All 31 remote archive tags still match their expected commits. The three pre-existing remote tags remain exact; all 35 local tags, all 7 local branch tips, all 5 private refs, stash, and all 84 worktree registrations are unchanged. Active checkout is clean. Exact maps, before/after snapshots, commands, push output and verification are stored at `/home/mingo/mingo-development/evidence/c006-remote-retirement-20261211/{preflight.json,push_result.json,postflight.json}`.

Preflight scripting had two corrected read-only assertion issues before the push: the first helper inverted ref-name/SHA columns while comparing local tags; the corrected run showed all 31 exact. A subsequent assertion expected all four local original tags to exist remotely, while C005 recorded only three remote originals; inspection confirmed those three unchanged and the fourth is local-only. No refs or remote state changed during these checks. A postflight script initially used the wrong JSON key for the saved remote-tag snapshot; it was corrected and the complete read-only postflight passed. No unresolved blocker.

C006 status: **EXECUTED**. Next responsible agent: **CHATGPT** to review C006 and prepare C007 for final rewrite preservation/retirement. Preserve every local branch, worktree, private ref, stash and tag. Do not resume QA or modify production.
