"""Read existing Task 4 products and publish a slowness and provenance PDF."""
import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import textwrap
from datetime import datetime, timedelta, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import LogNorm
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import yaml

REPO = Path(__file__).resolve().parents[4]
STATIONS = Path("PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS")
SIM = Path("PIPELINE/MINGO_DIGITAL_TWIN/SIMULATION_OUTPUTS/SIMULATED_DATA")
SNAPSHOTS = Path("CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/CONFIG_FILES")
EXEC = ["filename_base", "execution_timestamp", "code_commit_id", "config_snapshot_id"]
GEOMETRY = [f"z_p{i}" for i in range(1, 5)]
COLUMNS = ["event_id", "param_hash", "event_theta", "event_tim_s", "event_det_s",
           "event_s", "tt_task0_acq", "event_tim_timtrack_converged", *GEOMETRY]
ANGLES = np.arange(0, 81, 5)
RATIOS = np.linspace(0, 2, 81)
NORM = LogNorm(0.001, 1)
VERSIONS = ("Previous", "Corrected")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO)


def metadata(stage, task):
    path = stage / f"TASK_{task}/METADATA/task_{task}_metadata_execution.csv"
    frame = pd.read_csv(path, usecols=EXEC, dtype=str).dropna()
    frame["time"] = pd.to_datetime(frame.execution_timestamp, format="%Y-%m-%d_%H.%M.%S",
                                  utc=True, errors="coerce")
    return frame


def embedded_task4_record(path):
    parquet = pq.ParquetFile(path)
    attrs = json.loads((parquet.schema_arrow.metadata or {}).get(b"pandas", b"{}")).get("attributes", {})
    return attrs.get("reconstruction_provenance", {}).get("4")


def locate_products(stage, executions, commits, include_task5_errors=False, cutoff=None):
    """Resolve stage executions from embedded identity or legacy file timestamps."""
    found = {}
    paths = sorted(stage.glob("TASK_5/INPUT_FILES/*/fitted_*.parquet"))
    paths += sorted(stage.glob("TASK_4/OUTPUT_FILES/**/fitted_*.parquet"))
    records = {name: rows for name, rows in executions.groupby("filename_base")
               if rows.code_commit_id.isin(commits).any()}
    for path in paths:
        name = path.stem.removeprefix("fitted_")
        if name not in records or (path.parent.name == "ERROR_DIRECTORY" and
                                  not include_task5_errors):
            continue
        try:
            stamp = path.stat()
        except FileNotFoundError:
            continue
        mtime = pd.Timestamp(stamp.st_mtime_ns, unit="ns", tz="UTC")
        if cutoff is not None and mtime > cutoff:
            continue
        rows = records[name]
        try:
            embedded = embedded_task4_record(path)
        except (OSError, ValueError):
            continue
        if embedded:
            rows = rows.loc[rows.code_commit_id.eq(embedded["code_commit_id"])
                            & rows.config_snapshot_id.eq(embedded["config_snapshot_id"])]
        embedded_timestamp = embedded.get("execution_timestamp") if embedded else None
        if embedded_timestamp:
            candidates = rows.loc[rows.execution_timestamp.eq(embedded_timestamp)]
        else:
            seconds = stamp.st_mtime
            lower = datetime.fromtimestamp(seconds, tz=timezone.utc) - timedelta(seconds=90)
            upper = datetime.fromtimestamp(seconds, tz=timezone.utc) + timedelta(seconds=90)
            candidates = rows.loc[rows.time.between(lower, upper)]
        pairs = candidates[["code_commit_id", "config_snapshot_id"]].drop_duplicates()
        if len(pairs) != 1 or pairs.iloc[0].code_commit_id not in commits:
            continue
        row = candidates.iloc[(candidates.time - mtime).abs().argmin()]
        if name not in found or stamp.st_mtime > found[name][1].st_mtime:
            found[name] = (path, stamp, row)
    return found


def check_identity(frame, name):
    ids = pd.to_numeric(frame.event_id, errors="raise")
    if ids.isna().any() or (~ids.between(1, 2**53 - 1)).any() or (ids % 1 != 0).any():
        raise ValueError(f"{name} has invalid acquisition event IDs")
    if ids.duplicated().any():
        raise ValueError(f"{name} has duplicate acquisition event IDs")
    frame["event_id"] = ids.astype("int64")


def require_identity(frame, column, expected):
    if frame[column].isna().any() or set(frame[column].astype(str)) != {str(expected)}:
        raise ValueError(f"Acquisition identity mismatch in {column}")


def truth_speed(entry):
    """Prefer effective lineage, falling back to the historical publication archive."""
    raw = entry.get("effective_upstream_physics_json")
    if isinstance(raw, str) and raw:
        physics = json.loads(raw)
        speed = float(physics.get("STEP_2", {}).get(
            "c_mm_per_ns", physics.get("STEP_1", {}).get("c_mm_per_ns")
        ))
        if not np.isfinite(speed) or speed <= 0:
            raise ValueError("Invalid effective propagation speed")
        return speed, "effective upstream physics"

    root = REPO / SNAPSHOTS / "simulation_scripts/SNAPSHOTS"
    published = pd.Timestamp(entry.execution_time)
    available = []
    for path in root.glob("SIM-*/manifest.json"):
        manifest = json.loads(path.read_text())
        created = pd.Timestamp(manifest["created_at_utc"])
        if created <= published:
            available.append((created, path.parent))
    if not available:
        raise ValueError("No simulation configuration snapshot before publication")
    _, snapshot = max(available)
    settings = {}
    for step in (1, 2):
        paths = list(snapshot.glob(f"FILES/*/STEP_{step}/config_step_{step}_physics.yaml"))
        if len(paths) != 1:
            raise ValueError(f"STEP {step} physics configuration missing or ambiguous in {snapshot.name}")
        settings.update(yaml.safe_load(paths[0].read_text()))
    speed = float(settings["c_mm_per_ns"])
    if not np.isfinite(speed) or speed <= 0:
        raise ValueError("Invalid configured propagation speed")
    return speed, snapshot.name


def load_product(path, stamp, record, params, version, with_truth):
    table = pq.ParquetFile(path)
    frame = table.read(columns=COLUMNS).to_pandas()
    provenance = frame.attrs.get("reconstruction_provenance", {}).get("4")
    if provenance and (provenance["code_commit_id"], provenance["config_snapshot_id"]) != (
        record.code_commit_id, record.config_snapshot_id
    ):
        raise ValueError("Embedded Task 4 provenance disagrees with execution metadata")
    current_stat = path.stat()
    if (current_stat.st_ino, current_stat.st_mtime_ns) != (stamp.st_ino, stamp.st_mtime_ns):
        raise ValueError("Artifact changed during read")
    name = record.filename_base
    check_identity(frame, name)
    geometry = frame[GEOMETRY].drop_duplicates()
    if len(geometry) != 1 or not np.isfinite(geometry.to_numpy(dtype=float)).all():
        raise ValueError("Missing or mixed detector geometry")
    z = geometry.iloc[0].to_numpy(dtype=float)
    gaps = tuple(np.round(np.diff(z), 6))
    selected = (pd.to_numeric(frame.tt_task0_acq, errors="coerce").eq(1234)
                & frame.event_tim_timtrack_converged.eq(int(version == "Corrected"))
                & np.isfinite(frame[["event_tim_s", "event_det_s", "event_s", "event_theta"]]).all(axis=1)
                & frame[["event_tim_s", "event_det_s", "event_s"]].gt(0).all(axis=1)
                & frame.event_theta.between(0, np.pi / 2))
    total = len(frame)
    frame = frame.loc[selected].copy()
    frame["reconstructed"] = np.rad2deg(frame.event_theta)
    frame["TimTrack / detached"] = frame.event_tim_s / frame.event_det_s
    detail = dict(file=name, version=version, geometry_gaps_mm=gaps, rows=total,
                  events=len(frame), snapshot=record.config_snapshot_id, sha=record.code_commit_id,
                  task4_execution=record.execution_timestamp,
                  artifact_mtime_utc=pd.Timestamp(stamp.st_mtime_ns, unit="ns", tz="UTC").isoformat(),
                  artifact=str(path.relative_to(REPO)),
                  parquet_attributes=json.loads((table.schema_arrow.metadata or {}).get(
                      b"pandas", b"{}")).get("attributes", {}))
    if with_truth:
        matches = params.loc[params.file_name.eq(f"{name}.dat")]
        if len(matches) != 1:
            raise ValueError("Expected one STEP FINAL acquisition record")
        entry = matches.iloc[0]
        if entry.sidecar_file_name != f"sidecar_{name}.parquet":
            raise ValueError("Acquisition registry sidecar name disagrees with artifact")
        truth = pd.read_parquet(REPO / SIM / "FILES_SIDECARS" / entry.sidecar_file_name)
        check_identity(truth, entry.sidecar_file_name)
        require_identity(truth, "file_name", entry.file_name)
        for column in ("param_hash", "file_id", "simulation_run_id"):
            if column in truth:
                require_identity(truth, column, entry[column])
        require_identity(frame, "param_hash", entry.param_hash)
        registry_z = entry[[f"z_plane_{i}" for i in range(1, 5)]].to_numpy(dtype=float)
        if not np.allclose(np.diff(registry_z), gaps):
            raise ValueError("Registry and reconstruction geometry disagree")
        frame = frame.merge(truth[["event_id", "Theta_gen"]], on="event_id",
                            how="left", validate="one_to_one")
        if not (np.isfinite(frame.Theta_gen).all() and frame.Theta_gen.between(0, np.pi / 2).all()):
            raise ValueError("Incomplete or invalid generated angles for selected events")
        speed, snapshot = truth_speed(entry)
        frame["generated"] = np.rad2deg(frame.Theta_gen)
        for method, column in (("TimTrack", "event_tim_s"), ("Detached", "event_det_s"),
                               ("Combined", "event_s")):
            frame[f"{method} / truth"] = frame[column] * speed
        detail.update(sim_snapshot=snapshot, true_slowness_ns_per_mm=1/speed,
                      flux=float(entry.flux_cm2_min), efficiency=entry.efficiencies,
                      trigger=entry.trigger_combinations, cos_n=float(entry.cos_n))
    return frame, detail


def draw_panel(ax, frame, angle, ratio, *, theory):
    centers = (ANGLES[:-1] + ANGLES[1:]) / 2
    ax.set(xlim=(ANGLES[0], ANGLES[-1]), ylim=(RATIOS[0], RATIOS[-1]),
           xlabel=f"{angle.capitalize()} zenith [deg]", ylabel=ratio)
    ax.axhline(1, color="black", ls=":", lw=1.1, label="Unity")
    if theory:
        ax.plot(ANGLES, 1 / (1 + np.sin(np.deg2rad(ANGLES))**2), "--",
                lw=1.1, color="#dc543c", label="Previous TimTrack prediction")
    if frame.empty:
        ax.text(.5, .82, "No verified artifacts in this cohort", ha="center",
                transform=ax.transAxes, fontsize=9)
        return []
    x, y = frame[angle].to_numpy(), frame[ratio].to_numpy()
    counts = np.histogram(x, ANGLES)[0]
    hist = np.histogram2d(x, y, (ANGLES, RATIOS))[0]
    density = np.divide(hist, counts[:, None], out=np.zeros_like(hist),
                        where=counts[:, None] > 0)
    ax.pcolormesh(ANGLES, RATIOS, np.ma.masked_equal(density.T, 0), cmap="Blues", norm=NORM)
    bin_ids = np.minimum(np.searchsorted(ANGLES, x, side="right") - 1, len(centers)-1)
    quantiles = np.array([np.quantile(y[bin_ids == i], [.16, .50, .84])
                          if n else [np.nan] * 3 for i, n in enumerate(counts)])
    ax.fill_between(centers, quantiles[:, 0], quantiles[:, 2], color="#197977", alpha=.22)
    ax.plot(centers, quantiles[:, 1], "o-", color="#075b57", ms=2.8, lw=1.3,
            label="Median and central 68%")
    for center, count in zip(centers, counts):
        ax.text(center, .015, str(count), transform=ax.get_xaxis_transform(),
                ha="center", va="bottom", fontsize=5.1)
    return [dict(angle_low=int(ANGLES[i]), angle_high=int(ANGLES[i+1]), n=int(n),
                 q16=float(lo), median=float(mid), q84=float(hi))
            for i, (n, (lo, mid, hi)) in enumerate(zip(counts, quantiles)) if n]


def plot_page(pdf, title, products, panels, summaries, cohorts):
    fig, axes = plt.subplots(len(panels), 2, figsize=(11.7, 3.2 * len(panels) + 1.8),
                            squeeze=False)
    for j, version in enumerate(VERSIONS):
        pairs = [(frame, detail) for frame, detail in products if detail["version"] == version]
        frame = pd.concat([frame for frame, _ in pairs], ignore_index=True) if pairs else pd.DataFrame()
        identities = sorted({f'{d["snapshot"]} · {d["sha"][:7]}' for _, d in pairs}
                            or set(cohorts.get(version, [])))
        axes[0, j].set_title(f"{version}   |   {len(pairs)} files, {len(frame):,} events\n"
                             + "\n".join(identities), fontsize=8)
        for i, (angle, ratio) in enumerate(panels):
            bins = draw_panel(axes[i, j], frame, angle, ratio, theory=ratio.endswith("detached"))
            summaries.append(dict(group=title, version=version, angle=angle, ratio=ratio, bins=bins))
    fig.suptitle(title, fontsize=13)
    fig.subplots_adjust(left=.085, bottom=.23 if len(panels) == 1 else .16, right=.9, top=.87, wspace=.23, hspace=.45)
    bar = fig.colorbar(plt.cm.ScalarMappable(norm=NORM, cmap="Blues"), ax=axes, pad=.025)
    bar.set_label("Fraction of events in each angular bin per ratio cell")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, fontsize=8, bbox_to_anchor=(.5, .065))
    fig.text(.5, .035, "Bottom labels give event counts. Quantiles include ratios outside the displayed range.",
             ha="center", fontsize=8)
    pdf.savefig(fig)
    plt.close(fig)


def text_page(pdf, title, paragraphs):
    fig = plt.figure(figsize=(8.27, 11.69))
    fig.text(.075, .94, title, fontsize=16, weight="bold")
    blocks = [textwrap.wrap(paragraph, width=93) for paragraph in paragraphs]
    step = min(.0185, (.83 - len(blocks) * .014) / sum(map(len, blocks)))
    font_size = min(9, 9 * step / .015)
    y = .895
    for lines in blocks:
        fig.text(.075, y, "\n".join(lines), fontsize=font_size, va="top", linespacing=1.45)
        y -= step * len(lines) + .014
    pdf.savefig(fig)
    plt.close(fig)


def summarize(products):
    lines = []
    for version in VERSIONS:
        frames = [frame for frame, detail in products if detail["version"] == version]
        if not frames:
            lines.append(f"{version}: 0 verified files and 0 events.")
            continue
        data = pd.concat(frames)
        lines.append(f"{version}: {len(frames)} files and {len(data):,} selected events "
                     f"({int(data.reconstructed.between(0, 80).sum()):,} in plotted zenith range).")
        for angle in ("reconstructed", "generated"):
            if angle not in data:
                continue
            for low, high in ((10, 20), (35, 45), (50, 60)):
                group = data.loc[data[angle].ge(low) & data[angle].lt(high)]
                if len(group):
                    median = group["TimTrack / detached"].median()
                    prediction = np.median(1 / (1 + np.sin(np.deg2rad(group[angle]))**2))
                    lines.append(f"{angle.capitalize()} {low}–{high}°: TimTrack/detached "
                                 f"{median:.3f} (old curve {prediction:.3f}, n={len(group):,}).")
        truth = [column for column in data if column.endswith("/ truth")]
        if truth:
            errors = "; ".join(f"{col.split()[0]} median {data[col].median():.3f}, "
                               f"median |ratio−1| {(data[col]-1).abs().median():.3f}"
                               for col in truth)
            lines.append(f"Truth closure across the selected sample: {errors}.")
    return " ".join(lines)


def matched_truth(groups):
    """Weight each common geometry/angle bin equally in both revisions."""
    columns = ["TimTrack / truth", "Detached / truth", "Combined / truth"]
    rows = []
    for geometry, pairs in sorted(groups.items()):
        frames = {version: [f for f, d in pairs if d["version"] == version]
                  for version in VERSIONS}
        if not all(frames.values()):
            continue
        data = {version: pd.concat(frames[version]) for version in VERSIONS}
        for low, high in zip(ANGLES[:-1], ANGLES[1:]):
            samples = {version: f.loc[f.generated.ge(low) & f.generated.lt(high), columns]
                       for version, f in data.items()}
            if min(map(len, samples.values())) < 20:
                continue
            rows.append(dict(geometry=geometry, angle_low=int(low), angle_high=int(high),
                             count={v: len(f) for v, f in samples.items()},
                             median_absolute_error={
                                 v: (f - 1).abs().median().to_dict()
                                 for v, f in samples.items()}))
    if not rows:
        return rows, "Truth improvement is unmeasured on comparable samples."
    changes = []
    for column in columns:
        previous, corrected = (
            np.mean([row["median_absolute_error"][v][column] for row in rows]) for v in VERSIONS)
        changes.append(f"{column.split()[0]} {previous:.3f} → {corrected:.3f}")
    timtrack_improved = np.mean([
        row["median_absolute_error"]["Corrected"][columns[0]]
        - row["median_absolute_error"]["Previous"][columns[0]] for row in rows
    ]) < 0
    conclusion = ("TimTrack truth error fell in this sample." if timtrack_improved else
                  "The available sample shows no improvement in TimTrack truth error.")
    return rows, (f"Simulation truth closure on {len(rows)} shared geometry and generated-angle bins "
                  f"(at least 20 events per version). Equal-bin average of median |ratio−1|, "
                  + ", ".join(changes) + f". {conclusion} Flux and RPC efficiencies differ between the files, "
                  "so the observed change cannot be attributed to the fit correction alone.")



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", required=True, help="Previous Task 4 Git revision")
    parser.add_argument("--corrected", required=True, help="Corrected Task 4 Git revision")
    parser.add_argument("--real-station", default="01")
    parser.add_argument("--simulation-station", default="00")
    parser.add_argument("--as-of", help="Only use artifacts with mtime at or before this UTC timestamp")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--details", type=Path, required=True)
    parser.add_argument("--include-task5-errors", action="store_true",
                        help="Include intact Task 4 inputs held in the Task 5 error queue")
    args = parser.parse_args()
    commits = {git("rev-parse", rev).decode().strip(): version
               for rev, version in zip((args.previous, args.corrected), VERSIONS)}
    if len(commits) != 2:
        parser.error("Choose different previous and corrected revisions")
    cutoff = pd.to_datetime(args.as_of, utc=True) if args.as_of else pd.Timestamp.now(tz="UTC")
    params = pd.read_csv(REPO / SIM / "step_final_simulation_params.csv")
    sim_names = set(params.file_name.str.removesuffix(".dat"))
    products = {"Experimental": [], "Simulation": []}
    skipped, seen, summaries, stage_examples = [], set(), [], []
    pair_index = {version: set() for version in VERSIONS}
    for kind, station in (("Experimental", args.real_station), ("Simulation", args.simulation_station)):
        stage = REPO / STATIONS / f"MINGO{station}/STAGE_1/EVENT_DATA/STEP_1"
        executions = metadata(stage, 4)
        for row in executions.itertuples():
            if row.code_commit_id in commits:
                pair_index[commits[row.code_commit_id]].add(
                    f"{row.config_snapshot_id} · {row.code_commit_id[:7]}")
        available = locate_products(stage, executions, commits, args.include_task5_errors, cutoff)
        for name, (path, stamp, row) in sorted(available.items()):
            if (name in sim_names) != (kind == "Simulation") or name in seen:
                continue
            version = commits[row.code_commit_id]
            try:
                frame, details = load_product(path, stamp, row, params, version, kind == "Simulation")
            except (ValueError, KeyError, OSError) as exc:
                skipped.append(dict(file=name, version=version, reason=str(exc)))
                continue
            if frame.empty:
                skipped.append(dict(file=name, version=version, reason="No events pass common cuts"))
                continue
            seen.add(name)
            products[kind].append((frame, details))
        if kind == "Experimental":
            for task in range(5):
                stage_meta = metadata(stage, task)
                for _, brief in products[kind]:
                    if brief["version"] != "Corrected":
                        continue
                    rows = stage_meta.loc[stage_meta.filename_base.eq(brief["file"])]
                    before = rows.loc[rows.time <= pd.Timestamp(brief["artifact_mtime_utc"])]
                    if not before.empty:
                        item = before.sort_values("time").iloc[-1]
                        stage_examples.append(dict(file=brief["file"], task=task,
                                                   **{c: item[c] for c in EXEC[1:]}))
    current = json.loads((REPO / SNAPSHOTS / "task_scripts/CURRENT.json").read_text())
    manifest_path = REPO / current["manifest_path"]
    manifest = json.loads(manifest_path.read_text())
    task4 = next((REPO / "PIPELINE/MINGO_ANALYSIS").glob(
        "MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_4/script_4_list_to_fit.py"))
    head = git("rev-parse", "HEAD").decode().strip()
    source_digest = hashlib.sha256(task4.read_bytes()).hexdigest()
    git_digest = hashlib.sha256(git("show", f"{head}:{task4.relative_to(REPO)}")).hexdigest()
    provenance = {
        "artifact_cutoff_utc": cutoff.isoformat(),
        "head": head, "head_commit_time": git("show", "-s", "--format=%cI", head).decode().strip(),
        "task4_sha256": source_digest, "task4_matches_head": git_digest == source_digest,
        "current_configuration_manifest": str(manifest_path.relative_to(REPO)),
        "configuration_snapshot_created": manifest["created_at_utc"],
        "configuration_snapshot_files": manifest["file_count"],
        "snapshot_to_git_shas": {},
        "experimental_stage_metadata": stage_examples,
    }
    for entry in (*stage_examples, *(d for pairs in products.values() for _, d in pairs)):
        snap = entry.get("snapshot") or entry["config_snapshot_id"]
        sha = entry.get("sha") or entry["code_commit_id"]
        values = provenance["snapshot_to_git_shas"].setdefault(snap, [])
        if sha not in values:
            values.append(sha)
    for version, pairs in pair_index.items():
        for pair in pairs:
            snap = pair.split(" · ")[0]
            sha = next(sha for sha in commits if commits[sha] == version)
            values = provenance["snapshot_to_git_shas"].setdefault(snap, [])
            if sha not in values:
                values.append(sha)
    groups = {}
    for kind, pairs in products.items():
        by_geometry = {}
        for pair in pairs:
            by_geometry.setdefault(pair[1]["geometry_gaps_mm"], []).append(pair)
        # Compare versions only within a common geometry. Retain single-version geometry
        # panels as descriptive diagnostics and label the missing counterpart explicitly.
        groups[kind] = by_geometry
    split_example = next((entry["file"] for entry in stage_examples if entry["task"] < 3
                          and commits.get(entry["code_commit_id"]) == "Previous"), None)
    comparison = [f"Existing artifacts as of {cutoff.strftime('%Y-%m-%d %H:%M:%S UTC')}."]
    for kind, pairs in products.items():
        comparison += [f"{kind}. {summarize(pairs)}"]
    matched_bins, closure = matched_truth(groups["Simulation"])
    comparison.append(closure)
    comparison.extend([
        "Selection used four-plane acquisition trigger 1234, successful TimTrack with version-specific "
        "flag interpretation, positive finite method slownesses and physical reconstructed angles. "
        "Compare only within matching station and plane spacings. Files and run conditions differ "
        "between cohorts. Per-angle normalization controls angular occupancy, and residual differences "
        "in detector performance and acquisition conditions may affect the comparison.",
        "The generated track zenith comes from STEP FINAL sidecars joined by exact acquisition and "
        "event identity. Truth slowness is 1/c from the effective STEP 1/2 physics lineage when "
        "available. Historical products use the configuration archive in effect at final publication. "
        "Per-file source and simulation parameters are in the companion JSON.",
        f"{len(skipped)} artifacts were excluded by diagnostic checks. Per-file audit, rejected artifacts and exact "
        "angular bin statistics are in the companion JSON.",
    ])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.details.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=args.output.parent, suffix=".pdf", delete=False) as temp:
        temp_path = Path(temp.name)
    try:
        with PdfPages(temp_path) as pdf:
            text_page(pdf, "TimTrack slowness validation", comparison)
            lines = [
                f"Local Task 4 source matches HEAD {head[:7]}: {git_digest == source_digest}. "
                f"Commit time {provenance['head_commit_time']}. SHA-256 {source_digest}.",
                f"Current task configuration archive {current['snapshot_id']} was created "
                f"{manifest['created_at_utc']} with {manifest['file_count']} configuration files. "
                "The archive does not fingerprint Task 4 source. No source snapshot for the correction "
                "was verified. The execution metadata records configuration snapshot and Git SHA separately.",
                "Task 4 artifacts with embedded provenance are checked against execution metadata. "
                "For older artifacts, association requires a unique snapshot/SHA pair within "
                "90 seconds of the artifact timestamp.",
            ]
            lines += [f"{snapshot} → {', '.join(sha[:7] for sha in sorted(shas))}"
                      for snapshot, shas in sorted(provenance["snapshot_to_git_shas"].items())]
            if split_example:
                row_pairs = [f"Task {e['task']} {e['code_commit_id'][:7]} / {e['config_snapshot_id']}"
                             for e in stage_examples if e["file"] == split_example]
                lines.append(f"{split_example} retains stage-level lineage in the execution records. "
                             + ". ".join(row_pairs) + ".")
            text_page(pdf, "Artifact provenance", lines)
            for kind, geometries in groups.items():
                comparison_panels = [("reconstructed", "TimTrack / detached")]
                if kind == "Simulation":
                    comparison_panels.append(("generated", "TimTrack / detached"))
                for geometry, pairs in (sorted(geometries.items()) or [((), [])]):
                    label = f"{kind} · plane gaps " + "/".join(f"{g:g}" for g in geometry) + " mm"
                    plot_page(pdf, label, pairs, comparison_panels, summaries,
                              {v: sorted(pair_index[v]) for v in VERSIONS})
                    if kind == "Simulation":
                        plot_page(pdf, f"{label} · truth closure", pairs,
                                  [("generated", f"{m} / truth")
                                   for m in ("TimTrack", "Detached", "Combined")],
                                  summaries, {v: sorted(pair_index[v]) for v in VERSIONS})
        args.details.write_text(json.dumps({
            "products": {kind: [d for _, d in pairs] for kind, pairs in products.items()},
            "skipped": skipped, "summary": comparison, "provenance": provenance,
            "angular_bins": summaries, "matched_truth_bins": matched_bins,
        }, indent=2) + "\n")
        temp_path.chmod(0o644)
        os.replace(temp_path, args.output)
    finally:
        temp_path.unlink(missing_ok=True)
    for line in comparison[:4]:
        print(line)
    print(f"Skipped {len(skipped)} artifacts. Wrote {args.output} and {args.details}.")


if __name__ == "__main__":
    main()
