# J-002 real joint-calibration and binary-notation validation

**Status: EXECUTED. Next responsible agent: ChatGPT for scientific review.**

## Revisions and scope

The synchronized branch was `rewrite/step1-essential`, starting at `0a9b9ea4dd12750a7c568dcd8c33eed0d75b6b0b`. The validated implementation checkpoint is `39ded1e241bdf178a51e822b152d4ed93fd71c3e` (binary notation `071d1236…`, explicit pooled Task 2 `6e73d677…`, and identity hardening `39ded1e2…`). Codex changed no tracked source, test, or configuration files. No PR is listed for this branch; `main`, production data and the pre-existing stash were left untouched.

## Preparation and independent Task 2 baseline

- Changed Python compilation exited 0. The prescribed one-thread focused suite exited 0: **112 passed in 10.30 s**. It covers the central count-one guard, binary codec all-16 round trips, topology/compatibility checks and joined Task 2 contracts. Six warnings occurred: two synthetic-fit covariance `OptimizeWarning`s and four NumPy timedelta deprecation warnings in run-configuration transition tests.
- Read-only comparison against historical YAML at `61e99d21898df62150dcda92a838753f0b536ead` mapped the nine `plane_combination` lists by physical plane-digit presence (P1..P4) to four-bit strings. Parsed YAMLs were exactly equal after only this conversion; no other numerical parameter changed. An initial helper used integer binary formatting for the historical labels and reported a false mismatch; the corrected physical-plane mapping passed.
- Both O-004 archive trees passed the native archive-lineage verifier before and after the replay. Pinned original DAT, Task 0 raw, Task 1 cleaned, stage manifests, first Task 2 reference, fitted reference and manifests, run dictionary and dataflow config all retained their exact preflight SHA-256 values. Full paths and hashes are in the JSON evidence.
- The first member’s independent Task 2 replay exited 0 in **2.63 s**. Its decoded `12137x160` table compares exactly to O-004; Task 2 calibration payload and geometry match exactly; resolved numerical config matches after converting historical plane labels and excluding source hash-map provenance. The effective hash appropriately changed from `6fe81c1b…` to `1111f7c0…`; candidate Task 2 Parquet bytes differ because provenance/config identity changed, despite exact decoded table equality.

## Real-data join preflight and pooled Task 2

The inputs were O-004’s archived `mi0126317172949` then `mi0126317171353` Task 1 products, deliberately supplied in reverse chronological order. Recorded UTC intervals were 17:13:52–17:29:48 and 17:29:48–18:17:23 on 2026-11-13 (15m56s between acquisition starts). They share the 17:29:48 boundary second: 2 records in the earlier acquisition and 16 in the later; **zero exact cross-file measured-record duplicates**. Both resolve to run configuration 17 with matching geometry, mapping and upstream config hashes. The 2-hour policy and full-spans compatibility checks passed.

The joint Task 2 command exited 0 in **6.31 s** and emitted separate calibrated products with 12,137 and 38,299 rows. Its chronological member order, source/cleaned hashes, Task 0/1 generations, actual UTC spans, row counts, run dictionary hash, geometry, effective config digest and policy digest are shared in both manifests under group ID `072686d2d672cf2fc954cc52d8b30704e212166a0316034380ef5a9025e72016`. The Task 2 generation IDs are distinct and each manifest binds its own cleaned input hash.

A separate application-only validator re-applied the recorded calibration to each member without refitting. All four calibrated values for every active strip, conditions, POS masks, and NaNs outside PRE matched the joint outputs exactly. Input values, columns, order and event identities were preserved; PRE 32→16, PRE-based forward projections, and `POS=PRE & conditions` all passed.

The pooled fit’s recorded supports were: pedestal 32 fits, total 10,570 (64–1,061); Tdif 16 supports, total 71,705 (2,286–6,064; 11 plateau midpoint and 5 unstable-plateau median fallback); QFB and Q-Tdif 16 fits each, total 41,821 (1,361–4,132), all successful; Tsum 84 directed pair entries, total 92,849 (158–3,324); slewing fit support 94,796, successful. Task 2 accepted strip bits were 24,958 for the first member and 78,780 for the second.

For the first member, pooled versus independent Task 2 calibration changed 401 row POS masks. Rows with any accepted strip changed from 12,055 to 12,052; accepted strip bits changed from 25,057 to 24,958. Across 40,451 active strip values, pooled-minus-independent mean/max absolute deltas were Qsum 0.1399/1.1494, Qdif 0.02709/3.2862, Tsum 0.01967/0.4799 ns, and Tdif 0.02435/0.08650 ns. These are measured calibration-population differences, not improvements.

## Task 3/4 propagation

Both Task 3 runs and both Task 4 publications exited 0. Strict FITTED_LAKE validation passed for `12137x276` and `38299x276` products. Task 2 columns and values survived Task 3 exactly; Task 3 columns and values survived Task 4 exactly. Full PRE/condition/POS projections, event identities, the common Task 2 group provenance, and ten distinct task-generation IDs passed validation. All 16 physical-order plane-code/label round trips passed. Fitted products contain no `tt_task*` columns. The Task 5 adapter was exercised read-only with `prepare_task5_fitted_input`; its receiver-local topology alias validated without invoking Task 5 or writing output.

Observed Task 4 detector and track acceptance, compared with O-004 independent-calibration baseline:

| Acquisition | Joint detector events | O-004 | Difference | Joint accepted tracks | O-004 | Difference |
|---|---:|---:|---:|---:|---:|---:|
| `mi0126317171353` | 12,052 | 12,055 | -3 | 8,524 | 8,560 | -36 |
| `mi0126317172949` | 37,987 | 37,985 | +2 | 26,986 | 26,987 | -1 |

These acceptance changes follow the pooled calibration and are not evidence of improved timing resolution or detector efficiency. Detector-event and fit acceptance remain separate quantities.

## Limitations and handover

This validates one compatible Station 1 pair only. Duplicate screening at the shared boundary operates at recorded second resolution; it is not proof of global DAQ event identity. Automatic guide scheduling for count >1 and group-level atomic restart remain unimplemented. No timing-resolution study, simulation, other station, Task 5 script, CI, production, cron, or `main` merge was performed.

All scratch outputs and execution logs are under `/home/mingo/j002-joint-calibration-20261209/`. Detailed machine-readable evidence, input/output hashes, calibration supports, acceptance patterns and exact commands are in [J002_VALIDATION_EVIDENCE.json](J002_VALIDATION_EVIDENCE.json). ChatGPT should review the documented pooled-versus-independent calibration and acceptance differences before preparing the next packet.
