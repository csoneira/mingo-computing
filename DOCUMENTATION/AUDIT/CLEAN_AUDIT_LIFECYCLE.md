# Clean audit and test lifecycle

## Permanent workspace

One operational installation /home/mingo/mingo-computing. Diagnosis of its actual logs is normal, but tests and experimental writes remain isolated. Use existing independent checkout /home/mingo/mingo-workspace/development/repository for exact main validation, no separate running environment. Reuse existing P022 CPython 3.12.3 interpreter /home/mingo/mingo-workspace/development/environment/venv/bin/python and locked dependencies; no new clone/worktree/env. Preserve local work, stashes and historical refs. Fetch main nonforced, verify clean state and ancestry before an authorized local switch/fast-forward; no reset, force or clean. Use external development/scratch/<packet>/<run> and evidence/<packet>/<run>. Production updates require a specific authorized safe operational packet, independent of source integration. No automatic deletion.

## Test execution

For a new source/test audit, record revision, config/input identity, dependency environment, seeds, thread limits, expected output and reserve. Run workspace_guard.py before and after the authorized test or implementation packet. Verify branch, tracked/untracked/ignored state, checkout independence, refs and filesystem path delta (including empty directories). Keep caches, TMPDIR, MPLCONFIGDIR, XDG_CACHE_HOME and pytest temporary paths external; disable bytecode. Inputs read-only or private fixtures, no production links. The guard is not a sandbox.

Use one focused test invocation; reuse exact-revision CI or prior evidence when applicable. Accepted Step 1 suite uses DOCUMENTATION/AUDIT/tools/run_step1_checks.py with --workspace, --branch, --revision, --run-dir (fresh external root); same runner in CI with --ci. Preserve the existing test selections, lock and numerical thresholds. No plots. A numerical pass with failed postflight is BLOCKED. Report failures and preserve artifacts; do not retry mutations, clean or weaken tests automatically.

## Risk-based operations

Read-only status packets need only targeted status checks, not a full test/workspace audit. Before an irreversible operation, verify ownership, data integrity, bounded scope and representative synthetic evidence; require explicit authorization. Production changes need a specific operational packet, locks, storage reserve, and transaction-safe handling. No automatic recovery after interrupted mutation or uncertain state. Preserve journals and exact error evidence. No broad inventories or duplicate tests without a demonstrated need. Long jobs must be finite and independently managed; never kill writers for time budget.

Detailed established lifecycle and tool contracts remain available [at the immutable prior revision](https://github.com/csoneira/mingo-computing/blob/4663655fe618ccc4a6bfd42ccaab60e7e9ce538c/DOCUMENTATION/AUDIT/CLEAN_AUDIT_LIFECYCLE.md). Consult only the relevant section for complex operations.
