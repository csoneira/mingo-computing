"""P085: qualify the compact report against fixtures and existing catalogs."""
import os
from pathlib import Path
import subprocess
import sys
import time

WORK=Path("/home/mingo/mingo-workspace/development")
ROOT=WORK/"repository"
PROD=Path("/home/mingo/mingo-computing")
REL=Path("CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/OBSERVABILITY/SEARCH_FOR_ERRORS")
RUN=WORK/"scratch/P085/run_001"

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    status=0
    with (RUN/"report.md").open("x",encoding="utf-8") as report:
        def record(value):
            print(value,file=report,flush=True)
        for label, args in (
            ("Summary regression", [sys.executable,"-B",str(ROOT/REL/"test_compact_report.py")]),
            ("Existing-catalog summary", [sys.executable,"-B",str(ROOT/REL/"error_finder.py"),
             "--summary-only","--catalog-dir",str(PROD/REL/"ERROR_SUMMARIES"),
             "--summary-output",str(RUN/"operational_summary.txt")]),
        ):
            try:
                result=subprocess.run(args,cwd=ROOT,capture_output=True,text=True,timeout=60)
                record(f"{label}: exit {result.returncode}")
                if label=="Summary regression":
                    record(result.stdout[-1500:]+result.stderr[-2500:])
                if result.returncode:
                    status=1
            except Exception as exc:
                record(f"{label}: {type(exc).__name__}")
                status=1
        summary=RUN/"operational_summary.txt"
        if summary.is_file():
            text=summary.read_text()
            record(f"Summary bytes={summary.stat().st_size}; lines={len(text.splitlines())}")
            for line in text.splitlines():
                if line.startswith(("Historical catalog:", "ERROR:", "WARN:", "Latest recorded failed cron jobs:", "Historical traceback families:")):
                    record(line)
            if summary.stat().st_size>32768:
                record("Summary exceeds 32 KiB acceptance bound")
                status=1
        else:
            status=1
        record(f"Elapsed seconds={time.monotonic()-start:.3f}; no production edits or scanner invocation.")
    return status

if __name__=="__main__":
    raise SystemExit(main())
