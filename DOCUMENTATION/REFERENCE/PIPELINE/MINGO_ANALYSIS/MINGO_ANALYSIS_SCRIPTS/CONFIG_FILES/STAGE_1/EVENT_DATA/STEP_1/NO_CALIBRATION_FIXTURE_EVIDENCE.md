# No-calibration fixture evidence, 6 December 2026

## Scope and checkpoint

This report records C-001 evidence collection on `fix/task2-calibration-contract`, after fast-forwarding from `2aa0570` to remote handover head `23f4570`. The latest substantive reconstruction changes inspected are `2aa0570`; no code, calibration policy or production outputs were modified for this evidence packet. Existing isolated scratch worktrees and generated Parquets on the local host were inspected. Raw data and Parquets are not included here.

## Nonempty, zero-activity fixture

The fixture is a 100-row subset of Station 1 acquisition `mi0126317171353`, converted to coincidence-only input and with all measurement values set to zero. Task 0 produced `raw_mi0126317171353.parquet` with shape `(100, 78)`. Relevant columns are `event_id:int64`, `datetime:datetime64[ns]`, and `acquisition_type:int8`. Event IDs are unique and monotonically increasing. Timestamps span 2026-11-13 17:13:52 through 17:13:59. Task 0 attached `acquisition_envelope` with acquisition `mi0126317171353`, population `coincidence`, `recorded_rows:100`, coverage basis `task0_parsed_acquisition_span`, and the same recorded interval. Exposure is recorded timestamp coverage, not measured DAQ live time. Provenance contains Task 0 generation ID and code/config hashes.

Task 1 produced `cleaned_mi0126317171353.parquet`, shape `(100, 183)`, retained the ordered unique IDs and timestamp bounds, and recorded Task 0–1 provenance. `pos_channel_activity:uint32` is zero for all 100 rows. `tt_task1_clean:int16` is zero for all 100 rows. Task 1 filter metadata reports 100 retained rows, 0 active rows, 100 inactive rows, and 100% flagged as inactive. The data-purity field is 100%. The input then moved to Task 2 `PROCESSING_DIRECTORY`.

## Task 2 failure and publication state

Reusing the retained Task 2 log reproduced an exit status of 1 after 2.27 seconds. The trace points to `script_2_clean_to_cal.py:10496`, where the main calibration sample is required to contain at least one row after charge zeroing and exact-topology selection. Its message is `Task 2 calibration sample is empty after charge zeroing and exact-topology row selection.` The logged charge-zeroing summary reports failures of 0 for channel, strip, plane and detector. The exception occurs before the subsequent raw T-sum window, so no post-window count was produced.

The configured row-filter contract is in `config_calibration_subsample_task_2.yaml`. The exact plane combinations are `[1234, 123, 234, 124, 134]`; allowed four-bit strip patterns are `1000`, `0100`, `0010`, `0001`, `1100`, `0110`, `0011`, `1110`, `0111`, and `1111`. Charge zeroing is enabled with channel, strip, plane and detector minimum sequences `[60,65,65,65,65]`, `[60,70,65,65,65]`, `[55,65,65,65,65]`, and `[80,150,100,100,100]`, respectively. Raw T-sum filtering is enabled with per-plane left bounds `[-250,-180,-180,-250,-180]` and right bounds `[-50,-70,-70,-50,-70]`.

No calibrated Task 2 output was written for this fixture. The input remained in `PROCESSING_DIRECTORY`; it was not archived in `COMPLETED_DIRECTORY` or moved to `ERROR_DIRECTORY`. Task 2 metadata status remains at completion fraction `0.5`. Its execution metadata records a separate valid empty-population row for the zero-recorded-row sibling fixture, not this 100-row fixture.

## Empty-trigger and normal reference artifacts

Saved zero-row references exist for Task 3, 4 and 5 inputs for both trigger populations. They are the Task 2 output handed to Task 3, the Task 3 output handed to Task 4, and the Task 4 output handed to Task 5. The zero-row Task 2 product in `TASK_2/OUTPUT_FILES` and the final Task 5 product were not retained in the scratch worktrees. Consequently, this inspection cannot verify their output file schemas directly.

| Population / handoff | Artifact rows, columns | Activity and topology fields | Provenance stages |
|---|---:|---|---|
| Coincidence, Task 2 → 3 | 0, 279 | `event_id:int64`, `datetime:datetime64[ns]`, `acquisition_type:int8`, `pos_channel_activity:uint32`, `tt_task2_cal:int16`, `pre_strip_activity:uint16`, `pos_strip_activity:uint16`, `passes_task_2:uint16` | 0–2 |
| Coincidence, Task 3 → 4 | 0, 330 | Above fields plus `tt_task3_list:int16`, `pre_plane_activity:uint8`, `pos_plane_activity:uint8`, `passes_task_3:uint8` | 0–3 |
| Coincidence, Task 4 → 5 | 0, 357 | Above fields plus `tt_task3_list:int32`, `tt_task4_fit:int16`, `pre_event_activity:uint8`, `pos_event_activity:uint8`, `passes_task_4:uint8` | 0–4 |
| Self-trigger, Task 2 → 3 | 0, 214 | Same Task 2 activity fields and dtypes | 0–2 |
| Self-trigger, Task 3 → 4 | 0, 265 | Same Task 3 activity fields and dtypes | 0–3 |
| Self-trigger, Task 4 → 5 | 0, 292 | Same Task 4 activity fields and dtypes | 0–4 |

All inspected handoffs have an acquisition envelope with zero recorded rows, correct trigger population, timestamp-derived interval coverage, and stage-by-stage reconstruction provenance. Coincidence coverage is 17:17:01–17:18:01 UTC. Self-trigger coverage is 17:13:52–17:29:48 UTC. Both use `event_id:int64` and typed `datetime`/`acquisition_type` columns. The Task 5 all-events product, including `tt_task5_gated`, and its final output artifact were not retained in these empty-branch scratch worktrees.

For comparison, the normal 12,137-row coincidence and 54,347-row self-trigger Task 4 and Task 5 artifacts are retained from the Station 1 replay. They carry the same activity, topology, acceptance and event-identity fields with the dtypes above, include `gate_mask:uint64` and `tt_task5_gated:int16` at Task 5, and preserve exposure interval 17:13:52–17:29:48 UTC with provenance through stage 5. The normal Task 2 and Task 3 artifacts are also retained for coincidence. The normal self-trigger Task 2 handoff is not retained as an output file in the runner archive, while its Task 3 input is available.

## Result for handoff

The expected Task 2 failure is reproduced from the retained log and confirmed by the fixture's Task 1 artifact and Task 2 file state. The all-zero channel mask cannot satisfy the configured exact-topology calibration selection. Evidence collection is complete. The policy and implementation for publishing a nonempty acquisition with no usable calibration observations remain for ChatGPT to determine.
