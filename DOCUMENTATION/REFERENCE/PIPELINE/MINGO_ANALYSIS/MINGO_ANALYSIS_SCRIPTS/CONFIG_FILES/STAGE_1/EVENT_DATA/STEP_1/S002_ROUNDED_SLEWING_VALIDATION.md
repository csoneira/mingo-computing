# S-002 — Rounded empirical FEE slewing and FITTED_LAKE interface validation

**Status: EXECUTED. Interface limitations are recorded below. Next reviewer: ChatGPT.** This packet ran on `rewrite/step1-essential`, starting at synchronized handover `78e5218ffc695e18e5c6e01c1a62880d9fbdb928`, validating code checkpoint `2bc3316573041e5aaa724c2e71bf51e29e750c9e`. No source, test, configuration, simulation mesh, production data, or main-branch changes were made by local Codex.

## Compilation and tests

The prescribed Python compilation exited 0. The exact four-file, one-thread pytest command exited 0: **45 passed in 1.61 s**, with no warnings. The STEP_FINAL CLI publication/restart tests use isolated temporary directories; no production writes occurred. Logs are `/home/mingo/s002-rounded-slewing-20261208/logs/py_compile.log` and `/home/mingo/s002-rounded-slewing-20261208/logs/pytest.log`.

The tests cover the helper response, unchanged Q and source frame, no-slew behavior, and preservation of `Tdif` under a common endpoint shift. STEP_FINAL temporary publication checks enabled/disabled model fields in the parameter index and full upstream physics lineage/sidecars, verifies unknown lineage is null rather than zero, and confirms distinct physical parameter hashes after changing slope, pivot, clipping domain, or disabling the model. This validates synthetic publication fixtures, not a real simulated acquisition.

## Independent response and known-offset algebra

The active STEP 8 configuration is `/home/mingo/mingo-step1-essential/PIPELINE/MINGO_DIGITAL_TWIN/MASTER_STEPS/STEP_8/config_step_8_physics.yaml` (SHA-256 `dece3bed96f6cf244800556a9ec17713f30fe7772287526f049bc3c56d4de30c`). It selects `strip_common_log1p_tot_v1`, signed slope −0.5 ns, pivot 12 ns, and clipped mean-endpoint ToT range [0, 54.51674041353878] ns. The response is

`delay(Q) = -0.5 * (ln(1 + clip(Q, 0, 54.51674041353878)) - ln(13)) ns`.

| Mean endpoint ToT Q (ns) | Clipped Q (ns) | Applied time shift (ns) |
|---:|---:|---:|
| 2 | 2 | +0.7331685344 |
| 5 | 5 | +0.3865949441 |
| 12 | 12 | 0 |
| 20 | 20 | −0.2397865401 |
| 50 | 50 | −0.6834381376 |
| 100 | 54.5167404135 | −0.7258676234 |

The active helper requires positive endpoint charges and finite endpoint times; a zero or invalid endpoint is left unchanged. The independent asymmetric-endpoint check (20 ns and 30 ns ToT) applied the same −0.3465735903 ns shift to both times and preserved `Tdif` exactly. The lower clipping endpoint is 0; zero charge is treated as absent support, not as a value to correct. The upper clipping is exercised at Q=100 ns.

The STEP_FINAL temporary publication fixture propagated the enabled values exactly as `fee_slewing_model=strip_common_log1p_tot_v1`, slope −0.5, pivot 12, minimum 0 and maximum 54.51674041353878. Disabled lineage is `model=none`, slope 0 and null pivot/domain; absent/unknown STEP 8 lineage yields nulls for all five fields. Fixture hashes were distinct for enabled, changed slope, changed pivot, changed maximum domain and disabled model. Hash values and outputs are in machine evidence.

The known STEP 7 channel-offset algebra tests passed. For the deterministic test matrices, reference Tsum is −130.5 ns; Tsum correction is

`[[0,-2,-4,-5],[-2,-3,-4.5,-6],[-2,-4,-5.5,-7],[-4,-5,-6.5,-8]] ns`,

and Tdif offset is

`[[-0.5,-0.5,-0.5,-1.5],[0.5,-0.5,-1,-1.5],[-0.5,-0.5,-1,-1.5],[0.5,-0.5,-1,-1.5]] ns`.

Independent inversion under gauge `P1s1=0`, one connected component, reproduced all 32 relative channel offsets with maximum absolute error 0 ns. This is an algebraic fixture only. **No simulated acquisition or actual Task 2 calibration was run.**

## Read-only FITTED_LAKE / Task 5 contract inventory

The inspected input was the validated E-009 Task 4 artifact only: `/home/mingo/e009-task4-essential-20261208/output/fitted_mi0126317171353.parquet`, 12,137 × 276, SHA-256 `0cb450f5971aa9ce3c7712b6bfae6dcfe29542710b1708589d41693336043457`; manifest SHA-256 `fe8237a3ebaf72b7970d47a5a597dec05405eedfebdc3a3cb2347b95c42b164a`. Task 5, offload and publication were not run.

### Paths and selection

- Essential Task 4 writes `fitted_<basename>.parquet` plus `complete.json` only to its explicit `--output-dir` (`TASK_4/script_4_list_to_fit.py`, `save_data` and `main`, around lines 112–130). This experimental entry point does not publish to FITTED_LAKE by default.
- The retained legacy Task 4 script constructs a FITTED_LAKE path (legacy script around line 1899); it was inspected only and not executed.
- `guide_step_2.py` and `stage1_step2_driver.py` select `fitted_*.parquet` from `<station>/STAGE_1_PRODUCTS/EVENT_DATA/FITTED_LAKE`; the default Task 5 chain writes gate products under `.../PARQUET_LAKE`.
- Task 5 also supports a single explicit `--input-file` and requires an existing `fitted_*.parquet`. Its default output is PARQUET_LAKE. Nothing in this packet was copied into either lake.

### Gate and validation inputs

The active gate YAML defines six expressions: `event_id`, `pos_event_activity`, and three receiver-computed topology values (`task5_gate_max_strips_per_plane`, `task5_gate_all_planes_adjacent`, `task5_gate_any_plane_nonadjacent`). `analysis_functions.add_task5_strip_topology_gate_columns` derives those values from `pos_strip_activity_in_accepted_planes`; raw strip-charge fallback is used only when that mask is absent.

`reconstruction_activity.validate_task5_activity` requires `pos_strip_activity` (`uint16`), `pos_strip_activity_in_accepted_planes` (`uint16`), `pos_plane_activity` (`uint8`), `pos_event_activity` (`uint8`) and `tt_task4_fit`. The inspected product has the first, third and fourth. It lacks:

| Required field | Present? | Recovery from product |
|---|---|---|
| `pos_strip_activity_in_accepted_planes` | No | Deterministically derive by retaining strip bits only in planes set in `pos_plane_activity`. Result has 12,055 nonzero events. |
| `tt_task4_fit` | No | Deterministically derive the decimal plane topology from `pos_plane_activity` using `plane_topology(mask, 1)`; counts are recorded in evidence. |

These are redundant projections of existing authoritative masks. They need a receiver-side derivation or an explicit interface change; this audit did not add producer aliases. The existing `canonicalize_step1_columns` maps legacy `fit_tt` to `tt_task4_fit` only if that legacy source column exists; it does not derive topology. The 64 raw endpoint Q/T columns and short event-fit fields (`x`, `y`, `xp`, `yp`, `s`, `t0`, `theta`, `phi` and errors) are present. Four track-state columns are present as Booleans. Plane charge columns `p1_qsum`–`p4_qsum` and `event_charge` are present. The 16 old un-suffixed `pN_sN_qsum` aliases are absent; the active topology gate can use the accepted mask after its deterministic receiver-side derivation, and channel-pair diagnostics use raw endpoint columns. No equivalence alias for the old strip-charge names was asserted.

### Charge, exposure, self-trigger and zero conventions

A concrete additional charge-contract discrepancy was found. All **12,055 finite** stored `event_charge` values exactly match the Task 5 helper's accepted-plane charge sum. For the **82 rows with `pos_plane_activity == 0`**, Task 4 stores `event_charge=NaN`, while `accepted_plane_event_charge` returns 0.0. Task 5 checks a present event_charge against that helper with `np.allclose(..., equal_nan=True)`, so these NaNs do not match the zeros. Once the two missing topology projections are provided, this check would still reject the tested product unless Task 4 and Task 5 agree on the empty-activity charge convention. No convention or tolerance was changed.

The product carries acquisition start/end UTC columns, an exposure basis, and the interval in Parquet attributes: 2026-11-13 17:13:52 to 17:29:48 UTC. `acquisition_exposure_is_measured_live_time` is false; this is recorded acquisition span, not a detector live-time measurement. Task 5 stamps a `legacy_task_input_span` only when endpoints are absent, then uses preserved exposure intervals for rate metadata. It calls `require_current_shared_selftrigger`; for a `selftrigger_` basename this requires the shared Task 0 generation-state marker. This tested product is coincidence, so self-trigger compatibility remains untested.

Task 5 has legacy zero-sentinel behavior that should remain distinct from authoritative activity: its optional strip-charge topology fallback treats nonzero charge as active; channel-combination diagnostics use nonzero raw Q/T tests (pair support requires all endpoint Q/T values nonzero); and an all-components-zero diagnostic fills NaNs with zero before setting a `filter_task5_all_components_nonzero_pass` flag. That flag has no consumer elsewhere in this Task 5 script and does not itself remove rows. The gated topology column uses 0 for inactive events, with `pos_event_activity` as the authoritative discriminator. These legacy diagnostic conventions must not replace the validated packed masks or reinterpret physical zero coordinates as missing.

## Commands, limitations and handover

Compilation exited 0. The prescribed four-suite pytest command exited 0 with 45 passed. Independent calculations exited 1 on an initial scratch assertion that required NaN event charge to equal the Task 5 helper's zero for empty planes. The corrected scratch checker separated finite-value equality from empty-support semantics and exited 0, reporting the 82-row mismatch; this was retained as a scientific interface result, not normalized away. The exact commands, full logs, code/config/test SHA-256 values, curve calculations and read-only inventory are in [S-002 machine evidence](S002_ROUNDED_SLEWING_VALIDATION_EVIDENCE.json). Scratch artifacts are under `/home/mingo/s002-rounded-slewing-20261208/`.

No full simulation, Task 0–5 replay, Task 5 consumer execution, offload, production write, simulation mesh operation or `main` change occurred. No actual simulated calibration or timing-resolution result is claimed. **S-002 is EXECUTED with interface limitations; responsibility returns to ChatGPT** to review the charge convention and receiver-side derivations, then issue the controlled no-slew/rounded-slew simulation packet when an isolated configuration is ready.
