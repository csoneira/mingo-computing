"""Lossless transport for Stage 2 event counts and recorded-second exposure."""

import json
from pathlib import Path
import tempfile

import numpy as np
import pandas as pd

from .step1_shared import acquisition_exposure_intervals

SOURCE = "__acquisition"
TRANSPORT = "__acquisition_contributions"
LIVE = "__bin_live_seconds"
COUNT = "__count__"
CHARGE_SUM = "Q_event_sum"
CHARGE_COUNT = "Q_event_count"
CHARGE_MEAN = "Q_event_mean"
VALID_TOPOLOGIES = {0, 1, 2, 3, 4, 12, 13, 14, 23, 24, 34, 123, 124, 134, 234, 1234}


def utc_seconds(values):
    return pd.to_datetime(values, utc=True, errors="raise").dt.tz_convert(None).dt.floor("s")


def prepare_task5_input(frame, source):
    """Adapt Task 5's canonical columns at the Stage 2 boundary."""
    frame = frame.copy()
    for current, legacy in (("datetime", "Time"), ("event_theta", "theta"),
                            ("event_phi", "phi"), ("event_x", "x"), ("event_y", "y"),
                            ("event_charge", "charge_event")):
        if current in frame:
            frame[legacy] = frame[current]
    # New Task 4/5 artifacts retain rejected fit values for diagnostics. They
    # must not enter the Stage 2 angular or position observables as valid fits.
    # Historical artifacts without an explicit acceptance flag retain their
    # existing interpretation; detector topology and event charge are independent.
    if "track_fit_accepted" in frame:
        accepted = frame["track_fit_accepted"]
        if not pd.api.types.is_bool_dtype(accepted.dtype) or accepted.isna().any():
            raise ValueError("track_fit_accepted must contain non-null Boolean values")
        for column in ("theta", "phi", "x", "y"):
            if column in frame:
                frame[column] = frame[column].where(accepted)
    units = frame.attrs.get("angular_units", "rad")
    if units not in {"rad", "deg"}:
        raise ValueError(f"Unknown reconstruction angle unit {units!r}")
    if units == "deg":
        for column in ("theta", "phi"):
            if column in frame:
                frame[column] = np.deg2rad(pd.to_numeric(frame[column], errors="coerce"))
    # Task 5 outputs detector radians. A tagged geographic input is already rotated.
    frame["Time"] = utc_seconds(frame["Time"])
    frame[SOURCE] = source
    frame["_geographic_azimuth"] = frame.attrs.get("azimuth_frame") == "geographic"
    frame["definitive_tt"] = accepted_topology(frame)
    recorded = acquisition_exposure_intervals(frame)
    if frame.attrs.get("acquisition_intervals_utc") is None:
        if not recorded and frame["Time"].notna().any():
            recorded = [(frame["Time"].min(), frame["Time"].max())]
    return frame, recorded


def accepted_topology(frame):
    for column in ("tt_task5_gated", "tt_task5_post"):
        if column not in frame:
            continue
        topology = pd.to_numeric(frame[column], errors="coerce")
        if not topology.isin(VALID_TOPOLOGIES).all():
            raise ValueError("Invalid accepted Task 5 topology")
        return topology.astype("int64")
    labels = pd.Series("", index=frame.index, dtype="string")
    for plane in range(1, 5):
        columns = [c for c in frame if c.startswith((f"Q_P{plane}s", f"Q_M{plane}s"))
                   or c == f"p{plane}_qsum_task3"]
        values = frame[columns].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)
        active = (np.isfinite(values) & (values > 0)).any(axis=1)
        labels.loc[active] = labels.loc[active] + str(plane)
    if not any(c.startswith(("Q_P", "Q_M")) or c.endswith("_qsum_task3") for c in frame):
        raise ValueError("Missing accepted Task 5 topology and legacy charge columns")
    return labels.replace("", "0").astype("int64")


def geographic_phi(detector_phi, north_rotation_deg):
    """Apply the historical additive station rotation to detector radians once."""
    return (detector_phi + np.deg2rad(north_rotation_deg) + np.pi) % (2 * np.pi) - np.pi


def interval_union(intervals):
    merged = []
    for start, stop in sorted(intervals):
        if stop <= start:
            raise ValueError("Invalid half-open acquisition interval")
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(stop, merged[-1][1]))
        else:
            merged.append((start, stop))
    return merged


def recorded_intervals(intervals):
    result = []
    for start, end in intervals:
        start, end = pd.to_datetime(start, utc=True), pd.to_datetime(end, utc=True)
        if pd.isna(start) or pd.isna(end) or end < start:
            raise ValueError("Invalid acquisition exposure interval.")
        result.append((start.floor("s").value // 10**9,
                       end.floor("s").value // 10**9 + 1))
    return interval_union(result)


def acquisition_coverage_days(sources):
    """Original recorded-day coverage, before exclusion (including empty replacements)."""
    days = {}
    for source, intervals in sources.items():
        for start, stop in recorded_intervals(intervals):
            first = pd.Timestamp(start, unit="s").normalize()
            last = pd.Timestamp(stop - 1, unit="s").normalize()
            for day in pd.date_range(first, last, freq="D"):
                days.setdefault(day.strftime("%Y-%m-%d"), set()).add(source)
    return {day: sorted(names) for day, names in sorted(days.items())}


def exclude_intervals(intervals, exclusions):
    remaining = list(intervals)
    for lower, upper in exclusions:
        remaining = [part for start, stop in remaining
                     for part in ((start, min(stop, lower)), (max(start, upper), stop))
                     if part[0] < part[1]]
    return remaining


def bin_intervals(intervals, width):
    """Split half-open acquisition intervals at whole-second bin boundaries."""
    seconds = width.total_seconds()
    if seconds < 1 or seconds % 1:
        raise ValueError("Stage 2 bin width must be a positive whole number of seconds")
    width_seconds = int(seconds)
    bins = {}
    for start, stop in intervals:
        for edge in range(start // width_seconds * width_seconds, stop, width_seconds):
            bins.setdefault(pd.Timestamp(edge, unit="s"), []).append(
                (max(start, edge), min(stop, edge + width_seconds))
            )
    return bins


def summarize_contributions(contributions, columns):
    intervals = interval_union([pair for source in contributions.values()
                                for pair in source["intervals"]])
    exposure = sum(stop - start for start, stop in intervals)
    counts = [sum(source["counts"].get(column, 0) for source in contributions.values())
              for column in columns]
    charge_sum = sum(source["charge_sum"] for source in contributions.values())
    charge_count = sum(source["charge_count"] for source in contributions.values())
    return {
        LIVE: exposure,
        **{COUNT + column: count for column, count in zip(columns, counts)},
        **{column: count / exposure if exposure else np.nan
           for column, count in zip(columns, counts)},
        CHARGE_SUM: charge_sum,
        CHARGE_COUNT: charge_count,
        CHARGE_MEAN: charge_sum / charge_count if charge_count else np.nan,
        TRANSPORT: json.dumps(contributions, separators=(",", ":"), allow_nan=False),
    }


def accumulate(frame, sources, *, time_column, width, output_columns, group_columns,
               excluded_intervals=()):
    """Aggregate by acquisition first so overlaps can be resolved downstream."""
    by_bin = {}
    exclusions = recorded_intervals(excluded_intervals)
    for source, intervals in sources.items():
        coverage = exclude_intervals(recorded_intervals(intervals), exclusions)
        for timestamp, segments in bin_intervals(coverage, width).items():
            by_bin.setdefault(timestamp, {})[source] = {
                "intervals": segments, "counts": {}, "charge_sum": 0.0, "charge_count": 0,
            }
    # The caller has already selected the accepted population. Missing group,
    # acquisition or time keys would otherwise silently disappear in groupby.
    required = [time_column, SOURCE, "_output_group", "region"]
    if frame[required].isna().any().any():
        raise ValueError("Accepted Stage 2 event has missing time, acquisition or output classification")
    frame = frame.copy()
    seconds = frame[time_column].astype("datetime64[ns]").astype("int64") // 10**9
    frame["_recorded_second"] = seconds
    for start, stop in exclusions:
        frame = frame.loc[~frame["_recorded_second"].between(start, stop, inclusive="left")]
    frame[time_column] = frame[time_column].dt.floor(width)
    for (timestamp, source), events in frame.groupby([time_column, SOURCE]):
        try:
            contribution = by_bin[timestamp][source]
        except KeyError as exc:
            raise ValueError(f"{source}: events outside recorded exposure bin {timestamp}") from exc
        covered = np.zeros(len(events), dtype=bool)
        for start, stop in contribution["intervals"]:
            covered |= events["_recorded_second"].between(start, stop, inclusive="left").to_numpy()
        if not covered.all():
            raise ValueError(f"{source}: events outside recorded exposure in bin {timestamp}")
        for (group, region), count in events.groupby(["_output_group", "region"]).size().items():
            contribution["counts"][group_columns[group, region]] = int(count)
        # Retain sampling populations without assuming they share a physical
        # live time or changing the configured inclusive rate.
        source_types = events.get("acquisition_type", pd.Series(pd.NA, index=events.index))
        codes = pd.to_numeric(source_types, errors="coerce")
        labels = codes.where(np.isfinite(codes) & codes.between(-128, 127) & (codes % 1 == 0)).astype("Int64")
        labels = labels.astype("string").fillna("unknown")
        by_type = {}
        for (code, group, region), count in events.groupby(
            [labels, "_output_group", "region"]
        ).size().items():
            by_type.setdefault(str(code), {})[group_columns[group, region]] = int(count)
        contribution["counts_by_acquisition_type"] = by_type
        if "charge_event" in events:
            charge = pd.to_numeric(events["charge_event"], errors="coerce")
            charge = charge[np.isfinite(charge)]
            contribution["charge_sum"] = float(charge.sum())
            contribution["charge_count"] = len(charge)
    return pd.DataFrame([
        {time_column: timestamp, **summarize_contributions(contributions, output_columns)}
        for timestamp, contributions in sorted(by_bin.items())
    ], columns=[time_column, *output_columns, LIVE, CHARGE_SUM, CHARGE_COUNT, CHARGE_MEAN,
                *[COUNT + col for col in output_columns], TRANSPORT])


def combine_transports(rows, columns, *, timestamp=None, width=None):
    """Select the latest contribution per acquisition, then union exact coverage."""
    contributions = {}
    for payload in rows:
        for source, contribution in json.loads(payload).items():
            if timestamp is not None:
                left = pd.Timestamp(timestamp).value // 10**9
                right = left + int(width.total_seconds())
                if any(start < left or stop > right for start, stop in contribution["intervals"]):
                    raise ValueError(f"{source}: exposure segment falls outside {timestamp}")
            contributions[source] = contribution
    return summarize_contributions(contributions, columns)


def write_stage2_csv(frame, destination, header, **kwargs):
    """Publish complete CSV products beside their destination."""
    destination = Path(destination)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="",
                                     dir=destination.parent, prefix=".stage2-", delete=False) as handle:
        temporary = Path(handle.name)
        try:
            for line in header:
                handle.write(line + "\n")
            frame.to_csv(handle, index=False, **kwargs)
            handle.close()
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
