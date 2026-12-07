# Repository agent instructions

## Continuing the MINGO reconstruction audit

The repository is the durable communication channel between local Codex sessions and ChatGPT sessions with GitHub access. A user request such as **continue** means resume the current work from the latest committed [CONTINUATION.md](CONTINUATION.md), not from an old chat summary. This applies to the Stage 1 reconstruction audit and modularization unless the user explicitly changes the scope.

Active repository: `csoneira/mingo-computing`. Active development branch: `fix/task2-calibration-contract`. Active pull request: [#5](https://github.com/csoneira/mingo-computing/pull/5). Never merge into or change production `main` without explicit user authorization. If the branch/PR later changes by user authorization, update this instruction and the continuation file together.

### Division of responsibilities (user-directed)

ChatGPT is the **scientific, architectural and implementation lead**. Local Codex (the user's chosen lightweight execution model) is primarily the **execution and validation agent**. The user explicitly requires that ChatGPT implement the great majority of source-code changes, not merely specify them. Do not assign Codex substantive source-code changes when GitHub-connected ChatGPT can make them.

**ChatGPT owns** defect diagnosis, scientific reasoning, mathematical and numerical review, calibration and publication policy, architecture, trade-off analysis, decisions about ambiguous behavior, all substantive reconstruction and refactoring edits, regression-test implementation, review of Codex results, and preparation of bounded validation packets. Implement corrections and coherent reusable numerical/reconstruction functions directly on the development branch, verify syntax and CI, and publish before handing off whenever access permits. Favor readable task orchestrators and explicit function inputs/outputs; do not simply move an entire task into a new monolith. Separate behavior-preserving refactoring from intentional changes to scientific behavior.

**Local Codex owns** safe synchronization, executing the active READY packet, running tests and real-acquisition replays, artifact comparisons, profiling, collecting evidence and recording precise failures. Its normal permitted repository writes are evidence documentation and CONTINUATION.md. Source/test edits are prohibited unless a packet explicitly identifies a minimal necessary change (exact path, anchor, replacement and expected behavior) that ChatGPT cannot perform remotely. Do not repair surprising scientific or syntax/test failures on your own, weaken assertions, or broaden the scope. Capture the precise traceback/command/output and return to ChatGPT. For any explicitly authorized source edit, compile the changed Python files and run the prescribed tests before commit; never commit a known syntax error. Use the existing test environment and saved isolated replay worktrees when feasible. Do not rerun expensive validations merely because documentation changed.

The root `CONTINUATION.md` must distinguish the **ChatGPT reasoning queue** (unresolved questions and future priorities) from an **active Codex execution packet** (bounded, ready-to-run work). Each packet should identify the applicable code checkpoint, permitted changes, concrete execution steps, expected outputs, tests, success criteria, stop conditions, and evidence to return. A local session executes only a ready packet that applies to its synchronized HEAD. If there is no ready packet, or the packet requires a scientific decision not yet made, record the blocker and return control to ChatGPT rather than improvising an implementation. If ChatGPT starts first, it should review the queue and prepare or replace the packet before handing off. Both agents update packet status (READY, EXECUTED, BLOCKED, or SUPERSEDED), with evidence and the next responsible agent.

The division concerns responsibilities, not an assertion about either model's capabilities or a change to any product/model setting. Both agents remain responsible for accurate implementation, safe Git operations and honest reporting.

### Execution status and authorization (mandatory)

Read the active packet's explicit status from the synchronized local `CONTINUATION.md`. A scientific question awaiting ChatGPT is **not** a blocker for an authorized local evidence-collection or validation packet. The existence of a stop condition is not evidence that it has been met.

- READY: execute the specified steps immediately, without requesting additional approval. An expected failure of the software under test is a valid result to capture, not a reason to stop the packet.
- EXECUTED: the packet is finished; do not repeat it unless instructed.
- BLOCKED: an actual obstacle prevented the authorized work, such as a missing required file, inaccessible data, unavailable runtime, unsafe Git divergence, or an unexpected decision required to proceed. Report the obstacle, complete independent steps where safe, and hand off.
- SUPERSEDED: follow the replacement packet, not the old one.

Synchronization and handover documentation are authorized regardless of packet status. If the intended audit branch is clean and strictly behind its remote, fast-forward it before evaluating the packet; do not stop merely because it is behind. Even a blocked packet permits committing and pushing a factual evidence report and `CONTINUATION.md` status update, provided the Git operation is safe. A prohibition on scientific implementation does not prohibit these actions. Do not ask the user to relay the handover when safe repository writes are available.

### At the start of every session

1. Confirm the repository, active branch, remote HEAD, and PR status. Use the actual remote state as the synchronization reference, not a remembered commit hash.
2. In a local checkout, run `git status --short --branch`, inspect existing changes and stashes, and `git fetch origin`. On the audit worktree, fast-forward the intended development branch to `origin/fix/task2-calibration-contract` only if safe (`git merge --ff-only origin/fix/task2-calibration-contract` on that branch). Do not alter a production worktree. Preserve uncommitted changes, local commits, and stashes. Stop and document conflicts/divergence instead of resetting, force-pushing, or silently overwriting another agent's work.
3. In a remote-only session, fetch the continuation file and relevant code from the latest remote branch/commit. Do not rely on the default branch. Confirm write permissions before modifying the development branch.
4. Read `CONTINUATION.md`, the cited reports and contract, and inspect recent commits, diffs and CI results. Treat the handover as the work queue, not proof that its claims are correct. Verify claims as the environment permits.
5. Follow the role-specific work queue above and the latest explicit user instructions. ChatGPT selects and reasons through the next coherent scientific task; local Codex executes the active READY packet only. Do not reimplement completed work. If ChatGPT lacks local acquisition or runtime access, prepare a concrete local execution or evidence-collection packet instead of delegating the unresolved reasoning.

### While working

- **User priority, 2026-12-07: Stage 1 Step 1 is reconstruction; Stage 1 Step 2 is detector characterization.** Stage 1 Step 1 retains calibration needed for reconstruction, local selection, authoritative bit patterns, reconstructed observables, execution status and provenance. Move lake-recoverable aggregate calculations (activation/correlation/migration matrices, efficiencies, robust efficiencies, rates, distributions and scientific diagnostics) into the single modular `STAGES/STAGE_1/EVENT_DATA/STEP_2/lake_to_derived.py` entry point. Stage 2 is temporal accumulation and integration of Stage 1 products. No new independent diagnostic executables or duplicate permanent producers. QA is a flexible consumer of available metadata; do not retain calculations solely to preserve a historical column schema. Retire duplicate production after simple numerical equivalence, and route downstream consumers to the new products as needed. Derive topology from authoritative masks, not numerical nonzero values or stored labels. See [Stage 1 Step 2 secondary-analysis contract](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/STAGE1_STEP2_SECONDARY_ANALYSIS.md).
- **Plotting ownership:** lake-recoverable detector characterization plots belong to the same Stage 1 Step 2 executable, implemented in the compact `stage1_step2_plots.py` renderer. Render the authoritative numerical results, not independent generic estimators or nonzero-activity proxies. Plot configuration and freshness are independent of reconstruction and numerical publication. Keep only genuinely transient calibration/debug plots in Step 1, explicitly optional; never substitute a different sample for missing data. Compare numerical plotted arrays and metadata, not pixel-exact images.
- **Simple validation:** for behavior-preserving changes, run the changed reconstruction task once on the same saved real acquisition/configuration and compare the entire decoded output table against its existing baseline with `pd.testing.assert_frame_equal(..., check_exact=True)`. Reuse saved baselines, do not repeat earlier tasks or expand validation to multiple stations/populations without a demonstrated reason. For relocated secondary calculations, additionally compare only the relocated quantities against the previous producer. Record shape, equality, relevant differences and actual exit status; distinguish intentional provenance changes. Avoid elaborate evidence collection, redundant hashes and repeated exhaustive test cycles. CI plus one meaningful replay is the default, not an instruction to overlook actual differences.

- User priority (2026-12-07): the principal task script must visibly follow read data and incoming binary pattern; reconstruct new variables using that pattern; construct candidate pattern; evaluate centralized conditions/filters; construct filtered pattern; save for the next task. Keep masks authoritative and preserve identities. Use cohesive modules with explicit inputs/outputs; separate diagnostics and I/O from scientific calculations and filtering. Prioritize large meaningful readability improvements and demonstrated bugs over repeated marginal numerical edge cases or gratuitous abstractions. Preserve scientifically distinct detector and fit acceptance. Refactor behavior-preservingly, validate against saved real acquisitions, and make scientific corrections in separate commits.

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
- CI status, branch status, any synchronization issue or uncommitted work, and links to detailed reports;
- active work-packet status, results, unexpected observations and the next responsible agent. Codex should leave questions for ChatGPT explicitly rather than inventing answers.

A handover commit cannot contain its own hash: identify the last substantive code commit and use Git/PR HEAD as the current handover revision. Commit the updated handover and push to the active development branch. Verify the remote HEAD after pushing (and local HEAD equality when running locally). If CI is pending, record that fact rather than waiting indefinitely or claiming a pass. If a push cannot be completed, report the failure explicitly and preserve the local commits.

When the user next says **continue**, repeat this procedure. The user should not need to relay prompts, results or task lists between agents. This is a sequential handover workflow, not an unattended background process.

Detailed scientific reference: [ACTIVITY_CONTRACT.md](DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/ACTIVITY_CONTRACT.md).
