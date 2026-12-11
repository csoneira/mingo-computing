# Local workspace consolidation audit

**Snapshot:** 2026-12-11, Linux host `/home/mingo`; read-only audit except for this report branch checkout and the two documentation files being committed.
**Canonical production checkout:** `/home/mingo/mingo-computing` (not synchronized or modified).
**Remote baseline:** `main` at `1e39d1c14767f2d152c916d3429916522e04308f`.
**Scope:** local Git state and workspace directories relevant to consolidating `/home/mingo/mingo-development`, `/home/mingo/mingo-maintenance`, and `/home/mingo/mingo-audit-archive`.

This report contains file names, Git identities, aggregate sizes and preservation decisions. It intentionally excludes credential values, secret contents, raw crontab contents, detector data contents, and sensitive environment/configuration contents. Local paths are recorded only where necessary to make the inventory and proposed moves verifiable.

## Executive inventory

| Area | Observed state | Disposition |
|---|---:|---|
| Registered worktrees in the shared Git repository | 84 total: canonical production checkout 1; historical archive 79; development workspace 2; `/tmp` 2 | Preserve all pending independent review; do not run `git worktree remove/move` while it would alter production-root Git metadata. |
| Worktree state at audit | 45 clean; 39 dirty; 191 status entries across dirty trees (115 modified, 68 untracked, 8 deleted) | Preserve all dirty overlays and untracked content. The path/head inventory follows; unique content is summarized below. |
| Worktree commit tips | All 84 tips found reachable from local `main` or verified remote archival tags: 2 from main, 82 from archive tags | Commit reachability does not preserve uncommitted overlays or generated evidence. |
| Local branches | 7; all branch tips retained by their branch, main or an archival tag/private ref | No branch cleanup proposed in this audit. |
| Remote-tracking refs | `origin/HEAD` and `origin/main` only; main is `1e39d1c…`; the local `main` checkout is 20 commits behind | Do not fetch/pull/switch the canonical checkout as part of local consolidation. |
| Stash/private refs | One stash (`7bee1b87122c6f031136bf6ace5188a7ec722efa`), five private branch refs and one private stash ref | Preserve; do not drop or rewrite. |
| Local tags | 36 total, including 32 dated archival tags; remote mappings for archival tags were verified in C005–C007 | Preserve all tags; some older tags are local-only or have original annotated-tag identities. |
| Archive storage | `/home/mingo/mingo-audit-archive` 20 GiB; its worktrees 17 GiB; maintenance records 29 MiB | Treat as permanent historical evidence until ChatGPT reviews any specific candidate for deduplication. |
| Development storage | worktrees 274 MiB before this audit clone; evidence 780 KiB; scratch 187 MiB | Keep evidence; distinguish validated replay outputs from reproducible caches and generated docs. The isolated topic clone created for this documentation push is additional. |
| Filesystem | 228 GiB total, 182 GiB used, 35 GiB available, 85% used at snapshot | Capacity pressure is material; this report authorizes no deletion or move. `du` values are apparent tree usage, not guaranteed reclaimable bytes. |
| Git object database | 138.58 MiB packed, 28.80 MiB loose, zero garbage | No Git garbage collection or pruning proposed. |

## Registered worktrees

The table is the registered worktree set of the shared repository at `/home/mingo/mingo-computing` as observed on 2026-12-11. `state` is the audit snapshot; dirty rows are not disposable. Every row's commit tip is preserved by `main` or a verified archival tag, but some rows also carry unique working-tree content.

| Registered path | HEAD | Ref/state | Worktree status |
|---|---|---|---|
| `/home/mingo/mingo-computing` | `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4` | `refs/heads/main` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/a001r-png-evidence` | `938fac798b4bae9b88bd05517980a65e1ed3bdb0` | `refs/heads/review/diagnostic-pngs-20261209` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/c005-make-topology` | `9aa5768914dfab21acfbea149b1bf385ca7e48aa` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/c005-make-tsum` | `9aa5768914dfab21acfbea149b1bf385ca7e48aa` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/c005-normal` | `9aa5768914dfab21acfbea149b1bf385ca7e48aa` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/c005-null-control` | `9aa5768914dfab21acfbea149b1bf385ca7e48aa` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/c005-null-list-tsum` | `9aa5768914dfab21acfbea149b1bf385ca7e48aa` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/c005-null-scalar-topology` | `9aa5768914dfab21acfbea149b1bf385ca7e48aa` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/c006-normal` | `49663604820e13933fa072cbb5c33f51319224a3` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/c006-null-A` | `49663604820e13933fa072cbb5c33f51319224a3` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/c006-null-B` | `49663604820e13933fa072cbb5c33f51319224a3` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/c006-null-C` | `49663604820e13933fa072cbb5c33f51319224a3` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/c007-coin` | `49e1c990bfe7099962d9eeb3d6e0247c3ed0c9b8` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/c007-self` | `49e1c990bfe7099962d9eeb3d6e0247c3ed0c9b8` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-c002-empty-coin.fisPgD` | `28a10ed4870336b9a1f2267a604d9649f8b762d5` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-c002-empty-self.wBCwFZ` | `28a10ed4870336b9a1f2267a604d9649f8b762d5` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-c002-normal-current` | `28a10ed4870336b9a1f2267a604d9649f8b762d5` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-c002-stage2-pair` | `28a10ed4870336b9a1f2267a604d9649f8b762d5` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-c002-zero-coin.3bW44v` | `28a10ed4870336b9a1f2267a604d9649f8b762d5` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-c002-zero-self.dpslRY` | `28a10ed4870336b9a1f2267a604d9649f8b762d5` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-c003-empty-coin` | `c52b18b59a889eabfb2c1c4808967945fd829ab3` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-c003-empty-self` | `c52b18b59a889eabfb2c1c4808967945fd829ab3` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-c003-inactive-coin` | `c52b18b59a889eabfb2c1c4808967945fd829ab3` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-c003-inactive-self` | `c52b18b59a889eabfb2c1c4808967945fd829ab3` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-c003-normal-current` | `c52b18b59a889eabfb2c1c4808967945fd829ab3` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-dec6-baseline.dLedta` | `cac1cb43e044cb28b834867a7dae2db7f4e3734c` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-dec6-empty.31DBAQ` | `cac1cb43e044cb28b834867a7dae2db7f4e3734c` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-dec6-full.M0kxtT` | `e099eebae30d1534ac02d7b23c424447e4b790bf` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-dec6-full.VOpp6H` | `cac1cb43e044cb28b834867a7dae2db7f4e3734c` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-dec6-joined-false.JTKGBW` | `cac1cb43e044cb28b834867a7dae2db7f4e3734c` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-dec6-joined-true.R8i3Po` | `cac1cb43e044cb28b834867a7dae2db7f4e3734c` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-dec6-normal.aEynYW` | `e099eebae30d1534ac02d7b23c424447e4b790bf` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-dec6-second-after.wxnATa` | `e099eebae30d1534ac02d7b23c424447e4b790bf` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-dec6-second-before.PNbI9J` | `cac1cb43e044cb28b834867a7dae2db7f4e3734c` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-dec6-task4-compact-after.tCDFaq` | `2edafd0ec858c185c63dbcd0c80d661351e13f7c` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-dec6-task4-compact-before.6S6SQ9` | `cac1cb43e044cb28b834867a7dae2db7f4e3734c` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-final-zero-coin.RaLJ9O` | `70325cb8a5a3431e22c3e122eb13b73acbbf71d5` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-final-zero-self.fr9Deq` | `70325cb8a5a3431e22c3e122eb13b73acbbf71d5` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-inactive-followup.CcAmfP` | `70325cb8a5a3431e22c3e122eb13b73acbbf71d5` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-pr5-baseline-replay.sTf1ze` | `6fee2b6b1bb93c8b8a911764abf40ec80ae0976f` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-projection-followup.NuMTfE` | `a98b80f0049783e5a5a1c1323ccd6571a0e7b35b` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-second-followup.um5emr` | `70325cb8a5a3431e22c3e122eb13b73acbbf71d5` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-serial-after.GsaG9T` | `c1afa390d7fba8f296651874121b44557a759935` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-serial-before.l7jFOF` | `2edafd0ec858c185c63dbcd0c80d661351e13f7c` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-station2-after.We2wJc` | `70325cb8a5a3431e22c3e122eb13b73acbbf71d5` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-station2-before.lglxC4` | `2edafd0ec858c185c63dbcd0c80d661351e13f7c` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-task2-contract` | `6aae60c071fdeeef80882ca8a766b11fa6f398f4` | `refs/heads/fix/task2-calibration-contract` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-zero-replay.oUMVzV` | `2edafd0ec858c185c63dbcd0c80d661351e13f7c` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/mingo-zero-self-replay.zfTkuv` | `2edafd0ec858c185c63dbcd0c80d661351e13f7c` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c008-r1-run-n9ke1i3k/coin-after` | `07278ced5edfcd8a1205ea5ddf88bddcdcdff645` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c008-r1-run-n9ke1i3k/coin-before` | `159bb0914134295336416347a4d1fda8941ee6e4` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c008-r1-run-n9ke1i3k/self-after` | `07278ced5edfcd8a1205ea5ddf88bddcdcdff645` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c008-r1-run-n9ke1i3k/self-before` | `159bb0914134295336416347a4d1fda8941ee6e4` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c010-candidate-nd1lg87z/worktree` | `598d787653b70823634becd3e7ccaa3654b6893f` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c011-tdif-20261207T103732Z/insufficient-make/worktree` | `0fa553d08736be906b512815687a1cfcba487c47` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c011-tdif-20261207T103732Z/invalid-file/worktree` | `0fa553d08736be906b512815687a1cfcba487c47` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c011-tdif-20261207T103732Z/normal/worktree` | `0fa553d08736be906b512815687a1cfcba487c47` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c012-application-20261207T112722Z/worktree` | `07a28317f1777fb03d678879a2b957a939d22c29` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c013-task2-20261207T120344Z/invalid` | `40747b980d4cee71fd558f61922a9b50face473d` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c013-task2-20261207T120344Z/normal` | `40747b980d4cee71fd558f61922a9b50face473d` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c014-task4-20261207T122515Z/coin` | `5095df460093ba8e17f4d97bb2e8c36a77a5beb8` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c014-task4-20261207T122515Z/self` | `5095df460093ba8e17f4d97bb2e8c36a77a5beb8` | `detached` | clean |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c015-run-20261207T/run` | `6318a3ab2f519d18967b91a65de5cc6ae46645ee` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c016-stage1-step2-20261207TULu1ag/run` | `75244f2960152cc9f281d5b746fdfa9f05b53844` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c017-stage1-chain-20261207Tyd8QMV/run` | `f0e16f44ebd2e0b18fca04cab8dd1618df8c7c63` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c018-step2-reference-20261207T911475a/run` | `911475a8c40d32053429e4711097e06d4dae6760` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c020-task2-pair-event-20261207T150402Z/baseline/run` | `2e47f3897ecb939dc4c5151aa58ea9c63447784a` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c020-task2-pair-event-20261207T150402Z/candidate/run` | `9d19fbddfd04468deac39596a6110f48d7c7bb90` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c021-task2-calibrated-source-20261207T/run` | `8e44d2b82b9ea1c3ccb20806a9e825e94846c8bd` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c023-task2-strip-local-20261207T154112Z/run` | `962e5f7b1dae54aac99ff26f9d87f5f2cfbb6a0a` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c024-r1-replay-u93xheax/task2` | `a897467f5a656411edf06cb29d79520dac2da372` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c024-r1-replay-u93xheax/task3` | `a897467f5a656411edf06cb29d79520dac2da372` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c024-r1-replay-u93xheax/task4` | `a897467f5a656411edf06cb29d79520dac2da372` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c025-task2-9t2af2gv/coincidence` | `65e266668a9501d5809d8b0cf9de6cb3c2be9e13` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c025-task2-9t2af2gv/selftrigger` | `65e266668a9501d5809d8b0cf9de6cb3c2be9e13` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c026-linear-replay-20261207/task1_coin_code` | `0cd3686467f9d13f70cf6e1733ca2a0de98ade5a` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c026-linear-replay-20261207/task1_self_code` | `0cd3686467f9d13f70cf6e1733ca2a0de98ade5a` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c026-linear-replay-20261207/task2_coin_code` | `0cd3686467f9d13f70cf6e1733ca2a0de98ade5a` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c026-linear-replay-20261207/task3_coin_code` | `0cd3686467f9d13f70cf6e1733ca2a0de98ade5a` | `detached` | dirty |
| `/home/mingo/mingo-audit-archive/worktrees/nested/c026-linear-replay-20261207/task4_coin_code` | `0cd3686467f9d13f70cf6e1733ca2a0de98ade5a` | `detached` | dirty |
| `/home/mingo/mingo-development/worktrees/c002-consolidation-20261211` | `b83ee59de4fdd9fbc8f07e1237c5b651fb00c1a4` | `detached` | clean |
| `/home/mingo/mingo-development/worktrees/mingo-step1-essential` | `81051fdddb864dfcb7ab206dc657b65c2d6503b9` | `refs/heads/rewrite/step1-essential` | clean |
| `/tmp/c009-task2-901rztim/baseline` | `0ae1f84fbd86a5bee304f823271ba073eceda132` | `detached` | clean |
| `/tmp/c009-task2-901rztim/candidate` | `dad4e16a73db440b003595cc73c55cf0bb1f41d3` | `detached` | clean |

The extra checkout used to publish this report is a separate clone at `/home/mingo/mingo-development/worktrees/maintenance-local-workspace-consolidation`, branch `maintenance/local-workspace-consolidation`, based on remote main. It is not registered in the production repository's common Git metadata and was created after the 84-worktree inventory. Keep it as the dedicated topic workspace pending ChatGPT's review; it must not be mistaken for a historical duplicate.

### Local refs and preservation

Observed local branches:

| Branch | Tip | Preservation / relationship |
|---|---|---|
| `main` | `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4` | Canonical checkout; `origin/main` is 20 commits ahead. Do not synchronize it in this task. |
| `fix/task2-calibration-contract` | `6aae60c071fdeeef80882ca8a766b11fa6f398f4` | Historical branch; upstream retired; its tip is archived remotely. |
| `release/step1-preproduction` | `7a3d1949…` | Private historical branch, preserve. |
| `release/step1-preproduction-r1` | `e41d0a90…` | Private historical branch, preserve. |
| `release/step1-preproduction-r2` | `06dece76…` | Tip is reachable from current main. |
| `review/diagnostic-pngs-20261209` | `938fac798b4bae9b88bd05517980a65e1ed3bdb0` | Tip has verified remote archival preservation. |
| `rewrite/step1-essential` | `81051fdddb864dfcb7ab206dc657b65c2d6503b9` | Remote branch retired; tip preserved by verified archive tag and local branch. |

The abbreviated tips for the two release branches above are as displayed by the local branch audit; consult the live local ref before any future operation. The remote-tracking set is `origin/HEAD -> origin/main` and `origin/main`. Remote historical branches were retired in C006/C007 after exact archival-tag verification. The local stash is `stash@{0}` with SHA `7bee1b87122c6f031136bf6ace5188a7ec722efa`; its message is omitted from this public inventory. C003 preservation evidence records five private branch refs plus one private stash ref. Retain the stash, refs, tags, all local branches and all worktree tips.

### Dirty and untracked worktree content

The 39 dirty trees were observed under `/home/mingo/mingo-audit-archive/worktrees`; all worktree paths, HEADs and snapshot status are enumerated above. Dirty groups include `c005-*`, `c006-null-{A,B,C}`, `mingo-c002-stage2-pair`, `mingo-dec6-*`, `mingo-zero-*`, and nested C011/C013/C015/C016/C017/C018/C020/C021/C023/C024/C025/C026 replays. Preserve each complete overlay, including file deletions, until a scientific reviewer maps it to a durable commit/evidence record.

Content comparison against all local refs found 26 distinct modified tracked-file blob variants, across 10 paths (56 file instances in repeated worktrees). These are not in main, archival tags, private refs, or another local branch as exact blobs:

- Task 0: `script_0_acq_to_raw.py` (one distinct variant; two copies).
- Task 1: `config_task_1.yaml` (four variants).
- Task 2: `config_calibration_subsample_task_2.yaml` (seven variants) and `config_task_2.yaml` (seven variants).
- Task 3: `config_task_3.yaml` (one variant); Task 4: `config_task_4.yaml` (two); Task 5: `config_task_5.yaml` (one).
- Stage 1 Step 2: `config_step_2.yaml` (one); Stage 2 accumulation: `config_step_1_accumulation.yaml` (one); `tests/test_stage2_accumulation.py` (one).

Do not promote these as accepted settings or code without scientific review. Unique untracked contents include two different `CONTEXTUAL/CONFIG/c013_paths.yaml` files in C013 `invalid` and `normal`, and one shared `SUPPORT/SHARED_CODE/empty_acquisition.py` blob present in two zero-replay trees (three distinct untracked blob contents across two paths; four instances). Preserve them.

Eight deletion overlays in `/home/mingo/mingo-audit-archive/worktrees/nested/c024-r1-replay-u93xheax/task3` concern Task 5 files (`config_final_plots_task_5.yaml`, `config_gates_task_5.yaml`, `config_parameters_task_5.csv`, `config_task_5.yaml`), Task 6 and Task 7 `config_plots.yaml`, and Step 2 `config_plots.yaml` / `config_step_2.yaml`. The committed base blobs remain in preserved history; the deletion overlays themselves are unique local state. Retain until explicitly dispositioned.

Sixty-four other untracked entries were four Task 5 configuration files repeated across 16 nested worktrees; identical content exists in main or archival commits. These repeated copies are content-redundant, but their containing worktrees are registered and must not be removed outside a separately authorized Git-aware operation.

## Workspace directory inventory and integration candidates

### `/home/mingo/mingo-development`

- `evidence/` is about 780 KiB and holds C002 branch-content inventory plus C003/C005/C006/C007 preservation, publication, retirement, and final-seal records. These are essential audit evidence. The C002 JSON has SHA-256 `a030c11e790592428beadc2fdd5963e78218719e2dc6d674fdbe1a25b60a558f`; use the recorded verification rather than regenerate it.
- `worktrees/c002-consolidation-20261211` is a clean detached main-based candidate at `b83ee59de4fdd9fbc8f07e1237c5b651fb00c1a4`, about 131 MiB, ancestor content preserved by main/archive tags. It duplicates source checkout content but is registered and is evidence of the candidate; preserve until ChatGPT approves an exact retire disposition.
- `worktrees/mingo-step1-essential` is clean at sealed commit `81051fdddb864dfcb7ab206dc657b65c2d6503b9`, about 144 MiB. Its local rewrite branch is retained and remote branch retired. This historical development checkout is redundant in committed source content but is a registered worktree and contains audit context; preserve until explicitly reviewed.
- `scratch/q001-essential-qa-20261210` is about 61 MiB and contains the accepted Q001/C001 real-acquisition replay: pinned acquisition reference, sealed registry/configuration, Task 0–4 outputs, calibration JSON and logs. It is unique scientific validation evidence. Despite its name/location, retain; relocation to `evidence/` is reasonable only after a same-filesystem, hash/link verified move and explicit packet.
- `scratch/c004-final-20261211/tag_workflow_preflight.json` (24.7 KiB; SHA-256 `d24b9999597cdff4a596471cd6feff720a4f9dae23c797fe8a02ad96b975e27c`) is retained evidence for the archival-tag workflow and must remain. Its generated `docs-site/` output (~99 MiB) is reproducible and is a cleanup candidate after confirming no process has it open. Nested pytest fixtures/caches under `scratch/c002-consolidation-20261211/pytest-of-mingo` (~5.5 MiB), `scratch/c004-final-20261211/pytest-of-mingo` (~11 MiB), and top-level `scratch/pytest-of-mingo` (~11 MiB) are reproducible; delete only under later authorization and after confirming no active test uses them.
- Other Q001 nested pytest fixtures (~9.4 MiB) are reproducible test artifacts, but the replay products/logs and sealed input registry in that directory are evidence; classify file-by-file before a future cleanup.
- The two clean registered `/tmp/c009-task2-901rztim/{baseline,candidate}` worktrees are at `0ae1f84fbd86a5bee304f823271ba073eceda132` and `dad4e16a73db440b003595cc73c55cf0bb1f41d3`, about 274 MiB combined. They have replay products including cleaned Parquet. No matching process was found during the prior audit snapshot. They are temporary-path dependencies and valuable comparison evidence; retain until the C009 result is explicitly mapped and then archive/retire using Git-aware operations.

### `/home/mingo/mingo-maintenance` and archived maintenance records

- The only current utility is `scripts/cleanup_old_parquets.py` (7.7 KiB). It is reusable operational software as a manually invoked age-filtered Parquet cleanup utility: dry-run by default, excludes symlinks/non-regular files and non-Parquet files, writes a JSONL plan, rechecks inode/size/mtime before unlink, fsyncs journals/directories, and refuses deletion on scan errors. Do not run, edit, or integrate it as an automatically scheduled task without a separately approved maintenance review.
- It has absolute-path dependencies: `--root` defaults to `/home/data`; plan/journal scratch is hard-coded under `/home/mingo`. The worktree policy and relocation history also use absolute `/home/mingo/...` paths. Portability work should parameterize output roots and document path migration; never blindly rewrite paths in the preserved evidence.
- `/home/mingo/mingo-audit-archive/maintenance` is about 29 MiB. `cleanup/` contains dated age-cleanup plans, journals and outcomes. `retention/` contains candidate manifests and before/installed/paused/restored crontab snapshots, a production-state marker, and original config/hash records. These are essential operational provenance, not reusable code. Preserve their restricted local permissions; do not publish their raw contents because schedules and paths may be sensitive. The public report intentionally omits crontab content and line-level data.
- Reusable documentation is the repository's `DOCUMENTATION/AUDIT/AGENT_PROTOCOL.md`, audit index, this continuation, the historic C001–C007 audit reports, and H005 workspace policy. They describe the permanent directory hierarchy, archive journals, branch-preservation rules and safe worktree protocol. Integrate/maintain these as repository documentation, but treat the immutable audit records as evidence rather than rewriting their conclusions.

### `/home/mingo/mingo-audit-archive`

- Total about 20 GiB, including `worktrees/` about 17 GiB, maintenance records about 29 MiB and retained H001 manifests. It contains 79 registered historical worktrees plus scenario-specific scientific evidence.
- Large evidence roots noted during audit: `s003-two-arm-20261208` (~872 MiB), `c026-linear-replay-20261207` (~318 MiB), `j005-cartesian-residuals-20261209` (~290 MiB), `o004-essential-batch-20261209` (~277 MiB), `j006-task-local-lake-20261209` (~231 MiB), `s003-geometry-truth-20261208` (~192 MiB), `m001-multistation-20261209` (~158 MiB), `r001-release-preflight-20261209` (~130 MiB), `a001-real-data-20261209` (~80 MiB), `r007r-step1-equivalence-20261210` (~52 MiB), `e001-task0-replay-20261207` (~47 MiB), `r007-step1-equivalence-20261210` (~44 MiB), and O001/O002/O003 roots (~62 MiB each). These are potentially unique calibration, reconstruction, geometry, release, or parity evidence and must be retained pending expert review.
- All historical worktree HEADs are preserved by main or a remotely verified archival tag. This does not imply their generated outputs are byte-identical or scientifically redundant. Treat E/J/L/M/S/C/O/R scenario evidence, diagnostics and recorded manifests as permanent until the corresponding review identifies an exact duplicate and proves hard-link/content identity.
- Data audit under archived worktrees counted 635 Parquet paths (5,880,324,623 logical bytes) and 29 DAT paths (919,638,584 logical bytes). There were 630 unique Parquet inodes and five extra hard-link paths in five groups. Hash comparison covered 664 Parquet/DAT paths, 659 unique-inode files (~6.8 GB), and found 233 repeated SHA-256 groups across 350 duplicate paths, an upper-bound duplicate logical size of ~3,731,185,520 bytes. This is not safe/reclaimable capacity: the upper bound includes hard links and potentially distinct scientific roles. One DAT appears identically in 11 trees; one cleaned Parquet appears in 20. No data-file deletion is authorized.
- PNG/JPG/JPEG counts were 13,465 PNG (~4.58 GB), 1,659 JPG (~2.79 GB), and 237 JPEG (~144 MB). Those were not content-hash compared. They may include scientific diagnostic figures and must not be treated as disposable based on format or repeated names.

## Git common-dir and operational dependencies

All 84 registered worktrees use `/home/mingo/mingo-computing/.git` as their shared Git common directory. Even an operation issued from an archived worktree (such as `git worktree remove`, `git worktree move`, `git worktree prune`, branch deletion or ref cleanup) can mutate production-root Git metadata. This is a hard blocker to retiring or relocating registered worktrees under the present “do not modify production checkout” condition. A future safe plan must either obtain explicit authorization for Git metadata changes, or establish and validate an independent preservation clone that contains every required ref, stash, tag, uncommitted overlay and evidence mapping before moving/removing registered trees. Filesystem moves alone can strand registrations and absolute path references.

Other dependencies and blockers:

1. Active production/test processes were observed during the earlier audit snapshot, including Task 0 and Step 2 commands and a long-running self-trigger process. Their status is time-sensitive; recheck open files/processes immediately before any proposed move or temporary-output cleanup. Never stop them as part of cleanup.
2. The canonical checkout `main` is 20 commits behind `origin/main`. Synchronizing it is explicitly out of scope and can collide with active production behavior.
3. Historical relocation journals and scripts may contain former absolute paths. Resolve old paths from `/home/mingo/mingo-audit-archive/manifests` and the relocation logs; preserve journal content. The C009 registered worktrees additionally live under `/tmp` and must be moved only with verified Git-aware relocation.
4. Cleanup scripts and maintenance cron snapshots can refer to production roots/schedules. Keep the report free of their secret/sensitive values and do not execute them.
5. The host volume was 85% full (35 GiB free) at snapshot. Duplicate-content estimates are upper bounds and insufficient grounds for deletion; hard links mean logical file-size totals overstate reclaimable blocks.

## Proposed consolidation plan for ChatGPT review

No action below was performed by this audit. Sequence is proposed so content is preserved before any space is reclaimed.

1. **Approve a permanent hierarchy.** Keep one canonical checkout at `/home/mingo/mingo-computing`; one dedicated development area at `/home/mingo/mingo-development/{worktrees,evidence,scratch}`; and one historical archive at `/home/mingo/mingo-audit-archive/{worktrees,evidence,maintenance,manifests}`. Keep the compact maintenance entry point and reviewed operational documentation under `/home/mingo/mingo-maintenance` or integrate reviewed code/docs into repository only after a separate source review. No further top-level experiment directories.
2. **Resolve Git metadata ownership first.** Do not remove/move any registered worktree while all registrations point to production-root `.git`. Validate a preservation clone and manifest of refs, tags, stash, linked worktree commit tips, overlays, untracked files, and evidence. Then obtain a distinct explicit packet for each Git-aware location transition. Keep unique dirty content as immutable patch/bundle plus original path mapping only after independent verification; never reset it away.
3. **Protect scientific evidence.** Mark Q001 real-acquisition outputs, C002–C007 records, all E/J/L/M/S/C/O/R validation artifacts and maintenance journals permanent. Move Q001 outputs from `scratch/` to `evidence/` only via a verified reversible move preserving contents, metadata and hardlinks. Never delete acquisitions, fitted calibrations, event tables, geometry/timing outputs or diagnostic plots based on extension, mtime, name, or Git reachability alone.
4. **Map reusable materials.** Candidate repository materials are the reviewed cleanup utility and operator documentation; H005/AGENT_PROTOCOL hierarchy guidance; and selected historical scientific modules only after ChatGPT review. Do not directly integrate dirty Task configs/scripts or old Task 5–7/QA branches. Inventory absolute path literals and convert only in reviewed code changes.
5. **Remove low-risk reproducible artifacts last.** After process/open-file checks and confirmation that reports are committed, candidate cleanup is generated `scratch/c004-final-20261211/docs-site/` (~99 MiB), standalone pytest caches under `scratch/` (~27 MiB including duplicates) and verified regenerated caches. Do not include Q001's scientific outputs or sealed inputs in a broad scratch deletion.
6. **Deduplicate archive datasets only by verified identity and role.** For each SHA/inode group, identify acquisition, stage, calibration, code/config identity, event population and role. Prefer preserving hard links where valid; calculate allocated blocks with inode/link accounting before estimating reclaimable space. Require a reviewed manifest and reversible move/quarantine before eventual deletion.
7. **Retire redundant worktrees only after branch/evidence disposition.** Candidates for later review include repeated scenario worktrees at identical HEADs, the clean C002 candidate, and the sealed rewrite checkout. For each, compare status, untracked/deleted overlays, commit, evidence files, process/open-file references and Git registration. Keep at least one clean reproduction checkout for the accepted baseline and preserve all unique local changes. No branches/tags/stashes/private refs may be dropped under this proposal.
8. **Verify final state.** Produce path-to-content/hash manifests, worktree registration and branch/ref inventory, hardlink/inode map, `df`/allocated-byte totals, and absolute-path reference scan before/after each authorized stage. Require ChatGPT review between stage packets.

## Audit commands and limits

Read-only commands included `git worktree list --porcelain`, `git branch -avv`, `git stash list`, `git count-objects -vH`, `git status --porcelain`, bounded `du`, `df -h`, metadata-only `lstat` enumeration, targeted SHA-256 and hardlink grouping for Parquet/DAT files, and process snapshots. `GIT_OPTIONAL_LOCKS=0` was used for status observations. No tests, reconstruction, cleanup, data move/delete, production sync, branch retirement, or Git garbage collection were performed. The numeric counts describe the audited snapshot; worktree status and processes can change.
