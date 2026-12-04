#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Distribute accumulated event files to the next processing step."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Iterable, List, Tuple

import pandas as pd

_REPO_IMPORT_ROOT = Path(__file__).resolve().parents[8]
if str(_REPO_IMPORT_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_IMPORT_ROOT))
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_repo_root
REPO_ROOT = get_repo_root()
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage2_accumulation import write_stage2_csv

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Distribute accumulated_|*.csv files from STAGE_2/EVENT_DATA/ACCUMULATED_EVENTS into "
            "STEP_3/TASK_1_TO_2/<YEAR>/<MONTH>/<DAY>. "
            "Files spanning multiple days are split accordingly."
        )
    )
    parser.add_argument("station", help="Station identifier (e.g. 1, 2, 3, 4)")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show actions without moving or writing files.",
    )
    parser.add_argument(
        "-a",
        "--all",
        action="store_true",
        help="Process files from STAGE_2/EVENT_DATA/ACCUMULATED_EVENTS and the archive directory.",
    )
    parser.add_argument(
        "--archive",
        default="INPUT_FILES",
        help="Directory name (under TASK_1) where processed originals are moved.",
    )
    return parser.parse_args()


def collect_header_lines(path: Path) -> List[str]:
    header_lines: List[str] = []
    with path.open("r", encoding="utf-8") as handle:
        while True:
            pos = handle.tell()
            line = handle.readline()
            if not line:
                break
            if line.startswith("#"):
                header_lines.append(line.rstrip("\n"))
            else:
                # rewind to the start of the first non-comment line
                handle.seek(pos)
                break
    return header_lines


def load_dataframe(path: Path, *, allow_empty: bool = False) -> pd.DataFrame:
    df = pd.read_csv(path, comment="#")
    if "Time" not in df.columns:
        raise ValueError("Column 'Time' not present.")
    df["Time"] = pd.to_datetime(df["Time"], errors="coerce")
    if df.empty and allow_empty:
        return df
    if df["Time"].isna().any():
        raise ValueError("Invalid timestamps in 'Time' column; refuse partial publication.")
    df = df.dropna(subset=["Time"]).sort_values("Time").reset_index(drop=True)
    return df


def ensure_directory(path: Path, dry_run: bool = False) -> None:
    if dry_run:
        if not path.exists():
            print(f"[dry-run] mkdir -p {path}")
        return
    path.mkdir(parents=True, exist_ok=True)



def write_split_file(
    header_lines: Iterable[str],
    dataframe: pd.DataFrame,
    destination: Path,
    dry_run: bool = False,
) -> None:
    ensure_directory(destination.parent, dry_run=dry_run)
    if dry_run:
        print(f"[dry-run] write {destination}")
        return
    write_stage2_csv(dataframe, destination, header_lines)

def split_and_place_file(
    source_file: Path,
    destination_root: Path,
    archive_dir: Path,
    dry_run: bool = False,
) -> Tuple[List[Path], Path]:
    header_lines = collect_header_lines(source_file)
    prefix = "# acquisition_coverage_days="
    coverage_headers = [line for line in header_lines if line.startswith(prefix)]
    if len(coverage_headers) > 1:
        raise ValueError("Duplicate acquisition coverage metadata.")
    coverage = json.loads(coverage_headers[0][len(prefix):]) if coverage_headers else None
    if coverage is not None and (not isinstance(coverage, dict) or not coverage):
        raise ValueError("Empty or invalid acquisition coverage metadata.")
    df = load_dataframe(source_file, allow_empty=coverage is not None)

    df["date_bucket"] = df["Time"].dt.date
    groups = dict(tuple(df.groupby("date_bucket", sort=True)))
    if coverage is not None:
        # Validate all declared days before publishing the first split.
        # Otherwise a malformed later day leaves a partially distributed file.
        for day_key, names in coverage.items():
            parsed_day = pd.Timestamp(day_key)
            if pd.isna(parsed_day) or day_key != parsed_day.strftime("%Y-%m-%d"):
                raise ValueError("Invalid calendar day in coverage metadata.")
            if not isinstance(names, list) or not names or not all(isinstance(n, str) and n for n in names):
                raise ValueError("Invalid acquisition identities in coverage metadata.")
        declared_days = {pd.Timestamp(day).date() for day in coverage}
        if not set(groups) <= declared_days:
            raise ValueError("Accumulated data outside declared coverage days.")
        for day in declared_days:
            groups.setdefault(day, df.iloc[:0].copy())
    grouped = sorted(groups.items())

    base_name = source_file.name
    stripped_name = base_name.replace("accumulated_", "", 1)

    created_files: List[Path] = []
    for index, (date_bucket, group) in enumerate(grouped, start=1):
        year = f"{date_bucket:%Y}"
        month = f"{date_bucket:%m}"
        day = f"{date_bucket:%d}"

        target_dir = destination_root / year / month / day
        ensure_directory(target_dir, dry_run=dry_run)

        if len(grouped) == 1:
            target_name = base_name
        else:
            target_name = f"accumulated_{index}_{stripped_name}"


        destination_path = target_dir / target_name
        day_headers = header_lines
        if coverage is not None:
            day_key = date_bucket.strftime("%Y-%m-%d")
            names = coverage[day_key]
            day_headers = [line for line in header_lines if not line.startswith((prefix, "# source_basenames="))]
            day_headers += ["# source_basenames=" + ";".join(names),
                            prefix + json.dumps({day_key:names}, separators=(",", ":"))]
        write_split_file(day_headers, group.drop(columns=["date_bucket"]), destination_path, dry_run=dry_run)
        created_files.append(destination_path)

    archive_path = archive_dir / base_name
    already_archived = source_file.parent == archive_dir

    if already_archived:
        if dry_run:
            print(f"[dry-run] source already archived at {archive_path}")
    else:
        if not dry_run:
            ensure_directory(archive_dir, dry_run=False)
            shutil.move(str(source_file), str(archive_path))
        else:
            print(f"[dry-run] move {source_file} -> {archive_path}")

    return created_files, archive_path


def main() -> int:
    args = parse_args()
    station = args.station

    station_dir = REPO_ROOT / "PIPELINE" / "MINGO_ANALYSIS" / "MINGO_ANALYSIS_STATIONS" / f"MINGO0{station}"
    step2_to_3_dir = station_dir / "STAGE_2" / "EVENT_DATA" / "ACCUMULATED_EVENTS"
    step3_root = station_dir / "STAGE_2" / "EVENT_DATA" / "STEP_2_DAILY_EVENT_DATA"
    task1_root = step3_root / "TASK_1"
    destination_root = step3_root / "TASK_1_TO_2"
    archive_dir = task1_root / args.archive

    if not step2_to_3_dir.exists():
        print(f"Source directory not found: {step2_to_3_dir}")
        return 1

    ensure_directory(destination_root, dry_run=args.dry_run)
    ensure_directory(archive_dir, dry_run=args.dry_run)

    step2_files = sorted(p for p in step2_to_3_dir.glob("accumulated_*.csv"))
    archive_files: List[Path] = []
    if args.all:
        archive_files = sorted(p for p in archive_dir.glob("accumulated_*.csv"))

    source_files = step2_files + archive_files

    if not source_files:
        print("No accumulated CSV files found to process.")
        return 0

    archive_note = ""
    if archive_files:
        archive_note = f" (including {len(archive_files)} from archive)"

    print(
        f"Processing {len(source_files)} accumulated CSV file(s) for station {station}{archive_note}..."
    )

    failed_files = 0
    for csv_file in source_files:
        print(f"  > {csv_file.name}")
        try:
            created, archived = split_and_place_file(
                csv_file,
                destination_root,
                archive_dir,
                dry_run=args.dry_run,
            )
        except Exception as exc:
            failed_files += 1
            print(f"    ! Failed to distribute {csv_file.name}: {exc}")
            continue

        already_archived = csv_file.parent == archive_dir

        if args.dry_run:
            for target in created:
                print(f"    [dry-run] would create: {target}")
        else:
            for target in created:
                print(f"    Created: {target}")
            if already_archived:
                print(f"    Source already archived at: {archived}")
            else:
                print(f"    Archived original to: {archived}")

    print(f"Distribution complete. Failed files: {failed_files}.")
    return int(failed_files > 0)


if __name__ == "__main__":
    sys.exit(main())
