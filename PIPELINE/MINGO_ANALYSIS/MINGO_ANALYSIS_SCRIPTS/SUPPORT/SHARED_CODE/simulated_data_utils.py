
"""Provide shared helpers for loading simulated event data."""

from __future__ import annotations

from functools import lru_cache
import json
import math
from pathlib import Path
from typing import Optional, Tuple, List

import pandas as pd

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.path_config import get_repo_root


DATAFLOW_ROOT = get_repo_root()

SIM_PARAMS_DEFAULT = DATAFLOW_ROOT / "PIPELINE" / "MINGO_DIGITAL_TWIN" / "SIMULATION_OUTPUTS" / "SIMULATED_DATA" / "step_final_simulation_params.csv"

SIM_DATA_DIR = DATAFLOW_ROOT / "PIPELINE" / "MINGO_DIGITAL_TWIN" / "SIMULATION_OUTPUTS" / "SIMULATED_DATA"
SIM_DATA_FILES_DIR = SIM_DATA_DIR / "FILES"


@lru_cache(maxsize=16)
def _read_sim_params_csv_cached(path_text: str, mtime_ns: int, size: int) -> pd.DataFrame:
    """Read simulation parameters CSV and cache by path + file identity."""
    return pd.read_csv(path_text)


def _load_sim_params_df(sim_params_path: Path) -> Optional[pd.DataFrame]:
    path = Path(sim_params_path)
    if not path.exists():
        return None
    stat = path.stat()
    return _read_sim_params_csv_cached(str(path), stat.st_mtime_ns, stat.st_size)


def _normalize_param_hash(value: object) -> Optional[str]:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except TypeError:
        pass
    text = str(value).strip()
    return text or None


def extract_param_hash_from_dat(dat_path: Path) -> Optional[str]:
    try:
        with dat_path.open("r", encoding="ascii") as handle:
            first_line = handle.readline().strip()
    except FileNotFoundError:
        return None

    if not first_line.startswith("#"):
        return None
    if first_line.startswith("# param_hash="):
        value = first_line.split("=", 1)[1].strip()
        return value or None
    return None


def find_simulated_dat_path(basename_no_ext: str, base_directory: Path) -> Optional[Path]:
    filename = f"{basename_no_ext}.dat"
    candidate_dirs = [
        base_directory / "STEP_1" / "TASK_1" / "INPUT_FILES" / "COMPLETED_DIRECTORY",
        base_directory / "STEP_1" / "TASK_1" / "INPUT_FILES" / "PROCESSING_DIRECTORY",
        base_directory / "STEP_1" / "TASK_1" / "INPUT_FILES" / "UNPROCESSED_DIRECTORY",
        base_directory / "STAGE_0_TO_1",
        SIM_DATA_FILES_DIR,
        SIM_DATA_DIR,
    ]
    for directory in candidate_dirs:
        candidate = directory / filename
        if candidate.exists():
            return candidate
    return None


def extract_param_hash_from_parquet(parquet_path: Path) -> Optional[str]:
    try:
        import pyarrow.parquet as pq
    except ImportError:
        return None
    try:
        parquet = pq.ParquetFile(parquet_path)
    except Exception:
        return None
    if parquet.metadata is None or parquet.metadata.num_row_groups == 0:
        return None
    if "param_hash" not in parquet.schema.names:
        return None
    for row_group in range(parquet.metadata.num_row_groups):
        try:
            table = parquet.read_row_group(row_group, columns=["param_hash"])
        except Exception:
            continue
        values = table.column("param_hash").to_pylist()
        for value in values:
            normalized = _normalize_param_hash(value)
            if normalized:
                return normalized
    return None


def load_simulated_z_positions(
    param_hash: str,
    sim_params_path: Path = SIM_PARAMS_DEFAULT,
) -> Optional[List[float]]:
    sim_params = _load_sim_params_df(sim_params_path)
    if sim_params is None:
        return None
    if "param_hash" not in sim_params.columns:
        return None
    columns = [f"z_plane_{plane}" for plane in range(1, 5)]
    if not set(columns).issubset(sim_params.columns):
        return None
    matches = sim_params.loc[sim_params["param_hash"] == param_hash, columns].drop_duplicates()
    if len(matches) > 1:
        raise ValueError(f"Conflicting geometries for param_hash={param_hash}")
    if matches.empty:
        return None
    try:
        positions = [float(value) for value in matches.iloc[0]]
    except (TypeError, ValueError):
        return None
    return positions if all(math.isfinite(value) for value in positions) else None


def load_simulated_efficiencies(
    param_hash: str,
    sim_params_path: Path = SIM_PARAMS_DEFAULT,
) -> Optional[List[float]]:
    sim_params = _load_sim_params_df(sim_params_path)
    if sim_params is None:
        return None
    if "param_hash" not in sim_params.columns or "efficiencies" not in sim_params.columns:
        return None
    matches = sim_params[sim_params["param_hash"] == param_hash]
    if matches.empty:
        return None
    vectors = set()
    for raw in matches["efficiencies"]:
        try:
            parsed = json.loads(raw) if isinstance(raw, str) else raw
            if len(parsed) != 4:
                return None
            vector = tuple(float(value) for value in parsed)
        except (TypeError, ValueError):
            return None
        if not all(math.isfinite(value) for value in vector):
            return None
        vectors.add(vector)
    if len(vectors) > 1:
        raise ValueError(f"Conflicting efficiencies for param_hash={param_hash}")
    return list(vectors.pop())


def uniform_event_geometry(frame: pd.DataFrame, source: str) -> Optional[List[float]]:
    from .input_file_config import validate_detector_z

    vectors = []
    for prefix in ("z_p", "z_P"):
        columns = [f"{prefix}{plane}" for plane in range(1, 5)]
        present = set(columns) & set(frame.columns)
        if not present:
            continue
        if len(present) != 4:
            raise ValueError(f"{source}: incomplete {prefix}* detector geometry columns.")
        raw_values = frame[columns]
        if raw_values.empty or raw_values.isna().all().all():
            continue
        values = raw_values.apply(pd.to_numeric, errors="coerce")
        if not values.map(math.isfinite).all().all():
            raise ValueError(f"{source}: invalid {prefix}* detector geometry values.")
        distinct = values.drop_duplicates()
        if len(distinct) != 1:
            raise ValueError(f"{source}: inconsistent {prefix}* detector geometry.")
        vectors.append(validate_detector_z(distinct.iloc[0].tolist(), source=source).tolist())
    if not vectors:
        return None
    if any(vector != vectors[0] for vector in vectors[1:]):
        raise ValueError(f"{source}: conflicting canonical and legacy detector geometry.")
    return vectors[0]


def load_simulated_z_positions_for_file(
    basename_no_ext: str,
    sim_params_path: Path = SIM_PARAMS_DEFAULT,
) -> Tuple[Optional[List[float]], Optional[str]]:
    sim_params = _load_sim_params_df(sim_params_path)
    if sim_params is None:
        return None, None
    if "file_name" not in sim_params.columns:
        return None, None
    file_name = basename_no_ext if basename_no_ext.endswith(".dat") else f"{basename_no_ext}.dat"
    matches = sim_params[sim_params["file_name"] == file_name]
    if matches.empty:
        return None, None
    if len(matches) > 1:
        raise ValueError(f"Multiple simulation parameter records for {file_name}")
    row = matches.iloc[0]
    param_hash = _normalize_param_hash(row.get("param_hash"))
    try:
        z_positions = [
            float(row["z_plane_1"]),
            float(row["z_plane_2"]),
            float(row["z_plane_3"]),
            float(row["z_plane_4"]),
        ]
    except (KeyError, TypeError, ValueError):
        return None, param_hash
    return (z_positions if all(math.isfinite(value) for value in z_positions) else None), param_hash


def resolve_simulated_z_positions(
    basename_no_ext: str,
    base_directory: Path,
    sim_params_path: Optional[Path] = None,
    dat_path: Optional[Path] = None,
    parquet_path: Optional[Path] = None,
    param_hash: Optional[str] = None,
) -> Tuple[Optional[List[float]], Optional[str]]:
    basename_no_ext = basename_no_ext.removeprefix("selftrigger_")
    if not basename_no_ext.startswith("mi00"):
        return None, None
    if sim_params_path is None:
        sim_params_path = SIM_PARAMS_DEFAULT

    file_z, file_hash = load_simulated_z_positions_for_file(basename_no_ext, sim_params_path)
    if file_z is not None:
        return file_z, file_hash or _normalize_param_hash(param_hash)

    best_hash: Optional[str] = None

    param_hash = _normalize_param_hash(param_hash)
    if param_hash is None and parquet_path is not None:
        param_hash = extract_param_hash_from_parquet(parquet_path)

    if param_hash:
        best_hash = param_hash
        z_positions = load_simulated_z_positions(param_hash, sim_params_path)
        if z_positions is not None:
            return z_positions, param_hash
        # Hash found but no matching CSV row — fall through to file_name lookup.

    if best_hash is None:
        if dat_path is None:
            dat_path = find_simulated_dat_path(basename_no_ext, base_directory)
        if dat_path is not None:
            dat_hash = _normalize_param_hash(extract_param_hash_from_dat(dat_path))
            if dat_hash:
                best_hash = dat_hash
                z_positions = load_simulated_z_positions(dat_hash, sim_params_path)
                if z_positions is not None:
                    return z_positions, dat_hash
                # Hash found but no matching CSV row — fall through.

    resolved_hash = best_hash or file_hash
    if resolved_hash:
        # A temporarily absent acquisition can reappear after registry pruning.
        # Recover only a record tied to this exact file and its recorded hash.
        archive = _load_sim_params_df(
            sim_params_path.with_name(f"rejected_{sim_params_path.name}")
        )
        columns = [f"z_plane_{plane}" for plane in range(1, 5)]
        if archive is not None and {
            "file_name", "param_hash", "reject_reason", *columns
        }.issubset(archive.columns):
            matches = archive.loc[
                archive["file_name"].eq(f"{basename_no_ext}.dat")
                & archive["param_hash"].eq(resolved_hash)
                & archive["reject_reason"].eq("not_found_in_live_or_metadata"),
                columns,
            ].drop_duplicates()
            if len(matches) > 1:
                raise ValueError(f"{basename_no_ext}: conflicting archived simulation geometries")
            if len(matches) == 1:
                from .input_file_config import validate_detector_z

                positions = validate_detector_z(matches.iloc[0].tolist(), source=basename_no_ext)
                return positions.tolist(), resolved_hash
        return None, resolved_hash
    return None, None
