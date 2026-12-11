# C003 historical branch content disposition

**Purpose.** Compact Git-object inventory for later ChatGPT review. This records exact ref tips and blob/mode relationships only; it does not determine scientific validity, recommend deletion, or authorize integration.

## Comparison basis

- Main: `99767170d6f8a111c33cff456a3e642fa7a06db6`; accepted active rewrite snapshot: `557cf42800d57b64e2c7008627ef5c92ce6d8fbc`; main-based documentation candidate: `dc0e82eadfd1138a7bed2f3146a05f0006054a07`.
- For each historical head, C002 compared changed paths from its merge-base with rewrite against same-path tree entries in main and rewrite. `M` = exact main blob/mode; `R` = exact rewrite-only blob/mode; `D` = differs from both at that path; `A` = path absent from both baselines; `X` = deleted at the historical tip. Reachability is commit ancestry, not content equivalence.
- C002 inventory SHA256: `a030c11e790592428beadc2fdd5963e78218719e2dc6d674fdbe1a25b60a558f`; full machine-readable entries: `/home/mingo/mingo-development/evidence/c002-consolidation-20261211/branch_content_inventory.json`.

## Historical branch refs

| Ref | Exact tip | Main ancestor | Rewrite ancestor | M | R | D | A | X | Source/test/config records |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `local/fix/task2-calibration-contract` | `6aae60c071fdeeef80882ca8a766b11fa6f398f4` | no | yes | 0 | 0 | 0 | 0 | 0 | 0 |
| `local/release/step1-preproduction` | `7a3d19492d94a18238878229aa3821c74b1e6abe` | no | no | 115 | 1 | 6 | 0 | 0 | 5 |
| `local/release/step1-preproduction-r1` | `e41d0a90d5d74a7a5b337da81b3e9f309b92bfd5` | no | no | 117 | 0 | 4 | 0 | 0 | 2 |
| `local/release/step1-preproduction-r2` | `06dece7617446dc88ab352a524125e5dca0e7ef8` | yes | no | 120 | 0 | 1 | 0 | 0 | 0 |
| `local/review/diagnostic-pngs-20261209` | `938fac798b4bae9b88bd05517980a65e1ed3bdb0` | no | no | 0 | 0 | 0 | 26 | 0 | 2 |
| `origin/archive/main-pre-retention-20261209` | `4e9a1d0dfcf33e885d9a821a29fc1cf720260fa4` | yes | yes | 0 | 0 | 0 | 0 | 0 | 0 |
| `origin/audit/task2-slewing-next` | `7fe3ab4fccd3784dc962ef44c7526cb5df3367f3` | no | no | 0 | 0 | 6 | 0 | 0 | 4 |
| `origin/docs/hierarchical-activity-contract` | `b5570868a771122e0bde02acaf5f4659faa10983` | no | no | 0 | 0 | 1 | 0 | 0 | 0 |
| `origin/docs/notebook-2026-11-11-angular-generation` | `22d8c5a633d0cdf7161845ad2d4eb5f7cf361000` | no | no | 0 | 0 | 3 | 3 | 0 | 0 |
| `origin/fix/task2-calibration-contract` | `c44b8cee314b2a20190a1332365e27cda946ad21` | no | no | 0 | 0 | 3 | 0 | 0 | 2 |
| `origin/prep/retire-task2-pair-event-slewing` | `73d569bfe46bb769b2da493525c16ef6db8f0e88` | no | yes | 0 | 0 | 0 | 0 | 0 | 0 |
| `origin/prep/stage1-step2-plots` | `7a6fc8dd946ba2f8d59da93ff930c6ca0cb05a2f` | no | no | 0 | 0 | 3 | 0 | 0 | 2 |
| `origin/prep/stage1-step2-task-chain` | `4f8fe22e7492cdc2cf272e03955caae1e2469a18` | no | no | 0 | 23 | 9 | 0 | 0 | 29 |
| `origin/release/step1-preproduction-r2` | `76d118700797af07fdbb731a93a1b1009cc6e8a1` | yes | no | 123 | 0 | 0 | 0 | 0 | 0 |
| `origin/review/a001-scope-fix` | `8cf21c89d2b620486379adb0d2d260fb2177bdd5` | no | no | 0 | 0 | 3 | 0 | 0 | 2 |
| `origin/review/ancillary-diagnostics` | `5ac61b03e659ba2d12d3ab91bafc6ad5dccd9c3b` | no | no | 3 | 0 | 9 | 0 | 0 | 7 |
| `origin/review/correlation-diagnostics` | `cfe8e18dde60b65be1efc4ade04bb7081383edd2` | no | no | 5 | 2 | 2 | 0 | 0 | 2 |
| `origin/review/diagnostic-pngs-20261209` | `938fac798b4bae9b88bd05517980a65e1ed3bdb0` | no | no | 0 | 0 | 0 | 26 | 0 | 2 |
| `origin/review/legacy-retention-hotfix` | `e8107e4bc7aeed8aad0a4d909327eba3d03e50b2` | yes | yes | 0 | 0 | 0 | 0 | 0 | 0 |
| `origin/review/multistation-diagnostics` | `56fb7a9df8a22ecee7aeaf662034d2d600d91620` | no | no | 0 | 0 | 4 | 0 | 0 | 2 |
| `origin/review/release-consolidation` | `720919dc502622a73fb487c768b8b587d330bfe1` | no | no | 0 | 0 | 2 | 0 | 0 | 0 |
| `origin/review/task-partitioned-lake` | `4801bdbfba0f379e3aee315a792ce26eeeb4664f` | no | no | 1 | 0 | 11 | 0 | 0 | 8 |
| `origin/staging/essential-raw-activation` | `847b2746ee243ef0550439411ef7e8a68815ea01` | no | no | 1 | 0 | 7 | 0 | 0 | 4 |
| `origin/staging/essential-task2-strip` | `a0fae5f596a009fed0096782bd8054166783617d` | no | no | 3 | 1 | 17 | 1 | 0 | 15 |
| `origin/staging/essential-task3-plane` | `e7f1af60957d6c85bfb322e5432dbc9f0c5115a7` | no | no | 1 | 1 | 2 | 0 | 0 | 1 |
| `origin/staging/essential-task4-event` | `2cfb3b56661e08717b00c3421a1be798d8f5a3b2` | no | no | 0 | 3 | 6 | 0 | 0 | 7 |
| `origin/staging/essential-y-geometry` | `4bc3d72b5c7c335775b385f209bdd184e0e8e2ff` | no | no | 0 | 1 | 4 | 0 | 0 | 3 |
| `origin/staging/lean-fitted-alias-projection` | `8e102127c79d72704975027f50e05cd93af92a71` | no | no | 0 | 0 | 4 | 3 | 0 | 6 |
| `origin/staging/simulation-timing-truth` | `838c40ba2ce30326ba3ff4d4eabed6a19bbfdd74` | no | no | 0 | 6 | 6 | 0 | 0 | 8 |
| `origin/staging/slowness-histograms` | `7a5b7793c967219682b767299afbe39137744ea8` | no | no | 0 | 0 | 3 | 0 | 0 | 1 |
| `origin/staging/step1-closure-parity` | `1bc1bb907ad6b781612d020467fc2a6f85df6d5f` | no | no | 0 | 2 | 1 | 0 | 0 | 0 |
| `origin/staging/step1-dead-code-and-source-map` | `944dd728de06ce739038be7e5c30d169ebd51b6b` | no | no | 0 | 0 | 1 | 1 | 0 | 1 |
| `origin/staging/step1-linear-reconstruction` | `1944e6af655da03371fd68ecf3dc830932d5571a` | no | no | 0 | 3 | 7 | 0 | 0 | 7 |
| `origin/staging/step1-release-readiness` | `773c845193919c662b7ed57c85ab80471a5f2517` | no | no | 0 | 0 | 1 | 1 | 0 | 0 |
| `origin/staging/task2-visible-calibration` | `09c8ab3c76ed7f2345526e62b0103f2ab737271e` | no | no | 0 | 1 | 5 | 0 | 1 | 3 |

## Distinct source, test, and configuration paths

Every distinct non-main-matching path is listed below with the branch(es) where it occurs and its same-path disposition. A path appearing in several refs is listed once per observed disposition. These are preservation/review leads, not merge decisions.

### Source

- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/QUALITY_ASSURANCE/qa_core/runner.py` — rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_2/script_2_clean_to_cal.py` — differs from both: `audit/task2-slewing-next`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/ANCILLARY/compare_calibration.py` — differs from both: `review/ancillary-diagnostics`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/ANCILLARY/completed.py` — differs from both: `review/a001-scope-fix`, `review/ancillary-diagnostics`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/ANCILLARY/plot_common.py` — differs from both: `review/ancillary-diagnostics`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/ANCILLARY/plot_latest.py` — differs from both: `review/multistation-diagnostics`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/ANCILLARY/plot_task_2.py` — differs from both: `review/ancillary-diagnostics`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/ANCILLARY/plot_task_3.py` — differs from both: `review/ancillary-diagnostics`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/ANCILLARY/plot_task_4.py` — differs from both: `review/ancillary-diagnostics`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_0/script_0_acq_to_raw.py` — differs from both: `staging/essential-raw-activation`, `staging/essential-task2-strip`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_1/script_1_raw_to_clean.py` — differs from both: `staging/essential-raw-activation`, `staging/essential-task2-strip`, `staging/step1-dead-code-and-source-map`, `staging/step1-linear-reconstruction`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_2/script_2_clean_to_cal.py` — differs from both: `staging/essential-task2-strip`, `staging/step1-linear-reconstruction`, `staging/task2-visible-calibration`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_2/script_2_clean_to_cal_legacy.py` — rewrite exact: `staging/essential-task2-strip`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_3/script_3_cal_to_list.py` — differs from both: `fix/task2-calibration-contract`, `staging/step1-linear-reconstruction`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_4/script_4_list_to_fit.py` — differs from both: `prep/stage1-step2-task-chain`, `review/task-partitioned-lake`, `staging/essential-task4-event`, `staging/step1-linear-reconstruction`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_4/script_4_list_to_fit_legacy.py` — rewrite exact: `staging/essential-task4-event`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/SELF_TRIGGER/TASK_1_SELFTRIGGER/script_1_selftrigger_raw_to_diagnostic.py` — rewrite exact: `staging/step1-linear-reconstruction`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/guide_essential.py` — differs from both: `review/task-partitioned-lake`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_2/TASK_5/analysis_functions.py` — rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_2/TASK_5/final_plots_task_5.py` — rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_2/TASK_5/plotting_functions.py` — rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_2/TASK_5/script_5_fit_to_gated.py` — differs from both: `prep/stage1-step2-task-chain`, `staging/lean-fitted-alias-projection`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_2/TASK_6/script_6_topology.py` — rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_2/TASK_7/script_7_efficiency.py` — rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_2/guide_step_2.py` — differs from both: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/empty_acquisition.py` — rewrite exact: `release/step1-preproduction`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/essential_columns.py` — differs from both: `review/task-partitioned-lake`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/essential_event.py` — differs from both: `staging/essential-task4-event`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/essential_fitted_lake.py` — differs from both: `review/task-partitioned-lake`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/essential_geometry.py` — differs from both: `review/task-partitioned-lake`, `staging/essential-y-geometry`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/essential_plane.py` — differs from both: `staging/essential-task3-plane`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/essential_strip.py` — differs from both: `staging/essential-task2-strip`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/essential_strip_calibration.py` — differs from both: `staging/essential-task2-strip`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/essential_task2_config.py` — differs from both: `staging/essential-task2-strip`, `staging/essential-y-geometry`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/essential_task2_flow.py` — absent from both: `staging/essential-task2-strip`; deleted at tip: `staging/task2-visible-calibration`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/essential_task4_boundary.py` — differs from both: `staging/essential-task4-event`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/essential_task4_config.py` — differs from both: `staging/essential-task4-event`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/fitted_alias_projection.py` — absent from both: `staging/lean-fitted-alias-projection`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/raw_activation.py` — differs from both: `staging/essential-raw-activation`, `staging/essential-task2-strip`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/reconstruction_activity.py` — differs from both: `staging/lean-fitted-alias-projection`, `staging/step1-linear-reconstruction`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/stage1_step2_derived.py` — differs from both: `staging/lean-fitted-alias-projection`; rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/stage1_step2_driver.py` — rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/stage1_step2_metadata.py` — rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/stage1_step2_plots.py` — differs from both: `prep/stage1-step2-plots`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/stage1_step2_topology.py` — rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/step1_shared.py` — differs from both: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/task2_slewing.py` — differs from both: `audit/task2-slewing-next`.
- `PIPELINE/MINGO_DIGITAL_TWIN/MASTER_STEPS/STEP_8/step_8_uncalibrated_to_threshold.py` — rewrite exact: `staging/simulation-timing-truth`.
- `PIPELINE/MINGO_DIGITAL_TWIN/MASTER_STEPS/STEP_FINAL/step_final_daq_to_station_dat.py` — differs from both: `staging/simulation-timing-truth`.
- `PIPELINE/MINGO_DIGITAL_TWIN/MASTER_STEPS/STEP_SHARED/sim_fee_slewing.py` — rewrite exact: `staging/simulation-timing-truth`.
- `PIPELINE/MINGO_DIGITAL_TWIN/VALIDATION/validators/validate_step8_fee.py` — rewrite exact: `staging/simulation-timing-truth`.

### Tests

- `DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/test_S005_lake_histograms.py` — differs from both: `staging/slowness-histograms`.
- `DOCUMENTATION/REFERENCE/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/test_timing_channel_truth.py` — differs from both: `staging/simulation-timing-truth`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/ANCILLARY/test_ancillary.py` — differs from both: `review/a001-scope-fix`, `review/ancillary-diagnostics`; rewrite exact: `review/correlation-diagnostics`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/ANCILLARY/test_correlation_matrices.py` — rewrite exact: `review/correlation-diagnostics`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/ANCILLARY/test_plot_latest.py` — differs from both: `review/multistation-diagnostics`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/test_guide_essential.py` — differs from both: `review/task-partitioned-lake`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_2/TASK_5/tests/test_strip_topology_gates.py` — rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_columns.py` — differs from both: `review/task-partitioned-lake`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_geometry.py` — differs from both: `release/step1-preproduction`, `release/step1-preproduction-r1`, `staging/essential-y-geometry`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_reconstruction.py` — differs from both: `staging/essential-raw-activation`, `staging/essential-task2-strip`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_strip_calibration.py` — differs from both: `staging/essential-task2-strip`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_strip_timing.py` — differs from both: `staging/essential-task2-strip`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_task2_boundary.py` — differs from both: `staging/essential-task2-strip`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_task2_flow.py` — differs from both: `staging/essential-task2-strip`, `staging/task2-visible-calibration`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_task3_boundary.py` — differs from both: `release/step1-preproduction`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_essential_task4.py` — differs from both: `release/step1-preproduction`, `review/task-partitioned-lake`, `staging/essential-task4-event`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_fitted_alias_projection.py` — absent from both: `staging/lean-fitted-alias-projection`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_linear_reconstruction_conditions.py` — rewrite exact: `staging/step1-linear-reconstruction`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_reconstruction_activity.py` — differs from both: `release/step1-preproduction`, `release/step1-preproduction-r1`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_reconstruction_audit.py` — differs from both: `audit/task2-slewing-next`, `fix/task2-calibration-contract`, `prep/stage1-step2-task-chain`, `staging/essential-task2-strip`; rewrite exact: `staging/essential-task4-event`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_stage1_step2_chain.py` — differs from both: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_stage1_step2_derived.py` — differs from both: `prep/stage1-step2-task-chain`, `staging/lean-fitted-alias-projection`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_stage1_step2_metadata.py` — rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_stage1_step2_plots.py` — differs from both: `prep/stage1-step2-plots`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_step1_runtime_final_plot_split.py` — rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/SHARED_CODE/tests/test_task2_slewing.py` — differs from both: `audit/task2-slewing-next`.
- `PIPELINE/MINGO_DIGITAL_TWIN/MASTER_STEPS/tests/test_fee_slewing.py` — rewrite exact: `staging/simulation-timing-truth`.
- `PIPELINE/MINGO_DIGITAL_TWIN/MASTER_STEPS/tests/test_step_final_publication.py` — differs from both: `staging/simulation-timing-truth`.

### Configuration

- `CONTEXTUAL/CONFIG/CONTENTS/environment/runtime-directories.json` — rewrite exact: `prep/stage1-step2-task-chain`.
- `DIAGNOSTIC_EVIDENCE/20261209/A001R/index.json` — absent from both: `review/diagnostic-pngs-20261209`.
- `DIAGNOSTIC_EVIDENCE/20261209/M001/index.json` — absent from both: `review/diagnostic-pngs-20261209`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/config_step_1.yaml` — differs from both: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_2/TASK_5/config_final_plots_task_5.yaml` — rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_2/TASK_5/config_gates_task_5.yaml` — rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_2/TASK_5/config_parameters_task_5.csv` — rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_2/TASK_5/config_task_5.yaml` — rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_2/TASK_6/config_plots.yaml` — rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_2/TASK_7/config_plots.yaml` — rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_2/config_step_2.yaml` — rewrite exact: `prep/stage1-step2-task-chain`.
- `PIPELINE/MINGO_DIGITAL_TWIN/MASTER_STEPS/STEP_8/config_step_8_physics.yaml` — rewrite exact: `staging/simulation-timing-truth`.

## Documentation, figures, and relocation evidence

- Distinct non-main-matching paths: 36 documentation, 24 figures; branch/path observations: 62 and 48. The C002 inventory’s 153 distinct paths include 51 source, 28 tests, 12 configuration, 36 documentation, 24 figures and 2 other.
- Notable documentation/evidence groups: the simulation-timing channel truth and empirical slewing reports/tests on `origin/staging/simulation-timing-truth`; S005 histogram notes/tests on `origin/staging/slowness-histograms`; the separate angular-generation notebook and three SVGs on `origin/docs/notebook-2026-11-11-angular-generation`; A001R and M001 diagnostic figures on `origin/review/diagnostic-pngs-20261209`; and ancillary/correlation/multistation/lake/release design notes on their corresponding `origin/review/*` refs.
- C003 candidate validation confirms the angular-generation notebook has been retained under a distinct filename, both November 11 index entries resolve, and all three figure blobs are preserved. The selected notebook blob differs from the historical branch blob only by the two-line scope note at its top; the file was also given a distinct name to avoid replacing the existing notebook. The three SVG blobs are byte-identical.
- A targeted exact mode/blob lookup found four path-only legacy duplicates in `origin/staging/step1-linear-reconstruction`: its Task1–Task4 `script_N_*.py` entries are byte-identical to the corresponding existing `script_N_*_legacy.py` entries on rewrite. These are legacy-path copies/relocations, not distinct code bytes. Other `D` entries have different same-path blob/mode identities and remain actual content differences for review; `A` entries are branch-only paths, and `X` entries are deletions at a branch tip. A same blob at another path is evidence of identity, not proof of intent.
- The C002 comparison found no changed old `DOCUMENTATION/REFERENCE/CONFIG_FILES/` paths requiring the mapped-current-path check (0 mapped-path records).

## Residual scientific and architectural work

- `origin/staging/simulation-timing-truth` (`838c40ba2ce30326ba3ff4d4eabed6a19bbfdd74`) remains distinct scientific work: Step8 physics config/implementation, StepFinal publication/validator, fee-slewing code/tests, and timing-channel documentation/tests. Preserve for separate scientific review; no default simulation change is selected here.
- PR5 / `origin/fix/task2-calibration-contract` (`c44b8cee314b2a20190a1332365e27cda946ad21`) retains legacy Task3 exposure/rate behavior for separate compatibility review. Do not blanket merge it or transfer legacy fields into compact Tasks0–4.
- Deferred QA source is anchored at `43909ed648c60cbace6bfe5591fe997f47fdc03c`; Step2 Task5–7/topology/efficiency branches remain deferred. Historical replay reports, C001/C002 evidence, diagnostic PNGs, the existing stash and all local worktrees remain preserved.
- Blob/mode equality is not scientific equivalence. `D` rows, branch-only paths, and changed/deleted paths remain unresolved for ChatGPT; no content has been automatically selected or discarded.

## Preservation refs created

- Created locally and atomically: **30** lightweight archival tags for historical `origin/*` branch tips, **5** local-only `refs/archive/2026-12-11/local/heads/*` refs for historical local branch tips, and **1** local-only stash ref. Existing tags and refs/stash were verified unchanged. No detached tip required another ref because every registered detached tip is reachable from main, rewrite, or the current candidate; all worktrees remain registered.
- Exact source→preservation ref mappings and post-creation checks: `/home/mingo/mingo-development/evidence/c003-preservation-20261211/preservation_refs.json` (local only; no stash payload or checkout content). No archival tag has been published remotely.
