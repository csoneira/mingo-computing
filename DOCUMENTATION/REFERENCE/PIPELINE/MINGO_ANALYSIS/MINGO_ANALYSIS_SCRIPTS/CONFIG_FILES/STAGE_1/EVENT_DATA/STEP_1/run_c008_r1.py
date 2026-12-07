"""Local validation driver for C-008-R1; never run from production outputs.

Run with the existing MINGO venv from the clean audit worktree. This creates
four fresh detached worktrees beneath a unique scratch directory, uses copies
of the C-007 listed input and its configuration, and preserves all evidence.
No source repairs, automated Git commits, pushes, cleanup or production writes.
"""

import csv
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import traceback

import pandas as pd

HOME = Path("/home/mingo")
SCRIPTS = Path("PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS")
CONFIG = SCRIPTS / "SUPPORT/CONFIG_FILES"
STATION = Path("PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01")
STEP = STATION / "STAGE_1/EVENT_DATA/STEP_1"
TASK4 = SCRIPTS / "STAGES/STAGE_1/EVENT_DATA/COIN_TRIGGER/TASK_4/script_4_list_to_fit.py"
BASE = "159bb0914134295336416347a4d1fda8941ee6e4"
CANDIDATE = "07278ced5edfcd8a1205ea5ddf88bddcdcdff645"
BRANCH = "fix/task2-calibration-contract"
RUN_FIELDS = {
    "execution_timestamp", "total_execution_time_minutes", "code_commit_id",
    "generation_id", "script_sha256",
}


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, text=True).strip()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def contained(root, path):
    require(path.resolve().is_relative_to(root.resolve()),
            f"Path escapes isolated worktree: {path}")
    return path


def copy_configs(source, root):
    source_dir = source / CONFIG
    target_dir = contained(root, root / CONFIG)
    require(source_dir.is_dir(), f"Missing C-007 configuration: {source_dir}")
    # No symlinked destination may redirect a write outside this worktree.
    for path in target_dir.rglob("*"):
        contained(root, path)
        require(not path.is_symlink(), f"Unexpected configuration symlink: {path}")
    shutil.copytree(source_dir, target_dir, dirs_exist_ok=True)
    # The source snapshot is copied only if it exists. No fabricated provenance.
    rel = Path("CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/CONFIG_FILES/task_scripts/CURRENT.json")
    if (source / rel).is_file():
        dest = contained(root, root / rel)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / rel, dest)


def stable_attrs(frame):
    attrs = dict(frame.attrs)
    stages = dict(attrs["reconstruction_provenance"])
    stages["4"] = {k: v for k, v in stages["4"].items() if k not in RUN_FIELDS}
    attrs["reconstruction_provenance"] = stages
    return attrs


def close_value(a, b):
    if a == b:
        return True
    # Integral counts and identifiers must remain exactly equal.
    try:
        int(a)
        int(b)
    except (ValueError, TypeError):
        pass
    else:
        return False
    try:
        x, y = float(a), float(b)
        return math.isclose(x, y, abs_tol=1e-12, rel_tol=1e-12) or (
            math.isnan(x) and math.isnan(y)
        )
    except (ValueError, TypeError):
        return False


def compare_metadata(before, after):
    """Compare fields by name; report rather than suppress unknown differences."""
    dirs = [root / STEP / "TASK_4/METADATA" for root in (before, after)]
    def files(directory):
        return {p.name: p for p in directory.glob("*.csv")
                if "status" not in p.name and "profil" not in p.name}
    left, right = map(files, dirs)
    result = {"files_before": sorted(left), "files_after": sorted(right),
              "fields_compared": 0, "max_abs_numeric_difference": 0.0,
              "differences": [], "excluded": sorted(RUN_FIELDS)}
    for name in sorted(left.keys() & right.keys()):
        with left[name].open(newline="") as a, right[name].open(newline="") as b:
            rows_a, rows_b = list(csv.DictReader(a)), list(csv.DictReader(b))
        if len(rows_a) != len(rows_b):
            result["differences"].append([name, "row_count", len(rows_a), len(rows_b)])
            continue
        for i, (a, b) in enumerate(zip(rows_a, rows_b)):
            for field in sorted((a.keys() | b.keys()) - RUN_FIELDS):
                x, y = a.get(field), b.get(field)
                result["fields_compared"] += 1
                if x is None or y is None or not close_value(x, y):
                    result["differences"].append([name, i, field, x, y])
                try:
                    dx = abs(float(x) - float(y))
                    if math.isfinite(dx):
                        result["max_abs_numeric_difference"] = max(
                            result["max_abs_numeric_difference"], dx)
                except (ValueError, TypeError):
                    pass
    result["equal"] = bool(left) and left.keys() == right.keys() and not result["differences"]
    return result


def compare_tables(a, b):
    result = {"shape_before": list(a.shape), "shape_after": list(b.shape),
              "attrs_equal": stable_attrs(a) == stable_attrs(b),
              "before_stage4": a.attrs["reconstruction_provenance"]["4"],
              "after_stage4": b.attrs["reconstruction_provenance"]["4"]}
    try:
        pd.testing.assert_frame_equal(a, b, check_exact=True)
        result["table_equal"] = True
    except AssertionError as exc:
        result["table_equal"] = False
        result["assertion"] = str(exc)[:8000]
        if a.index.equals(b.index) and a.columns.equals(b.columns):
            differences = {}
            rows = set()
            for col in a.columns:
                same = (a[col].eq(b[col]) | (a[col].isna() & b[col].isna())).fillna(False)
                bad = list(same.index[~same])
                if bad or a[col].dtype != b[col].dtype:
                    differences[col] = {"changed_rows": len(bad),
                                        "dtypes": [str(a[col].dtype), str(b[col].dtype)]}
                    rows.update(bad[:10])
            result["column_differences"] = differences
            sample = sorted(rows)[:10]
            columns = list(dict.fromkeys(
                [c for c in ("event_id", "datetime", "track_fit_eligible",
                            "track_fit_attempted", "track_fit_successful",
                            "track_fit_accepted") if c in a] + list(differences)))
            result["sample_before"] = a.loc[sample, columns].to_dict("records")
            result["sample_after"] = b.loc[sample, columns].to_dict("records")
    for tag, frame in (("before", a), ("after", b)):
        result[tag + "_counts"] = {
            c: int(frame[c].eq(1).sum())
            for c in ("track_fit_eligible", "track_fit_attempted",
                      "track_fit_successful", "track_fit_accepted",
                      "timtrack_converged", "tim_timtrack_converged") if c in frame}
        result[tag + "_loo_counts"] = {
            c: int(frame[c].notna().sum()) for c in frame if c.startswith("tim_ext_res_")}
    return result


def run_one(repo, scratch, source, input_path, marker, tag, revision):
    root = scratch / tag
    subprocess.run(["git", "worktree", "add", "--detach", str(root), revision],
                   cwd=repo, check=True)
    require(git(root, "rev-parse", "HEAD") == revision, "Incorrect worktree revision")
    station = contained(root, root / STATION)
    if station.exists():
        for path in station.rglob("*"):
            contained(root, path)
            require(not path.is_symlink(), f"Unexpected station symlink: {path}")
    copy_configs(source, root)
    copied = contained(root, root / "replay_input" / input_path.name)
    copied.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(input_path, copied)
    require(sha(copied) == sha(input_path), "Input copy differs")
    if marker is not None:
        dest = contained(root, root / STEP / "TASK_0/OUTPUT_FILES" / marker.name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(marker, dest)
    paths = root / "replay_paths.json"
    paths.write_text(json.dumps({"repo_root": str(root), "home_path": str(scratch)}))
    env = dict(os.environ, DATAFLOW_PATHS_CONFIG=str(paths),
               PYTHONPATH=str(root), OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
               MKL_NUM_THREADS="1", MPLBACKEND="Agg", MPLCONFIGDIR=str(root / "mplconfig"))
    preflight = (
        "from pathlib import Path; "
        "from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_repo_root; "
        "assert get_repo_root().resolve() == Path.cwd().resolve()"
    )
    subprocess.run([sys.executable, "-c", preflight], cwd=root, env=env, check=True)
    command = [sys.executable, str(root / TASK4), "1", "--input-file", str(copied)]
    log = scratch / (tag + ".log")
    print("RUN", command, flush=True)
    with log.open("w") as stream:
        completed = subprocess.run(command, cwd=root, env=env, stdout=stream, stderr=subprocess.STDOUT)
    output = contained(root, root / STEP / "TASK_4/OUTPUT_FILES" /
                       input_path.name.replace("listed_", "fitted_", 1))
    result = {"root": str(root), "revision": revision, "input": str(copied),
              "command": command, "log": str(log), "exit_code": completed.returncode,
              "output": str(output), "output_exists": output.is_file()}
    print("RESULT", json.dumps(result), flush=True)
    return result


def population(repo, scratch, tag, source_name, filename, shape, evidence):
    source = HOME / source_name
    input_path = source / STEP / "TASK_3/OUTPUT_FILES" / filename
    if not input_path.is_file():
        # Restrict fallback to this previously validated scratch worktree.
        candidates = [
            p for p in (source / STATION).rglob(filename)
            if p.is_file() and pd.read_parquet(p).attrs.get(
                "reconstruction_provenance", {}).get("3", {}).get("code_commit_id")
                == "49e1c990bfe7099962d9eeb3d6e0247c3ed0c9b8"
        ]
        require(candidates, f"No actual C-007 listed output found under {source / STATION}")
        require(len({sha(p) for p in candidates}) == 1,
                f"Ambiguous C-007 listed outputs: {candidates}")
        input_path = sorted(candidates)[0]
    frame = pd.read_parquet(input_path)
    require(frame.shape == shape, f"Unexpected input shape {frame.shape}, expected {shape}")
    stages = frame.attrs.get("reconstruction_provenance", {})
    require(all(str(i) in stages for i in range(4)), "Missing Task 0–3 provenance")
    require(stages["3"].get("code_commit_id") == "49e1c990bfe7099962d9eeb3d6e0247c3ed0c9b8",
            "Input is not the documented C-007 generation")
    require("event_id" in frame and frame["event_id"].is_unique and
            frame["event_id"].notna().all(), "Missing or nonunique event IDs")
    marker = None
    if tag == "self":
        marker = source / STEP / "TASK_0/OUTPUT_FILES/selftrigger_state_mi0126317171353.json"
        if not marker.is_file():
            matches = []
            for p in (source / STATION).rglob(marker.name):
                state = json.loads(p.read_text())
                if (state.get("state") == "ready" and
                        state.get("generation_id") == stages["0"]["generation_id"]):
                    matches.append(p)
            require(matches, f"Missing genuine matching C-007 marker under {source / STATION}")
            marker = sorted(matches)[0]
        state = json.loads(marker.read_text())
        require(state.get("state") == "ready" and state.get("generation_id") and
                state["generation_id"] == stages["0"]["generation_id"], "Stale self-trigger marker")
    evidence.update({"source": str(source), "input": str(input_path), "input_sha256": sha(input_path),
                     "shape": list(frame.shape), "input_provenance": stages,
                     "marker": str(marker) if marker else None,
                     "marker_sha256": sha(marker) if marker else None})
    del frame
    for side, revision in (("before", BASE), ("after", CANDIDATE)):
        try:
            evidence[side] = run_one(repo, scratch, source, input_path, marker,
                                     tag + "-" + side, revision)
        except Exception:
            evidence[side] = {"setup_error": traceback.format_exc()}
    a, b = evidence["before"], evidence["after"]
    if all(x.get("exit_code") == 0 and x.get("output_exists") for x in (a, b)):
        fa, fb = (pd.read_parquet(x["output"]) for x in (a, b))
        evidence["tables"] = compare_tables(fa, fb)
        evidence["metadata"] = compare_metadata(Path(a["root"]), Path(b["root"]))


def main():
    repo = Path(git(Path.cwd(), "rev-parse", "--show-toplevel"))
    require(git(repo, "branch", "--show-current") == BRANCH, "Run from the audit branch")
    require(not git(repo, "status", "--porcelain"), "Audit worktree must be clean")
    require(git(repo, "rev-parse", "HEAD") == git(repo, "rev-parse", "origin/" + BRANCH),
            "Synchronize the audit branch first")
    require(not git(repo, "diff", "--name-only", CANDIDATE, "HEAD", "--", "PIPELINE"),
            "Unexpected substantive change since candidate")
    scratch = Path(tempfile.mkdtemp(prefix="c008-r1-run-", dir=HOME))
    report = scratch / "evidence.json"
    evidence = {"scratch": str(scratch), "python": sys.executable,
                "audit_head": git(repo, "rev-parse", "HEAD"), "populations": {}}
    print("EVIDENCE", report, flush=True)
    for tag, source, filename, shape in (
        ("coin", "c007-coin", "listed_mi0126317171353.parquet", (12137, 490)),
        ("self", "c007-self", "listed_selftrigger_mi0126317171353.parquet", (54347, 406)),
    ):
        result = evidence["populations"][tag] = {}
        try:
            population(repo, scratch, tag, source, filename, shape, result)
        except Exception:
            result["error"] = traceback.format_exc()
        finally:
            report.write_text(json.dumps(evidence, indent=2, default=str) + "\n")
            print(tag, "recorded in", report, flush=True)
    success = all(x.get("tables", {}).get("table_equal") and
                  x.get("tables", {}).get("attrs_equal") and
                  x.get("metadata", {}).get("equal")
                  for x in evidence["populations"].values())
    print("PASS" if success else "CHECK EVIDENCE: incomplete or different", report, flush=True)
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
