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

    def _address(self, node_id, parent_product_id):
        return self.root / _digest({
            "schema_version": 1, "node_id": node_id,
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
