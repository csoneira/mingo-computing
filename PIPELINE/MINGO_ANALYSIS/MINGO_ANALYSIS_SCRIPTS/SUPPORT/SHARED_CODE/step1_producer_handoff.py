"""Opt-in handoff of one producer-closed DAT to an isolated Step 1 root.

This function is called at a producer's verified close point. It does not
discover files or infer closure from a suffix, mtime, or a quiet directory.
The producer remains responsible for excluding its legacy queue and recording
successful delivery only after this call returns.
"""
from __future__ import annotations

from pathlib import Path

from .step1_operations import station_arguments
from .essential_launch_policy import station_enabled
from ...STAGES.STAGE_1.EVENT_DATA.ingest_step1 import deliver_sealed_dat


def deliver_closed_output(profile, station, source, *, producer, closed, exclusive,
                          legacy_destination, legacy_reconciled, reprocessing=False,
                          expected_arguments=None,before_transfer=None,after_transfer=None):
    """Deliver one file after the producer explicitly selects canonical routing.

    A paused or filtered canonical route is a deferred delivery, NOT
    permission to fall back to the legacy queue. Legacy routing is a
    separate explicit producer decision made before invoking this function.
    The caller must never treat an exception as completed delivery or retry
    after a mutation failure without inspecting the ingress guard.
    """
    if producer not in {"physical", "hld", "simulation"}:
        raise ValueError("Unknown Stage 0 producer")
    if closed is not True or exclusive is not True:
        raise ValueError("Producer has not established closed exclusive ownership")
    if legacy_reconciled is not True:
        raise ValueError("Historical acquisition identity has not been reconciled")
    if reprocessing is not False:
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
        raise BlockingIOError("Canonical producer route paused by operational profile")
    if expected_arguments is not None and tuple(argv) != tuple(expected_arguments):
        raise RuntimeError("Canonical operational route changed during preflight")
    options = dict(zip(argv[::2], argv[1::2], strict=True))
    if not station_enabled(options["--step1-config"], station):
        raise BlockingIOError("Canonical producer route excluded by run matrix")
    if legacy_destination.exists() or legacy_destination.is_symlink():
        raise FileExistsError("Acquisition already present in legacy queue")
    config = ({"simulation_registry": options["--simulation-registry"]}
              if station == "0" else {"run_config": options["--run-config"]})
    if before_transfer is not None:
        config["before_transfer"] = before_transfer
    if after_transfer is not None:
        config["after_transfer"] = after_transfer
    return deliver_sealed_dat(source, options["--root"], station,
                              int(options["--minimum-free-bytes"]), **config)
