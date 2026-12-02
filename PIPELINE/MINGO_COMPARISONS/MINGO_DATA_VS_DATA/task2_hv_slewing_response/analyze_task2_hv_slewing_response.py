#!/usr/bin/env python3
"""Compare historical Task 2 fitted charge coordinates/slopes with MINGO01 HV."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

HERE = Path(__file__).resolve().parent
REPO = Path(__file__).resolve().parents[4]
ARCHIVE = Path('/home/mingo/.MINGO_ANALYSIS_STATIONS.preoffload-2026-11-05')
STATION = 'MINGO01'
TASK2_META = ARCHIVE / STATION / 'STAGE_1/EVENT_DATA/STEP_1/TASK_2/METADATA/task_2_metadata_calibration.csv'
HV_META = REPO / 'PIPELINE/MINGO_COMPARISONS/MINGO_DATA_VS_DATA/task3_efficiency_charge_fwhm/hv_environment_logs_aug_to_latest.csv'

header = pd.read_csv(TASK2_META, nrows=0).columns
usecols = ['filename_base', 'execution_timestamp']
for plane in range(1, 5):
    for strip in range(1, 5):
        prefix = f'P{plane}_s{strip}_T_slew_'
        for field in ('coeffs__0', 'basis_means__0', 'domain__0', 'domain__1', 'coordinate'):
            name = prefix + field
            if name in header:
                usecols.append(name)
meta = pd.read_csv(TASK2_META, usecols=usecols, low_memory=False)
meta['date'] = pd.to_datetime(meta['filename_base'].str[4:9], format='%y%j', errors='coerce').dt.floor('D')
byfit = meta.groupby('execution_timestamp', sort=False)
execs = byfit.first().reset_index()
execs['date'] = pd.to_datetime(execs['filename_base'].str[4:9], format='%y%j', errors='coerce').dt.floor('D')
for plane in range(1, 5):
    for strip in range(1, 5):
        col = f'P{plane}_s{strip}'
        for field, suffix in [('T_slew_coeffs__0', 'slope'), ('T_slew_basis_means__0', 'xmean'),
                              ('T_slew_domain__0', 'xmin'), ('T_slew_domain__1', 'xmax')]:
            name = f'{col}_{field}'
            execs[f'{col}_{suffix}'] = byfit[name].first().to_numpy()
    cols = [f'P{plane}_s{s}_' for s in range(1, 5)]
    for suffix in ('slope', 'xmean', 'xmin', 'xmax'):
        execs[f'P{plane}_{suffix}'] = execs[[c + suffix for c in cols]].median(axis=1)

# Daily medians prevent execution snapshots that repeat the same fit from dominating.
value_cols = ([f'P{p}_s{s}_{v}' for p in range(1,5) for s in range(1,5) for v in ('slope','xmean','xmin','xmax')]
             + [f'P{p}_{v}' for p in range(1,5) for v in ('slope','xmean','xmin','xmax')])
daily = execs.groupby('date')[value_cols].median()

# CAEN channel map from station_automation_scripts/hv_analysis/caen_bars_monitor.sh.
hv = pd.read_csv(HV_META, usecols=['Time'] + [f'caen_vmon_ch{i}_v' for i in range(8)], low_memory=False)
hv['date'] = pd.to_datetime(hv['Time'], errors='coerce').dt.floor('D')
for plane in range(1, 5):
    hv[f'P{plane}_hv_kv'] = hv[[f'caen_vmon_ch{plane-1}_v', f'caen_vmon_ch{plane+3}_v']].mean(axis=1) / 1000.0
hv_daily = hv.groupby('date')[[f'P{p}_hv_kv' for p in range(1,5)]].median()
joined = daily.join(hv_daily, how='inner')
joined.to_csv(HERE / 'task2_slewing_hv_daily_mingo01.csv')

colors = ['#2864a5', '#df4b37', '#2e8b57', '#7b4ab5']
fig, axes = plt.subplots(4, 2, figsize=(15, 12), sharex='col')
for plane in range(1, 5):
    ax = axes[plane-1, 0]
    for strip, color in enumerate(colors, 1):
        ax.plot(execs['date'], execs[f'P{plane}_s{strip}_xmean'], '.', ms=2, alpha=.22, color=color)
    ax.plot(joined.index, joined[f'P{plane}_xmean'], color='black', lw=1.3, label='daily median charge coordinate')
    ax.set_ylabel('mean signed-log Qsum')
    ax2 = ax.twinx()
    ax2.plot(joined.index, joined[f'P{plane}_hv_kv'], color='#888888', lw=1.0, alpha=.65, label='measured HV')
    ax2.set_ylabel('HV (kV)')
    ax.grid(alpha=.2)
    ax.set_title(f'Plane {plane}: event charge coordinate and own-plane HV')
    ax = axes[plane-1, 1]
    for strip, color in enumerate(colors, 1):
        ax.plot(execs['date'], execs[f'P{plane}_s{strip}_slope'], '.', ms=2, alpha=.30, color=color, label=f'strip {strip}' if plane == 1 else None)
    ax.plot(joined.index, joined[f'P{plane}_slope'], color='black', lw=1.3, label='daily median')
    ax.set_ylabel('slope (ns / signed-log Q)')
    ax.grid(alpha=.2)
    ax.set_title(f'Plane {plane}: per-strip fitted linear slewing slopes')
    if plane == 1:
        ax.legend(ncol=5, fontsize=8)
axes[-1,0].set_xlabel('Acquisition date')
axes[-1,1].set_xlabel('Acquisition date')
fig.suptitle('MINGO01 Task 2: historical event-charge coverage and slewing fits\nCharge coverage uses the saved per-channel mean in the fitted charge coordinate, not Q_sum pedestal metadata', y=1.01)
fig.tight_layout()
fig.savefig(HERE / 'historical_charge_hv_slewing_mingo01.png', dpi=190, bbox_inches='tight')
plt.close(fig)

scan = joined.loc['2026-10-15':'2026-11-05'].dropna(subset=['P2_hv_kv'])
fig, axes = plt.subplots(4, 2, figsize=(13, 12), sharex=True)
for plane in range(1, 5):
    ax = axes[plane-1, 0]
    sc = ax.scatter(scan.P2_hv_kv, scan[f'P{plane}_xmean'], c=np.arange(len(scan)), cmap='viridis', s=38, edgecolor='white', linewidth=.3)
    ax.set_ylabel(f'P{plane} mean fitted charge coordinate')
    ax.grid(alpha=.25)
    if plane == 1: ax.set_title('Event charge coverage vs scanned P2 HV')
    ax = axes[plane-1, 1]
    ax.plot(scan.P2_hv_kv, scan[f'P{plane}_slope'], '-', color='0.45', lw=.9, alpha=.6)
    ax.scatter(scan.P2_hv_kv, scan[f'P{plane}_slope'], c=np.arange(len(scan)), cmap='viridis', s=38, edgecolor='white', linewidth=.3)
    ax.set_ylabel(f'P{plane} median slope\n(ns / signed-log Q)')
    ax.grid(alpha=.25)
    if plane == 1: ax.set_title('Fitted slewing slope vs scanned P2 HV')
for ax in axes[-1,:]: ax.set_xlabel('P2 measured HV (kV; mean CAEN CH1 and CH5)')
fig.suptitle('MINGO01 P2 HV scan: event-charge coverage and shared-fit slewing response\nPoint color advances with date; slopes on every plane can respond to the changed event sample', y=.995)
fig.subplots_adjust(left=.10, right=.89, bottom=.07, top=.92, wspace=.28, hspace=.28)
cax=fig.add_axes([.92,.16,.015,.68]); cb=fig.colorbar(sc, cax=cax); cb.set_label('Day order: Oct 15 → Nov 5')
fig.savefig(HERE / 'p2_hv_scan_charge_slewing_response_mingo01.png', dpi=200, bbox_inches='tight')
plt.close(fig)

print(f'Unique fit snapshots: {len(execs)}; daily Task2/HV overlap days: {len(joined)}')
for plane in range(1,5):
    print(f'P{plane}: charge-coordinate mean {joined[f"P{plane}_xmean"].min():.3f}..{joined[f"P{plane}_xmean"].max():.3f}; '
          f'slope {joined[f"P{plane}_slope"].min():.3f}..{joined[f"P{plane}_slope"].max():.3f}; '
          f'slope vs coordinate r={joined[f"P{plane}_slope"].corr(joined[f"P{plane}_xmean"]):.3f}')
print(f'Wrote figures and CSV under {HERE}')

# Read the archived triggerless Task 2 event outputs one file at a time. This
# recovers the actual charge response without loading the 2.2 GB archive at once.
import pyarrow.parquet as pq
EVENTS = ARCHIVE / STATION / 'STAGE_1/EVENT_DATA/STEP_1/TASK_2_SELFTRIGGER/OUTPUT_FILES'
fit_cols = ['filename_base', 'execution_timestamp'] + [
    f'P{p}_s{s}_T_slew_{field}' for p in range(1,5) for s in range(1,5)
    for field in ('coeffs__0', 'basis_means__0', 'domain__0', 'domain__1')
]
fit_history = pd.read_csv(TASK2_META, usecols=fit_cols, low_memory=False)
fit_history['exec_time'] = pd.to_datetime(fit_history.execution_timestamp, format='%Y-%m-%d_%H.%M.%S', errors='coerce')
fit_history = fit_history.dropna(subset=['exec_time'])
fits_by_file = {name: part for name, part in fit_history.groupby('filename_base', sort=False)}
event_hv = hv.sort_values('Time').reset_index(drop=True)
hv_times = event_hv['Time'].to_numpy(dtype='datetime64[ns]')
charge_cols = ['datetime'] + [
    f'p{p}_s{s}_{column}' for p in range(1,5) for s in range(1,5)
    for column in ('qsum', 'qsum_cal')
]
event_rows = []
for file_index, parquet_path in enumerate(sorted(EVENTS.glob('selftrigger_calibrated_*.parquet')), 1):
    frame = pq.read_table(parquet_path, columns=charge_cols).to_pandas()
    event_times = pd.to_datetime(frame['datetime'], errors='coerce').dropna()
    if event_times.empty:
        continue
    event_time = event_times.median()
    row = {'filename': parquet_path.stem.removeprefix('selftrigger_calibrated_'), 'event_time': event_time, 'event_count': len(frame)}
    hv_position = int(np.searchsorted(hv_times, np.datetime64(event_time)))
    hv_candidates = [j for j in (hv_position-1, hv_position) if 0 <= j < len(hv_times)]
    hv_index = min(hv_candidates, key=lambda j: abs(hv_times[j] - np.datetime64(event_time)))
    hv_delta = abs((hv_times[hv_index] - np.datetime64(event_time)).astype('timedelta64[s]').astype(int))
    row['hv_match_minutes'] = hv_delta / 60.0
    for p in range(1,5):
        row[f'hv_p{p}_kv'] = event_hv[f'P{p}_hv_kv'].iloc[hv_index] if hv_delta <= 600 else np.nan
        raw_values, cal_values = [], []
        for s in range(1,5):
            raw = pd.to_numeric(frame[f'p{p}_s{s}_qsum'], errors='coerce').to_numpy(float)
            cal = pd.to_numeric(frame[f'p{p}_s{s}_qsum_cal'], errors='coerce').to_numpy(float)
            hit = np.isfinite(raw) & np.isfinite(cal) & (raw != 0)
            raw_values.extend(raw[hit])
            cal_values.extend(cal[hit & (cal > 0)])
        raw_values = np.asarray(raw_values, dtype=float)
        cal_values = np.asarray(cal_values, dtype=float)
        row[f'p{p}_hits'] = len(raw_values)
        row[f'p{p}_qsum_raw_mean_hit'] = float(np.mean(raw_values)) if len(raw_values) else np.nan
        row[f'p{p}_qsum_cal_mean_positive'] = float(np.mean(cal_values)) if len(cal_values) else np.nan
        row[f'p{p}_qsum_cal_median_positive'] = float(np.median(cal_values)) if len(cal_values) else np.nan
        row[f'p{p}_qsum_cal_p10_positive'] = float(np.quantile(cal_values, .10)) if len(cal_values) else np.nan
        row[f'p{p}_qsum_cal_p90_positive'] = float(np.quantile(cal_values, .90)) if len(cal_values) else np.nan
    file_fits = fits_by_file.get(row['filename'])
    row['fit_match_hours'] = np.nan
    if file_fits is not None:
        distances = (file_fits['exec_time'] - event_time).abs()
        fit_row = file_fits.loc[distances.idxmin()]
        lag_hours = (fit_row['exec_time'] - event_time).total_seconds() / 3600.0
        if abs(lag_hours) <= 24 * 7:
            row['fit_match_hours'] = lag_hours
            for p in range(1,5):
                vals = [fit_row.get(f'P{p}_s{s}_T_slew_coeffs__0', np.nan) for s in range(1,5)]
                row[f'p{p}_slew_slope'] = pd.to_numeric(pd.Series(vals), errors='coerce').median()
    event_rows.append(row)
    if file_index % 100 == 0:
        print(f'Event charge files streamed: {file_index}', flush=True)

by_file = pd.DataFrame(event_rows)
by_file.to_csv(HERE / 'task2_event_charge_slewing_hv_by_file_mingo01.csv', index=False)
print(f'Event files processed={len(by_file)}; valid HV matches={by_file.hv_p1_kv.notna().sum()}; '
      f'nearest contemporaneous fit matches={by_file.fit_match_hours.notna().sum()}')

# Historical event charge and fitted slope time series.
by_file['event_day'] = pd.to_datetime(by_file.event_time).dt.floor('D')
fig3, axes3 = plt.subplots(4, 2, figsize=(15, 12), sharex='col')
for p in range(1,5):
    ax = axes3[p-1,0]
    ax.scatter(by_file.event_time, by_file[f'p{p}_qsum_cal_median_positive'], s=5, alpha=.35, color=colors[p-1], label='event-level positive Qsum_cal median')
    dmed = by_file.groupby('event_day')[f'p{p}_qsum_cal_median_positive'].median().dropna()
    ax.plot(dmed.index, dmed.values, color='black', lw=1.1, label='daily median')
    ax.set_ylabel('positive hit Qsum_cal'); ax.grid(alpha=.2)
    ax2=ax.twinx(); hvmed=by_file.groupby('event_day')[f'hv_p{p}_kv'].median().dropna()
    ax2.plot(hvmed.index,hvmed.values,color='#888888',lw=1,alpha=.65); ax2.set_ylabel('HV (kV)')
    ax.set_title(f'Plane {p}: event hit charge and own-plane HV')
    ax=axes3[p-1,1]
    valid=by_file.dropna(subset=[f'p{p}_slew_slope'])
    ax.scatter(valid.event_time,valid[f'p{p}_slew_slope'],s=7,alpha=.35,color=colors[p-1])
    smed=valid.groupby('event_day')[f'p{p}_slew_slope'].median().dropna()
    ax.plot(smed.index,smed.values,color='black',lw=1.1)
    ax.set_ylabel('slope (ns / signed-log Q)');ax.grid(alpha=.2);ax.set_title(f'Plane {p}: nearest historical fit slope')
axes3[-1,0].set_xlabel('Event acquisition time'); axes3[-1,1].set_xlabel('Event acquisition time')
for ax in axes3[-1,:]:
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
fig3.suptitle('MINGO01: streamed event charge and contemporaneous Task 2 slewing-fit history\nCharge uses per-event Qsum_cal for nonzero hits; slope uses nearest Task 2 fit snapshot within 7 days',y=1.01)
fig3.tight_layout()
fig3.savefig(HERE/'event_charge_hv_and_slew_history_mingo01.png',dpi=190,bbox_inches='tight');plt.close(fig3)

# The CAEN history shows two sequential plane scans: P1 (Oct 19–29), then P2
# (Oct 29–Nov 05). Plot each scan against all four planes to expose shared-fit effects.
for scan_plane, start, stop in [(1, '2026-10-19', '2026-10-29'), (2, '2026-10-29', '2026-11-06')]:
    scan = by_file[(by_file.event_time >= start) & (by_file.event_time < stop)].dropna(subset=[f'hv_p{scan_plane}_kv']).copy()
    scan = scan.sort_values('event_time')
    if scan.empty: continue
    fig4, axes4 = plt.subplots(4, 2, figsize=(13, 12), sharex=True)
    for p in range(1,5):
        ax=axes4[p-1,0]
        ax.plot(scan[f'hv_p{scan_plane}_kv'],scan[f'p{p}_qsum_cal_median_positive'], '-', color='0.55', lw=.8, alpha=.5)
        sc=ax.scatter(scan[f'hv_p{scan_plane}_kv'],scan[f'p{p}_qsum_cal_median_positive'],c=np.arange(len(scan)),cmap='viridis',s=18,alpha=.75)
        ax.set_ylabel(f'P{p}: median positive Qsum_cal');ax.grid(alpha=.2)
        if p==1:ax.set_title('Event charge distribution vs scanned-plane HV')
        ax=axes4[p-1,1]
        matched=scan.dropna(subset=[f'p{p}_slew_slope'])
        ax.plot(matched[f'hv_p{scan_plane}_kv'],matched[f'p{p}_slew_slope'],'-',color='0.55',lw=.8,alpha=.5)
        ax.scatter(matched[f'hv_p{scan_plane}_kv'],matched[f'p{p}_slew_slope'],c=np.arange(len(matched)),cmap='viridis',s=22,alpha=.8)
        ax.set_ylabel(f'P{p}: slope (ns / signed-log Q)');ax.grid(alpha=.2)
        if p==1:ax.set_title('Nearest fitted Task 2 slope vs scanned-plane HV')
    for ax in axes4[-1,:]:ax.set_xlabel(f'P{scan_plane} measured HV (kV)')
    fig4.suptitle(f'MINGO01 P{scan_plane} HV scan ({start} to {stop}): gain and all-plane slewing response\nColor advances with time; per-plane fits can move because the Task 2 pair regression shares events',y=.995)
    fig4.subplots_adjust(left=.11,right=.91,bottom=.07,top=.92,wspace=.28,hspace=.28)
    cax=fig4.add_axes([.93,.16,.015,.68]); cb=fig4.colorbar(sc,cax=cax);cb.set_label('File order in scan')
    fig4.savefig(HERE/f'p{scan_plane}_hv_scan_event_charge_slewing_mingo01.png',dpi=200,bbox_inches='tight');plt.close(fig4)
