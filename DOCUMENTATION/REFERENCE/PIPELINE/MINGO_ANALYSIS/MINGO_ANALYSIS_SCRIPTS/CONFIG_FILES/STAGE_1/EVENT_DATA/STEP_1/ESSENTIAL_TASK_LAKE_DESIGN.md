# Task-partitioned Step 1 scientific Parquet lake (J-006)

> R-001 durability update: guide now fsyncs the new DAT claim, new regular products and calibration/status files, working/metadata/archival directories and lake link directories before removing the durable publication guard; final working-directory fsync follows guard removal. This is a local Linux filesystem durability barrier, not a transactional group publication or verified power-loss guarantee. Only new group files are synchronized; no historical content reads. R001 tests/parity pending. Earlier statements about lack of explicit synchronization describe J006 historical baseline.

User-approved final schema, 2026-12-09. Supersedes the detached earlier proposal af5c921 and review publication commit 4801bdb. Code candidate is based on J005 evidence at 341ae8a, with no numerical estimator, configuration or acceptance changes. Real replay pending J006.

## File lifecycle and ownership

Station scratch guide root/lake/PARQUET_LAKE/TASK_0..4. Task0 raw, selftrigger_raw and auxiliary separately named; Task1 cleaned, Task2 calibrated, Task3 listed, Task4 fitted and TASK_4/SCIENCE/fitted_science_<acq>.parquet. Direct Task4 writes the companion and primary as siblings in the fresh task4 output directory. Working products feed the next task. After all group tasks complete, preflight every destination and source, require same filesystem, keep working/.publishing guard, rename all acquisitions to completed, hard-link eight products per member without overwrite (primary fitted last), remove guard only after success. No second Parquet write to archive, no content reads to publish, no routine metadata reads; explicit calibration reuse is the only allowed calibration JSON input. New v3 scratch marker, no migration of v2 roots. Inventory uses names and samefile inode identity, O(number of archived acquisitions); does not detect in-place byte modifications and is not an atomic transaction or power-loss durability guarantee. Immutable usage required; explicit review after interruption. Production layout/deployment and Task5 migration are not authorized.

## Activity

Three packed local masks per primary: activity_<width>bit_pre/filter/pos for widths 64,32,16,4,1. No inherited or forward-projection fields in any retention mode. PRE&FILTER=POS; successor PRE=projection of predecessor POS, Q AND T, F AND B, strip OR, plane OR. Existing numerical projection operations remain available in memory; reconstruct all ten former forward fields from the owner's PRE using raw_activation.activity_patterns(...,include_occupancy=False). Distinguish inclusive OR occupancy from mixed reconstruction projections. Writer validates predecessor transition before dropping predecessor POS; reader validates local relation. Explicit cross-product audit aligns acquisition-local event IDs; no inferred topology from residuals or charge. Task4 detector POS is not track acceptance.

## Schema

Identity (4): event_id, datetime, acquisition_type, param_hash. Raw (64): p{p}_s{s}_e{f,b}_{q,t}, p,s=1..4. Calibrated (64): p{p}_s{s}_{qsum,qdif,tsum,tdif}_cal. Z (4): p{p}_zpos, float64 mm normalized to first plane 0. Measured planes (20): p{p}_{qsum,tsum,xpos,ypos,zpos}. Track (6): x0,y0,t0,s,xp,yp. Additional fit fields: track_fit_accepted (bool), track_chi2, track_ndf (float64, integer-valued NDF when defined). Primary core includes identity, task magnitudes, local POS, and Task4 fit fields. Non-core local PRE/filter. Pre-core optionally carries expired raw/strip magnitudes. Science consists of 24 TimTrack ordinary/external Cartesian residuals tim_res_{x,y,t}_{p},tim_ext_res_{x,y,t}_{p}, X/Y mm, T ns; sidecar also event_id. Ancillary optional timtrack_iterations,timtrack_conv_distance,timtrack_converged in sidecar only. No plane Qdif/Tdif, exposure, aliases, inherited masks or forward projections in any output mode. All rows retained in primary and science; no fabricated residuals for absent/nonconverged TT.

| Task | Core | Non-core | Pre-core optional | Primary default/max | Science default/max |
|---|---:|---:|---:|---:|---:|
| 0 |69|2|0|71/71|0|
| 1 |69|2|0|71/71|0|
| 2 |73|2|64|75/139|0|
| 3 |25|2|128|27/155|0|
| 4 |34|2|128|36/164|25/28|

Exact ordered schema is executable in essential_columns.output_columns and science_columns. keep_previous=false,keep_ancillary=false unchanged. No mandatory science inputs. Identity matching across station, native acquisition basename and event_id; require uniqueness, full event population match and matching ordinary identity fields across primaries. Science uses event_id only within its corresponding acquisition file. Standalone fitted validator checks primary local mask, geometry, accepted-track finiteness and quality. Supply listed and science explicitly for aligned plane support checks; absence of companion limits what can be verified. No legacy fallback for malformed compact inputs.

## Final-track quality

For accepted plane set A and published (x0,y0,t0,s,xp,yp), Xpred=x0+xp*z, Ypred=y0+yp*z, Tpred=t0+0.5*lenx*ss+s*z*sqrt(1+xp²+yp²). track_chi2=sum of squared residuals divided by configured sigma_x²,sigma_y²,sigma_t² over A only. Uses signed slowness, current time offset and no strip-speed conversion of spatial residuals. Computed on successful finite fits including those rejected by later track conditions; absent fit NaN in both fields. Nominal track_ndf=3|A|-6 if slowness estimated by any participating detached or free-speed TimTrack fit, else 3|A|-5 for fixed-speed TimTrack-only; two-plane free fits have zero NDF. Do not divide by zero or interpret combined estimate as a calibrated chi-square minimizer or p-value. No quality filter added. Sidecar residuals remain actual TimTrack (not combined and not used for final quality); external residuals are LOO. J005 established method-specific parity but does not validate this new final-track statistic until J006.

## Validation

Use J005 independent and joined products as immutable references. Test exact retained values and recovered forward masks, unchanged event identities/calibration/acceptance, exact sidecar residuals and optional diagnostics, independently evaluate final-track quality and nominal NDF, all eight links, failures and no hidden reads. See root CONTINUATION for bounded execution. Task5 migration remains a separate production blocker; no live changes.
