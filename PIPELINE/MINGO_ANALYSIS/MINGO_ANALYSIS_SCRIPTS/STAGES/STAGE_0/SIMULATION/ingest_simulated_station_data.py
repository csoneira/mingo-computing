#!/usr/bin/env python3

"""Ingest simulated events into the station dataflow."""

from __future__ import annotations

import argparse
import csv
import fcntl
import json
import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
import sys

_REPO_IMPORT_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_IMPORT_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_IMPORT_ROOT))
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_repo_root
REPO_ROOT = get_repo_root()
sys.path.insert(0, str(REPO_ROOT))

DEFAULT_SIM_SOURCE_DIR = get_repo_root() / "PIPELINE/MINGO_DIGITAL_TWIN/SIMULATION_OUTPUTS/SIMULATED_DATA/FILES"
REGISTRY_FIELDS = ["basename", "execution_timestamp"]
LIVE_REGISTRY_FILENAME = "imported_basenames.csv"
HISTORY_REGISTRY_FILENAME = "imported_basenames_history.csv"
LOCK_FILENAME = ".ingest_simulated_station_data.lock"
CANONICAL_OWNER_FILENAME = ".canonical-step1-owner.json"


def load_retired_simulation_basenames(repo_root: Path) -> set[str]:
    """Retirement receipts are separate from physical ingestion history."""
    from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.DATA_MAINTENANCE.FILE_FLOW_TRACKER.file_flow_tracker import load_retirement_receipts
    stations = repo_root / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS"
    runtime = repo_root / "CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/FILE_FLOW_TRACKER"
    return set(load_retirement_receipts(0, stations, runtime))


def now_timestamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def write_registry_rows_atomic(registry_path: Path, rows: list[dict[str, str]]) -> None:
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{registry_path.name}.",
        suffix=".tmp",
        dir=str(registry_path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="ascii", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=REGISTRY_FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        tmp_path.replace(registry_path)
    finally:
        try:
            tmp_path.unlink()
        except FileNotFoundError:
            pass


def acquire_lock_or_exit(lock_path: Path, *, canonical: bool = False):
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    handle = lock_path.open("w", encoding="ascii")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        if canonical:
            raise BlockingIOError(f"Simulation ingester busy; canonical source retained: {lock_path}")
        print(f"Another ingest run is active (lock: {lock_path}); skipping this run.")
        raise SystemExit(0)
    return handle


def select_canonical_owner(state_dir: Path, profile: Path, repo_root: Path,
                           source_dir: Path, arguments: list[str] | None) -> dict:
    """Durably exclude future legacy ingester calls under the shared lock.

    Existing ownership must match. A partial marker fails closed, including
    for the legacy default path, and requires explicit manual review.
    """
    marker = state_dir / CANONICAL_OWNER_FILENAME
    base = {"mode": "canonical-step1", "profile": str(profile.resolve(strict=True)),
            "repository_root": str(repo_root), "source_dir": str(source_dir)}
    options = dict(zip(arguments[::2], arguments[1::2], strict=True)) if arguments else {}
    route_root = options.get("--root")
    route_registry = options.get("--simulation-registry")
    if marker.exists() or marker.is_symlink():
        if marker.is_symlink():
            raise RuntimeError("Conflicting or incomplete canonical simulation owner")
        record = json.loads(marker.read_text(encoding="utf-8"))
        if (any(record.get(key) != value for key, value in base.items())
                or not isinstance(record.get("baseline_files"), dict)
                or any(not isinstance(name, str) or not isinstance(signature, list)
                       or len(signature) != 4 for name, signature in record["baseline_files"].items())):
            raise RuntimeError("Conflicting or incomplete canonical simulation owner")
        if route_root is not None:
            if record.get("root") not in (None, route_root) or record.get("registry") not in (None, route_registry):
                raise RuntimeError("Canonical simulation route identity changed")
            if record.get("root") is None:
                record["root"] = route_root
                record["registry"] = route_registry
                descriptor, name = tempfile.mkstemp(prefix=".canonical-owner-", dir=state_dir)
                temporary = Path(name)
                try:
                    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                        json.dump(record, handle, sort_keys=True)
                        handle.write("\n")
                        handle.flush()
                        os.fsync(handle.fileno())
                    os.replace(temporary, marker)
                    _sync_directory(state_dir)
                finally:
                    temporary.unlink(missing_ok=True)
        return record
    generator_lock = source_dir.parent / ".step-final-publication.lock"
    journal = source_dir.parent / ".step-final-publication.json"
    if generator_lock.is_symlink() or not generator_lock.is_file():
        raise ValueError("Missing STEP_FINAL publication lock")
    with generator_lock.open("rb") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise BlockingIOError("STEP_FINAL publication busy; owner not selected") from exc
        if journal.exists() or journal.is_symlink():
            raise RuntimeError("Pending STEP_FINAL publication journal")
        baseline = {}
        for path in source_dir.glob("*.dat"):
            if path.is_symlink() or not path.is_file():
                raise ValueError("Invalid baseline STEP_FINAL DAT")
            info = path.stat()
            baseline[path.name] = [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns]
        record = {**base, "root": route_root, "registry": route_registry,
                  "baseline_files": baseline}
    descriptor = os.open(marker, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        json.dump(record, handle, sort_keys=True)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    _sync_directory(state_dir)
    return record


def _sync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def canonical_next_names(source_dir: Path, owner: dict, state_dir: Path,
                         limit: int) -> list[tuple[Path, tuple[int, ...]]]:
    """Select only post-selection producer FILES, in deterministic order."""
    from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_join_policy import acquisition_timestamp
    if any((state_dir / "canonical_delivery").glob("*.intent.json")):
        raise RuntimeError("Unresolved canonical delivery intent; review before next acquisition")
    if owner.get("root") is None:
        raise BlockingIOError("Canonical simulation route paused by operational profile")
    generator_lock = source_dir.parent / ".step-final-publication.lock"
    journal = source_dir.parent / ".step-final-publication.json"
    if generator_lock.is_symlink() or not generator_lock.is_file():
        raise ValueError("Missing STEP_FINAL publication lock")
    with generator_lock.open("rb") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise BlockingIOError("STEP_FINAL publication busy; no selection") from exc
        if journal.exists() or journal.is_symlink():
            raise RuntimeError("Pending STEP_FINAL publication journal")
        baseline = owner["baseline_files"]
        baseline_aliases = {name.casefold() for name in baseline}
        candidates = []
        from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_0.SIMULATION.canonical_delivery import _identity, _regular
        for path in source_dir.glob("*.dat"):
            if path.name.casefold() in baseline_aliases and path.name not in baseline:
                raise RuntimeError("Baseline STEP_FINAL DAT spelling changed; manual review required")
            if path.name in baseline:
                if path.is_symlink() or not path.is_file():
                    raise ValueError("Invalid baseline STEP_FINAL DAT")
                info = path.stat()
                signature = [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns]
                if signature != baseline[path.name]:
                    raise RuntimeError("Baseline STEP_FINAL DAT changed; manual review required")
            else:
                acquisition_timestamp(path.stem, "0")
                candidates.append((path, _identity(_regular(path))))
        return sorted(candidates, key=lambda entry: (acquisition_timestamp(entry[0].stem, "0"), entry[0].name))[:limit]


def load_imported_basenames(registry_path: Path) -> set[str]:
    imported: set[str] = set()
    if not registry_path.exists():
        return imported
    with registry_path.open("r", encoding="ascii", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            basename = (row.get("basename") or "").strip()
            if basename:
                imported.add(basename)
    return imported


def load_canonical_history_basenames(registry_path: Path) -> set[str]:
    """Read legacy identity evidence without normalizing or silently dropping it."""
    if not registry_path.exists():
        raise FileNotFoundError(f"Missing legacy simulation identity registry: {registry_path}")
    if registry_path.is_symlink() or not registry_path.is_file():
        raise ValueError(f"Invalid legacy simulation registry: {registry_path}")
    with registry_path.open("r", encoding="ascii", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != REGISTRY_FIELDS:
            raise ValueError(f"Unreconciled legacy simulation registry schema: {registry_path}")
        names = set()
        for row in reader:
            if (None in row or not (row.get("basename") or "").strip()
                    or not (row.get("execution_timestamp") or "").strip()):
                raise ValueError(f"Incomplete legacy simulation registry row: {registry_path}")
            names.add(row["basename"].strip())
        return names


def normalize_registry_schema(registry_path: Path) -> int:
    if not registry_path.exists() or registry_path.stat().st_size == 0:
        return 0

    placeholder_timestamp = now_timestamp()
    normalized_rows: list[dict[str, str]] = []
    needs_rewrite = False

    with registry_path.open("r", encoding="ascii", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = reader.fieldnames or []
        has_basename = "basename" in fieldnames
        has_execution_timestamp = "execution_timestamp" in fieldnames
        if not has_basename or not has_execution_timestamp:
            needs_rewrite = True

        for row in reader:
            basename = (row.get("basename") or "").strip()
            if not basename:
                continue
            execution_timestamp = (row.get("execution_timestamp") or "").strip() if has_execution_timestamp else ""
            if not execution_timestamp:
                execution_timestamp = placeholder_timestamp
                needs_rewrite = True
            normalized_rows.append(
                {
                    "basename": basename,
                    "execution_timestamp": execution_timestamp,
                }
            )

    if not needs_rewrite:
        return 0

    write_registry_rows_atomic(registry_path, normalized_rows)
    return len(normalized_rows)


def load_simulation_param_basenames(sim_params_path: Path) -> set[str]:
    basenames: set[str] = set()
    if not sim_params_path.exists():
        return basenames
    with sim_params_path.open("r", encoding="ascii", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = reader.fieldnames or []
        file_name_column = "file_name" if "file_name" in fieldnames else None
        basename_column = "basename" if "basename" in fieldnames else None
        for row in reader:
            raw_name = (row.get(file_name_column) or "").strip() if file_name_column else ""
            if raw_name:
                basenames.add(Path(raw_name).stem)
                continue
            raw_basename = (row.get(basename_column) or "").strip() if basename_column else ""
            if raw_basename:
                basenames.add(Path(raw_basename).stem if raw_basename.endswith(".dat") else raw_basename)
    return basenames


def append_registry_basenames(registry_path: Path, basenames: list[str]) -> None:
    if not basenames:
        return
    write_header = (not registry_path.exists()) or registry_path.stat().st_size == 0
    execution_timestamp = now_timestamp()
    with registry_path.open("a", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=REGISTRY_FIELDS)
        if write_header:
            writer.writeheader()
        writer.writerows(
            {
                "basename": basename,
                "execution_timestamp": execution_timestamp,
            }
            for basename in basenames
        )


def load_task_metadata_basenames(station_root: Path) -> set[str]:
    basenames: set[str] = set()
    step1_root = station_root / "STAGE_1" / "EVENT_DATA" / "STEP_1"
    for task_id in range(1, 6):
        metadata_csv = (
            step1_root
            / f"TASK_{task_id}"
            / "METADATA"
            / f"task_{task_id}_metadata_execution.csv"
        )
        if not metadata_csv.exists():
            continue
        with metadata_csv.open("r", encoding="ascii", newline="") as handle:
            reader = csv.DictReader(handle)
            fieldnames = reader.fieldnames or []
            base_col = None
            for candidate in ("filename_base", "basename", "dat_name", "hld_name"):
                if candidate in fieldnames:
                    base_col = candidate
                    break
            if base_col is None:
                continue
            for row in reader:
                raw = (row.get(base_col) or "").strip()
                if not raw:
                    continue
                basename = Path(raw).stem
                if basename.startswith("mi00"):
                    basenames.add(basename)
    return basenames


def find_ground_truth_basenames(station_root: Path) -> set[str]:
    """Return basenames found in the station downstream file structure.

    Searches the two fixed locations described in the prompt and returns
    a set of filename stems that start with ``mi00``. The caller is
    responsible for filtering the prefix and for any further use.
    """
    truth: set[str] = set()

    # first location: STAGE_0_TO_1/**/*. any file under that tree
    stage01 = station_root / "STAGE_0_TO_1"
    for p in stage01.rglob("*"):
        if p.is_file():
            truth.add(p.stem)

    # second location: STAGE_1/EVENT_DATA/STEP_1/TASK_*/INPUT_FILES/*/*
    step1 = station_root / "STAGE_1" / "EVENT_DATA" / "STEP_1"
    for task in step1.glob("TASK_*"):
        input_base = task / "INPUT_FILES"
        for subdir in input_base.glob("*"):
            if not subdir.is_dir():
                continue
            for f in subdir.glob("*"):
                if f.is_file():
                    truth.add(f.stem)

    # filter by prefix
    return {b for b in truth if b.startswith("mi00")}


def sync_registry_with_ground_truth(registry_path: Path, station_root: Path) -> tuple[int, int]:
    """Ensure ``registry_path`` matches the ground truth set.

    Returns a pair ``(added, removed)`` counts.  The CSV is rewritten
    atomically; existing ``execution_timestamp`` values are preserved for
    basenames that remain, and a fresh timestamp is assigned to new entries.
    """
    truth = find_ground_truth_basenames(station_root)

    existing: dict[str, str] = {}
    if registry_path.exists():
        with registry_path.open("r", encoding="ascii", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                b = (row.get("basename") or "").strip()
                if not b:
                    continue
                ts = (row.get("execution_timestamp") or "").strip()
                existing[b] = ts or now_timestamp()

    truth_set = set(truth)
    existing_set = set(existing.keys())

    to_add = sorted(truth_set - existing_set)
    to_remove = sorted(existing_set - truth_set)

    if to_add or to_remove:
        # build new row list preserving timestamps where available
        new_rows: list[dict[str, str]] = []
        timestamp_now = now_timestamp()
        for b in sorted(truth_set):
            new_rows.append(
                {
                    "basename": b,
                    "execution_timestamp": existing.get(b, timestamp_now),
                }
            )
        write_registry_rows_atomic(registry_path, new_rows)

    return len(to_add), len(to_remove)


def relocate_legacy_root_dat_files(source_dir: Path) -> int:
    if source_dir.name != "FILES":
        return 0
    legacy_root = source_dir.parent
    if legacy_root == source_dir:
        return 0
    moved = 0
    for legacy_dat in sorted(legacy_root.glob("mi0*.dat")):
        if not legacy_dat.is_file():
            continue
        destination = source_dir / legacy_dat.name
        if destination.exists():
            continue
        shutil.move(legacy_dat, destination)
        moved += 1
    return moved



def main() -> None:
    parser = argparse.ArgumentParser(description="Stage 0 simulation: move .dat files into station buffers.")
    parser.add_argument(
        "--source-dir",
        default=DEFAULT_SIM_SOURCE_DIR,
        help="Directory containing simulated .dat files.",
    )
    parser.add_argument("--canonical-profile", type=Path,
                        help="Opt in to canonical Station 0 ownership using an external profile")
    parser.add_argument("--canonical-dat", type=Path,
                        help="One explicitly selected STEP_FINAL-published DAT; never a queue scan")
    parser.add_argument("--canonical-next", action="store_true",
                        help="Deliver up to a bounded number of post-selection STEP_FINAL FILES")
    parser.add_argument("--canonical-max-files", type=int, default=1,
                        help="Maximum new producer FILES to deliver per invocation (1–16; default 1)")
    parser.add_argument("--canonical-repo-root", type=Path,
                        help="Explicit legacy/generator repository root for canonical identity reconciliation")
    args = parser.parse_args()

    if any((args.canonical_profile, args.canonical_dat, args.canonical_repo_root,
            args.canonical_next, args.canonical_max_files != 1)):
        if (not args.canonical_profile or not args.canonical_repo_root
                or bool(args.canonical_dat) == args.canonical_next):
            parser.error("Canonical route requires profile, repository root and exactly one of DAT or --canonical-next")
        if not 1 <= args.canonical_max_files <= 16 or (args.canonical_dat and args.canonical_max_files != 1):
            parser.error("Canonical max files must be 1–16 and only batch mode may exceed one")
        canonical_repo = args.canonical_repo_root
        if not canonical_repo.is_absolute() or canonical_repo.is_symlink() or not canonical_repo.is_dir():
            parser.error("Canonical repository root must be an existing absolute non-symlink directory")
        canonical_repo = canonical_repo.resolve(strict=True)
        source_dir = Path(args.source_dir)
        if not source_dir.is_absolute() or source_dir.is_symlink() or not source_dir.is_dir():
            parser.error("Canonical source directory must already exist and be absolute")
        source_dir = source_dir.resolve(strict=True)
        if source_dir != canonical_repo / "PIPELINE/MINGO_DIGITAL_TWIN/SIMULATION_OUTPUTS/SIMULATED_DATA/FILES":
            parser.error("Canonical source must be STEP_FINAL FILES")
        if args.canonical_dat and (not args.canonical_dat.is_absolute() or args.canonical_dat.parent != source_dir):
            parser.error("Canonical route requires one explicit FILES DAT")
        from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_operations import station_arguments
        arguments = station_arguments(args.canonical_profile, "0")
        if arguments is not None:
            options = dict(zip(arguments[::2], arguments[1::2], strict=True))
            if Path(options["--simulation-registry"]) != source_dir.parent / "step_final_simulation_params.csv":
                parser.error("Canonical route requires STEP_FINAL geometry registry")
            root = Path(options["--root"])
            if root == canonical_repo or root in canonical_repo.parents or canonical_repo in root.parents:
                parser.error("Canonical root must be separate from legacy repository")
        station_root = canonical_repo / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO00"
        state_dir = station_root / "STAGE_0/SIMULATION"
        if not state_dir.is_dir() or state_dir.is_symlink():
            parser.error("Canonical route requires existing isolated producer state")
        lock_handle = acquire_lock_or_exit(state_dir / LOCK_FILENAME, canonical=True)
        try:
            owner = select_canonical_owner(state_dir, args.canonical_profile,
                                           canonical_repo, source_dir, arguments)
            if arguments is None:
                raise BlockingIOError("Canonical simulation route paused by operational profile")
            from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_0.SIMULATION.canonical_delivery import deliver
            names = (load_canonical_history_basenames(state_dir / HISTORY_REGISTRY_FILENAME)
                     | load_canonical_history_basenames(state_dir / LIVE_REGISTRY_FILENAME)
                     | load_task_metadata_basenames(station_root)
                     | find_ground_truth_basenames(station_root))
            retired = load_retired_simulation_basenames(canonical_repo)
            records = state_dir / "canonical_delivery"
            if not records.is_dir() or records.is_symlink():
                raise ValueError("Require initialized canonical delivery state")
            # Do not let explicit-DAT mode bypass the batch interruption fence.
            if any(records.glob("*.intent.json")):
                raise FileExistsError("Unresolved canonical delivery intent; manual review required")
            selected = (canonical_next_names(source_dir, owner, state_dir, args.canonical_max_files)
                        if args.canonical_next else [(args.canonical_dat, None)])
            if not selected:
                print("Canonical simulation status=no_new_file delivered=0", flush=True)
                return
            for source, signature in selected:
                target = deliver(canonical_repo, source_dir, source,
                                 args.canonical_profile, historical_names=names,
                                 retired_names=retired, expected_arguments=arguments,
                                 selected_identity=signature)
                print(f"Canonical simulation delivery complete: {target}", flush=True)
            return
        finally:
            fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)
            lock_handle.close()

    current_path = Path(__file__).resolve()
    master_dir = next(
        (p for p in current_path.parents if p.name == "MINGO_ANALYSIS_SCRIPTS"),
        None,
    )
    if master_dir is None:
        raise RuntimeError(f"Unable to resolve MASTER directory from {current_path}")
    repo_root = get_repo_root()
    # Abort before modifying registries or moving files if a cleanup is unresolved.
    retired_basenames = load_retired_simulation_basenames(repo_root)
    source_dir = Path(args.source_dir).expanduser().resolve()
    source_dir.mkdir(parents=True, exist_ok=True)
    if not source_dir.is_dir():
        raise NotADirectoryError(f"Source path is not a directory: {source_dir}")

    station_root = repo_root / "PIPELINE" / "MINGO_ANALYSIS" / "MINGO_ANALYSIS_STATIONS" / "MINGO00"
    stage0_sim_dir = station_root / "STAGE_0" / "SIMULATION"
    stage01_dir = station_root / "STAGE_0_TO_1"
    stage0_sim_dir.mkdir(parents=True, exist_ok=True)
    stage01_dir.mkdir(parents=True, exist_ok=True)
    lock_handle = acquire_lock_or_exit(stage0_sim_dir / LOCK_FILENAME)
    try:
        if (stage0_sim_dir / CANONICAL_OWNER_FILENAME).exists() or (stage0_sim_dir / CANONICAL_OWNER_FILENAME).is_symlink():
            raise BlockingIOError("Canonical simulation owner selected; legacy delivery excluded")
        relocated = relocate_legacy_root_dat_files(source_dir)

        live_registry_path = stage0_sim_dir / LIVE_REGISTRY_FILENAME
        history_registry_path = stage0_sim_dir / HISTORY_REGISTRY_FILENAME
        sim_params_path = (
            repo_root
            / "PIPELINE" / "MINGO_DIGITAL_TWIN"
            / "SIMULATION_OUTPUTS"
            / "SIMULATED_DATA"
            / "step_final_simulation_params.csv"
        )

        normalized_live_rows = normalize_registry_schema(live_registry_path)
        normalized_history_rows = normalize_registry_schema(history_registry_path)

        imported_history = load_imported_basenames(history_registry_path)
        imported_live = load_imported_basenames(live_registry_path)

        # Bootstrap history from any existing live registry entries.
        history_bootstrap_from_live = sorted(imported_live - imported_history)
        append_registry_basenames(history_registry_path, history_bootstrap_from_live)
        if history_bootstrap_from_live:
            imported_history.update(history_bootstrap_from_live)

        # Recover prior continuity from TASK metadata (historical evidence that
        # files passed through Stage 1).
        metadata_basenames = load_task_metadata_basenames(station_root)
        history_recovered_from_tasks = sorted(metadata_basenames - imported_history)
        append_registry_basenames(history_registry_path, history_recovered_from_tasks)
        if history_recovered_from_tasks:
            imported_history.update(history_recovered_from_tasks)

        moved = 0
        skipped_already_in_history = 0
        skipped_retired = 0
        history_new_from_ingest: list[str] = []
        for dat_file in sorted(source_dir.glob("*.dat")):
            name = dat_file.name
            if not name.startswith("mi00"):
                continue
            basename = dat_file.stem
            if basename in retired_basenames:
                skipped_retired += 1
                continue
            if basename in imported_history:
                skipped_already_in_history += 1
                continue
            dest_path = stage01_dir / dat_file.name
            shutil.move(dat_file, dest_path)
            imported_history.add(basename)
            history_new_from_ingest.append(basename)
            moved += 1

        append_registry_basenames(history_registry_path, history_new_from_ingest)

        # Keep the live registry aligned with files currently in Stage 0/Task 1
        # input locations. This is operational state, not historical continuity.
        added_count, removed_count = sync_registry_with_ground_truth(live_registry_path, station_root)
        live_truth = find_ground_truth_basenames(station_root)
        imported_live_after = load_imported_basenames(live_registry_path)

        # Defensive: ensure live entries also exist in history.
        history_recovered_from_live = sorted(imported_live_after - imported_history)
        append_registry_basenames(history_registry_path, history_recovered_from_live)
        if history_recovered_from_live:
            imported_history.update(history_recovered_from_live)

        sim_param_basenames = load_simulation_param_basenames(sim_params_path)
        sim_params_missing_from_history = len(sim_param_basenames - imported_history)
        source_remaining = len(
            [entry for entry in source_dir.glob("mi00*.dat") if entry.is_file()]
        )

        print(
            f"Moved {moved} .dat files from {source_dir} into {stage01_dir}; "
            f"relocated {relocated} legacy root .dat files into {source_dir}; "
            f"normalized live/history rows={normalized_live_rows}/{normalized_history_rows}; "
            f"history bootstrap_from_live={len(history_bootstrap_from_live)}; "
            f"history recovered_from_tasks={len(history_recovered_from_tasks)}; "
            f"history new_from_ingest={len(history_new_from_ingest)}; "
            f"history recovered_from_live={len(history_recovered_from_live)}; "
            f"source skipped_already_in_history={skipped_already_in_history}; "
            f"source skipped_retired={skipped_retired}; "
            f"live sync added {added_count}, removed {removed_count}, live count={len(live_truth)}; "
            f"history count={len(imported_history)}; "
            f"sim_params_total={len(sim_param_basenames)}, sim_params_missing_from_history={sim_params_missing_from_history}; "
            f"source_remaining={source_remaining}"
        )
    finally:
        fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)
        lock_handle.close()


if __name__ == "__main__":
    main()
