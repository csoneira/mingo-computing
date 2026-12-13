"""Bounded, sequential diagnostics for one explicitly enabled station."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys

from .step1_operations import station_arguments

PLOT = "PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.ANCILLARY.plot_latest"
QA = "PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.QUALITY_ASSURANCE.step1_calibration"


def run(profile, station, output_root, *, executable=sys.executable):
    argv = station_arguments(profile, station)
    if argv is None:
        return False
    options = dict(zip(argv[::2], argv[1::2], strict=True))
    root = Path(options["--root"])
    output = Path(output_root)
    if not output.is_absolute() or output.is_symlink() or not output.is_dir():
        raise ValueError("Require initialized absolute diagnostic output root")
    output = output.resolve(strict=True)
    if output == root or output in root.parents or root in output.parents:
        raise ValueError("Diagnostic output overlaps station root")
    jobs = [(f"plot Task {task}", [executable, "-B", "-m", PLOT, "--task", str(task),
                                    "--station-root", station, str(root), "--output-root", str(output)])
            for task in range(5)]
    jobs.append(("calibration QA", [executable, "-B", "-m", QA, "--station", station,
                                    "--root", str(root), "--output-root", str(output)]))
    failures = []
    for label, command in jobs:
        try:
            subprocess.run(command, check=True)
        except (subprocess.CalledProcessError, OSError) as exc:
            print(f"Step 1 diagnostics station {station}: {label} failed: {exc}",
                  file=sys.stderr, flush=True)
            failures.append(exc)
    if failures:
        # Preserve nonzero aggregate job status without suppressing independent
        # downstream diagnostics. Interrupts still stop execution immediately.
        raise failures[0]
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--station", choices=tuple(str(n) for n in range(5)), required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    if not run(args.profile, args.station, args.output_root):
        print(f"Step 1 diagnostics station {args.station} explicitly disabled", flush=True)


if __name__ == "__main__":
    main()
