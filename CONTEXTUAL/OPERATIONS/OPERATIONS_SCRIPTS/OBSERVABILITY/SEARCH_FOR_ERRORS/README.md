# Error finder

`error_finder.py` scans directory trees recursively. Its directory roots are
listed in `error_finder_config.conf`; add a root only when logs or cron status
records move to a new tree. New files placed anywhere below an existing root
are discovered automatically.

- Log trees: all `*.log` and `*.jsonl` files are scanned.
- Status trees: `*.csv` files are selected by the cron status header
  (`started_at_utc`, `finished_at_utc`, `exit_code`, and `status`). Other CSVs
  are ignored.
- Paths in the config can be relative to the repository root or absolute.
- Multiple roots are supported. Overlapping roots do not scan a file twice.

The finder does not require one config entry per cron job or file.

Issue reports and the JSON issue catalog include a category. Explicit network
and SSH connection failures use `connectivity` with `WARN` severity. Original
messages and tracebacks remain available for diagnosis. Generic nonzero exits,
ambiguous deployment checks, and authentication failures retain their usual
severity. The next scan classifies existing catalog records using their samples.
