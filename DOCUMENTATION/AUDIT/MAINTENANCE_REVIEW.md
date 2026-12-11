# Historical Parquet maintenance utility review

Reviewed exact original source from L004 at e90f0762616bc4d10a4152c7b19cc6f58ea57f2c (SHA256 reported locally 12637b0b78c6b3ee7b27307344089df4c6a787513d76b2bb2ead9c0d9c77c501). Original private copy remains under archive/worktree-state and maintenance/records/legacy-maintenance. The exact repository copy is retained as historical text in tools/cleanup_old_parquets_review.py.txt, not an installed command. No execution/import, no production data read.

Useful original features: dry-run default, age cutoff, regular Parquet-only selection, scan error refusal, inode/size/mtime recheck, fsynced plan and grouped outcome journal.

Confirmed deficiencies from source:
- Default /home/data and new per-run /home/mingo directories violate explicit root and permanent workspace policy.
- --apply creates a fresh scan; it does not apply the previously reviewed immutable plan.
- os.walk and later os.open(parent) can race parent replacement/symlinks and mount boundaries; final stat then unlink is not atomic with the identity check. A producer can modify a candidate between these calls. O_NOFOLLOW alone does not close the final race.
- Age is not evidence that a scientific product is disposable or unused; allocated-block sums count hardlinked paths more than once.
- Outcomes are journaled after groups of deletions, leaving an interruption window; final scan can include newly discovered old files and is not proof of exact plan execution.

Disposition: original source preserved, destructive execution **not approved**. Do not schedule, execute, or assume this is a safe retention policy. A future specifically authorized maintenance task must require explicit allowed roots and journal directory, an immutable reviewed plan, filesystem/identity and dependency checks, writer exclusion/coordination, durable per-item outcome records, and fixture tests for failure paths, symlink/mount and hardlink behavior. Production-retention changes are independent of structural workspace completion. No need to delay guard and test-runner validation for a destructive utility.
