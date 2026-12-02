"""Recoverable ordered publication of related simulation artifacts."""

from contextlib import contextmanager
import json
import os
import tempfile
from pathlib import Path


def _sync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _sync_file(path: Path) -> None:
    with path.open("rb") as handle:
        os.fsync(handle.fileno())


class FinalPublication:
    """Stage outputs beside their targets, then replay an ordered rename journal."""

    def __init__(self, journal: Path, targets: list[Path], *, consumable_last: bool = False):
        self.journal = journal
        self.consumable_last = consumable_last
        self.targets = [path.parent.resolve() / path.name for path in targets]
        self.staged = {
            path: path.with_name(f".{path.name}.step-final-staged") for path in self.targets
        }

    def staged_path(self, destination: Path) -> Path:
        return self.staged[destination.parent.resolve() / destination.name]

    def _record(self, state: str) -> None:
        descriptor, name = tempfile.mkstemp(prefix=f".{self.journal.name}.", dir=self.journal.parent)
        temporary = Path(name)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                json.dump({
                    "state": state,
                    "targets": [str(path) for path in self.targets],
                    "consumable_last": self.consumable_last,
                }, handle)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.journal)
            _sync_directory(self.journal.parent)
        finally:
            temporary.unlink(missing_ok=True)

    @contextmanager
    def prepare(self):
        if self.journal.exists():
            raise RuntimeError(f"Unrecovered STEP_FINAL publication: {self.journal}")
        self._record("preparing")
        try:
            yield self
        finally:
            recover_publication(self.journal, preparing_only=True)

    def commit(self) -> None:
        for path in self.staged.values():
            _sync_file(path)
            _sync_directory(path.parent)
        self._record("ready")
        recover_publication(self.journal)


def recover_publication(journal: Path, *, preparing_only: bool = False) -> None:
    if not journal.exists():
        return
    record = json.loads(journal.read_text(encoding="utf-8"))
    state = record["state"]
    if state not in {"preparing", "ready"}:
        raise ValueError(f"Unknown STEP_FINAL publication state {state!r}")
    if state == "ready" and preparing_only:
        return

    publication = FinalPublication(
        journal, [Path(path) for path in record["targets"]],
        consumable_last=record.get("consumable_last", True),
    )
    for destination, staged in publication.staged.items():
        if state == "preparing":
            staged.unlink(missing_ok=True)
        elif staged.exists():
            os.replace(staged, destination)
        elif not destination.exists() and not (publication.consumable_last and destination == publication.targets[-1]):
            raise FileNotFoundError(f"Missing STEP_FINAL publication artifact {destination}")
        # Ingestion can move the public station file immediately after its rename.
        _sync_directory(destination.parent)
    journal.unlink()
    _sync_directory(journal.parent)
