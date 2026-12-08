# Step 1 user-priority closure review (2026-12-08)

User explicitly prioritizes Tasks 0–4 and the durable ungated FITTED_LAKE. Defer independent Tasks 5+ expansion. Reviewed remote 74fbd1c6853bdb9bbd0be3c1fa45e36ad092238e, no L004 result visible yet; user reports Codex finished. Do not overwrite or race local handover. This is a staged report and proposed bounded check, not an active packet.

## Actual principal script size

Count physical source lines (blank/comment lines included; final newline not counted as an extra empty line), retrieved full canonical and adjacent preserved legacy scripts from GitHub at 74fbd1c6853bdb9bbd0be3c1fa45e36ad092238e. Scope COIN_TRIGGER/TASK_0–4 only; shared modules and independent self-trigger scripts not counted.

| Task | Legacy | Essential | Legacy nonblank | Essential nonblank |
|---|---:|---:|---:|---:|
| 0 | 798 | 217 | 732 | 191 |
| 1 | 5639 | 159 | 5101 | 136 |
| 2 | 13819 | 298 | 12723 | 265 |
| 3 | 7074 | 120 | 6297 | 103 |
| 4 | 5173 | 191 | 4673 | 173 |
| Total | 32503 | 985 | 29526 | 868 |

Principal physical lines reduced 96.9695%, factor 32.998. The size reduction does not measure total repository code elimination; shared scientific kernels retained.

## Numerical evidence reviewed

- E001: exact 64 raw mapped measurements and all event identities, 66484 total raw rows. New validity cut excludes 114 extreme measurements but does not erase raw values.
- E002: 89730 accepted channel bits and 179460 accepted Q/T values exactly equal C026/C002. All relations valid.
- E004: same 25057 accepted strip bits in aggregate, 16 different bits across four events; E005 demonstrates equally minimal valid covers with severity differences <=4.44e-16. Before geometry correction 25049 common strips: max Qsum/Qdif/Tsum/Tdif differences 1.427e-6/7.477e-3/5.435e-3/3.110e-8 ns. Pedestal max 1.42e-14 ns, Tdif 4.45e-16 ns, fit populations exact. QFB/Q-Tdif/Tsum/slew coefficient differences present; support and float64 changes not fully causally isolated. Do not claim exact old-vs-new calibration parity.
- E005 exact E004 decoded 12137x160 and calibration/geometry after visible orchestration refactor.
- E006-G exact pre-Tsum calibration and magnitudes, 73 edges and 16 slew fits same support; geometry intentionally changes Tsum RMS 30.161ps and max 59.817ps, all 16 slew coefficients change, acceptance exactly unchanged.
- E008-R independent plane scalar arithmetic exact, 160 inherited columns exact, no relation violations. Not full legacy plane equality: geometry, reference and deterministic position realization changed.
- E009-R 188 inherited columns exact, 8560 accepted fits and 12055 detector events. Geometry-only timing counterfactual mean slowness 3.718367->3.517617 ns/m, identical accepted support. S003 simulated signed bias +0.2091->-0.0131 (no slew) and +0.2052->-0.0138 (rounded), approximately 94%/93% absolute bias reduction. S004 explains slew coefficient discrepancy by coordinate/saturation; channel RMS at common physical 12ns 20.50/26.40ps. No estimator change justified.
- L002 exact 12137x276 decoded final table vs E009-R. L003 38 tests, immutable append and collision tests. Legacy C026 final 12137x745; essential 276 (62.95% fewer columns). Full legacy-vs-essential final numerical comparison not established by controlled geometry comparison or publication parity. Legacy C026 Task4 was run on separately saved listed product rather than C026 Task2/3 lineage; direct comparison descriptive, not isolated causal study.

## Queued final parity check (not authorized until active handover reviewed)

Staged STEP1_final_parity.py reads the two pinned actual fitted products (C026 and L003), validates new manifest and exact source hashes, matches events by identity, compares accepted mask and common-support plane/track magnitudes, separates acceptance changes, angular circular differences and signed slowness. No Task replay, no Task5+, no production changes. After L004 remote result is visible, integrate this staged report/comparator into active branch and authorize compile and one read-only invocation with scratch output. Report actual missing fields if any; don't infer old values from sentinel zero. No claim of numerical results before execution. Retain all six calibration steps and corrected physical geometry. Next priority after comparison: preserve full resolved Step1 configuration provenance in the durable fitted artifact, including Task2 application policy; validate exact decoded table equality, then address operational integration only as authorized. No new marginal simulation or secondary-analysis work.
