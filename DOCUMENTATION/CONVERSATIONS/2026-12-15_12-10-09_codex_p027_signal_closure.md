# Codex exchange: P027 retained-product signal closure

- **Timestamp:** 2026-12-15T12:10:09+02:00
- **Agent:** Codex
- **Checkout branch / starting revision:** `test` / `f5e0ef7745486d92ba5f8b3dcfbbe2718719b7c3`
- **Packet:** P027, fetched from `origin/develop` at `ce4ca6d3593d31220bee815ec0e0e1e193bfce07`
- **Request:** Complete read-only event-population closure for the retained P023 products; report aggregate evidence only.

## Result

The corrected P026 reader was copied into fresh P027 scratch. Only its output binding was corrected to `run`; NumPy JSON serialization was checked and enabled. The successful single analysis invocation exited 0. Parent-first `load_stream` verified the exact product chain. STEP 3–8 each held 19,445 unique, aligned events; the crossing population/order stayed unchanged. Charge values were finite; no new activity appeared on planes absent from STEP 3 avalanche flags.

| Request | STEP 3–7 accepted | STEP 8 predicted | STEP 9 actual | STEP 7→8 lost / gained | STEP 8→9 lost / gained | Persistent loss stage | Transient recovery |
|---|---:|---:|---:|---:|---:|---|---:|
| A | 11,631 | 11,611 | 11,611 | 20 / 0 | 0 / 0 | STEP 8: 20 | 0 |
| B | 2,873 | 2,858 | 2,858 | 15 / 0 | 0 / 0 | STEP 8: 15 | 0 |

Every earlier accepted transition (STEP 3→4 through STEP 6→7) had zero losses and zero gains. STEP 8 predicted acceptance IDs exactly matched STEP 9 for both requests. All final missing IDs were assigned to the first persistent STEP 8 loss.

The independently checked charge identities matched all 311,120 values at `rtol=1e-6`, `atol=1e-9 fC`: `(Q_front+Q_back)/2` at STEP 6 versus STEP 5 `Y_mea`, and STEP 7 versus STEP 6 front/back endpoints. Both maximum absolute residuals were 0 fC.

For final-lost events, the following are aggregate ranges. Per-plane lost-event counts may overlap when an event loses multiple required planes. STEP 4/5 ranges summarize positive induced strip `Y_mea` in fC; STEP 6/7 ranges summarize all relevant front/back endpoint values in fC, with the front/(front+back) charge partition shown as a fraction. STEP 7 ranges and partitions equal STEP 6. Every stored relevant STEP 8 endpoint was zero (0 positive, 0 negative); all were nonpositive.

| Request | Plane | Relevant lost events | STEP 4/5 positive strip charge (fC) | STEP 6/7 endpoints (fC) | Front/(front+back) | STEP 8 final ToT (ns) |
|---|---:|---:|---:|---:|---:|
| A | 1 | 4 | 0.095–64.250 | 0.090–64.256 | 0.475274–0.505125 | 0–0 |
| A | 2 | 5 | 0.100–57.586 | 0.091–57.586 | 0.455181–0.523078 | 0–0 |
| A | 3 | 8 | 0.038–69.077 | 0.034–69.079 | 0.447602–0.515493 | 0–0 |
| A | 4 | 3 | 0.063–59.590 | 0.062–59.592 | 0.488366–0.515320 | 0–0 |
| B | 1 | 4 | 0.125–70.697 | 0.110–70.697 | 0.492010–0.559891 | 0–0 |
| B | 2 | 6 | 0.235–64.213 | 0.229–64.221 | 0.484966–0.517844 | 0–0 |
| B | 3 | 4 | 0.212–60.558 | 0.209–60.566 | 0.479172–0.506676 | 0–0 |
| B | 4 | 1 | 0.799–41.203 | 0.798–41.217 | 0.499281–0.501418 | 0–0 |

The planned calibration resolved the STEP 8 threshold to 0.806059 ns. Planned front offsets ranged 85–94 ns and back offsets 86–95 ns. The confirmed evidence is the persisted loss at the STEP 8 product boundary and zero stored ToT. Prethreshold noisy STEP 8 values are not persisted; the internal conversion/noise/threshold/offset subcause cannot be isolated from these products and is not claimed.

## Execution and lifecycle

- Tested SHA `f5e0ef7745486d92ba5f8b3dcfbbe2718719b7c3`; exit 0. One corrected bounded invocation; no retry or simulation rerun.
- Runtime 2.12 s; peak RSS 298,316 KiB. Whole agent/session elapsed time and overhead were not separately measured.
- Pre/post guards passed; snapshots matched 2,297 paths. Checkout remained clean. CPython 3.12.3, lock SHA-256 `41061c2f12a8a80d9e66427afe58104723c2352e9794e889c8a277e595fe8bd1`, and all 101 package versions matched P022.
- P023 product store was read-only. No source, production, schedule or environment changes. No plots or tests. No private raw event rows included.
- Preserve P025/P026 failures unchanged. P027 script, JSON summary, command, log, exit status, timings and snapshots are under `/home/mingo/mingo-workspace/development/scratch/P027/run_001/`.

**Next actor:** ChatGPT reviews closure and prioritizes the actual matched real/MC angular-efficiency study.
