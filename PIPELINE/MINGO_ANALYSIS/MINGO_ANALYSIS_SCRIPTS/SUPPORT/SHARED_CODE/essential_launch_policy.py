"""Fail-closed operational selection for complete canonical Step 1 groups."""
from pathlib import Path
import yaml


def station_enabled(path: Path, station: str) -> bool:
    settings = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    matrix = settings.get("event_data_step1_run_matrix") if isinstance(settings, dict) else None
    if not isinstance(matrix, dict) or type(matrix.get("enabled")) is not bool:
        raise ValueError("Invalid coincidence run matrix")
    if matrix["enabled"] is False:
        # Legacy matrix semantics: bypass the filter, not pause the launcher.
        # Activation is a separate explicit operational decision.
        return True
    if matrix.get("mode") != "whitelist" or not isinstance(matrix.get("stations"), dict):
        raise ValueError("Unsupported coincidence run matrix")
    selected = matrix["stations"].get(station, matrix.get("default_tasks"))
    if selected == []:
        return False
    if (not isinstance(selected,list) or any(type(task) is not int for task in selected)
            or selected != list(range(5))):
        raise ValueError("Canonical Step 1 requires exactly Tasks 0–4 for each enabled station")
    return True
