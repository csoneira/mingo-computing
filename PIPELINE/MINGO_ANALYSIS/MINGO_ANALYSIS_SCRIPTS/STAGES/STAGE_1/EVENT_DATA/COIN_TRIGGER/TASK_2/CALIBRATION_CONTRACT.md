# Task 2 calibration contract correction

- Both strip semidifferences now use (back - front)/2. T_dif and the X
  coordinate convention are unchanged. Q_dif pedestal subtraction and both
  charge-difference polynomial fits/applications use the new sign. Reprocess
  from Task 2 before comparing signed Q_dif with older products. Imported
  Q_FB/Q_TDIF coefficients require an explicit file_qdif_convention; old
  front_minus_back coefficients are negated on import.
- A successful direct three-strip sigmoid center is used even if the separate
  legacy diagnostic sample is empty. Failed fits use the configured historical
  station/endpoint median if present; otherwise the median of successful direct
  endpoint centers in the current acquisition. Pooled fits and previous
  fallbacks do not enter that median. No legacy derivative or zero fallback is
  used in the configured sigmoid method. If all fits fail and the relevant
  historical median is absent, fail explicitly instead of inventing an offset.
- Historical station calibration CSVs are not tracked in the repository.
  Consequently the historical fallback mapping is deliberately empty rather
  than fabricated. Generate the frozen values from each station's measured
  calibration metadata using generate_pedestal_fallback_medians.py and commit
  the resulting station mapping. Use the actual three-strip successful-center
  columns, not applied pedestal offsets. The tool reports per-end sample counts.
- Unified production strip filtering and its plots/dry run read only accepted
  _task2 values from the preceding calibrated-strip gate. No fallback to _cal
  or raw components is permitted. The combined passes_task_2 mask reflects
  both gates. The _cal columns remain intact. Existing
  nonzero Q_dif/T_dif requirements are unchanged by explicit request.
- No changes to Task 1, Task 3, Task 4 or Task 5 selection policy.
