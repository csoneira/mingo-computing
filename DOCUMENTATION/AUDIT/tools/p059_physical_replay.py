"""One physical DAT replay on a private scratch copy; no production writes."""
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import sys
import time

from workspace_guard import assert_clean_workspace

REPO = Path(__file__).resolve().parents[3]
WORKSPACE = REPO.parent.parent
RUN = WORKSPACE / "development/scratch/P059/run_001"
PROD = Path("/home/mingo/mingo-computing")
QUEUE = Path("/home/data/mingo/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_0_TO_1")
PREFIX = "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS"
CONFIG = PROD / PREFIX / "SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY/STATION_1/input_file_mingo01.csv"
STAGE = REPO / PREFIX / "STAGES/STAGE_1/EVENT_DATA"
# Exclude the known Task0 duplicate; do not search other trees.
NAMES = ("mi0126343154049.dat", "mi0126349150642.dat", "mi0126349155348.dat",
         "mi0126349164220.dat", "mi0126349173118.dat", "mi0126349200356.dat",
         "mi0126349221730.dat", "mi0126350001757.dat", "mi0126350003417.dat")
MAX_BYTES = 64 * 1024**2
RESERVE = 5 * 1024**3


def signature(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def copy_checked(source, dest, limit):
    digest = hashlib.sha256()
    fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        initial = os.fstat(stream.fileno())
        if not stat.S_ISREG(initial.st_mode) or not 0 < initial.st_size <= limit:
            raise ValueError("Source not a bounded regular nonempty file")
        size = 0
        with dest.open("xb") as target:
            for chunk in iter(lambda: stream.read(1024**2), b""):
                size += len(chunk)
                if size > limit:
                    raise ValueError("Source exceeded copy bound")
                digest.update(chunk)
                target.write(chunk)
        if size != initial.st_size or signature(initial) != signature(os.fstat(stream.fileno())) or signature(initial) != signature(source.stat(follow_symlinks=False)):
            raise ValueError("Source changed during private copy")
    return size, digest.hexdigest()


def main():
    os.umask(0o077)
    RUN.mkdir(parents=True, exist_ok=False)
    report = RUN / "report.md"
    started = time.monotonic()
    status = 1
    rev = subprocess.check_output(["git", "-C", str(REPO), "rev-parse", "HEAD"], text=True).strip()
    with report.open("x") as out:
        def record(text):
            print(text, flush=True)
            print(text, file=out, flush=True)

        record(f"Revision {rev}; Python {sys.version.split()[0]}; UTC {datetime.now(timezone.utc).isoformat()}")
        record("Private-copy replay only; original queue and run config read-only. No closure attestation or production publication.")
        try:
            assert_clean_workspace(WORKSPACE, "develop", rev)
            record("Preflight guard PASS")
            candidates = []
            for name in NAMES:
                p = QUEUE / name
                try:
                    s = p.stat(follow_symlinks=False)
                except FileNotFoundError:
                    continue
                if stat.S_ISREG(s.st_mode) and 0 < s.st_size <= MAX_BYTES:
                    candidates.append((s.st_size, name))
            if not candidates:
                raise RuntimeError("No exact eligible queue DAT within 64 MiB bound")
            size, name = max(candidates)
            if size <= 3448094:
                raise RuntimeError("No larger acquisition than the failed P057 fixture within the size bound")
            fs = os.statvfs(RUN)
            if fs.f_bavail * fs.f_frsize < RESERVE + 4 * MAX_BYTES:
                raise RuntimeError("Insufficient scratch free-space reserve")
            for folder in ("source", "tmp", "mpl", "cache"):
                (RUN / folder).mkdir()
            source = RUN / "source" / name
            config = RUN / "run_config.csv"
            record(f"Input {name}: bytes/hash {copy_checked(QUEUE/name, source, MAX_BYTES)}")
            record(f"Run CSV bytes/hash {copy_checked(CONFIG, config, 4*1024**2)}")
            env = dict(os.environ, PYTHONPATH=str(REPO), PYTHONDONTWRITEBYTECODE="1",
                       TMPDIR=str(RUN/"tmp"), MPLCONFIGDIR=str(RUN/"mpl"), XDG_CACHE_HOME=str(RUN/"cache"),
                       OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")
            root = RUN / "station1"
            args = ["--station", "1", "--root", str(root), "--minimum-free-bytes", str(RESERVE), "--run-config", str(config)]
            with (RUN/"run.log").open("x") as log:
                for program, extra in (("guide_step1.py", ["--initialize"]),
                                       ("ingest_step1.py", ["--sealed-dat", str(source), "--confirm-exclusive-source"]),
                                       ("guide_step1.py", ["--max-files", "1"])):
                    tick = time.monotonic()
                    result = subprocess.run([sys.executable, "-B", str(STAGE/program), *args, *extra],
                                            cwd=REPO, env=env, stdout=log, stderr=subprocess.STDOUT)
                    record(f"{program} exit={result.returncode} elapsed={time.monotonic()-tick:.3f}s")
                    if result.returncode:
                        log.flush()
                        with (RUN/"run.log").open("rb") as diagnostic:
                            diagnostic.seek(0, os.SEEK_END)
                            diagnostic.seek(max(0, diagnostic.tell()-24000))
                            tail=diagnostic.read().decode("utf-8", errors="replace").splitlines()[-60:]
                        record("Bounded failure log:")
                        for line in tail:
                            record(line[:600])
                        raise RuntimeError("Reconstruction failed; no retry")
            sys.path.insert(0, str(REPO))
            from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA.guide_step1 import validate_completed_lake
            validate_completed_lake(root, "1")
            groups = list((root/"completed").iterdir())
            lake = list((root/"lake/PARQUET_LAKE").glob("TASK_*/*.parquet")) + list((root/"lake/PARQUET_LAKE/TASK_4/SCIENCE").glob("*.parquet"))
            record(f"Completed groups={len(groups)}; validated lake products={len(lake)}")
            if len(groups) != 1 or len(lake) != 8:
                raise RuntimeError("Incomplete expected acquisition group")
            status = 0
        except Exception as exc:
            record(f"BLOCKED: {type(exc).__name__}: {exc}")
        finally:
            try:
                assert_clean_workspace(WORKSPACE, "develop", rev)
                record("Postflight guard PASS")
            except Exception as exc:
                record(f"Postflight BLOCKED: {exc}")
                status = 1
            record(f"Elapsed {time.monotonic()-started:.3f}s; report {report}; no production activation.")
    return status


if __name__ == "__main__":
    sys.exit(main())
