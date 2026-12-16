# MINGO collaboration protocol

The [portable collaboration core](../COLLABORATION/README.md) applies to both agents; this file supplies MINGO-specific rules and the report-only publication procedure. Read the core initially/on version change; each turn reads pinned AGENTS, adapter, compact handover and one linked packet/result, not historical reports by default. Control branch is always remote develop. The user's single word `continue` is sufficient in either interface; dispatch by the live Owner field, and stop read-only on a wrong-agent request. No new exchange record for a pure no-op.

## Execution

The user normally opens Codex directly in `~/mingo-computing` (the established principal/production checkout on this host). That is the **session entry point**, not permission to change its source, branch, index, packages, jobs or data. For authorized development/test execution, run commands from the already provisioned independent repository `/home/mingo/mingo-workspace/development/repository` using explicit `cd` or `git -C` in the same Codex session; use its shared P022 interpreter. Do not fetch, switch or merge the production checkout merely to discover the handover. Fetch and read remote develop through the independent repository. No new clone, worktree, session or environment. If the independent path is unavailable, stop and publish a blocker via the available remote integration; do not fall back to running validation in production. A future change of the actual production checkout's role requires a separate operational authorization and verified isolation.

Current [CONTINUATION.md](CONTINUATION.md) at fetched `origin/develop` is the sole live packet, including when the checkout is on a frozen test candidate. Use the portable state table: READY → Codex; EXECUTED/PARTIAL/BLOCKED/INTERRUPTED/SUPERSEDED → ChatGPT; RUNNING → Codex status check of same job only; IDLE → User. The user's latest explicit authorization governs. Fetch remote main and the authorized branch; check its tip and ancestry. The permanent [release workflow](DEVELOPMENT_WORKFLOW.md) is develop → test → main. Fix failures in develop, never independently in test. Promote coherent milestones via reviewed pull requests; no automatic release or deployment. Never revive retired topics or stale packets. Preserve divergence, stashes and local work; stop on conflicts. No concurrent agent writes.

ChatGPT designs and implements substantive code/tests, verifies remote CI and prepares executable instructions. Codex executes locally using the lowest-cost reliable user-selected model/effort, measures results, reports and stops. Prepare precise runnable commands; prefer committed scripts to ad hoc harnesses. Codex does not redesign, repair unexpected scientific/source failures or broaden scope. A packet may explicitly authorize one limited technical retry for a mechanical scratch launcher/reporting error, preserving all evidence and scientific criteria. One objective, one focused test invocation and at most one existing-data smoke check when necessary. Use exact commands where practical. Agent-work target 3 minutes, review/stop by 5; no repeated polling. Long computations may run independently only with an authorized durable process, lock, bounded workload and log; record PID/start identity and log. Never interrupt a writer or abandon a partially committed transaction to meet the budget. Report agent overhead, command/runtime waiting and elapsed time separately; unknown timing stays unknown.

For operational incidents follow the Error Finder-first rule in AGENTS.md. Use its existing consolidated issue and traceback catalogs, not the wrapper log; retrieve only the raw-log context needed to resolve a demonstrated gap. Never trigger a full log scan by default. Keep agent work proportional to the diagnosis.

## Handoff between agents

- ChatGPT records the branch, starting revision, one objective, permitted commands/actions, expected evidence and stop conditions in the linked execution packet, not the compact handover. Codex fetches only the relevant refs, checks the packet status, executes it and returns control. An unreachable host or remote is a blocker, not permission to retry indefinitely or guess state.
- Codex reports the tested revision, commands and exit status, numerical results or changed paths, actual timing, blockers, and whether source/production state changed. Distinguish observed results, hypotheses and untested claims. Preserve unique local work and report unexpected failures without broad repair. ChatGPT independently reviews the evidence, fixes defects in develop and issues the next bounded packet.
- Validation in test uses a frozen candidate. Publish the result directly to develop using the report-only procedure below, referencing that exact test SHA; never alter test to make validation pass. Chat is a fallback only if the remote report cannot be published. Only reviewed promotions change test. Main releases require separate approval.
- Keep one writer at a time; while Codex is running, ChatGPT reviews read-only. When the host is unavailable, remote development can proceed in develop if no local agent is writing. No agent assumes a successful test, synchronized checkout or completed computation without evidence.

## Direct repository exchange (mandatory from P024)

After a packet finishes, including BLOCKED or INTERRUPTED, Codex replaces the live handover with its compact result and an immutable evidence-record link, sets the actual status and next actor ChatGPT, and writes one append-only exchange record. No next READY packet from Codex. Use the portable nine-field schema, increment Sequence and final ISO timestamp/author/owner. Include tested SHA, quantitative outcomes, failed attempts, limitations, timings, evidence locations and lifecycle results. No raw private evidence. The user need only signal completion; ChatGPT fetches develop and reviews the report before issuing another packet. If a durable job is still running, publish RUNNING with Owner: CODEX, PID/start/log and no new task; finalize only after postflight. On later user-triggered status check, use current remote parent, not the original READY commit; retain the exact tested source and job identity.

The user's standing authorization covers report-only updates on develop, even while test is checked out. Prefer the existing GitHub integration if available. Otherwise, after numerical postflight, use a temporary Git index in the existing private scratch run directory to make a documentation-only child of the exact fetched develop head. This avoids switching branches or changing the real index/config. For ordinary completed or partial packets use the automated report-only publisher from the independent checkout, with a concise already-written scratch report and the exact fetched develop base:

```bash
python -B DOCUMENTATION/AUDIT/tools/publish_codex_report.py --base "$base" --status PARTIAL --report "$run/report.md"
```

Use EXECUTED, PARTIAL, BLOCKED or INTERRUPTED as appropriate. Do not manually compose Summary/Next or reread old reports. The following manual procedure is retained only for an explicitly authorized fallback; do not repeat it by default.

```bash
# Variables base, run, handover, exchange, exchange_path are set explicitly.
# exchange_path must be a NEW DOCUMENTATION/CONVERSATIONS/*_codex_*.md.
# Require no inherited Git redirection variables; choose an absent index path.
(
  set -e
  export GIT_INDEX_FILE="$run/report.index"
  test ! -e "$GIT_INDEX_FILE" && test ! -L "$GIT_INDEX_FILE"
  git read-tree "$base"
  hblob=$(git hash-object -w -- "$handover")
  eblob=$(git hash-object -w -- "$exchange")
  git update-index --add --cacheinfo "100644,$hblob,DOCUMENTATION/AUDIT/CONTINUATION.md"
  git update-index --add --cacheinfo "100644,$eblob,$exchange_path"
  tree=$(git write-tree)
  git show "$base:DOCUMENTATION/COLLABORATION/check_handoff.py" > "$run/check_handoff.py"
  git show "$base:DOCUMENTATION/AUDIT/CONTINUATION.md" > "$run/previous_handover.md"
  /home/mingo/mingo-workspace/development/environment/venv/bin/python -B "$run/check_handoff.py" \
    --file "$handover" --handover-path DOCUMENTATION/AUDIT/CONTINUATION.md \
    --repo-root "$PWD" --tree "$tree" --previous "$run/previous_handover.md" --expected-base "$base"
  git diff-tree --no-commit-id --name-status -r "$base" "$tree"
  # Before creating the commit, require exactly M CONTINUATION and A exchange;
  # otherwise stop. (Perform the check, not merely print the diff.)
  commit=$(git commit-tree "$tree" -p "$base" -m "Codex: record packet outcome")
  printf '%s\n' "$commit" > "$run/report_commit.txt"
  # Reconfirm expected remote head, then push once without force.
  test "$(git ls-remote origin refs/heads/develop | cut -f1)" = "$base"
  git push origin "$commit:refs/heads/develop"
)
```

Check remote develop equals the recorded commit, main/test unchanged and checkout still clean if previously clean. Use actual status rather than claiming success if guards failed. A report-only push may update origin/develop; compare numerical snapshots before this intentional report publication. No real index/worktree/config changes, forced push, new branch, stash, retry on conflict, or source changes. Preserve scratch report and commit identity on any failure; tell the user only the short blocker (not a full pasted report). Never report credentials or private raw data.

## Contracts

Essential belongs to MINGO_ANALYSIS. Tasks 0–4 are one universal DAT reconstruction path, with accepted compact masks, geometry, calibration provenance, eight products and group publication barrier. QA is observational, not a reconstruction gate. Step 2 reads completed products without mutation; study gating is independent of efficiency estimation. Preserve scientific populations, algorithms, units, DAT/hash/CSV interfaces and historical data. No fabricated context, production mutations, legacy restart, cleanup, automatic QAR, plots, branch retirement or merges without separate authorization. Task 7 and simulation architecture changes are independent of immediate operational recovery.

For specific frozen scientific contracts or unusual operations, consult the relevant reference section only: [previous detailed protocol at immutable revision](https://github.com/csoneira/mingo-computing/blob/4663655fe618ccc4a6bfd42ccaab60e7e9ce538c/DOCUMENTATION/AUDIT/AGENT_PROTOCOL.md), [audit index](README.md), [workspace rules](CLEAN_AUDIT_LIFECYCLE.md). Historical packets do not authorize actions.

## Exchange record

One new Markdown file in [CONVERSATIONS](../CONVERSATIONS/README.md) per exchange, with actual Europe/Bucharest ISO timestamp and filename YYYY-MM-DD_HH-MM-SS_agent_subject.md; unique suffix if needed. Include agent, branch, starting revision, packet, request, outcome, decisions, tests, limitations and next actor. No private evidence or invented timing. Defer logs during concurrent execution and label retrospective records. Direct repository reporting replaces routine pasted chat output. Commit handover and log once, expected-head guard, verify remote. Maximum 100 words AND 2,000 UTF-8 bytes; one linked packet and evidence; link history by immutable revision instead of copying it. No unnecessary reports.

## Final visible response

Both agents use the portable final-response footer: next actor, project, sequence, packet/status and verified remote commit (or No new handoff / Handoff NOT published), then actual UTC completion time, date and seconds as the last line. Codex can obtain the time with `date -u '+%Y-%m-%d %H:%M:%S UTC'` on this Linux host. ChatGPT obtains the current UTC clock (or converts an actual offset-aware time source to UTC). Never copy a previous timestamp. A wrong-agent response does not change remote authority; read the live Owner field. Handoff timestamp is the recording time before commit; visible final timestamp follows remote verification. Use relative report links or actual report commit references, never a pre-report SHA for a newly added file.

The last line of every ChatGPT and Codex response is exclusively the actual response-completion timestamp in UTC, exactly `YYYY-MM-DD HH:MM:SS UTC` (24-hour clock, seconds, no prefix, bullets, code fences, bold, local time or trailing text). Obtain it after remote verification; Codex uses `date -u '+%Y-%m-%d %H:%M:%S UTC'`; ChatGPT uses an actual clock and converts to UTC. If unavailable, use `Completion time unavailable` alone. This is a display rule: retain existing offset-aware Handoff fields and archive timestamp conventions; do not rewrite history.
