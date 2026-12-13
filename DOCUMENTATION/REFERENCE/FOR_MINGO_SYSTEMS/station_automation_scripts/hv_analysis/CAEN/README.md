# CAEN monitor

`monitor.py` is the newer MINGO01 CAEN high-voltage monitor/controller, copied
from `/home/rpcuser/CAEN/monitor.py` on 2026-09-30. Its SHA-256 at retrieval was
`b29778c15661d5abd90e21c115461d69d688c01c65e259e3f6e7b7ea663c427a`.
The live MINGO01 copy was retrieved again on 2026-12-13 with the same SHA-256;
the managed source now contains those exact installed bytes. The earlier
managed text differed in comments, whitespace, the module docstring and help
text. Its imports and executable functions were AST equivalent. No station
configuration was copied into the repository.

This supersedes the older MINGO01 copy at `/home/rpcuser/CAENOLD/monitor.py`.
Compared with that copy, it adds comma-separated and all-channel selection,
detects the connected supply's channel count, uses a non-interactive five
second lock timeout, resolves `variables.txt` beside the program, and supports
relative log directories.

The source is now under
`FOR_MINGO_SYSTEMS/station_automation_scripts/hv_analysis/CAEN/monitor.py`.
The monitor's executable functions are unchanged. Normal station synchronization includes this
source directory, but excludes station-local `variables.txt` and
`cron_logs.txt`. Never publish local connection settings.

The new installed path is
`/home/rpcuser/station_automation_scripts/hv_analysis/CAEN/monitor.py`.
The cron template, bot and plateau CLI prefer it only when the executable and
readable local configuration are present; the old installed
`/home/rpcuser/CAEN/monitor.py` remains a migration fallback. Existing explicit
plateau overrides remain available. Not every station has a CAEN supply.

Before a path-only migration, verify the existing controller matches the
reviewed source, preserve all original station-local settings and the effective
absolute log destination (relative log paths are interpreted from the
controller directory), and check the existing scheduled sync source and its
deletion preview. Do not overwrite a different controller or run a voltage
scan. Keep the old directory intact for rollback. Do not reinstall an entire
station crontab; only the already enabled CAEN monitoring entry may be adapted
without changing frequency or hardware command. A station with no CAEN
installation needs no hardware deployment. No station is certified migrated
until local verification is recorded.
