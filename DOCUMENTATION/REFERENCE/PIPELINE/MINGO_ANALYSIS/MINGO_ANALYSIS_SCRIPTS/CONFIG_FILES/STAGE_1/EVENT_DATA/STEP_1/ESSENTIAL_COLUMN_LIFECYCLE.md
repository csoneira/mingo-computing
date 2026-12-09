# Essential coincidence column lifecycle and exact event schemas (J-005 candidate)

> **J-006 superseding contract (2026-12-09):** [Task-local Parquet lake](ESSENTIAL_TASK_LAKE_DESIGN.md) is authoritative for persisted schema, paths, residual sidecar, quality and column roles. The following historical schema descriptions are J005 baseline material; they do not prescribe current output widths, paths or inherited activity. Scientific algorithms otherwise remain unchanged.

The source authority is SUPPORT/SHARED_CODE/essential_columns.py. Each principal script exposes GENERATED_COLUMNS and COLUMN_ROLES. The latter is stage-specific, includes inherited live columns, and describes four disjoint roles. The on-disk contract uses one consistent activity_ prefix. Existing scientific kernels use the previous internal names; I/O renames them without storing duplicate aliases. All retained activity history is SCIENCE unless live as NEXT. No exposure columns or custom metadata footer. This is a new schema candidate, not an already executed replay.

## Retention

config_step_1.yaml:
```yaml
keep_previous: false
keep_ancillary: false
```

NEXT and SCIENCE always retained. PREVIOUS preserves expired raw/strip magnitudes when requested; ANCILLARY preserves the three optional TimTrack convergence diagnostics. Guide passes these switches explicitly to Tasks2–4 (Task4 only for ancillary). A direct invocation can use --keep-previous / --keep-ancillary. Retention must be enabled before the fields expire; later tasks cannot reconstruct discarded columns and fail if requested previous columns are absent. No extra metadata read. Default outputs retain all 25 activity columns by Task4; previous does not mean discarding the agreed scientific matrix. Optional previous mode retains raw Q/T until fitted and calibrated strip Qsum/Qdif/Tsum/Tdif until fitted. Plane Qdif/Tdif are used transiently for local filters and not published in any mode.

| Task | NEXT | SCIENCE | PREVIOUS optional | ANCILLARY optional | Default | All allowed |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 69 | 6 | 0 | 0 | 75 | 75 |
| 1 | 69 | 12 | 0 | 0 | 81 | 81 |
| 2 | 73 | 17 | 64 | 0 | 90 | 154 |
| 3 | 25 | 21 | 128 | 0 | 46 | 174 |
| 4 | 34 | 49 | 128 | 3 | 83 | 214 |

The three Task0 trigger partitions share the same 75-column schema. Event ID is acquisition-local, not globally unique; acquisition identity remains in native filenames, not a new unapproved column. Preserve physical units and validated dtypes. Task2 z1..z4 float64 mm, normalized homogeneous increasing. Raw Q/T float32. All calibrated strip/plane/track/residual magnitudes float64. Packed activity uint64/uint32/uint16/uint8/uint8 by width (projection dtype = target width). Track lifecycle Boolean. Event datetime is retained, no acquisition_start_utc/acquisition_end_utc/acquisition_exposure_basis in any mode; no new exposure metadata. Exposure and live-time studies belong to later analysis; coincidence min/max is not full acquisition span or live time.

## Activity contract

64→32 Q AND T, 32→16 F AND B, 16→4 strip OR, 4→1 plane OR. Three same-width masks per task, ten forward PRE projections in total. Forward row starts at owner PRE; POS=PRE&FILTER and receiver PRE derives from previous POS. Do not infer activity from zero-valued reconstructed magnitudes, or treat the 1-bit detector event as track acceptance. Pure-OR occupancy kernels retained only for historical/explicit studies. No stored _or or tt_task* columns. Four-bit display physical P1..P4 (e.g. "1100" packed 3). The 25 columns are all retained through fitted.

## Fitting

Task4 actual inputs: Qsum, Tsum, Xpos, Ypos per plane, four Z values and accepted plane support, plus configured uncertainties and physical constants. Compute detached and TimTrack (default both; existing explicit fit_method still available). Retain the existing valid-method numerical combination including circular azimuth and conversion to slopes, with resulting x0,y0,t0,s,xp,yp only. No persisted x/y aliases, angles, individual method parameters, signed half-difference _err, combined residuals, chi2, redundant total charge, per-method plane charge, or historical topology labels. Compute event charge locally from POS planes for the existing detector condition; later analysis can reconstruct it from per-plane Qsum and mask. Preserve eligible/attempted/successful/accepted fit flags (detector presence and fit validity are distinct). TimTrack's actual full-fit residuals and leave-one-out residuals, not method averages, are published. If TimTrack did not return a valid result, residuals are NaN even if detached succeeds. External residuals may be NaN due to configured LOO sampling/eligibility or invalid hidden-plane refit. Both ordinary and external residuals use Cartesian X/Y in mm and T in ns: tim_res_{x,y,t}_{p} and tim_ext_res_{x,y,t}_{p}, p=1..4. Compute r_x directly as measured X minus the predicted X (no intermediate conversion to Tdif); r_y and r_t likewise use measured minus predicted values. For ordinary residuals use the configured diagonal weights: (r_x/sigma_x)² + (r_y/sigma_y)² + (r_t/sigma_t)². The existing time model retains t_pred=t0+half_lenx_ss+s*sqrt(1+xp²+yp²)*z. The fitter uses TimTrack parameters, not the combined track parameters, for these residuals. The compact path never writes strip-time residual aliases. Historical APIs/consumers still use their original names and units through explicit conversion at the historical boundary only. This generalizes the residual interface, not the strip-specific timing model or four-plane geometry. Sum only actual finite complete TimTrack fit support; do not use leave-one-out residuals or assume NaN means zero. NDF=3N−npar, npar=6 variable speed or 5 fixed speed; no reduced chi2 for NDF≤0. Stored TimTrack residuals are not residuals of the combined track; a later combined-track study can calculate residuals directly from measured X,Y,Z,Tsum and the resulting parameters. Existing model time intercept convention includes strip propagation offset, so use the established timing equation. Compact batch path skips redundant private charge/chi2/topology writebacks and fit disagreement/residual averaging; historical reference-only functions retained for tests. Numerical kernels and acceptance rules unchanged.

## Exact ordered default schema for each Parquet

### Task 0 (75 columns)

```text
event_id
datetime
acquisition_type
param_hash
p1_s1_ef_q
p1_s1_ef_t
p1_s2_ef_q
p1_s2_ef_t
p1_s3_ef_q
p1_s3_ef_t
p1_s4_ef_q
p1_s4_ef_t
p1_s1_eb_q
p1_s1_eb_t
p1_s2_eb_q
p1_s2_eb_t
p1_s3_eb_q
p1_s3_eb_t
p1_s4_eb_q
p1_s4_eb_t
p2_s1_ef_q
p2_s1_ef_t
p2_s2_ef_q
p2_s2_ef_t
p2_s3_ef_q
p2_s3_ef_t
p2_s4_ef_q
p2_s4_ef_t
p2_s1_eb_q
p2_s1_eb_t
p2_s2_eb_q
p2_s2_eb_t
p2_s3_eb_q
p2_s3_eb_t
p2_s4_eb_q
p2_s4_eb_t
p3_s1_ef_q
p3_s1_ef_t
p3_s2_ef_q
p3_s2_ef_t
p3_s3_ef_q
p3_s3_ef_t
p3_s4_ef_q
p3_s4_ef_t
p3_s1_eb_q
p3_s1_eb_t
p3_s2_eb_q
p3_s2_eb_t
p3_s3_eb_q
p3_s3_eb_t
p3_s4_eb_q
p3_s4_eb_t
p4_s1_ef_q
p4_s1_ef_t
p4_s2_ef_q
p4_s2_ef_t
p4_s3_ef_q
p4_s3_ef_t
p4_s4_ef_q
p4_s4_ef_t
p4_s1_eb_q
p4_s1_eb_t
p4_s2_eb_q
p4_s2_eb_t
p4_s3_eb_q
p4_s3_eb_t
p4_s4_eb_q
p4_s4_eb_t
activity_64bit_pre
activity_64bit_filter
activity_64bit_pos
activity_64bit_pre_to_32bit
activity_64bit_pre_to_16bit
activity_64bit_pre_to_4bit
activity_64bit_pre_to_1bit
```

NEXT (69): event_id, datetime, acquisition_type, param_hash, p1_s1_ef_q, p1_s1_ef_t, p1_s2_ef_q, p1_s2_ef_t, p1_s3_ef_q, p1_s3_ef_t, p1_s4_ef_q, p1_s4_ef_t, p1_s1_eb_q, p1_s1_eb_t, p1_s2_eb_q, p1_s2_eb_t, p1_s3_eb_q, p1_s3_eb_t, p1_s4_eb_q, p1_s4_eb_t, p2_s1_ef_q, p2_s1_ef_t, p2_s2_ef_q, p2_s2_ef_t, p2_s3_ef_q, p2_s3_ef_t, p2_s4_ef_q, p2_s4_ef_t, p2_s1_eb_q, p2_s1_eb_t, p2_s2_eb_q, p2_s2_eb_t, p2_s3_eb_q, p2_s3_eb_t, p2_s4_eb_q, p2_s4_eb_t, p3_s1_ef_q, p3_s1_ef_t, p3_s2_ef_q, p3_s2_ef_t, p3_s3_ef_q, p3_s3_ef_t, p3_s4_ef_q, p3_s4_ef_t, p3_s1_eb_q, p3_s1_eb_t, p3_s2_eb_q, p3_s2_eb_t, p3_s3_eb_q, p3_s3_eb_t, p3_s4_eb_q, p3_s4_eb_t, p4_s1_ef_q, p4_s1_ef_t, p4_s2_ef_q, p4_s2_ef_t, p4_s3_ef_q, p4_s3_ef_t, p4_s4_ef_q, p4_s4_ef_t, p4_s1_eb_q, p4_s1_eb_t, p4_s2_eb_q, p4_s2_eb_t, p4_s3_eb_q, p4_s3_eb_t, p4_s4_eb_q, p4_s4_eb_t, activity_64bit_pos.

SCIENCE (6): activity_64bit_pre, activity_64bit_filter, activity_64bit_pre_to_32bit, activity_64bit_pre_to_16bit, activity_64bit_pre_to_4bit, activity_64bit_pre_to_1bit.

PREVIOUS (0, optional): none.

ANCILLARY (0, optional): none.

### Task 1 (81 columns)

```text
event_id
datetime
acquisition_type
param_hash
p1_s1_ef_q
p1_s1_ef_t
p1_s2_ef_q
p1_s2_ef_t
p1_s3_ef_q
p1_s3_ef_t
p1_s4_ef_q
p1_s4_ef_t
p1_s1_eb_q
p1_s1_eb_t
p1_s2_eb_q
p1_s2_eb_t
p1_s3_eb_q
p1_s3_eb_t
p1_s4_eb_q
p1_s4_eb_t
p2_s1_ef_q
p2_s1_ef_t
p2_s2_ef_q
p2_s2_ef_t
p2_s3_ef_q
p2_s3_ef_t
p2_s4_ef_q
p2_s4_ef_t
p2_s1_eb_q
p2_s1_eb_t
p2_s2_eb_q
p2_s2_eb_t
p2_s3_eb_q
p2_s3_eb_t
p2_s4_eb_q
p2_s4_eb_t
p3_s1_ef_q
p3_s1_ef_t
p3_s2_ef_q
p3_s2_ef_t
p3_s3_ef_q
p3_s3_ef_t
p3_s4_ef_q
p3_s4_ef_t
p3_s1_eb_q
p3_s1_eb_t
p3_s2_eb_q
p3_s2_eb_t
p3_s3_eb_q
p3_s3_eb_t
p3_s4_eb_q
p3_s4_eb_t
p4_s1_ef_q
p4_s1_ef_t
p4_s2_ef_q
p4_s2_ef_t
p4_s3_ef_q
p4_s3_ef_t
p4_s4_ef_q
p4_s4_ef_t
p4_s1_eb_q
p4_s1_eb_t
p4_s2_eb_q
p4_s2_eb_t
p4_s3_eb_q
p4_s3_eb_t
p4_s4_eb_q
p4_s4_eb_t
activity_64bit_pre
activity_64bit_filter
activity_64bit_pos
activity_64bit_pre_to_32bit
activity_64bit_pre_to_16bit
activity_64bit_pre_to_4bit
activity_64bit_pre_to_1bit
activity_32bit_pre
activity_32bit_filter
activity_32bit_pos
activity_32bit_pre_to_16bit
activity_32bit_pre_to_4bit
activity_32bit_pre_to_1bit
```

NEXT (69): event_id, datetime, acquisition_type, param_hash, p1_s1_ef_q, p1_s1_ef_t, p1_s2_ef_q, p1_s2_ef_t, p1_s3_ef_q, p1_s3_ef_t, p1_s4_ef_q, p1_s4_ef_t, p1_s1_eb_q, p1_s1_eb_t, p1_s2_eb_q, p1_s2_eb_t, p1_s3_eb_q, p1_s3_eb_t, p1_s4_eb_q, p1_s4_eb_t, p2_s1_ef_q, p2_s1_ef_t, p2_s2_ef_q, p2_s2_ef_t, p2_s3_ef_q, p2_s3_ef_t, p2_s4_ef_q, p2_s4_ef_t, p2_s1_eb_q, p2_s1_eb_t, p2_s2_eb_q, p2_s2_eb_t, p2_s3_eb_q, p2_s3_eb_t, p2_s4_eb_q, p2_s4_eb_t, p3_s1_ef_q, p3_s1_ef_t, p3_s2_ef_q, p3_s2_ef_t, p3_s3_ef_q, p3_s3_ef_t, p3_s4_ef_q, p3_s4_ef_t, p3_s1_eb_q, p3_s1_eb_t, p3_s2_eb_q, p3_s2_eb_t, p3_s3_eb_q, p3_s3_eb_t, p3_s4_eb_q, p3_s4_eb_t, p4_s1_ef_q, p4_s1_ef_t, p4_s2_ef_q, p4_s2_ef_t, p4_s3_ef_q, p4_s3_ef_t, p4_s4_ef_q, p4_s4_ef_t, p4_s1_eb_q, p4_s1_eb_t, p4_s2_eb_q, p4_s2_eb_t, p4_s3_eb_q, p4_s3_eb_t, p4_s4_eb_q, p4_s4_eb_t, activity_32bit_pos.

SCIENCE (12): activity_64bit_pre, activity_64bit_filter, activity_64bit_pos, activity_64bit_pre_to_32bit, activity_64bit_pre_to_16bit, activity_64bit_pre_to_4bit, activity_64bit_pre_to_1bit, activity_32bit_pre, activity_32bit_filter, activity_32bit_pre_to_16bit, activity_32bit_pre_to_4bit, activity_32bit_pre_to_1bit.

PREVIOUS (0, optional): none.

ANCILLARY (0, optional): none.

### Task 2 (90 columns)

```text
event_id
datetime
acquisition_type
param_hash
activity_64bit_pre
activity_64bit_filter
activity_64bit_pos
activity_64bit_pre_to_32bit
activity_64bit_pre_to_16bit
activity_64bit_pre_to_4bit
activity_64bit_pre_to_1bit
activity_32bit_pre
activity_32bit_filter
activity_32bit_pos
activity_32bit_pre_to_16bit
activity_32bit_pre_to_4bit
activity_32bit_pre_to_1bit
activity_16bit_pre
activity_16bit_filter
activity_16bit_pos
activity_16bit_pre_to_4bit
activity_16bit_pre_to_1bit
z1
z2
z3
z4
p1_s1_qsum_cal
p1_s1_qdif_cal
p1_s1_tsum_cal
p1_s1_tdif_cal
p1_s2_qsum_cal
p1_s2_qdif_cal
p1_s2_tsum_cal
p1_s2_tdif_cal
p1_s3_qsum_cal
p1_s3_qdif_cal
p1_s3_tsum_cal
p1_s3_tdif_cal
p1_s4_qsum_cal
p1_s4_qdif_cal
p1_s4_tsum_cal
p1_s4_tdif_cal
p2_s1_qsum_cal
p2_s1_qdif_cal
p2_s1_tsum_cal
p2_s1_tdif_cal
p2_s2_qsum_cal
p2_s2_qdif_cal
p2_s2_tsum_cal
p2_s2_tdif_cal
p2_s3_qsum_cal
p2_s3_qdif_cal
p2_s3_tsum_cal
p2_s3_tdif_cal
p2_s4_qsum_cal
p2_s4_qdif_cal
p2_s4_tsum_cal
p2_s4_tdif_cal
p3_s1_qsum_cal
p3_s1_qdif_cal
p3_s1_tsum_cal
p3_s1_tdif_cal
p3_s2_qsum_cal
p3_s2_qdif_cal
p3_s2_tsum_cal
p3_s2_tdif_cal
p3_s3_qsum_cal
p3_s3_qdif_cal
p3_s3_tsum_cal
p3_s3_tdif_cal
p3_s4_qsum_cal
p3_s4_qdif_cal
p3_s4_tsum_cal
p3_s4_tdif_cal
p4_s1_qsum_cal
p4_s1_qdif_cal
p4_s1_tsum_cal
p4_s1_tdif_cal
p4_s2_qsum_cal
p4_s2_qdif_cal
p4_s2_tsum_cal
p4_s2_tdif_cal
p4_s3_qsum_cal
p4_s3_qdif_cal
p4_s3_tsum_cal
p4_s3_tdif_cal
p4_s4_qsum_cal
p4_s4_qdif_cal
p4_s4_tsum_cal
p4_s4_tdif_cal
```

NEXT (73): event_id, datetime, acquisition_type, param_hash, z1, z2, z3, z4, p1_s1_qsum_cal, p1_s1_qdif_cal, p1_s1_tsum_cal, p1_s1_tdif_cal, p1_s2_qsum_cal, p1_s2_qdif_cal, p1_s2_tsum_cal, p1_s2_tdif_cal, p1_s3_qsum_cal, p1_s3_qdif_cal, p1_s3_tsum_cal, p1_s3_tdif_cal, p1_s4_qsum_cal, p1_s4_qdif_cal, p1_s4_tsum_cal, p1_s4_tdif_cal, p2_s1_qsum_cal, p2_s1_qdif_cal, p2_s1_tsum_cal, p2_s1_tdif_cal, p2_s2_qsum_cal, p2_s2_qdif_cal, p2_s2_tsum_cal, p2_s2_tdif_cal, p2_s3_qsum_cal, p2_s3_qdif_cal, p2_s3_tsum_cal, p2_s3_tdif_cal, p2_s4_qsum_cal, p2_s4_qdif_cal, p2_s4_tsum_cal, p2_s4_tdif_cal, p3_s1_qsum_cal, p3_s1_qdif_cal, p3_s1_tsum_cal, p3_s1_tdif_cal, p3_s2_qsum_cal, p3_s2_qdif_cal, p3_s2_tsum_cal, p3_s2_tdif_cal, p3_s3_qsum_cal, p3_s3_qdif_cal, p3_s3_tsum_cal, p3_s3_tdif_cal, p3_s4_qsum_cal, p3_s4_qdif_cal, p3_s4_tsum_cal, p3_s4_tdif_cal, p4_s1_qsum_cal, p4_s1_qdif_cal, p4_s1_tsum_cal, p4_s1_tdif_cal, p4_s2_qsum_cal, p4_s2_qdif_cal, p4_s2_tsum_cal, p4_s2_tdif_cal, p4_s3_qsum_cal, p4_s3_qdif_cal, p4_s3_tsum_cal, p4_s3_tdif_cal, p4_s4_qsum_cal, p4_s4_qdif_cal, p4_s4_tsum_cal, p4_s4_tdif_cal, activity_16bit_pos.

SCIENCE (17): activity_64bit_pre, activity_64bit_filter, activity_64bit_pos, activity_64bit_pre_to_32bit, activity_64bit_pre_to_16bit, activity_64bit_pre_to_4bit, activity_64bit_pre_to_1bit, activity_32bit_pre, activity_32bit_filter, activity_32bit_pos, activity_32bit_pre_to_16bit, activity_32bit_pre_to_4bit, activity_32bit_pre_to_1bit, activity_16bit_pre, activity_16bit_filter, activity_16bit_pre_to_4bit, activity_16bit_pre_to_1bit.

PREVIOUS (64, optional): 64 raw endpoint measurements (exact Task0 measurement family)..

ANCILLARY (0, optional): none.

### Task 3 (46 columns)

```text
event_id
datetime
acquisition_type
param_hash
activity_64bit_pre
activity_64bit_filter
activity_64bit_pos
activity_64bit_pre_to_32bit
activity_64bit_pre_to_16bit
activity_64bit_pre_to_4bit
activity_64bit_pre_to_1bit
activity_32bit_pre
activity_32bit_filter
activity_32bit_pos
activity_32bit_pre_to_16bit
activity_32bit_pre_to_4bit
activity_32bit_pre_to_1bit
activity_16bit_pre
activity_16bit_filter
activity_16bit_pos
activity_16bit_pre_to_4bit
activity_16bit_pre_to_1bit
z1
z2
z3
z4
activity_4bit_pre
activity_4bit_filter
activity_4bit_pos
activity_4bit_pre_to_1bit
p1_qsum
p1_tsum
p1_xpos
p1_ypos
p2_qsum
p2_tsum
p2_xpos
p2_ypos
p3_qsum
p3_tsum
p3_xpos
p3_ypos
p4_qsum
p4_tsum
p4_xpos
p4_ypos
```

NEXT (25): event_id, datetime, acquisition_type, param_hash, z1, z2, z3, z4, p1_qsum, p1_tsum, p1_xpos, p1_ypos, p2_qsum, p2_tsum, p2_xpos, p2_ypos, p3_qsum, p3_tsum, p3_xpos, p3_ypos, p4_qsum, p4_tsum, p4_xpos, p4_ypos, activity_4bit_pos.

SCIENCE (21): activity_64bit_pre, activity_64bit_filter, activity_64bit_pos, activity_64bit_pre_to_32bit, activity_64bit_pre_to_16bit, activity_64bit_pre_to_4bit, activity_64bit_pre_to_1bit, activity_32bit_pre, activity_32bit_filter, activity_32bit_pos, activity_32bit_pre_to_16bit, activity_32bit_pre_to_4bit, activity_32bit_pre_to_1bit, activity_16bit_pre, activity_16bit_filter, activity_16bit_pos, activity_16bit_pre_to_4bit, activity_16bit_pre_to_1bit, activity_4bit_pre, activity_4bit_filter, activity_4bit_pre_to_1bit.

PREVIOUS (128, optional): 64 raw endpoint measurements and 64 calibrated strip magnitudes (exact Task0 and Task2 families)..

ANCILLARY (0, optional): none.

### Task 4 (83 columns)

```text
event_id
datetime
acquisition_type
param_hash
activity_64bit_pre
activity_64bit_filter
activity_64bit_pos
activity_64bit_pre_to_32bit
activity_64bit_pre_to_16bit
activity_64bit_pre_to_4bit
activity_64bit_pre_to_1bit
activity_32bit_pre
activity_32bit_filter
activity_32bit_pos
activity_32bit_pre_to_16bit
activity_32bit_pre_to_4bit
activity_32bit_pre_to_1bit
activity_16bit_pre
activity_16bit_filter
activity_16bit_pos
activity_16bit_pre_to_4bit
activity_16bit_pre_to_1bit
z1
z2
z3
z4
activity_4bit_pre
activity_4bit_filter
activity_4bit_pos
activity_4bit_pre_to_1bit
p1_qsum
p1_tsum
p1_xpos
p1_ypos
p2_qsum
p2_tsum
p2_xpos
p2_ypos
p3_qsum
p3_tsum
p3_xpos
p3_ypos
p4_qsum
p4_tsum
p4_xpos
p4_ypos
activity_1bit_pre
activity_1bit_filter
activity_1bit_pos
track_fit_eligible
track_fit_attempted
track_fit_successful
track_fit_accepted
x0
y0
t0
s
xp
yp
tim_res_x_1
tim_res_x_2
tim_res_x_3
tim_res_x_4
tim_res_y_1
tim_res_y_2
tim_res_y_3
tim_res_y_4
tim_res_t_1
tim_res_t_2
tim_res_t_3
tim_res_t_4
tim_ext_res_x_1
tim_ext_res_x_2
tim_ext_res_x_3
tim_ext_res_x_4
tim_ext_res_y_1
tim_ext_res_y_2
tim_ext_res_y_3
tim_ext_res_y_4
tim_ext_res_t_1
tim_ext_res_t_2
tim_ext_res_t_3
tim_ext_res_t_4
```

NEXT (34): event_id, datetime, acquisition_type, param_hash, z1, z2, z3, z4, p1_qsum, p1_tsum, p1_xpos, p1_ypos, p2_qsum, p2_tsum, p2_xpos, p2_ypos, p3_qsum, p3_tsum, p3_xpos, p3_ypos, p4_qsum, p4_tsum, p4_xpos, p4_ypos, x0, y0, t0, s, xp, yp, track_fit_accepted, activity_1bit_pos, activity_16bit_pos, activity_4bit_pos.

SCIENCE (49): activity_64bit_pre, activity_64bit_filter, activity_64bit_pos, activity_64bit_pre_to_32bit, activity_64bit_pre_to_16bit, activity_64bit_pre_to_4bit, activity_64bit_pre_to_1bit, activity_32bit_pre, activity_32bit_filter, activity_32bit_pos, activity_32bit_pre_to_16bit, activity_32bit_pre_to_4bit, activity_32bit_pre_to_1bit, activity_16bit_pre, activity_16bit_filter, activity_16bit_pre_to_4bit, activity_16bit_pre_to_1bit, activity_4bit_pre, activity_4bit_filter, activity_4bit_pre_to_1bit, activity_1bit_pre, activity_1bit_filter, track_fit_eligible, track_fit_attempted, track_fit_successful, tim_res_x_1, tim_res_x_2, tim_res_x_3, tim_res_x_4, tim_res_y_1, tim_res_y_2, tim_res_y_3, tim_res_y_4, tim_res_t_1, tim_res_t_2, tim_res_t_3, tim_res_t_4, tim_ext_res_x_1, tim_ext_res_x_2, tim_ext_res_x_3, tim_ext_res_x_4, tim_ext_res_y_1, tim_ext_res_y_2, tim_ext_res_y_3, tim_ext_res_y_4, tim_ext_res_t_1, tim_ext_res_t_2, tim_ext_res_t_3, tim_ext_res_t_4.

PREVIOUS (128, optional): 64 raw endpoint measurements and 64 calibrated strip magnitudes (exact Task0 and Task2 families)..

ANCILLARY (3, optional): timtrack_iterations, timtrack_conv_distance, timtrack_converged.

## Downstream and production boundary

Current Task5 script/gates request former error/angle/strip columns and historical geometry/metadata. Compact reader must fail explicitly with a migration requirement rather than fabricate missing fields or route to legacy fallback. Existing historical 276-column validators remain separate. Task5+ migration is a production blocker and outside this bounded Step1 validation. Required next: derive angles and total accepted plane charge from compact rows, use four-bit notation, use the actual plane/Z columns, audit configured gates and scientific consumers of removed fields, move collective exposure studies beyond Step1. No actual output or performance claims until J005 real replay. No production installation or main merge authorized.
