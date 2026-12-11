# MINGO current handover

**Source baseline consolidation, 2026-12-11. No READY execution packet on this branch. QA and Step 2 deferred. No production activation authorized.**

This main-based consolidation candidate is intended to become the durable starting point for later development, not an instruction to merge, deploy or retire branches. Until the user authorizes final consolidation, the current audit is coordinated on the separately authorized topic branch. Its last accepted C002 execution record is [183e4ae](https://github.com/csoneira/mingo-computing/blob/183e4ae0007b4f17e1e053f74bf5117345d1dfcd/DOCUMENTATION/AUDIT/CONTINUATION.md). Historical READY instructions are not current authorization. After consolidation, inspect actual remote main and any explicitly authorized new topic branch before working. Do not depend on the existence of an old branch.

## Accepted scientific baseline

- Stage 1 Step 1 Tasks 0–4 were integrated in main at [99767170](https://github.com/csoneira/mingo-computing/commit/99767170d6f8a111c33cff456a3e642fa7a06db6), via PR6. This is additive pre-production source integration, not replacement of the installed legacy route.
- R006R2/R007R: 221 selected nonplot tests passed; exact Station 1 eight-product equivalence, including original byte equality, calibration JSON and archive/lake identity. Details in the [accepted source report](https://github.com/csoneira/mingo-computing/blob/be5c42625c4febc99f3101c069df16ffeb09bdf1/DOCUMENTATION/AUDIT/CONTINUATION.md).
- Q001/C001: 233 focused tests passed on the historical rewrite including experimental QA unit tests; replay of the archived acquisition mi0126317171353 reproduced eight ordered decoded tables exactly. Task0 populations 12137/54347/0; Tasks1–4 12137 each. Primary shapes 71/71/75/27/36 columns, science sidecar 25. Detector POS 12055 and accepted tracks 8560; do not conflate. Five execution CSVs had exact header acquisition,execution_date,completion_fraction, one start and one success row per acquisition and matching valid timestamp per file. Calibration JSON and eight hard-link pairs verified. QA invocation did not publish reports and was deferred; no QA acceptance claimed.
- C002: exact main-based CI/notebook candidate dc0e82e, 221 tests locally passed (7.62 s), remote Essential Step 1 Checks 48733818892 and Simulation Checks 48733818884 passed. The permanent workflow runs on main pushes and main PRs, without historical branch guards. Three historical SVGs copied byte-identically and angular study preserved under distinct notebook filename. No scientific algorithms or configurations changed. Subsequent documentation-only onboarding changes require candidate CI and review before integration.

## Deferred work and limits

- QA metadata consumption, provenance and scientifically defined statistical thresholds: not accepted, explicitly deferred. Preserve experimental QA code at [43909ed](https://github.com/csoneira/mingo-computing/commit/43909ed648c60cbace6bfe5591fe997f47fdc03c); no implicit legacy substitution.
- Stage 1 Step 2 (Tasks 5–7), legacy consumer compatibility, scheduler/ingress activation and canonical production checkout synchronization: separate authorized work. Preserve legacy implementations until dependencies and migration are verified.
- Historical simulation timing truth [838c40b](https://github.com/csoneira/mingo-computing/commit/838c40ba2ce30326ba3ff4d4eabed6a19bbfdd74) and legacy Task3 exposure normalization [c44b8ce](https://github.com/csoneira/mingo-computing/commit/c44b8cee314b2a20190a1332365e27cda946ad21) are distinct preserved scientific work, not approved for default integration. Review separately if resumed.
- C002 local branch content matrix: 35 historical refs, 34 unique tips, 726 branch/path records; 153 distinct non-main-matching paths do not imply missing scientific improvements. Full private evidence: /home/mingo/mingo-development/evidence/c002-consolidation-20261211/branch_content_inventory.json (SHA256 a030c11e790592428beadc2fdd5963e78218719e2dc6d674fdbe1a25b60a558f). Preserve historical commits, tags, worktrees, stash and evidence; no deletion by inference.
- Canonical checkout /home/mingo/mingo-computing was last reported clean at 4e9a1d0; it is not synchronized or activated by source integration. Use the separate workspace policy in [AGENT_PROTOCOL.md](AGENT_PROTOCOL.md).

## Next action

No READY packet on this candidate. Follow the actual user-authorized active handover. Any final main integration, historical branch retirement, worktree operation, production checkout update or new scientific development requires its own explicit authorization and verified prerequisites. Once consolidation is closed, new work starts from actual main on a newly authorized topic branch and isolated worktree.
