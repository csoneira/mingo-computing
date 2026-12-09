# R-002 ingress and storage validation

**Status: EXECUTED. Next reviewer: ChatGPT.** Validation was run from `/home/mingo/mingo-step1-essential` on `rewrite/step1-essential`. Starting revision: `63051707106d8cff3e562e78a3db13783069f3eb`; source checkpoint: `ac51c4edce6447d354692f209f08bbe136f296cf`. The documentation-only handover is the resulting branch HEAD; its exact revision is verified after push and reported in the session handover.

## Validation results

- Compiled all changed Python paths relative to `95d626f11999567f565447c73de33a88937dfb21`: exit 0.
- Ran the four authorized non-plot test files (`test_guide_essential.py`, `test_ingest_essential.py`, `test_essential_physical_configuration.py`, `test_essential_task2_boundary.py`): **70 passed, 20 NumPy timedelta deprecation warnings, 1.46 s**, exit 0. No plot calls were found in these tests. The existing Simulation Checks workflow YAML parses successfully and its tracked test selection includes both new Step 1 tests. CI was not triggered by this packet.
- Same-device Station 0 ingress: copied the pinned 32,901,478-byte simulation DAT to scratch, initialized an isolated root with the packet's 64 MiB smoke-test reserve, then ingested it. Exit 0 in 0.64 s. The source and inbox have SHA-256 `ae31551539c8dc15ba24a233a80ac1ee0be4383f5090d4e8ef0fdf12599cbe0b`; both are device 66306, with different inodes (`7209376` and `7225588`). The disposable sealed copy was consumed after the inbox link and directory sync; the original simulation artifact remains intact. The registry SHA-256 is `11467ccd687e3b5d6488e346b72325d33f74b7999a926c7f59750639d5c6a74d`; its row and the output both contain parameter hash `9c32406180f1841390b2b4c07925a88a87c1baf37f30c6944c2163b9f3114596`. The strace shows inbox `fsync` before source unlink, followed by sealed-directory sync and removal of the temporary working marker.
- Reserve-denial probe on the queued scratch root: requested 38,653,980,672 bytes while 37,580,238,848 were available; guide exited 1 with the expected insufficient-space error. Before/after root inventories are identical: no claim, working, or product changes.
- Direct Task 0 only, using the queued scratch DAT and matching registry: exit 0. The 49,700×71 raw product and both empty 0×71 partitions are exactly equal to the pinned M-001 references by decoded values, ordered columns, dtypes, index, and SHA-256. The raw output's parameter hash equals the selected registry row. No Task 1–4 or full guide run occurred.
- Cross-device ingress: `/dev/shm` device 29 to the audit filesystem device 66306, using only a 68-byte opaque synthetic fixture. Exit 0. Source and inbox SHA-256 are both `04fa139467e4da1bedc54af811903d92805e15382278463c4048406dec2b9382`; destination inode differs. The trace shows temporary-copy file sync, inbox publication/link, inbox sync, temporary unlink and sync, then source unlink and sync. The source fixture was consumed after publication; I removed only its now-empty private fixture directory. No reconstruction ran on these bytes.

## Disk and worktree findings

At the final reading, `/home/data` was ext4 `/dev/sda1`, 100% in `df`'s display with 6,630,252,544 bytes available and 60,888,753 free inodes. Available bytes fluctuated from 5,689,196,544 to 6,630,252,544 across the read-only checks, so these are observations rather than a stable reserve. The root/NVMe filesystem had 38,608,199,680 bytes available. A low-priority metadata-only `du` completed with exit 0: `MINGO_ANALYSIS_STATIONS` 677,792,468,992 B; `PARQUET_LAKES` 82,230,915,072 B; `MINGO_ANALYSIS_STATIONS_CUTOVER_BACKUP_20261105` 69,978,880,384 B; `.MINGO_ANALYSIS_STATIONS.preoffload-2026-11-05` 31,027,335,168 B; `UNPACKER_WORKSPACES` 31,706,062,848 B; `REMOTE_LOG_BACKUP` 31,219,580,928 B; and `SIMULATION_INTERSTEPS` 3,576,119,296 B. No file contents were decoded. Unprivileged `lsof +L1` reported no deleted-open files on `/home/data`; its output warned that the FUSE portal could not be inspected.

The earlier user-authorized retention cleanup is confirmed in [R-001 cleanup report](R001_DATA_CLEANUP_20261209.md): 338 `.parquet` files older than 720 hours were removed from the actual lake backing store while retaining the 100 newest per station, reclaiming 9,754,757,706 bytes. No additional production data or files were deleted during R-002. The cleanup intentionally left Task 5 metadata unchanged; that metadata can refer to removed products. The cleaner's recorded retention preview found no further eligible files under that exact policy.

The prior inventory recorded 1,134 files in `STAGE_0_TO_1` queues and 126 in Task 0 unprocessed queues. One complete successful Station 1 R-001 scratch acquisition occupied 53,646,042 bytes, including a 45,675,416-byte DAT and retained Task 0–4 products. Applying that one acquisition's size to only the 1,134 queued files gives 60,834,611,628 bytes (about 56.7 GiB), before the separate Task 0 queue, concurrent work, temporary publication, or headroom. This is a rough scale estimate, not a capacity guarantee; `/home/data`'s observed free space is far below it.

Rechecked the ten largest clean-status historical worktrees by recorded ignored logical size, then measured allocated usage and current Git status. All ten have ignored/untracked content and a stash entry; all selected HEADs are contained in remote refs, none has a process with its working directory there, and none is referenced by the installed crontab. They remain **BLOCKED** from retirement because ignored data, stashes, and evidence dependencies have not been independently reviewed. Exact paths, revisions, allocated sizes, status lines, stash refs, and remote refs are in `logs/worktree_candidates_rechecked.json` and `logs/worktree_candidate_allocated_du.txt`. No worktree or stash was modified.

## Architecture and compatibility review

- The legacy `route_dat_outputs` in `STAGES/STAGE_0/REPROCESSING/STEP_2/unpack_reprocessing_files.sh` selects `*.dat*` from the unpacker's `asci` directory and moves files to `STATIONS_BASE/MINGOxx/STAGE_0_TO_1`; it touches the destination mtime. It skips existing names unless reprocessing is enabled, in which case it removes the old destination first. The unpacking path holds `.unpacker_io.lock`, and MINGO01 also has a workspace cutover lock. There is no route-level ready manifest, source checksum, or producer-generation identity. The route runs once before unpacking to drain prior outputs and again following successful unpacker return. Thus the current destination is visible to the old queue consumers as soon as the move completes. The active crontab still schedules the legacy Stage 0 bring scripts for Stations 1 and 3 and legacy analysis jobs; it does not schedule `guide_essential.py`.
- Production STEP_FINAL does provide a stronger simulation publication boundary. `write_with_timestamps` writes a staged DAT inside a context manager (so the file is closed on return). The final publisher fsyncs staged files/directories, records a ready journal under `.step-final-publication.lock`, renames sidecar/parameter/registry products, publishes the DAT last, and syncs parent directories. The Station 0 simulation ingester has its own exclusive lock, moves generated files into `MINGO00/STAGE_0_TO_1`, and maintains live/history registries keyed by basename, with history recovery from prior Task metadata. These locks are not shared across the generator, simulation ingester, and physical unpacker. The simulation history does not itself bind a DAT checksum or generation ID. Production and audit STEP_FINAL source hashes differ (`653983e3…` and `751c9b1f…`); both contain the inspected staged publication path, but the development version has additional changes and was not substituted for production evidence.
- Per-station routing must be changed before publishing into `STAGE_0_TO_1` if new acquisitions are to avoid old consumers. The installed jobs, physical queues, simulation path, and basename-only legacy history need a reconciled per-station ownership/identity ledger before cutover. No raw queue scan, producer run, live route change, or scheduler change was made in this packet.
- In the development branch, the default Task 5 gate YAML defines six independent bits: all events; at most one active strip per plane; at most two adjacent; at most three adjacent; any contiguous cluster up to four; and any nonadjacent strips. Its `config_task_5.yaml` has `create_plots: false`, `keep_all_columns_output: false`, random selection, one joined file, and a five-hour tolerance. The candidate `config_step_2.yaml` says `enabled: false` for stations 0, 1, and 3. The production `main` checkout does not contain the new `STEP_2/config_step_2.yaml` or `guide_step_2.py`; the installed crontab contains no schedule for the new guide. In the development branch, `guide_step_2.py` reads `FITTED_LAKE` and writes default gate products to `STAGE_1_PRODUCTS/EVENT_DATA/PARQUET_LAKE`.
- A material compatibility blocker is explicit in `essential_fitted_lake.py`: the compact row-fitted schema is recognized and validated, then rejected with `Compact fitted schema requires Task5 consumer migration`. The current Task 5 adapter only materializes receiver-local columns for the older 276-column fitted schema. The legacy file-flow tracker also reads `postprocessed_*.parquet` from the old gated lake and legacy `STEP_1/TASK_5` metadata paths. Task 5 and the Step 2 guide were not run.

## Commands executed

All commands ran from the audit worktree unless their absolute paths specify otherwise. Setup mistakes were corrected before ingress or reconstruction; details are preserved in `/home/mingo/r002-ingress-preflight-20261209/logs/command_setup_errors.log`.

```bash
git fetch origin
git merge --ff-only origin/rewrite/step1-essential
git diff --name-only -z 95d626f11999567f565447c73de33a88937dfb21 HEAD -- '*.py' | xargs -0 /home/mingo/mingo-computing/.venv/bin/python -m py_compile
/home/mingo/mingo-computing/.venv/bin/python -u -m pytest -q \
  PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/test_guide_essential.py \
  PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/test_ingest_essential.py \
  PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_physical_configuration.py \
  PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_task2_boundary.py
cp -- /home/mingo/s003-two-arm-20261208/no_slew/FINAL/FILES/mi0000001000000.dat \
  /home/mingo/r002-ingress-preflight-20261209/sealed/mi0000001000000.dat
env -i HOME=/home/mingo PATH=/usr/bin:/bin OPENBLAS_NUM_THREADS=1 BLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg \
  /home/mingo/mingo-computing/.venv/bin/python -u PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/guide_essential.py \
  -s 0 --root /home/mingo/r002-ingress-preflight-20261209/station0 --initialize --minimum-free-bytes 67108864
/usr/bin/strace -f -y -e trace=%file,fsync,fdatasync \
  -o /home/mingo/r002-ingress-preflight-20261209/logs/ingress_same_device.strace \
  env -i HOME=/home/mingo PATH=/usr/bin:/bin OPENBLAS_NUM_THREADS=1 BLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg \
  /home/mingo/mingo-computing/.venv/bin/python -u PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/ingest_essential.py \
  --station 0 --root /home/mingo/r002-ingress-preflight-20261209/station0 \
  --sealed-dat /home/mingo/r002-ingress-preflight-20261209/sealed/mi0000001000000.dat \
  --simulation-registry /home/mingo/s003-two-arm-20261208/no_slew/FINAL/step_final_simulation_params.csv \
  --minimum-free-bytes 67108864 --confirm-exclusive-source
env -i HOME=/home/mingo PATH=/usr/bin:/bin OPENBLAS_NUM_THREADS=1 BLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg \
  /home/mingo/mingo-computing/.venv/bin/python -u PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/guide_essential.py \
  -s 0 --root /home/mingo/r002-ingress-preflight-20261209/station0 \
  --simulation-registry /home/mingo/s003-two-arm-20261208/no_slew/FINAL/step_final_simulation_params.csv \
  --minimum-free-bytes 38653980672
env -i HOME=/home/mingo PATH=/usr/bin:/bin OPENBLAS_NUM_THREADS=1 BLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg \
  /home/mingo/mingo-computing/.venv/bin/python -u PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_0/script_0_acq_to_raw.py \
  0 --input-file /home/mingo/r002-ingress-preflight-20261209/station0/inbox/mi0000001000000.dat \
  --output-dir /home/mingo/r002-ingress-preflight-20261209/task0_station0 \
  --simulation-registry /home/mingo/s003-two-arm-20261208/no_slew/FINAL/step_final_simulation_params.csv
/home/mingo/mingo-computing/.venv/bin/python \
  /home/mingo/r002-ingress-preflight-20261209/compare_task0.py
FIX=/dev/shm/r002-ingress-DHwhd7
mkdir "$FIX"
printf 'R002 cross-device opaque ingress fixture; no scientific event data.\n' \
  > "$FIX/mi0126317171353.dat"
env -i HOME=/home/mingo PATH=/usr/bin:/bin OPENBLAS_NUM_THREADS=1 BLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg \
  /home/mingo/mingo-computing/.venv/bin/python -u PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/guide_essential.py \
  -s 1 --root /home/mingo/r002-ingress-preflight-20261209/cross_device_station1 --initialize --minimum-free-bytes 67108864
/usr/bin/strace -f -y -e trace=%file,fsync,fdatasync \
  -o /home/mingo/r002-ingress-preflight-20261209/logs/ingress_cross_device.strace \
  env -i HOME=/home/mingo PATH=/usr/bin:/bin OPENBLAS_NUM_THREADS=1 BLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg \
  /home/mingo/mingo-computing/.venv/bin/python -u PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/ingest_essential.py \
  --station 1 --root /home/mingo/r002-ingress-preflight-20261209/cross_device_station1 \
  --sealed-dat /dev/shm/r002-ingress-DHwhd7/mi0126317171353.dat \
  --run-config /home/mingo/mingo-c003-normal-current/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY/STATION_1/input_file_mingo01.csv \
  --minimum-free-bytes 67108864 --confirm-exclusive-source
timeout 90s nice -n 19 ionice -c 3 du -x -d 1 -B1 /home/data/mingo
lsof -nP +L1
crontab -l
systemctl --user list-timers --all --no-pager
```

## Limits, changes, and handover

All authorized R-002 validation cases completed with their expected outcomes. This packet establishes bounded ingress behavior and exact Task 0 parity for one Station 0 simulation acquisition; it does not establish power-loss safety, physical producer readiness, all-station routing, production reserve sufficiency, or downstream Task 5 compatibility. No scientific source/configuration changes, Task 3–4 executions, plots, production writes, cron changes, or main merge occurred. The production checkout remained clean at `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4`; main and PR #5 refs were unchanged at handover verification.

Logs and machine evidence remain outside Git under `/home/mingo/r002-ingress-preflight-20261209/`; the evidence JSON links the pinned artifacts, outputs, commands, statuses, and logs. **Next responsible agent: ChatGPT**, to review R-002 evidence, resolve the compact Task 5 interface and Stage 0 ownership/identity requirements, then prepare the next bounded packet.
