"""Raw acquisition physical mapping, with no characterization dependencies."""
from __future__ import annotations

import re

RAW_CHANNEL_COLUMN_INDICES = {
    ("t", 1, "ef"): range(55, 59),
    ("t", 1, "eb"): range(59, 63),
    ("q", 1, "ef"): range(63, 67),
    ("q", 1, "eb"): range(67, 71),
    ("t", 2, "ef"): range(39, 43),
    ("t", 2, "eb"): range(43, 47),
    ("q", 2, "ef"): range(47, 51),
    ("q", 2, "eb"): range(51, 55),
    ("t", 3, "ef"): range(23, 27),
    ("t", 3, "eb"): range(27, 31),
    ("q", 3, "ef"): range(31, 35),
    ("q", 3, "eb"): range(35, 39),
    ("t", 4, "ef"): range(7, 11),
    ("t", 4, "eb"): range(11, 15),
    ("q", 4, "ef"): range(15, 19),
    ("q", 4, "eb"): range(19, 23),
}


def station_matches_file(file_name: str, station: str) -> bool:
    match = re.match(r"^mi0(?P<station>[0-9I]).*\.dat$", file_name, re.IGNORECASE)
    if match is None:
        return False
    label = match.group("station")
    file_station = "1" if label.upper() == "I" else label
    return int(file_station) == int(station)


def raw_channel_rename_map() -> dict[str, str]:
    rename_map: dict[str, str] = {}
    for (quantity, plane, end), idx_range in RAW_CHANNEL_COLUMN_INDICES.items():
        for strip, col_idx in enumerate(idx_range, start=1):
            rename_map[f"column_{col_idx}"] = f"p{plane}_s{strip}_{end}_{quantity}"
    return rename_map
