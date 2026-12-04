"""Generate frozen per-station pedestal medians from actual Task-2 calibration metadata.

Usage: python generate_pedestal_fallback_medians.py 1 /path/to/metadata_calibration.csv
Paste the printed station mapping into charge_pedestal.fallback_medians_by_station.
Only successful, finite three-strip endpoint centers are used; applied fallback
offsets and pooled-end fits are excluded. Each acquisition contributes once.
"""
import argparse
import json

import numpy as np
import pandas as pd


def historical_medians(frame):
    required = {"filename_base", "execution_timestamp"}
    if not required.issubset(frame.columns):
        raise ValueError("Calibration metadata requires filename_base and execution_timestamp")
    frame = frame.copy()
    timestamps = frame["execution_timestamp"].astype("string").str.replace(
        r"^(\d{4}-\d{2}-\d{2})_(\d\d)\.(\d\d)\.(\d\d)$",
        r"\1T\2:\3:\4",
        regex=True,
    )
    frame["execution_timestamp"] = pd.to_datetime(timestamps, format="mixed", errors="raise", utc=True)
    if frame[list(required)].isna().any().any():
        raise ValueError("Missing acquisition identity or execution timestamp")
    frame = frame.sort_values("execution_timestamp", kind="stable").drop_duplicates("filename_base", keep="last")
    medians = {}
    counts = {}
    for plane in range(1, 5):
        for strip in range(1, 5):
            for side, name in (("F", "front"), ("B", "back")):
                column = f"P{plane}_s{strip}_Q_offset_crosstalk_sigmoid_3strip_{name}"
                if column not in frame:
                    continue
                values = pd.to_numeric(frame[column], errors="coerce").to_numpy(dtype=float)
                values = values[np.isfinite(values)]
                if values.size:
                    key = f"P{plane}_s{strip}_{side}"
                    medians[key] = float(np.median(values))
                    counts[key] = int(values.size)
    if not medians:
        raise ValueError("No successful three-strip endpoint centers in calibration metadata")
    return medians, counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("station", choices=[str(i) for i in range(5)])
    parser.add_argument("metadata_csv", nargs="+")
    args = parser.parse_args()
    frames = [
        pd.read_csv(path, usecols=lambda col: col in {"filename_base", "execution_timestamp"}
                    or "_Q_offset_crosstalk_sigmoid_3strip_" in col)
        for path in args.metadata_csv
    ]
    medians, counts = historical_medians(pd.concat(frames, ignore_index=True))
    print(json.dumps({args.station: medians}, indent=2))
    print("Successful acquisition counts:", json.dumps(counts, sort_keys=True))
