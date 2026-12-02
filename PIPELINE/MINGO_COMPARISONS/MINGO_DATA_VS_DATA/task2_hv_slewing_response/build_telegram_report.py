from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import pandas as pd

study = Path(__file__).resolve().parent
repo = study.parents[3]
out = repo / 'CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/NOTIFICATIONS/TELEGRAM_BOT/GUN_CHAMBER/MINGO01_Task2_HV_scan_slewing_response_2026-12-02.pdf'
runs = pd.read_csv(study / 'calibration_pairs_by_run.csv')
pages = ['slewing_file_curves_shared_pivot.png', 'slewing_pivot_sensitivity.png'] + [
    'historical_matched_slew_offset_summary.png',
    'historical_matched_slew_offset_untracked_legacy.png',
    'historical_matched_slew_offset_same_code_config.png',
] + [
    f'p{p}_calibration_pairs_slewing.png' for p in range(1, 5)
] + [
    'p1_hv_scan_event_charge_slewing_mingo01.png', 'p2_hv_scan_event_charge_slewing_mingo01.png',
    'event_charge_hv_and_slew_history_mingo01.png', 'historical_charge_hv_slewing_mingo01.png',
]
pivot_changes = pd.read_csv(study / 'slewing_pivot_slope_changes.csv')
pivot_fits = pd.read_csv(study / 'slewing_pivot_sensitivity.csv')
cv_fits = pd.read_csv(study / 'slewing_offset_cross_validation.csv')
offset_comparison = []
for run, group in pivot_fits.groupby('run'):
    production = group.loc[group.model.eq('production_mean_centered'), 'rmse_ns'].iloc[0]
    free = group.loc[group.model.eq('free_strip_offsets') & group['pivot'].eq('mean'), 'rmse_ns'].iloc[0]
    cv = cv_fits.loc[cv_fits.run.eq(run)].iloc[0]
    changes = pivot_changes.loc[pivot_changes.run.eq(run), 'relative_slope_range_pct']
    offset_comparison.append([
        run, f'{production:.4f}', f'{free:.4f}',
        f'{cv.production_oof_rmse_ns:.4f}', f'{cv.free_offsets_oof_rmse_ns:.4f}',
        f'{cv.oof_rmse_gain_pct:.2f}%',
        f'{changes.median():.1f}%', f'{changes.quantile(.9):.1f}%',
    ])
historical_pairs = pd.read_csv(study / 'historical_matched_slew_pairs.csv')
historical_comparison = []
for cohort, group in historical_pairs.groupby('comparison_cohort'):
    correlation_data = group.loc[~((group.plane == 1) & (group.strip == 1))]
    rho = correlation_data.delta_tsum_later_minus_earlier_ns.corr(
        correlation_data.delta_slope_later_minus_earlier, method='spearman'
    )
    historical_comparison.append([
        cohort.replace('_', ' '), f'{len(correlation_data):,}',
        f'{correlation_data.abs_delta_slope.median():.4f}',
        f'{correlation_data.abs_delta_slope.quantile(.9):.4f}',
        f'{correlation_data.relative_abs_delta_slope_pct.median():.2f}%',
        f'{correlation_data.abs_delta_tsum_ns.median():.3f}',
        f'{rho:.3f}',
    ])
historical_fit_samples = pd.read_csv(study / 'historical_slew_fit_samples_with_hv.csv')
# Publish the complete PDF in one rename so the chamber always has a readable file.
temporary = out.with_name('.' + out.name + '.tmp')
with PdfPages(temporary) as pdf:
    fig = plt.figure(figsize=(11.69, 8.27))
    fig.text(.07, .91, 'MINGO01 | Slewing on the Task 2 calibration sample', fontsize=20)
    fig.text(.07, .84, 'Each replay joins three coincidence files from one scan setting and fits the current Task 2 model.', fontsize=12)
    fig.text(.07, .75, 'For each accepted pair, R = Tsum₂ − Tsum₁ − flight time. The blue curve uses calibrated times\n'
             'before slewing. The orange curve uses the times read back after applying both strip corrections.\n'
             'The dashed black curve is the actual Task 2 strip fit, linear in signed-log(Qsum) and centered\n'
             'at its fit-sample mean. Solid curves are observed charge-binned medians. Width is the IQR.', linespacing=1.5)
    ax = fig.add_axes([.07, .39, .86, .28])
    ax.axis('off')
    table = ax.table(cellText=[[int(r.plane), r.run, f'{r.events:,}', f'{r.pairs:,}', f'{r.iqr_before_ns:.3f}', f'{r.iqr_after_ns:.3f}']
                               for r in runs.itertuples()],
                     colLabels=['Scan plane', 'Replay file ID', 'Events', 'All pairs', 'Before (ns)', 'After (ns)'],
                     cellLoc='center', loc='center', colWidths=[.14,.24,.14,.14,.17,.17])
    table.scale(1, 1.65)
    fig.text(.07, .30, 'Pages 2–5 show strips of the scanned plane. Each point represents one cross-plane pair.\n'
             'The sign is oriented toward the plotted strip. Events can contribute several pairs.\n'
             'The table uses all plane combinations admitted by the fit and counts each pair once.', linespacing=1.5)
    strips = pd.read_csv(study / 'calibration_pairs_by_strip.csv')
    before_gap = strips.low_minus_high_before_ns.abs()
    after_gap = strips.low_minus_high_after_ns.abs()
    fig.text(.07, .20, f'Across the 16 strips, the absolute low-to-high charge timing gap ranged from '
             f'{before_gap.min():.2f} to {before_gap.max():.2f} ns before slewing\n'
             f'and from {after_gap.min():.2f} to {after_gap.max():.2f} ns afterward (lowest versus highest charge quintile).')
    fig.text(.07, .10, 'These widths describe the fit sample at four settings. The remaining pages give historical context\n'
             'for gain and fitted slopes, drawn from the earlier archive.', linespacing=1.5)
    pdf.savefig(fig)
    plt.close(fig)
    fig = plt.figure(figsize=(11.69, 8.27))
    fig.text(.07, .92, 'Pivot sensitivity and additive Tsum offsets', fontsize=20)
    fig.text(.07, .84,
             'The fit is S(Q)=a[x(Q)−p]+b, where x(Q)=signed_log1p(Q). Changing p does not change a\n'
             'if b is transformed or fitted. Changing p while forcing b=0 changes the slope artificially.',
             fontsize=12, linespacing=1.5)
    ax = fig.add_axes([.07, .47, .86, .28])
    table = ax.table(cellText=offset_comparison,
                     colLabels=['Sample', 'Train RMSE', 'Train + offsets',
                                'Held-out RMSE', 'Held-out + offsets', 'Held-out gain',
                                'Median pivot range', '90th percentile'],
                     cellLoc='center', loc='center',
                     colWidths=[.17,.12,.13,.13,.14,.12,.12,.12])
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1, 1.6)
    ax.axis('off')
    fig.text(.07, .37,
             'The free-offset fit adds a residual time offset per strip on top of current Tsum calibration\n'
             '(one strip fixes the arbitrary time gauge).\n'
             'Its in-sample RMSE gain is 0.6–0.7% (about 0.004 ns). Held-out scores test whether that gain generalizes:\n'
             'folds are grouped by event ID, so pairs from the same event cannot leak across folds.',
             fontsize=11, linespacing=1.35)
    fig.text(.07, .25,
             'The mean-centered production slopes are already close to the offset-separated slopes: median difference\n'
             '0.27%, 90th percentile 0.64%, maximum 2.32%. The much larger 14–36% ranges in the table occur only\n'
             'when the pivot is changed and the additive offset is incorrectly held fixed.',
             fontsize=11, linespacing=1.35)
    fig.text(.07, .13,
             'Four scan samples have different dates and settings. Their file-to-file slope differences cannot be\n'
             'assigned to Tsum offsets alone. The following pages put fitted strip curves on a common charge pivot\n'
             'to compare shape separately from vertical offset.', fontsize=11, linespacing=1.35)
    pdf.savefig(fig)
    plt.close(fig)
    fig = plt.figure(figsize=(11.69, 8.27))
    fig.text(.07, .92, 'Historical fits compared at matched HV and charge coverage', fontsize=19)
    fig.text(.07, .84,
             f'{len(historical_fit_samples)} fit executions have a CAEN measurement within 10 minutes.\n'
             'Pairs match only when all four plane HVs differ by ≤15 V, strip charge means differ by ≤0.10\n'
             'in signed-log Q, and charge-fit domains overlap by ≥80%.',
             fontsize=11, linespacing=1.4)
    ax = fig.add_axes([.06, .55, .88, .22])
    table = ax.table(cellText=historical_comparison,
                     colLabels=['Cohort', 'Matched pairs', 'Median |Δ slope|', '90th pct |Δ slope|',
                                'Median relative Δ', 'Median |Δ Tsum| (ns)', 'Spearman ρ'],
                     cellLoc='center', loc='center',
                     colWidths=[.18,.13,.14,.15,.14,.15,.11])
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1, 1.65)
    ax.axis('off')
    fig.text(.07, .44,
             'Median |Δ slope| is about 0.013–0.015 ns per signed-log-charge unit (about 3%); median |Δ Tsum|\n'
             'is about 0.03–0.05 ns. The pooled slope/offset correlation is near zero. P1s1 is the Tsum\n'
             'gauge reference, so it is excluded from that correlation.', fontsize=11, linespacing=1.4)
    fig.text(.07, .31,
             'The legacy cohort has more pairs but lacks historical code/config IDs. The same-code/config cohort\n'
             'is stricter and smaller. Neither shows a consistent slope movement with Tsum offset; the tracked\n'
             'subset is supportive, but too small to exclude subtle effects.', fontsize=11, linespacing=1.4)
    fig.text(.07, .18,
             'The CAEN log ends on November 10, so later acquisitions are not included. Pairs are selected\n'
             'disjointly within each strip to avoid inflating counts from all possible pairings. A fit can still\n'
             'appear in comparisons for different strips.', fontsize=11, linespacing=1.4)
    pdf.savefig(fig)
    plt.close(fig)
    for name in pages:
        fig = plt.figure(figsize=(11.69, 8.27))
        ax = fig.add_axes([.01, .01, .98, .98])
        ax.imshow(plt.imread(study / name))
        ax.axis('off')
        pdf.savefig(fig, dpi=210)
        plt.close(fig)
temporary.replace(out)
print(out)
