# Step 1 pre-production candidate status

This branch is a release candidate, not the active collaboration branch. Do not execute historical packets from this checkout. The live handover is maintained on [rewrite/step1-essential](https://github.com/csoneira/mingo-computing/blob/rewrite/step1-essential/DOCUMENTATION/AUDIT/CONTINUATION.md); the agent protocol is preserved for historical reference.

## Accepted source and validation

- Scientific source candidate `06dece7617446dc88ab352a524125e5dca0e7ef8`, tree `d7676cc5118efc0dd7147ae9a16666a88289e3cc`, parent main `e8107e4bc7aeed8aad0a4d909327eba3d03e50b2`: 121 selected paths, 119 additions and two README modifications, zero removals or changes to existing scientific code/config. All 15 configuration copies exact.
- R006R2: 221/221 selected non-plot tests passed (7.39 s, 27 recorded warnings).
- R007R: exact Station 1 end-to-end equivalence using actual ESSENTIAL defaults, with all eight decoded products and Parquet bytes identical, calibration JSON identical, 12,137 coincidence events, 12,055 detector accepted, 8,560 accepted tracks, z=[0,90,190,420] mm. All eight archive/lake pairs share device/inode; original input/reference hashes unchanged. Initialization 0.508 s, ingress 0.505 s, guide 9.664 s. Details: [Codex handover](https://github.com/csoneira/mingo-computing/blob/be5c42625c4febc99f3101c069df16ffeb09bdf1/DOCUMENTATION/AUDIT/CONTINUATION.md).
- R008: dedicated GitHub Actions validation uses the exact v3 21-module selection; no plot tests, legacy discovery, deployment or setup in this job. Independent CI result pending at this revision. The general Simulation Checks job is retained except for this exact same-repository release PR, which uses the dedicated suite. Main-push behavior unchanged.

Scope: Stage 1 Step 1 Tasks 0–4 only; isolated invocation, default 36-column fitted and 25-column science. No main merge, live routing, scheduler activation, legacy consumer replacement, production capacity/cleanup claim or Step 2 readiness. Preserve all history and local evidence. No active execution packet exists on this branch.
