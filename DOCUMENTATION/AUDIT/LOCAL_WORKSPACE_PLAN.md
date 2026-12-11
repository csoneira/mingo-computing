# Permanent local workspace architecture and consolidation plan

Proposed target, 2026-12-11. Reviewed [inventory](LOCAL_WORKSPACE_INVENTORY.md) at immutable commit 88fd848413ac8fdc0e4ad2ea1c2b804f5c528007. No deletion, relocation, production metadata mutation or production sync authorized by this document.

## Target structure

```text
/home/mingo/
  mingo-computing/                    # Existing canonical production checkout; unchanged
  mingo-workspace/                    # Single managed non-production workspace, mode 0700
    development/
      repository/                     # Independent development clone, not linked to production .git
      worktrees/                      # Only explicitly needed checkouts of dev clone
      scratch/                        # Reproducible outputs, explicit run IDs
    evidence/                         # Accepted scientific results and audit evidence
    archive/
      git-preservation-20261211/        # Private independent Git history, refs and stash
      worktree-state/                  # Historical overlays/index/outputs, not active checkouts
      historical-results/             # Retained scientific results, figures and provenance
      manifests/                      # Path mapping, preservation/verification records
    maintenance/
      records/                        # Restricted plans, journals, backups
      staging/                        # Manual maintenance plan/journal workspace
```

This replaces the three top-level directories mingo-development, mingo-maintenance and mingo-audit-archive once migration is authorized and verified. Do not retain duplicate active directories or permanent compatibility symlinks by default. Keep production path unchanged. Resolve root from explicit workspace-root argument or MINGO_WORKSPACE_ROOT, default /home/mingo/mingo-workspace for this host. Do not change live AGENTS paths until relocation is verified. Permanent policy and reusable scripts belong in repository; private evidence, data and operational records do not.

## Findings and preservation boundaries

Independent review counted 84 inventory rows, 45 clean and 39 dirty; 191 status entries (115 modified, 68 untracked, 8 deleted). 26 modified tracked blob variants absent from all refs, 3 unique untracked contents, and eight deletion overlays. These are historical experimental states, not accepted configurations. Clean Git status does not account for ignored outputs. All 84 HEADs are reported reachable from preserved history. The 17 GiB worktree files include scientific products and diagnostics; neither the 3.73 GB duplicate logical-byte bound nor the 20 GiB archive implies reclaimable disk capacity. The current separate maintenance-topic clone is not one of the 84 registrations and can become the independent development clone after verified relocation. Canonical main is reported 20 commits behind; active production/test processes observed; no operational synchronization or service changes.

## Execution phases and gates

1. **L001 non-destructive preservation foundation.** Establish new private workspace root and independent local Git preservation store, separate from production and active maintenance clone. Preserve all local refs, annotated tag object identities, stash and all 84 HEADs; capture full staged/unstaged/untracked/deleted overlay records and index metadata for 39 dirty trees, with no raw private content sent to GitHub. All original files and registrations remain intact. Record reflog-only/index-only objects requiring additional preservation, Git object format, reachability and restore limitations. Record only safe aggregate summary remotely.
2. **L002 exact disposition and verified reversible migration.** For every registered non-production tree, build private filesystem manifest including ignored files, symlinks, executable bits, ACL/xattr metadata if present, hardlink groups including external links, and per-file classification. Distinguish reproducible tracked base files from actual overlay and generated results. Preserve staged/index state, all modified/untracked/ignored/deleted content, and original path-to-HEAD mapping. File content and role both matter; keep all scientific results and diagnostic plots until scoped review determines redundancy. Never restore by applying a patch alone if it omits data or index state. Use exact byte verification and local restoration test of representative dirty states in independent scratch before removal. Use same-filesystem no-clobber moves where possible for evidence and maintenance records, preserve ownership/permissions/hardlinks, use journal and reversible path mapping; never rewrite original scientific evidence. Cross-filesystem moves require verified copy and separate deletion authority. Retain all original source trees until preservation verified. Recheck active processes and path consumers immediately before moving; no interruption of production. Avoid full 20 GiB duplicate copy under capacity pressure; stage per-tree, use bounded batches; no unsafe hardlink substitution.
3. **L003 metadata-authorized retirement.** Requires explicit user authorization to modify only linked-worktree registration metadata in canonical .git, retire named non-production local worktrees and, separately, any redundant historical local branch refs. An independent clone is necessary but does NOT grant permission to mutate original registrations. Preserve exact local ref and stash mappings and verify restore; no reset, force deletion of unpreserved state, blanket prune, garbage collection, branch rewrites or production tracked-file/index/HEAD changes. Worktree-specific retirement only after verified private archive and no active user. Prefer git worktree remove for genuinely clean/redundant trees after ignored outputs preserved; dirty states must first be verified recoverable as full archival states, and any force-removal explicitly approved per manifest. Retain canonical worktree and independent dev clone. Future authorization must state whether local historical branch refs may be retired; private preservation refs/stash remain intact. No removal or metadata edits in L001.
4. **L004 permanent policy and reviewed maintenance utility.** Inspect exact cleanup_old_parquets.py source on topic branch, check default root and journal paths, dry-run/delete gating, symlink/path safety and race handling; integrate only reviewed manual utility with explicit roots and isolated tests using temporary fixture data. Never execute against /home/data or schedule automatically. Preserve original script bytes privately and original journal records. Update AGENTS.md, AGENT_PROTOCOL.md, CODEX.md, CHATGPT_START.md, audit index and live continuation together when actual workspace locations verified. No changes to historical reports. Migrate independent clone (standalone clone, not linked worktree) only after confirming no running agent has cwd or files open there; verify origin, branch, status, HEAD, config and permissions before/after. Merge documentation and reviewed utility only via separately authorized PR with CI.
5. **L005 final housekeeping and closure.** Remove only exact proven reproducible artifacts after user approval and process checks (initial candidates ~99 MiB docs-site, ~27 MiB standalone pytest outputs; Q001 evidence and C004 workflow preflight retained). Old top-level dirs retired only when all contents accounted for and no references need them. No production checkout sync/activation under local cleanup authorization. Verify final directory tree, independent clone common-dir, remote main pin, refs, local branch/worktree counts, exact preservation mappings, remaining scientific evidence, actual allocated space and free space. Report pending exceptions explicitly rather than hiding them.

## Specific placement

- Development evidence C002–C007 and Q001/C001 real-acquisition replay (~61 MiB) including eight hardlinks, sealed registry, calibration JSON and logs -> evidence/; keep original paths in migration journal.
- C004 tag_workflow_preflight.json -> evidence/ (hash recorded); docs-site and pytest caches optional later cleanup.
- Historical archive scenario directories (E/J/L/M/S/C/O/R etc.), plots, DAT/Parquet, C009 /tmp replay products -> archive/historical-results or worktree-state with original relative mappings. Keep C009 live registrations until safe metadata phase.
- Maintenance records (29 MiB), cleanup/retention journals, cron snapshots -> maintenance/records/ restricted, never commit raw content. Original cleanup utility is only ~7.7 KiB; review and integrate code, not schedules or backup contents.
- Existing H001/H005 relocation manifests -> archive/manifests/; chain old and new mappings rather than editing old evidence. Use longest prefix path mapping for old paths.

## No standing production authorization

Production checkout remains at observed local main; remote main remains 1e39d1c14767f2d152c916d3429916522e04308f. No production synchronization, running-process termination, scheduler activation, data modification, QA or Step2 work. Historical scientific overlays preserved for review, not blindly merged. C007 remote consolidation closure is recorded in PR7 and sealed rewrite commit 81051fdddb864dfcb7ab206dc657b65c2d6503b9. All new work uses maintenance topic branch in its separate clone until verified migration.
