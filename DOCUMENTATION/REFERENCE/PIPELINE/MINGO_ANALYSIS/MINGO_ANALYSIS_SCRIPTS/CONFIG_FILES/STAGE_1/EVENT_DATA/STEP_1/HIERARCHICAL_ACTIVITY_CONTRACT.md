# Stage 1 Step 1: hierarchical binary activity contract

**User-approved architectural requirement, 2026-12-07.** Applies to Tasks 0–4. This document specifies the target contract, not a claim that the current implementation already satisfies it. It supersedes conflicting projection semantics in [ACTIVITY_CONTRACT.md](ACTIVITY_CONTRACT.md) once integrated; all nonconflicting scientific and publication invariants remain in force. C-024-R1 has completed. Implementation began at 65e266668a9501d5809d8b0cf9de6cb3c2be9e13: shared OR projection, both Task 2 pre-mask constructors, local paired validity and regression tests. Real replay and CI validation are still required; other schema and consumer changes remain pending.

## 1. Fundamental distinction

The authoritative value at each reconstruction level is its binary activity pattern. Hierarchical projection is a logical **OR** of the constituent bits, independent of the reconstruction requirements or filters of future tasks. Local reconstruction validity and acceptance are logical **AND** conditions on the incoming activity. Never use a numerical observable (including a zero coordinate, time difference or charge) to infer activity when its authoritative mask exists.

| Task | Level | Number of bits | Existing authoritative post-mask |
|---|---|---:|---|
| 0 | Column (individual Q/T measurements) | 64 | pos_column_activity |
| 1 | Channel (F/B endpoints) | 32 | pos_channel_activity |
| 2 | Strip | 16 | pos_strip_activity |
| 3 | Plane | 4 | pos_plane_activity |
| 4 | Event | 1 | pos_event_activity |

Retain existing packed unsigned integer types (uint64, uint32, uint16, uint8, uint8), with unused bits zero. Bit 0 is least significant. Within each plane, channels are F1–F4 then B1–B4; each channel has Q then T measurement bits; strips are S1–S4; planes P1–P4. Thus F and B for the same strip are not adjacent in the channel mask. Use the actual detector mapping, not naive adjacent-pair reduction. Displayed binary strings in this document follow physical order (first component first), not conventional most-significant-bit-first integer formatting.

## 2. Authoritative/derived activity matrix

Each row describes the population **after the local conditions of its source task**, before any future task's conditions. An OR cell is an exact deterministic projection of that row's authoritative mask, not a separate source of truth.

| Source task | Column | Channel | Strip | Plane | Event |
|---|---|---|---|---|---|
| Task 0 | **Authoritative** | OR | OR | OR | OR |
| Task 1 | — | **Authoritative** | OR | OR | OR |
| Task 2 | — | — | **Authoritative** | OR | OR |
| Task 3 | — | — | — | **Authoritative** | OR |
| Task 4 | — | — | — | — | **Authoritative** |

These are 15 logical representations, with five independent authoritative masks. Preserve all five in the fitted lake. Derived cells must be reproducible losslessly; materializing them as additional columns versus deriving them on demand is a separate schema/performance decision, not a new scientific policy. A lower-level pattern cannot be recovered from a higher-level mask alone. Do not overwrite historical masks with backward-propagated acceptance.

## 3. OR projections

For each event independently:

- Column to channel: activity(Q) OR activity(T).
- Channel to strip: activity(F) OR activity(B) for the same physical strip.
- Strip to plane: OR of its four strips.
- Plane to event: OR of the four planes.

These projections are composable. Task 0 may infer channel, strip, plane and event activity without knowledge of the criteria applied by Tasks 1–4. A single measured Q or T is sufficient for projected channel activity; a single accepted endpoint is sufficient for projected strip activity. Neither implies a valid reconstructed channel or double-ended strip.

Example supplied by the user: strip pattern `1001 0110 0000 0010` (planes 1–4, strips 1–4 in physical order) projects to plane pattern `1101`, topology 124, packed plane integer 11, and event activity 1.

## 4. Local reconstruction sequence

For each task k, denote its incoming pattern by A_pre(k), its local condition mask by C(k), and its accepted pattern by A_pos(k). The contract is:

```text
A_pre(k) = OR_project(A_pos(k-1))      # k = 1..4
A_pos(k) = A_pre(k) & C(k)
```

Task 0 initializes activity from the mapped recorded measurements, retaining its current finite/nonzero presence convention and no additional measurement filter. Its pre and post masks coincide.

The primary architecture is the [linear reconstruction execution contract](LINEAR_RECONSTRUCTION_EXECUTION.md): load, infer the current-level input binary pattern, calculate magnitudes on reconstructible support, build the local condition mask, apply AND, save and exit. The principal script must expose this order directly. Materialize accepted quantities at the publication boundary, preserve earlier authoritative patterns and identity, and retain only essential operational metadata. The durable-column audit is secondary to this execution-flow simplification. The existing passes_task_N is the local mask. Temporary candidate masks used by sequential filters are subsets of the pre-mask and must not redefine it. Conditions need not be independent per component: relational filters may use the relevant local candidate population.

Task 1: OR establishes channel presence. Where the existing coincidence policy requires both Q and T, encode this as local validity, not a projection rule. Retain the distinct self-trigger policy and document its validity conditions.

Task 2: OR establishes strip presence. Both accepted F and B endpoints are required for valid double-ended reconstruction, so F AND B belongs to the local reconstruction-validity mask, before arithmetic or pairwise filtering. Partial strips remain visible in pre_strip_activity and are rejected explicitly by the local mask. Do not fabricate semisums/differences or treat incomplete strips as double-ended. Existing calibration estimation populations, numerical cuts, accepted-copy conventions, and dedicated self-trigger semantics must be reviewed and preserved where scientifically appropriate. The expected change in pre-mask semantics is intentional; unchanged accepted numerical output is a hypothesis requiring validation.

Task 3: OR of accepted strips establishes plane presence; finite reconstructable quantities and plane-consistency conditions determine acceptance.

Task 4: OR of accepted planes establishes event presence; detector-level conditions determine event acceptance. A single-plane event may be active without a viable track. Track fit eligibility, attempted/successful/accepted status and measured topology remain distinct from detector acceptance.

Future conditions are never included in an earlier row of the activity matrix. Step 2 gates do not change any Step 1 authoritative pattern.

## 5. Comparing activity at a common level

Illustrative progression for one event (not measured data):

| Source task | P1 | P2 | P3 | P4 | Plane pattern | Topology | Event activity |
|---|---:|---:|---:|---:|---|---:|---:|
| 0 | 1 | 1 | 0 | 1 | 1101 | 124 | 1 |
| 1 | 1 | 1 | 0 | 1 | 1101 | 124 | 1 |
| 2 | 1 | 0 | 0 | 1 | 1001 | 14 | 1 |
| 3 | 1 | 0 | 0 | 0 | 1000 | 1 | 1 |
| 4 | — | — | — | — | — | — | 0 |

Compare plane projections from Tasks 0, 1, 2 and 3. The difference between Task 0 and Task 3 captures cumulative plane activity loss from the intervening local filters. Adjacent rows attribute that loss to the responsible task. Task 4 does not provide a new authoritative plane pattern; event rejection does not erase the measured Task 3 topology.

For any common downstream level l, define B(k,l) as the projection of A_pos(k) onto l, including the identity when k=l.

```text
B(k,l) & B(k-1,l) == B(k,l)              # monotonicity
loss(k,l) = B(k-1,l) & ~B(k,l)          # lost bits at this task
```

Interpret the complement within the valid bit width. Compute per-component survival as the number of events with that bit after the task divided by the number before, for the same event population and component. A zero denominator is undefined, not zero efficiency. These are reconstruction survival fractions, not intrinsic physical detector efficiencies without an independently justified incident-particle denominator.

## 6. Required audit and regression coverage

- Centralize pure, reusable projections and verify bit mapping exhaustively for one-hot inputs, empty/full masks, partial Q/T and F/B inputs, and the supplied example. Check composition and monotonicity over mixed patterns and row order.
- Audit all production pre-mask constructors, local pass masks, validators, topology labels, compact projections and both trigger paths. The current documented Task 2 both-endpoint pre-mask conflicts with this target; audit implementation and relocate that prerequisite to the local condition. Verify Task 4 event projection separately.
- Test single-ended strip pre-activity and explicit rejection, no arithmetic on invalid prerequisites, legitimate zero observables, preserved historical masks, reserved bits and accepted-copy invariants.
- Test each transition's pre-mask equality to the OR projection of the previous post-mask, and post-mask equality to pre-mask AND local passes. Check all comparable triangular cells, stage losses and topologies against independent reference calculations.
- Inspect existing tt_taskN labels individually. Preserve explicitly named charge-only or other diagnostic labels as distinct from the authoritative OR projections; do not silently relabel historical diagnostic products. Publish or derive unambiguous mask-based topology.
- Validate fitted-lake retention of all five authoritative masks, event identity/order/population and separate detector and track acceptance, including compact and joined publication. Older products missing masks require explicit compatibility/reconstruction policy, not guessed activity.
- Use isolated saved coincidence and self-trigger acquisitions, compare accepted numerical observables, masks, and topology against matching baselines, report intended pre-mask/diagnostic changes separately from unexpected differences. No production modification, deployment or main merge.

## 7. Integration and handover

This specification was staged independently while local Codex was executing C-024-R1 and integrated after its evidence was committed and reviewed. AGENTS.md and ACTIVITY_CONTRACT.md adopt the matrix. Subsequent implementation and validation follow the bounded packet in the root continuation file. ChatGPT owns source and regression implementation; Codex owns local execution and evidence. Do not treat this document as a READY Codex source-edit packet. No new source code or tests are implemented by the documentation commit.
