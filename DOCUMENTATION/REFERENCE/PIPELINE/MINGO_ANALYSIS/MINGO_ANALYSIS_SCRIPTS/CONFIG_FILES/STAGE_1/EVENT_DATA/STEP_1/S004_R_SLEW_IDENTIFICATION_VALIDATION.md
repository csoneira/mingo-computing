# S-004-R paired slew identification

**Status: EXECUTED. Next actor: ChatGPT.** Completed on `rewrite/step1-essential`, starting and code revision `d616503904635b51d01486c2f17f3057bba0dbd2`. This is a read-only analysis of the already saved no-slew and rounded-slew products. No generation or reconstruction was rerun, and no scientific source, test, configuration, calibration product or production data was changed.

## Execution and identities

The diagnostic and its test module compiled successfully. The prescribed suite passed **3 tests**. One invocation of `S004_slew_identification.py` exited 0 and wrote `/home/mingo/s004-slew-identification-retry-20261208/identification.json` (41,612 bytes; SHA-256 `31ece5b21fa213eabcad8af3c8dd3cd72714101fcbd31264d265d7d0312472ae`). Its internal assertions reproduced each saved fitted model and applied Tsum, verified the serializer/float32 endpoint identities, and checked all nine pinned inputs before and after the analysis. Their paths and SHA-256 hashes, exact commands/statuses, source hashes and aggregate outputs are recorded in [S-004-R machine evidence](S004_R_SLEW_IDENTIFICATION_EVIDENCE.json). Logs are in `/home/mingo/s004-slew-identification-retry-20261208/`.

## Serialization consistency

The new check distinguishes pre-serialization endpoint equality from the DAT-format timing quantization. Before serialization, measured endpoint differences agree with the injected response to a maximum `4.84e-14 ns`. The reconstructed endpoints match the actual float32 values after reproducing the four-decimal DAT formatter exactly. On 86,889 matched strip instances, the serialized response error has RMS `2.9563e-5 ns` and maximum `1.0494e-4 ns`; the original `1e-4 ns` guard is exceeded once (original error maximum `1.0550e-4 ns`). The saved-data discrepancy is therefore at the scale of the formatter's time quantization and is now retained as a diagnostic measurement, not used as a pass/fail threshold. Serialized charge-coordinate error is RMS `2.0946e-5 ns`, maximum `7.0588e-5 ns`.

Common support comprises **86,889 strip instances** and **129,994 paired rows**. **13,524 instances (15.56%)** exceed the injected upper charge clip. The average per-strip endpoint-pedestal displacement has mean `0.9354 ns`, RMS `1.1620 ns`, and maximum absolute value `2.0693 ns`.

## Slope attribution

Slope error statistics below compare each fitted coefficient with the injected `−0.5 ns/log` slope. They are means, RMS values and maximum absolute errors across 16 strips, in ns/log.

| Charge coordinate | Joint fit: ideal injected differential | Joint fit: measured differential | Sequential centered fit: measured differential |
|---|---:|---:|---:|
| Estimated signed `log1p(Q)` | `+0.114521 / 0.118886 / 0.162939` | `+0.114521 / 0.118886 / 0.162939` | `+0.114755 / 0.119147 / 0.163300` |
| True, unclipped `log1p(Q)` | `+0.076328 / 0.077167 / 0.101042` | `+0.076328 / 0.077168 / 0.101043` | `+0.076602 / 0.077471 / 0.101770` |
| True, clipped `log1p(Q)` | approximately `0 / 5.0e-16 / 1.0e-15` | `+1.8e-7 / 4.5e-7 / 9.3e-7` | `+0.000335 / 0.000609 / 0.001721` |

The measured and ideal injected differential produce effectively identical slope errors under the estimated and true-unclipped coordinates. Serialization is therefore negligible for the observed slope attenuation. Replacing estimated charge with true unclipped charge reduces the slope-error RMS from `0.11889` to `0.07717 ns/log`; using the true clipped coordinate recovers the injected slope to about `4.5e-7 ns/log` in the measured joint fit. This isolates both pedestal-coordinate displacement and the upper clipping from the remaining sequential-fit effect. The sequential fit changes slope-error RMS by only `0.00026`, `0.00030`, and `0.00061 ns/log`, respectively, compared with each joint fit. The joint fit includes nuisance strip constants and is a diagnostic only, not a proposed production estimator.

The actual saved rounded-minus-no-slew production coefficient difference has mean `−0.385226`, RMS `0.386557`, and maximum absolute value `0.424537 ns/log` over 16 strips. In the previous full fits, the no-slew mean coefficient was `+0.000306` and rounded-slew mean was `−0.384920 ns/log`, versus injected `−0.5`. The fixed-support analysis reproduces this attenuation: the estimated signed-log model's measured joint fit has mean slope about `−0.38548 ns/log`. This is explained chiefly by charge-coordinate displacement and clipping in this simulated sample, rather than the serialized differential error or the sequential nuisance-constant fit.

## Curves and Tsum offsets at physical charge

The fitted response was evaluated at the same **true physical ToT** for each arm after accounting for the estimated pedestal displacement. All 16 strips lie in the common fit domain at the five listed charges.

| True charge (ns) | Injected rounded response (ns) | No-slew curve error RMS / max (ns) | Rounded-slew curve error RMS / max (ns) |
|---:|---:|---:|---:|
| 2 | +0.73317 | 0.01348 / 0.02567 | 0.07645 / 0.13588 |
| 5 | +0.38659 | 0.00666 / 0.01321 | 0.05306 / 0.07925 |
| 12 | 0 | 0 / 0 | 0 / 0 |
| 20 | −0.23979 | 0.00396 / 0.00802 | 0.04539 / 0.05876 |
| 50 | −0.68344 | 0.01114 / 0.02268 | 0.14065 / 0.18942 |

At true physical `Q=12 ns`, all-channel offset error changes from the earlier same-numerical-charge reference `0.01978/0.04263 ns` RMS/max to `0.02050/0.04344 ns` for no-slew, and from `0.03999/0.09957` to `0.02640/0.06401 ns` for rounded-slew. Tsum specifically changes `0.01590/0.02961→0.01679/0.03068 ns` in no-slew, and `0.03822/0.07411→0.02363/0.04100 ns` in rounded-slew. Tdif is unchanged by this reference-coordinate adjustment: approximately `0.01177/0.02546 ns` RMS/max in both arms. These are simulation-truth coordinate diagnostics. They do not authorize replacing experimental pedestal estimates with simulator values.

## Limits and handover

The comparison uses a single generated realization and has no independent holdout. The true charge coordinates are known only because this is the controlled simulation. Coordinate attribution does not establish that the real-data estimator should change. No additional runs are authorized by this completed packet. The complete aggregate evidence is in the linked JSON; no event-level rows were committed. ChatGPT should review whether the measured attribution supports any separately justified implementation packet.
