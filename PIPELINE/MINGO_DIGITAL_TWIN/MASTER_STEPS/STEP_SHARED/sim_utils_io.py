
"""Filesystem and dataframe I/O helpers for simulation steps."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import shutil
import tempfile
from typing import Dict, Iterable, List, Optional, Tuple

import pandas as pd


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def param_mesh_lock_path(mesh_path: Path) -> Path:
    return mesh_path.with_name(".param_mesh.lock")


@contextmanager
def param_mesh_lock(mesh_path: Path):
    lock_path = param_mesh_lock_path(mesh_path)
    ensure_dir(lock_path.parent)
    with lock_path.open("a+", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def write_csv_atomic(df: pd.DataFrame, path: Path, *, index: bool = False) -> None:
    ensure_dir(path.parent)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=str(path.parent),
    )
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        df.to_csv(tmp_path, index=index)
        os.replace(tmp_path, path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink()


def _sync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _sync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_text_atomic(path: Path, text: str, *, encoding: str = "utf-8") -> None:
    ensure_dir(path.parent)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=str(path.parent),
    )
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        with tmp_path.open("w", encoding=encoding) as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
        _sync_directory(path.parent)
    finally:
        if tmp_path.exists():
            tmp_path.unlink()


class IncompleteArtifactError(RuntimeError):
    """A declared simulation product could not be read in full."""


def new_chunk_directory(output_dir: Path, name: str) -> Path:
    ensure_dir(output_dir)
    return Path(tempfile.mkdtemp(prefix=f".{name}-", dir=output_dir))


def write_frame_atomic(frame: pd.DataFrame, path: Path, output_format: str) -> None:
    fd, name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    os.close(fd)
    temporary = Path(name)
    try:
        if output_format == "csv":
            frame.to_csv(temporary, index=False)
        elif output_format == "pkl":
            frame.to_pickle(temporary)
        else:
            raise ValueError(f"Unsupported output_format: {output_format}")
        with temporary.open("rb") as handle:
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        _sync_directory(path.parent)
        _sync_directory(path.parent)
    finally:
        temporary.unlink(missing_ok=True)


def _publication_journal(path: Path) -> Path:
    return path.with_name(f".{path.name}.publication.json")


def _require_published(path: Path) -> None:
    if _publication_journal(path).exists():
        raise IncompleteArtifactError(f"Unfinished publication for {path}")


@contextmanager
def prepare_frame_publication(path: Path, metadata: Dict):
    from .publication import FinalPublication, recover_publication

    meta_path = path.with_suffix(path.suffix + ".meta.json")
    journal = _publication_journal(path)
    with param_mesh_lock(path):
        recover_publication(journal)
        with FinalPublication(journal, [meta_path, path]).prepare() as publication:
            yield publication.staged_path(path)
            write_text_atomic(publication.staged_path(meta_path), json.dumps(metadata, indent=2))
            publication.commit()


def sim_run_has_data(path: Path) -> bool:
    return any(path.glob("*.chunks.json")) or any(
        item.is_file() and item.suffix in {".csv", ".pkl"} and not _publication_journal(item).exists()
        for item in path.glob("*") if not item.name.startswith(".")
    )


def load_with_metadata(path: Path) -> Tuple[pd.DataFrame, Dict]:
    if path.name.endswith(".chunks.json"):
        frames, metadata, _ = iter_input_frames(path, None)
        chunks = list(frames)
        return (pd.concat(chunks, ignore_index=True) if chunks else pd.DataFrame()), metadata
    if path.suffix not in {".pkl", ".csv"}:
        raise ValueError(f"Unsupported input format: {path.suffix}")
    with param_mesh_lock(path):
        _require_published(path)
        df = pd.read_pickle(path) if path.suffix == ".pkl" else pd.read_csv(path)
        meta = df.attrs.get("metadata", {}) if path.suffix == ".pkl" else {}
        meta_path = path.with_suffix(path.suffix + ".meta.json")
        if not meta and meta_path.exists():
            meta = json.loads(meta_path.read_text())
        return df, meta


def iter_input_frames(path: Path, chunk_rows: Optional[int]) -> Tuple[Iterable[pd.DataFrame], Dict, bool]:
    if path.name.endswith(".chunks.json"):
        manifest_path = path
    else:
        manifest_path = path.with_suffix(".chunks.json")
    if path.name.endswith(".chunks.json") or manifest_path.exists():
        manifest = json.loads(manifest_path.read_text())
        meta = manifest.get("metadata", {})
        chunk_paths = manifest["chunks"]
        expected = manifest.get("row_count", meta.get("row_count"))
        if "version" in manifest and expected is None:
            raise IncompleteArtifactError(f"Missing row_count in {manifest_path}")
        if not isinstance(chunk_paths, list) or not all(isinstance(item, str) for item in chunk_paths):
            raise IncompleteArtifactError(f"Invalid chunk list in {manifest_path}")
        if len(set(chunk_paths)) != len(chunk_paths):
            raise IncompleteArtifactError(f"Duplicate chunks in {manifest_path}")
        if expected is not None and (type(expected) is not int or expected < 0):
            raise IncompleteArtifactError(f"Invalid row_count in {manifest_path}: {expected!r}")

        def _iter() -> Iterable[pd.DataFrame]:
            total_rows = 0
            for chunk_path in chunk_paths:
                chunk_file = Path(chunk_path)
                try:
                    if chunk_file.suffix == ".csv":
                        frame = pd.read_csv(chunk_file)
                    elif chunk_file.suffix == ".pkl":
                        frame = pd.read_pickle(chunk_file)
                    else:
                        raise ValueError(f"Unsupported chunk format: {chunk_file.suffix}")
                    if not isinstance(frame, pd.DataFrame):
                        raise TypeError("Expected a DataFrame")
                except Exception as exc:
                    raise IncompleteArtifactError(
                        f"Cannot read declared chunk {chunk_file} in {manifest_path}: {exc}"
                    ) from exc
                total_rows += len(frame)
                yield frame
            if expected is not None and total_rows != expected:
                raise IncompleteArtifactError(
                    f"{manifest_path}: expected {expected} rows, read {total_rows}"
                )

        return _iter(), meta, True

    if chunk_rows and path.suffix == ".csv":
        meta_path = path.with_suffix(path.suffix + ".meta.json")
        with param_mesh_lock(path):
            _require_published(path)
            meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
            # Opening the reader under the lock pins this published data generation.
            reader = pd.read_csv(path, chunksize=int(chunk_rows))

        def _stream() -> Iterable[pd.DataFrame]:
            with reader:
                count = 0
                for frame in reader:
                    count += len(frame)
                    yield frame
                expected = meta.get("row_count")
                if expected is not None and count != expected:
                    raise IncompleteArtifactError(f"{path}: expected {expected} rows, read {count}")

        return _stream(), meta, True

    df, meta = load_with_metadata(path)
    return [df], meta, False


def find_latest_data_path(root_dir: Path) -> Optional[Path]:
    """Return the most recently modified data file under root_dir."""
    candidates = []
    for manifest_path in root_dir.rglob("*.chunks.json"):
        chunks = json.loads(manifest_path.read_text())["chunks"]
        if chunks:
            candidates.append(Path(chunks[-1]))
    candidates.extend(
        path for pattern in ("*.pkl", "*.csv") for path in root_dir.rglob(pattern)
        if not path.name.startswith(("part_", ".")) and not _publication_journal(path).exists()
    )
    return max(candidates, key=lambda path: path.stat().st_mtime, default=None)


def find_sim_run_dir(path: Path) -> Optional[Path]:
    """Return the nearest SIM_RUN_* parent directory for a given path."""
    for parent in path.parents:
        if parent.name.startswith("SIM_RUN_"):
            return parent
    return None


def write_chunked_output(
    df_iter: Iterable[pd.DataFrame],
    output_dir: Path,
    out_stem: str,
    output_format: str,
    chunk_rows: int,
    metadata: Dict,
) -> Tuple[Path, Optional[pd.DataFrame], int]:
    chunks_dir_name = out_stem if out_stem.endswith("_chunks") else f"{out_stem}_chunks"
    chunks_dir = new_chunk_directory(output_dir, chunks_dir_name)

    chunk_paths: List[str] = []
    buffer: List[pd.DataFrame] = []
    buffered_rows = 0
    full_chunks = 0
    last_chunk: Optional[pd.DataFrame] = None

    def flush_chunk(chunk_df: pd.DataFrame) -> None:
        nonlocal full_chunks, last_chunk
        chunk_path = chunks_dir / f"part_{full_chunks:04d}.{output_format}"
        write_frame_atomic(chunk_df, chunk_path, output_format)
        chunk_paths.append(str(chunk_path))
        full_chunks += 1
        last_chunk = chunk_df

    def maybe_flush_buffer() -> None:
        nonlocal buffer, buffered_rows
        while buffered_rows >= chunk_rows:
            chunk_df = pd.concat(buffer, ignore_index=True)
            out_df = chunk_df.iloc[:chunk_rows].copy()
            remainder = chunk_df.iloc[chunk_rows:].copy()
            flush_chunk(out_df)
            buffer = [remainder] if not remainder.empty else []
            buffered_rows = len(remainder)

    total_rows = 0
    for df in df_iter:
        if df.empty:
            continue
        total_rows += len(df)
        buffer.append(df)
        buffered_rows += len(df)
        maybe_flush_buffer()

    if buffered_rows > 0:
        flush_chunk(pd.concat(buffer, ignore_index=True))
        buffered_rows = 0
        buffer = []

    row_count = total_rows
    manifest = {
        "version": 1,
        "chunks": chunk_paths,
        "row_count": row_count,
        "metadata": metadata,
    }
    manifest_path = output_dir / f"{out_stem}.chunks.json"
    write_text_atomic(manifest_path, json.dumps(manifest, indent=2))
    return manifest_path, last_chunk, row_count


def save_with_metadata(df: pd.DataFrame, path: Path, metadata: Dict, output_format: str) -> None:
    if output_format == "pkl":
        df.attrs["metadata"] = metadata
    with prepare_frame_publication(path, metadata) as staged_path:
        write_frame_atomic(df, staged_path, output_format)


def reset_dir(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)
    ensure_dir(path)
