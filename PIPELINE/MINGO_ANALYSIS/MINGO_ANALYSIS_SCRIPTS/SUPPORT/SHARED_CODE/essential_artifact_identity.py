"""Content identity for essential reconstruction inputs, independent of pandas."""
import hashlib
from pathlib import Path


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def checked_input_sha256(path, expected):
    """Reject changed input rather than publish an unbound completion record."""
    if sha256_file(path) != expected:
        raise ValueError(f"Reconstruction input changed: {path}")
    return expected
