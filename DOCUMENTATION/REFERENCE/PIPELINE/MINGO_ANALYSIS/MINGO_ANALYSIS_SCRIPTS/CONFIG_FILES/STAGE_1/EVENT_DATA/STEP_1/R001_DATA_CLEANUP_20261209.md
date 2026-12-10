# User-authorized `/home/data` Parquet cleanup

On 2026-12-09 the user explicitly authorized removal of old production data, especially Parquet files. Cleanup was limited to `.parquet` files under `/home/data/mingo/PARQUET_LAKES`; no other file type or directory was removed.

## Selection policy

The installed repository cleaner configuration defines a 720-hour Parquet lake age boundary and retains the 100 newest files per station. Its `parquet_lake` category is disabled by default, and its normal scanner refuses the station lake symlinks. Read-only inspection confirmed those station paths resolve directly to `/home/data/mingo/PARQUET_LAKES/MINGOxx`; the external directory is the backing store, not a second copy. The user’s instruction authorized this one-time retention action.

Cutoff: **2026-11-09 17:30:35 UTC**. Files were ranked by mtime separately for each station; only files older than 720 hours and outside each station’s newest 100 were selected. Before deletion there were 3,004 lake files across MINGO00/01/02.

| Station | Files removed | Bytes removed |
|---|---:|---:|
| MINGO00 | 60 | 2,174,037,030 |
| MINGO01 | 278 | 7,580,720,676 |
| MINGO02 | 0 | 0 |
| **Total** | **338** | **9,754,757,706 (9.085 GiB)** |

## Verification and impact

Before each unlink, the cleanup command recomputed the retention selection and checked that every candidate still matched its recorded device, inode, size and mtime, was a regular `.parquet` file under the selected station root, remained older than cutoff, and was not open by a process. It refused if any check changed. It then unlinked only those files and fsynced the two affected station directories.

After cleanup, all 338 manifest paths were absent; no remaining lake product was older than cutoff outside the 100 newest for its station. The lake contains 1,523 MINGO00, 1,141 MINGO01 and 2 MINGO02 Parquet files. `df -hT /home/data` reports `/dev/sda1` at 99% used with **9.1 GiB available**, up from zero available. The audit worktree remains clean apart from this documentation handover; no source, queue, non-Parquet file or Task 5 metadata was modified.

Task 5 metadata was read only. It still refers to the 338 deliberately removed products. After cleanup, missing product counts from the metadata were 1,130 MINGO00, 1,790 MINGO01 and 1,142 MINGO02; the deleted set accounts for 60, 278 and 0 respectively. The corresponding pre-cleanup counts were 1,070, 1,512 and 1,142, so the metadata inventory already had substantial missing-product discrepancies. The legacy archive-consistency checker may report the additional intentional removals. No attempt was made to rewrite metadata because the user authorized deleting old Parquet files only.

The existing cleaner dry run selected no files because its safe-path check skips the mounted station-tree symlinks. A separate read-only preview of the documented remote-log retention policy selected zero files; remote logs and old station/cutover backups were left untouched. In particular, backup roots contained unique older files and were not presumed disposable.

## Evidence

The full before-deletion manifest is `/home/mingo/r001-release-preflight-20261209/parquet_retention_plan.before.json`; the exact removed path/device/inode/size/mtime list is `/home/mingo/r001-release-preflight-20261209/parquet_retention_deletion.json`. Post-cleanup path and policy checks completed successfully. No Parquet contents were opened for this cleanup.
