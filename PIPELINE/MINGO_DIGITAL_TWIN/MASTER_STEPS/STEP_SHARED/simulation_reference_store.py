"""Opt-in local reference-product reuse, not a production cache.

Only use a trusted private scratch directory: pickle is not a safe format for
untrusted input. Digests detect accidental corruption, not hostile authorship.
The store never discovers or adopts legacy products, overwrites committed
products, deletes existing data, or modifies simulation publication records.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
from uuid import uuid4

import pandas as pd

from .simulation_plan import _digest


def _sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class ReferenceProductStore:
    """Immutable small products keyed by planned node and exact parent product."""

    def __init__(self, root):
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError("Reference store must be an existing private directory")

    def _address(self, node_id, parent_product_id, *, version=1):
        return self.root / _digest({
            "schema_version": version, "node_id": node_id,
            "parent_product_id": parent_product_id,
        })

    def load(self, node_id, parent_product_id):
        path = self._address(node_id, parent_product_id)
        if path.is_symlink():
            raise ValueError("Unexpected symlink in reference store")
        if not path.exists():
            return None
        receipt_path = path / "receipt.json"
        payload_path = path / "events.pkl"
        if receipt_path.is_symlink() or payload_path.is_symlink():
            raise ValueError("Unexpected symlink in reference product")
        if not receipt_path.is_file() or not payload_path.is_file():
            raise ValueError("Incomplete committed reference product")
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        product_id = receipt.pop("product_id")
        if (
            receipt.get("schema_version") != 1
            or receipt.get("node_id") != node_id
            or receipt.get("parent_product_id") != parent_product_id
            or _digest(receipt) != product_id
        ):
            raise ValueError("Reference product receipt does not match its identity")
        payload = payload_path.read_bytes()
        if hashlib.sha256(payload).hexdigest() != receipt["payload_sha256"]:
            raise ValueError("Reference product payload digest mismatch")
        frame = pd.read_pickle(io.BytesIO(payload))
        if not isinstance(frame, pd.DataFrame) or len(frame) != receipt["row_count"]:
            raise ValueError("Reference product row count or type mismatch")
        return frame, product_id

    def commit(self, node_id, parent_product_id, frame):
        """Publish both files together via a same-filesystem directory rename."""
        destination = self._address(node_id, parent_product_id)
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(destination)
        with tempfile.TemporaryDirectory(prefix=".staging-", dir=self.root) as temporary:
            stage = Path(temporary) / "product"
            stage.mkdir()
            payload = stage / "events.pkl"
            frame.to_pickle(payload)
            with payload.open("rb") as handle:
                content_hash = hashlib.file_digest(handle, "sha256").hexdigest()
                os.fsync(handle.fileno())
            receipt = {
                "schema_version": 1,
                "node_id": node_id,
                "parent_product_id": parent_product_id,
                "realization_id": uuid4().hex,
                "payload_sha256": content_hash,
                "row_count": len(frame),
            }
            product_id = _digest(receipt)
            with (stage / "receipt.json").open("x", encoding="utf-8") as handle:
                json.dump({**receipt, "product_id": product_id}, handle, sort_keys=True)
                handle.flush()
                os.fsync(handle.fileno())
            _sync_directory(stage)
            # A competing completed writer has a nonempty destination, so
            # POSIX rename refuses replacement. No concurrent execution is
            # promised; the loser fails rather than overwriting the winner.
            os.rename(stage, destination)
            _sync_directory(self.root)
        return product_id

    def load_stream(self, node_id, parent_product_id):
        """Open an immutable chunk manifest; verify every declared payload."""
        path = self._address(node_id, parent_product_id, version=2)
        if path.is_symlink():
            raise ValueError("Unexpected symlink in reference store")
        if not path.exists():
            return None
        product = ChunkedReferenceProduct(path, node_id, parent_product_id)
        product.verify()
        return product

    def commit_stream(self, node_id, parent_product_id, frames, metadata, *, max_chunk_rows):
        destination = self._address(node_id, parent_product_id, version=2)
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(destination)
        if type(max_chunk_rows) is not int or not 0 < max_chunk_rows <= 100000:
            raise ValueError("Invalid maximum chunk size")
        with tempfile.TemporaryDirectory(prefix=".staging-", dir=self.root) as temporary:
            stage = Path(temporary) / "product"
            stage.mkdir()
            chunks = []
            for index, frame in enumerate(frames):
                if not isinstance(frame, pd.DataFrame) or len(frame) > max_chunk_rows:
                    raise ValueError("Invalid reference chunk")
                payload = stage / f"part_{index:08d}.pkl"
                frame.to_pickle(payload)
                with payload.open("rb") as handle:
                    digest = hashlib.file_digest(handle, "sha256").hexdigest()
                    os.fsync(handle.fileno())
                chunks.append({"name": payload.name, "sha256": digest, "rows": len(frame)})
            if not chunks:
                raise ValueError("Stream must supply at least an empty schema chunk")
            receipt = {
                "schema_version": 2, "node_id": node_id,
                "parent_product_id": parent_product_id, "realization_id": uuid4().hex,
                "row_count": sum(part["rows"] for part in chunks),
                "max_chunk_rows": max_chunk_rows, "chunks": chunks,
                "metadata": metadata,
            }
            with (stage / "receipt.json").open("x", encoding="utf-8") as handle:
                json.dump({**receipt, "product_id": _digest(receipt)}, handle,
                          sort_keys=True, allow_nan=False)
                handle.flush()
                os.fsync(handle.fileno())
            _sync_directory(stage)
            os.rename(stage, destination)
            _sync_directory(self.root)
        return ChunkedReferenceProduct(destination, node_id, parent_product_id)


class ChunkedReferenceProduct:
    """Small receipt in memory; data are read one verified chunk at a time."""

    def __init__(self, path, node_id, parent_product_id):
        self.path = path
        receipt_path = path / "receipt.json"
        if receipt_path.is_symlink() or not receipt_path.is_file():
            raise ValueError("Incomplete committed stream")
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        self.product_id = receipt.pop("product_id")
        if (receipt.get("schema_version") != 2 or receipt.get("node_id") != node_id
                or receipt.get("parent_product_id") != parent_product_id
                or _digest(receipt) != self.product_id):
            raise ValueError("Stream receipt does not match its identity")
        chunks = receipt["chunks"]
        limit = receipt["max_chunk_rows"]
        if (type(limit) is not int or not 0 < limit <= 100000 or not chunks
                or any(part["name"] != f"part_{i:08d}.pkl"
                       or type(part["rows"]) is not int or not 0 <= part["rows"] <= limit
                       for i, part in enumerate(chunks))
                or sum(part["rows"] for part in chunks) != receipt["row_count"]):
            raise ValueError("Invalid stream chunk manifest")
        self._chunks = chunks
        self.realization_id = receipt["realization_id"]
        self.row_count = receipt["row_count"]
        self.metadata = receipt["metadata"]

    def _path(self, part):
        path = self.path / part["name"]
        if path.is_symlink() or not path.is_file():
            raise ValueError("Missing or invalid stream chunk")
        return path

    def verify(self):
        for part in self._chunks:
            with self._path(part).open("rb") as handle:
                if hashlib.file_digest(handle, "sha256").hexdigest() != part["sha256"]:
                    raise ValueError("Stream chunk digest mismatch")

    def iter_frames(self):
        for part in self._chunks:
            payload = self._path(part).read_bytes()
            if hashlib.sha256(payload).hexdigest() != part["sha256"]:
                raise ValueError("Stream chunk digest mismatch")
            frame = pd.read_pickle(io.BytesIO(payload))
            if not isinstance(frame, pd.DataFrame) or len(frame) != part["rows"]:
                raise ValueError("Stream chunk row count or type mismatch")
            yield frame
