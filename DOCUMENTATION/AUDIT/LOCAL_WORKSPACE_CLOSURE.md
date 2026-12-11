# Local workspace consolidation — acceptance and closure

**Date:** 2026-12-11. **Status:** local structural consolidation, local prevention validation and remote source integration COMPLETE. No new local execution packet.

## Verified outcomes

| Measure | Initial | Final |
| --- | ---: | ---: |
| Production-linked registrations | 84 | 1 (canonical) |
| Historical linked worktrees | 83 | 0 |
| Historical local branch heads | 6 | 0 |
| Original Git refs retained in private store | 52 | 52 (plus recovery anchors) |
| Original production repository refs | 52 | 46 (six explicitly authorized historical heads retired) |
| Historical dirty states preserved | 39 | 39 |
| Obsolete top-level development/maintenance/archive directories | 3 | 0 |

All historical payloads retained, including ignored outputs and experimental modifications. Cross-device C009 copies verified by full file hashes, metadata and link topology. Same-device relocations verified by inode/metadata continuity. Preservation is on local storage and is not independent disaster recovery. No broad content deduplication or disk-space-reclamation claim. Local private evidence is accepted as reported by Codex; ChatGPT independently verified repository reports and commit identities, not the private host filesystem.

## Permanent layout

- Production: /home/mingo/mingo-computing, unchanged at local HEAD 4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4; index SHA256 2f1eea63310808bd0ac29e632ee7401ba9778fc1d29292dc0eabe7f828553b96; clean.
- Independent development: /home/mingo/mingo-workspace/development/repository.
- Run roots: development/scratch/<packet>/<run>; accepted evidence: evidence/<packet>/<run>.
- Historical archive and private manifests: archive/; restricted operational records: maintenance/records/ and maintenance/staging/.
- Historical path mappings: archive/manifests/l004/relocations.jsonl and earlier journals, longest matching prefix.
- Only remaining /tmp/c009-task2-901rztim parent is unregistered, nonempty and outside this cleanup scope. Do not remove unrelated contents.

## Local validation

L005 tested a088aaf5a71280169f8f6d5fbabe748122128fa2, exact frozen v3 selection (21 modules), original pinned lock, threads=1 and 60 s timeout. Runner fixture passed (21 success-path tests; deliberately failing case correctly reported with clean postflight). Full suite: **224 passed, 27 warnings in 9.02 s**, runner elapsed 9.737287180032581 s, postflight PASS. Final guard passed at reporting revision 6bf3927e02db454f5a7fb81174eab20de5d801c5. Latest L005 published result 1fcf1692800b6430d7db3d64e837ba51f8f691e4.

Selection SHA256 2945b6750e3c88b49ebb5533959009689823d32cd6bd4c8636117bef895b2b5e; pinned lock SHA256 41061c2f12a8a80d9e66427afe58104723c2352e9794e889c8a277e595fe8bd1; pytest log SHA256 d3419e7f287a77ce42e70e9dfd06bdf03320b7e810cb3024efa76b759afdc1b5. Evidence retained privately at /home/mingo/mingo-workspace/evidence/L005/step1-validation. Known bytecode cache preserved in development/scratch/L005/quarantine/tools-pycache. No QA/plotting or scientific algorithm changes. No repeated local validation required for documentation-only closure.

## Prevention and remaining gates

The binding [clean audit lifecycle](CLEAN_AUDIT_LIFECYCLE.md), workspace guard, shared runner, and append-only [conversation history](../CONVERSATIONS/README.md) are implemented. The guard checks repository lifecycle state, not OS-level containment. The final shared runner and all 18 audit-utility fixture tests passed Essential Step 1 Checks (48835838250); Simulation Checks (48835838233) passed at exact reviewed head b98380187f1585f283c4f999e42ecbf6d88b8b07. User-authorized PR #8 was merged as 2979ec00bf4c34328c5a1de5f01ce23d6e503bbe. The merge tree cd1f60fc47f5e6d08a541503e8fd210f3cf4a59f exactly equals the tested head tree. No operational activation authorized. This documentation-only closure records the accepted merge without altering scientific source or workflows; automatic post-integration CI remains separately observable. General simulation discovery unchanged. Independent environment directory exists; existing production interpreter was used read-only for L005, independent dependency provisioning is a future task when needed. Original maintenance utility retained as text, destructive mode explicitly unapproved ([review](MAINTENANCE_REVIEW.md)). No further cleanup or retention actions authorized. QA and Step 2 deferred until explicitly resumed. No local Codex action necessary.

## Immutable execution evidence

- [Inventory](https://github.com/csoneira/mingo-computing/blob/88fd848413ac8fdc0e4ad2ea1c2b804f5c528007/DOCUMENTATION/AUDIT/LOCAL_WORKSPACE_INVENTORY.md)
- [L001R preservation](https://github.com/csoneira/mingo-computing/blob/ce378fd0134650f4aa84f4f8610c4430a49acb4f/DOCUMENTATION/AUDIT/CONTINUATION.md)
- [L003 worktree retirement](https://github.com/csoneira/mingo-computing/blob/8072259c1e1c2a0a76625dbc1a8db53365d23655/DOCUMENTATION/AUDIT/CONTINUATION.md)
- [L004 final relocation](https://github.com/csoneira/mingo-computing/blob/e90f0762616bc4d10a4152c7b19cc6f58ea57f2c/DOCUMENTATION/AUDIT/CONTINUATION.md)
- [L005 local acceptance](https://github.com/csoneira/mingo-computing/blob/1fcf1692800b6430d7db3d64e837ba51f8f691e4/DOCUMENTATION/AUDIT/CONTINUATION.md)
