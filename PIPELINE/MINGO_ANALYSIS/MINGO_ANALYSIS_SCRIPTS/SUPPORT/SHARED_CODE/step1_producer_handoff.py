"""Opt-in handoff of one producer-closed DAT to an isolated Step 1 root.

This function is called at a producer's verified close point. It does not
discover files or infer closure from a suffix, mtime, or a quiet directory.
The producer remains responsible for excluding its legacy queue and recording
successful delivery only after this call returns.
"""
from __future__ import annotations

from pathlib import Path

from .step1_operations import station_arguments
from ...STAGES.STAGE_1.EVENT_DATA.ingest_step1 import deliver_sealed_dat


def deliver_closed_output(profile, station, source, *, producer, closed, exclusive,
                          legacy_destination, reprocessing=False):
    """Deliver one file with explicit producer assertions; return destination or None.

    ``None`` means the independent operations profile disables this station.
    A disabled route must keep its historical producer behavior. The caller
    must never treat an exception as completed delivery or retry after a
    mutation failure without inspecting the ingress guard.
    """
    if producer not in {"physical", "hld", "simulation"}:
        raise ValueError("Unknown Stage 0 producer")
    if closed is not True or exclusive is not True:
        raise ValueError("Producer has not established closed exclusive ownership")
    if reprocessing:
        raise ValueError("Reprocessing replacement cannot enter canonical Step 1")
    if producer == "simulation" and station != "0":
        raise ValueError("Simulation must use station 0")
    if producer != "simulation" and station == "0":
        raise ValueError("Physical or HLD output cannot use station 0")
    source = Path(source)
    legacy_destination = Path(legacy_destination)
    if not source.is_absolute() or not legacy_destination.is_absolute():
        raise ValueError("Producer source and legacy destination must be absolute")
    if source.suffix != ".dat" or legacy_destination.name != source.name:
        raise ValueError("Require matching canonical .dat filename")
    argv = station_arguments(profile, station)
    if argv is None:
        return None
    if legacy_destination.exists() or legacy_destination.is_symlink():
        raise FileExistsError("Acquisition already present in legacy queue")
    options = dict(zip(argv[::2], argv[1::2], strict=True))
    config = ({"simulation_registry": options["--simulation-registry"]}
              if station == "0" else {"run_config": options["--run-config"]})
    return deliver_sealed_dat(source, options["--root"], station,
                              int(options["--minimum-free-bytes"]), **config)
