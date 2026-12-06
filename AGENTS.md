# Repository agent instructions

## Continuing the MINGO reconstruction audit

The repository is the durable communication channel between local Codex sessions and ChatGPT sessions with GitHub access. A user request such as **continue** means resume the current work from the latest committed [CONTINUATION.md](CONTINUATION.md), not from an old chat summary. This applies to the Stage 1 reconstruction audit and modularization unless the user explicitly changes the scope.

Active repository: `csoneira/mingo-computing`. Active development branch: `fix/task2-calibration-contract`. Active pull request: [#5](https://github.com/csoneira/mingo-computing/pull/5). Never merge into or change production `main` without explicit user authorization. If the branch/PR later changes by user authorization, update this instruction and the continuation file together.

### At the start of every session

1. Confirm the repository, active branch, remote HEAD, and PR status. Use the actual remote state as the synchronization reference, not a remembered commit hash.
2. In a local checkout, run `git status --short --branch`, inspect existing changes and stashes, and `git fetch origin`. On the audit worktree, fast-forward the intended development branch to `origin/fix/task2-calibration-contract` only if safe (`git merge --ff-only origin/fix/task2-calibration-contract` on that branch). Do not alter a production worktree. Preserve uncommitted changes, local commits, and stashes. Stop and document conflicts/divergence instead of resetting, force-pushing, or silently overwriting another agent's work.
3. In a remote-only session, fetch the continuation file and relevant code from the latest remote branch/commit. Do not rely on the default branch. Confirm write permissions before modifying the development branch.
4. Read `CONTINUATION.md`, the cited reports and contract, and inspect recent commits, diffs and CI results. Treat the handover as the work queue, not proof that its claims are correct. Verify claims as the environment permits.
5. Pick the next coherent task, respecting the priority order and the latest explicit user instructions. Do not reimplement completed work. If the task requires unavailable local acquisitions, runtime access or credentials, perform a meaningful remote review or independently testable improvement instead, and record the precise blocker for the local agent.

### While working

- Keep commits small, coherent and reviewable. Separate pure refactoring from intentional changes to scientific behavior.
- Follow the activity contract: preserve recorded event identity/order/population, authoritative activity masks, physical units and sign conventions, topology derivation, and distinct detector/fit acceptance. Never fabricate calibration constants, timestamps or exposure. Temporary calibration samples may have their own selections.
- Prefer independently importable scientific modules and thin task entry points. Plotting and diagnostics must not mutate reconstruction decisions.
- Compare real acquisition artifacts in isolated worktrees when data are available. Never overwrite production outputs, modify production services or deploy without explicit permission.
- Run relevant tests and, when feasible, the full suite. Clearly distinguish local results, independently verified CI, reported evidence, and untested assumptions.
- Use one writer at a time: do not intentionally perform simultaneous overlapping changes. Before committing/pushing, recheck remote HEAD. If it advanced, integrate safely and revalidate; do not overwrite concurrent work. Do not claim to have synchronized or tested another agent's machine.

### At the end of every session

Update the root `CONTINUATION.md` before ending, even for an audit-only session. Preserve earlier evidence via linked reports and Git history; keep the latest checkpoint and prioritized next actions at the top. Record:

- author/environment and date, starting commit, resulting **code** commit(s), and what changed;
- scientific decisions, invariants, tests and real-data results, with limitations;
- exact open defects, concrete reproduction steps and next tasks, including local-only requirements;
- CI status, branch status, any synchronization issue or uncommitted work, and links to detailed reports.

A handover commit cannot contain its own hash: identify the last substantive code commit and use Git/PR HEAD as the current handover revision. Commit the updated handover and push to the active development branch. Verify the remote HEAD after pushing (and local HEAD equality when running locally). If CI is pending, record that fact rather than waiting indefinitely or claiming a pass. If a push cannot be completed, report the failure explicitly and preserve the local commits.

When the user next says **continue**, repeat this procedure. The user should not need to relay prompts, results or task lists between agents. This is a sequential handover workflow, not an unattended background process.

Detailed scientific reference: [ACTIVITY_CONTRACT.md](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/ACTIVITY_CONTRACT.md).
