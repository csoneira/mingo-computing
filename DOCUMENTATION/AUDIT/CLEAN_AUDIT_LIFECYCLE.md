# Clean audit and test lifecycle

## Permanent workspace

Use the single independent development repository at /home/mingo/mingo-workspace/development/repository and shared development/environment. Production /home/mingo/mingo-computing is separate and not a worktree parent. No new clones, worktrees, per-run environments or experiment directories without explicit approval. Use external development/scratch/<packet>/<run> and evidence/<packet>/<run>; archives are inert, maintenance records restricted. Preserve existing stashes, historical outputs and unique work. No automatic deletion.

The permanent shared interpreter is `/home/mingo/mingo-workspace/development/environment/venv/bin/python`. P022 provisioned CPython 3.12.3 with the exact frozen candidate's 101 pinned distributions, lock SHA-256 41061c2f12a8a80d9e66427afe58104723c2352e9794e889c8a277e595fe8bd1; isolation, imports and dependency consistency passed according to the Codex report. Evidence is under development/scratch/P022/run_001/. Reuse this environment; verify the relevant candidate lock and dependencies before execution. Any dependency changes require a separate authorized provisioning decision. Never use the production interpreter for development validation.

## Test execution

For a new source/test audit, record revision, config/input identity, dependency environment, seeds, thread limits, expected output and reserve. Run workspace_guard.py before and after the authorized test or implementation packet. Verify branch, tracked/untracked/ignored state, checkout independence, refs and filesystem path delta (including empty directories). Keep caches, TMPDIR, MPLCONFIGDIR, XDG_CACHE_HOME and pytest temporary paths external; disable bytecode. Inputs read-only or private fixtures, no production links. The guard is not a sandbox.

Use one focused test invocation; reuse exact-revision CI or prior evidence when applicable. Accepted Step 1 suite uses DOCUMENTATION/AUDIT/tools/run_step1_checks.py with --workspace, --branch, --revision, --run-dir (fresh external root); same runner in CI with --ci. Preserve the existing test selections, lock and numerical thresholds. No plots. A numerical pass with failed postflight is BLOCKED. Report failures and preserve artifacts; do not retry mutations, clean or weaken tests automatically.

## Risk-based operations

Read-only status packets need only targeted status checks, not a full test/workspace audit. Before an irreversible operation, verify ownership, data integrity, bounded scope and representative synthetic evidence; require explicit authorization. Production changes need a specific operational packet, locks, storage reserve, and transaction-safe handling. No automatic recovery after interrupted mutation or uncertain state. Preserve journals and exact error evidence. No broad inventories or duplicate tests without a demonstrated need. Long jobs must be finite and independently managed; never kill writers for time budget.

Detailed established lifecycle and tool contracts remain available [at the immutable prior revision](https://github.com/csoneira/mingo-computing/blob/4663655fe618ccc4a6bfd42ccaab60e7e9ce538c/DOCUMENTATION/AUDIT/CLEAN_AUDIT_LIFECYCLE.md). Consult only the relevant section for complex operations.
