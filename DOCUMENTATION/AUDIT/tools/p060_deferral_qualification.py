"""Qualify the explicit physical deferral on the existing two replay fixtures."""
import os
from pathlib import Path
import subprocess
import sys
import time

from p059_physical_replay import REPO, WORKSPACE, STAGE, RESERVE, copy_checked
from workspace_guard import assert_clean_workspace

SCRATCH=WORKSPACE/"development/scratch"
RUN=SCRATCH/"P060/run_001"
SMALL="mi0126350001757"
LARGE="mi0126349221730"


def main():
    os.umask(0o077)
    RUN.mkdir(parents=True,exist_ok=False)
    rev=subprocess.check_output(["git","-C",str(REPO),"rev-parse","HEAD"],text=True).strip()
    start=time.monotonic()
    status=1
    with (RUN/"report.md").open("x") as report:
        def record(text):
            print(text,flush=True)
            print(text,file=report,flush=True)
        record(f"Revision {rev}; Python {sys.version.split()[0]}; private scratch only")
        try:
            assert_clean_workspace(WORKSPACE,"develop",rev)
            record("Preflight guard PASS")
            for folder in ("source","tmp","mpl","cache"):
                (RUN/folder).mkdir()
            env=dict(os.environ,PYTHONPATH=str(REPO),PYTHONDONTWRITEBYTECODE="1",
                     TMPDIR=str(RUN/"tmp"),MPLCONFIGDIR=str(RUN/"mpl"),XDG_CACHE_HOME=str(RUN/"cache"),
                     OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1")
            config=RUN/"run_config.csv"
            record(f"Run CSV {copy_checked(SCRATCH/'P057/run_001/run_config.csv',config,4*1024**2)}")
            policy=RUN/"step1.yaml"
            policy.write_text("joined_analysis_files: 1\njoined_analysis_time_tolerance_hours: 2.0\ndefer_insufficient_calibration: true\n")
            root=RUN/"station1"
            args=["--station","1","--root",str(root),"--minimum-free-bytes",str(RESERVE),"--run-config",str(config)]
            with (RUN/"run.log").open("x") as log:
                def run(cmd, label):
                    tick=time.monotonic()
                    result=subprocess.run(cmd,cwd=REPO,env=env,stdout=log,stderr=subprocess.STDOUT)
                    record(f"{label}: exit={result.returncode} elapsed={time.monotonic()-tick:.3f}s")
                    if result.returncode:
                        log.flush()
                        with (RUN/"run.log").open("rb") as diagnostic:
                            diagnostic.seek(0,os.SEEK_END)
                            diagnostic.seek(max(0,diagnostic.tell()-24000))
                            for line in diagnostic.read().decode("utf-8",errors="replace").splitlines()[-60:]:
                                record(line[:600])
                        raise RuntimeError(f"{label} failed; no retry")
                def guide(*extra):
                    run([sys.executable,"-B",str(STAGE/"guide_step1.py"),*args,*extra],"guide")
                guide("--initialize")
                for name,fixture,expected in (
                    (SMALL,SCRATCH/"P057/run_001/station1/working"/SMALL/(SMALL+".dat"),
                     "eba0db2d0f0fa0b35878bfddf38b639b51bf8273b8b658b84961fd9e3cc3e2a5"),
                    (LARGE,SCRATCH/"P059/run_001/station1/completed"/LARGE/(LARGE+".dat"),
                     "5e66fea3dbcbbeb1fb1e07c3a2eacbdb8a9dd6b7a29de36607d1b71aa21a3184"),
                ):
                    source=RUN/"source"/(name+".dat")
                    size,digest=copy_checked(fixture,source,64*1024**2)
                    if digest!=expected:
                        raise RuntimeError("Fixture hash differs from prior replay")
                    record(f"Fixture {name}: {size} bytes, SHA256 {digest}")
                    run([sys.executable,"-B",str(STAGE/"ingest_step1.py"),*args,
                         "--sealed-dat",str(source),"--confirm-exclusive-source"],"ingress")
                    guide("--max-files","1","--step1-config",str(policy))
                    if name==SMALL:
                        if not (root/"deferred"/name/"deferral.json").is_file() or list((root/"working").iterdir()):
                            raise RuntimeError("Expected durable deferral without interruption")
                        if list((root/"lake").rglob("*.parquet")) or (root/"metadata"/f"calibration_{name}.json").exists():
                            raise RuntimeError("Unexpected published product from deferred acquisition")
                        record("Small acquisition deferred; no lake products; working empty")
                sys.path.insert(0,str(REPO))
                from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.guide_step1 import validate_completed_lake
                validate_completed_lake(root,"1")
                if len(list((root/"lake").rglob("*.parquet")))!=8 or not (root/"completed"/LARGE).is_dir():
                    raise RuntimeError("Expected eight products for larger acquisition")
                record("Large acquisition completed; eight products validated")
                tests=STAGE/"STEP_1"
                run([sys.executable,"-B","-m","pytest","-q","-p","no:cacheprovider",
                     "--basetemp",str(RUN/"pytest"),
                     str(tests/"test_guide_essential.py"),str(tests/"test_ingest_essential.py")],
                    "guide/ingress regression")
            status=0
        except Exception as exc:
            record(f"BLOCKED: {type(exc).__name__}: {exc}")
        finally:
            try:
                assert_clean_workspace(WORKSPACE,"develop",rev)
                record("Postflight guard PASS")
            except Exception as exc:
                record(f"Postflight BLOCKED: {exc}")
                status=1
            record(f"Elapsed {time.monotonic()-start:.3f}s; no production writes.")
    return status


if __name__=="__main__":
    sys.exit(main())
