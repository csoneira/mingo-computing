"""P087: qualify scheduler exit semantics and report the existing P086 failure."""
import csv
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

WORK=Path("/home/mingo/mingo-workspace/development")
ROOT=WORK/"repository"
PROD=Path("/home/mingo/mingo-computing")
PREV=WORK/"scratch/P086/run_001"
RUN=WORK/"scratch/P087/run_001"
DT=ROOT/"PIPELINE/MINGO_DIGITAL_TWIN"
STATE=PROD/"CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/STATE/run_step"

def read_tail(path,limit=131072):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing or nonregular evidence")
    with path.open("rb") as f:
        f.seek(max(0,path.stat().st_size-limit))
        return f.read(limit).decode(errors="replace").splitlines()

def safe(line):
    if re.search(r"password|passwd|secret|credential|bearer|authorization|api[_ -]?key|token|private.key|cookie|https?://|@",line,re.I):
        return "[sensitive text omitted]"
    # Retain exact repo-relative script names, error class and diagnostic IDs.
    line=re.sub(r"/home/mingo/mingo-computing/","",line)
    line=re.sub(r"/home/data/mingo/","<DATA>/",line)
    line=re.sub(r"/home/mingo/mingo-workspace/","<WORKSPACE>/",line)
    return " ".join(line.split())[:500]

def cache():
    with (STATE/"work_cache.csv").open(newline="") as f:
        rows=list(csv.DictReader(f))
    fields=("step","has_work","pending_prefixes","available_prefixes","produced_dirs","expected_dirs")
    return [{k:int(r[k]) for k in fields} for r in rows[:10]]

def state():
    keys={"strict_line_closure","active_open_step1_lines","unopened_step1_lines",
          "stuck_step1_lines","broken_runs","step1_new_lines_allowed"}
    with (STATE/"work_state.csv").open(newline="") as f:
        return {r["key"]:int(r["value"]) for r in csv.DictReader(f) if r["key"] in keys}

def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    status=0
    with (RUN/"report.md").open("x",encoding="utf-8") as out:
        def record(s):
            print(s,file=out,flush=True)
        for label,args in (
            ("Bash syntax",["bash","-n",str(DT/"ORCHESTRATOR/core/run_step.sh")]),
            ("Dispatch regression",[sys.executable,"-B",str(DT/"MASTER_STEPS/tests/test_run_step_exit_status.py")]),
        ):
            try:
                result=subprocess.run(args,cwd=ROOT,text=True,capture_output=True,timeout=30)
                record(f"{label}: exit={result.returncode}")
                record((result.stdout+result.stderr)[-3000:])
                if result.returncode: status=1
            except Exception as exc:
                record(f"{label}: {type(exc).__name__}")
                status=1
        try:
            lines=read_tail(PREV/"simulation-line.log")
            patterns=re.compile(r"Traceback|(?:Error|Exception):|status=(?:failed|progress|cache-blocked)|failed|blocked|lineage|processing batch finished|already matches|skipping|no eligible|no pending|not found|missing|no work",re.I)
            findings=[safe(l) for l in lines if patterns.search(l)]
            record("P086 decisive simulation lines (last 35 matches):")
            for line in findings[-35:]: record(line)
            if not findings:
                record("No decisive matches; final 15 sanitized lines:")
                for line in lines[-15:]: record(safe(line))
        except Exception as exc:
            record("P086 simulation log unavailable: "+type(exc).__name__)
            status=1
        for label, fn in (("Scheduler work cache",cache),("Scheduler state",state)):
            try: record(label+": "+json.dumps(fn(),sort_keys=True))
            except Exception as exc:
                record(label+" unavailable: "+type(exc).__name__)
                status=1
        try:
            with (PREV/"crontab.original").open("rb") as f:
                original=f.read()
            current=subprocess.check_output(["crontab","-l"],timeout=5)
            record("Original P086 cron verified="+str(current==original))
            if current!=original: status=1
        except Exception as exc:
            record("Cron comparison unavailable: "+type(exc).__name__)
            status=1
        record(f"Elapsed seconds={time.monotonic()-started:.3f}; no production scientific execution or changes.")
    return status

if __name__=="__main__":
    raise SystemExit(main())
