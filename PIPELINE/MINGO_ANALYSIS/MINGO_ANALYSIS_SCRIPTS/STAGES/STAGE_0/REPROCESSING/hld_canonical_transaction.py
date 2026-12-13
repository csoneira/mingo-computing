"""Opt-in single-HLD source transaction. No remote closure authentication.

A separately authorized producer must publish the closure manifest and owner
marker. This adapter verifies their exact contents and local bytes; neither a
filename nor a local hash proves that a remote writer closed its source.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_0.REPROCESSING import hld_export_publish
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_operations import station_arguments
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_launch_policy import station_enabled
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_producer_handoff import deliver_closed_output
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_1.EVENT_DATA import guide_step1

SOFTWARE = Path(__file__).resolve().parent / "UNPACKER_ZERO_STAGE_FILES/software"
REQUIRED_LOOKUPS = ("lookUpTables_RPC.m", "timeCalibrationParametersC001.mat")


def _regular(path: Path) -> os.stat_result:
    if path.is_symlink():
        raise ValueError(f"Symlink path: {path}")
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size <= 0 or info.st_nlink != 1:
        raise ValueError(f"Require nonempty singly linked regular file: {path}")
    return info


def _signature(info: os.stat_result) -> tuple[int, int, int, int]:
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _sync(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _new_json(path: Path, payload: dict) -> None:
    fd, name = tempfile.mkstemp(prefix=".hld-transaction-", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, path, follow_symlinks=False)
        _sync(path.parent)
    finally:
        temporary.unlink(missing_ok=True)


def _read_json(path: Path) -> dict:
    _regular(path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"Invalid JSON object: {path}")
    return payload


def _names(path: Path) -> set[str]:
    if path.is_symlink():
        raise ValueError("Symlink identity manifest")
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Invalid identity manifest")
    names = path.read_text(encoding="utf-8").splitlines()
    if any(not re.fullmatch(r"mi0[1-4]\d{11}", name) for name in names):
        raise ValueError("Invalid historical/retired identity manifest")
    return set(names)


def _run_octave(workspace: Path, selected: str, log: Path) -> None:
    env = dict(os.environ, RPCSYSTEM=f"mingo0{selected[3]}", RPCRUNMODE="oneRun",
               MINGO_HLD_STAGED_EXPORT="1", MINGO_HLD_SELECTED=selected,
               MINGO_HLD_SOURCE_MAT=f"{selected[:-4]}.mat", MINGO_HLD_WORKSPACE=str(workspace))
    with log.open("xb") as output:
        result = subprocess.run(["octave", "--quiet", "--no-gui", "unpackingContinuous.m"],
                                cwd=SOFTWARE, env=env, stdout=output, stderr=subprocess.STDOUT,
                                timeout=180, check=False)
        output.flush()
        os.fsync(output.fileno())
    _sync(log.parent)
    if result.returncode:
        raise RuntimeError(f"Checked Octave unpack failed (exit {result.returncode}); see {log}")


def transact(*, station: str, source: Path, closure: Path, state: Path,
             workspace: Path, lookup: Path, profile: Path, run_config: Path,
             historical: Path, retired: Path, legacy_destination: Path) -> Path:
    """Produce one DAT and hand it off; keep intent and evidence on any error."""
    if station not in ("1", "2", "3", "4"):
        raise ValueError("HLD station must be 1–4")
    source, state, workspace, lookup = map(Path, (source, state, workspace, lookup))
    profile, run_config = Path(profile), Path(run_config)
    if any(not path.is_absolute() for path in (source, closure, state, workspace, lookup,
                                               profile, run_config, historical, retired,
                                               legacy_destination)):
        raise ValueError("All transaction paths must be absolute")
    if not re.fullmatch(rf"mi0{station}\d{{11}}\.hld", source.name):
        raise ValueError("Selected HLD name/station mismatch")
    if source.parent.is_symlink() or state.is_symlink() or lookup.is_symlink():
        raise ValueError("Aliased transaction path")
    state = state.resolve(strict=True)
    lookup = lookup.resolve(strict=True)
    if workspace.parent.resolve(strict=True) != workspace.parent:
        raise ValueError("Aliased HLD workspace parent")
    source = source.parent.resolve(strict=True) / source.name
    if not state.is_dir() or not lookup.is_dir() or workspace.exists() or workspace.is_symlink():
        raise FileExistsError("Require existing private state/lookup and fresh workspace")
    checkout = SOFTWARE.parents[7]
    if any(path == checkout or checkout in path.parents for path in (source, state, lookup, workspace)):
        raise ValueError("HLD transaction paths must be outside checkout")
    if source.parent == state or state in source.parents or lookup in source.parents:
        raise ValueError("Source and state/lookup must be disjoint")
    lock_path = state / ".canonical-hld.lock"
    with lock_path.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise BlockingIOError("HLD transaction owner busy") from exc
        name = source.stem
        intent, receipt = state / f"{name}.intent.json", state / f"{name}.receipt.json"
        if any(path.exists() or path.is_symlink() for path in (intent, receipt)):
            raise FileExistsError("Existing HLD intent/receipt requires review")
        owner = _read_json(state / ".canonical-hld-owner.json")
        manifest = _read_json(Path(closure))
        info = _regular(source)
        digest = _sha256(source)
        if _signature(source.stat()) != _signature(info):
            raise RuntimeError("Selected HLD changed during hashing")
        if manifest != {"version": 1, "producer": "sealed-hld-v1", "station": station,
                        "route": "canonical-step1", "source_path": str(source),
                        "file_name": source.name, "size": info.st_size, "sha256": digest,
                        "closed": True, "exclusive": True, "historical_reconciled": True}:
            raise ValueError("Closure manifest identity/content mismatch")
        if name in _names(Path(historical)) or name in _names(Path(retired)):
            raise FileExistsError("Historical or retired HLD acquisition")
        _regular(profile)
        _regular(run_config)
        argv = station_arguments(profile, station)
        if argv is None:
            raise BlockingIOError("Canonical HLD route paused")
        options = dict(zip(argv[::2], argv[1::2], strict=True))
        if options.get("--run-config") != str(run_config) or not station_enabled(options["--step1-config"], station):
            raise BlockingIOError("Canonical HLD route/config mismatch or excluded")
        root = Path(options["--root"])
        if owner != {"version": 1, "station": station, "route": "canonical-step1",
                     "source_dir": str(source.parent), "profile": str(profile),
                     "run_config": str(run_config), "root": str(root),
                     "legacy_destination": str(legacy_destination),
                     "historical": str(historical), "retired": str(retired),
                     "lookup_dir": str(lookup)}:
            raise ValueError("HLD owner route/source identity mismatch")
        guide_step1.prepare_root(root, station)
        guide_step1.require_free_space(workspace.parent, int(options["--minimum-free-bytes"]), info.st_size * 3)
        if legacy_destination.name != f"{name}.dat" or legacy_destination.exists() or legacy_destination.is_symlink():
            raise FileExistsError("Legacy destination present or mismatched")
        required = (*REQUIRED_LOOKUPS, f"mingo0{station}export2asic.m")
        if set(entry.name for entry in lookup.iterdir()) != set(required):
            raise ValueError("Missing or extra private LUT/calibration file")
        lookup_hashes = {}
        for filename in required:
            _regular(lookup / filename)
            lookup_hashes[filename] = _sha256(lookup / filename)
        _new_json(intent, {"version": 1, "source": str(source), "sha256": digest,
                           "workspace": str(workspace), "station": station,
                           "closure": str(closure), "lookups": lookup_hashes,
                           "status": "started"})
        workspace.mkdir()
        (workspace / "input").mkdir()
        (workspace / "lookUpTables").mkdir()
        for filename in required:
            copied = workspace / "lookUpTables" / filename
            shutil.copyfile(lookup / filename, copied)
            if _sha256(copied) != lookup_hashes[filename]:
                raise RuntimeError("Private lookup changed during copy")
            with copied.open("rb") as stream:
                os.fsync(stream.fileno())
        shutil.copyfile(source, workspace / "input" / source.name)
        if _signature(source.stat()) != _signature(info) or _sha256(workspace / "input" / source.name) != digest:
            raise RuntimeError("Selected HLD changed during private copy")
        with (workspace / "input" / source.name).open("rb") as stream:
            os.fsync(stream.fileno())
        _sync(workspace / "input")
        _sync(workspace / "lookUpTables")
        _sync(workspace)
        _run_octave(workspace, source.name, state / f"{name}.octave.log")
        if _signature(source.stat()) != _signature(info) or _sha256(source) != digest:
            raise RuntimeError("Original HLD changed during decode")
        if _read_json(state / ".canonical-hld-owner.json") != owner or _read_json(Path(closure)) != manifest:
            raise RuntimeError("HLD owner or closure changed during decode")
        var_root = workspace / "system/devices/TRB3" / f"mingo0{station}" / "data/daqData"
        mats = list((var_root / "varData" / f"tmp_{name}").glob("*.mat"))
        if len(mats) != 1 or mats[0].name != f"{name}.mat":
            raise RuntimeError("Exact private MAT missing after checked Octave")
        output = var_root / "asci"
        stage, final = output / f".{name}.dat.hld-stage", output / f"{name}.dat"
        hld_export_publish.publish(stage, final, source.name, f"{name}.mat")
        def after_transfer(target: Path) -> None:
            _new_json(receipt, {"version": 1, "source_hld": str(source),
                                "sha256": digest, "output": str(target),
                                "publisher_receipt": str(output / f".{name}.dat.receipt.json")})
        delivered = deliver_closed_output(profile, station, final, producer="hld",
                                          closed=True, exclusive=True,
                                          legacy_destination=legacy_destination,
                                          legacy_reconciled=True, reprocessing=False,
                                          expected_arguments=argv, after_transfer=after_transfer)
        return delivered


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("station", "sealed-hld", "closure", "state-dir", "workspace",
                 "lookup-dir", "profile", "run-config", "historical-names",
                 "retired-names", "legacy-destination"):
        parser.add_argument(f"--{flag}", required=True)
    args = parser.parse_args()
    target = transact(station=args.station, source=Path(args.sealed_hld),
                      closure=Path(args.closure), state=Path(args.state_dir),
                      workspace=Path(args.workspace), lookup=Path(args.lookup_dir),
                      profile=Path(args.profile), run_config=Path(args.run_config),
                      historical=Path(args.historical_names), retired=Path(args.retired_names),
                      legacy_destination=Path(args.legacy_destination))
    print(target, flush=True)


if __name__ == "__main__":
    main()
