"""Manual registration and retired automatic retry admission remain separate."""

import csv
from pathlib import Path
import re
import subprocess

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE import reprocessing_state
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.STAGES.STAGE_0.REPROCESSING.STEP_1 import process_reprocessing_inbox


ROOT = Path(__file__).resolve().parents[6]


def test_inbox_uses_manual_registry_without_losing_other_requests(tmp_path):
    assert process_reprocessing_inbox.register_active_requests is reprocessing_state.register_active_requests
    registry = tmp_path / "active_reprocessing.csv"
    register = reprocessing_state.register_active_requests
    register("MINGO01", ["mi0126317171353"], 2, set(), registry_path=registry)
    register("MINGO02", ["mi0226317171353"], 0, {"mi0226317171353"}, registry_path=registry)
    register("MINGO01", ["mi0126317171353"], 1, set(), registry_path=registry)
    with registry.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert [(row["station"], row["basename"], row["start_task"], row["stage0_fallback"])
            for row in rows] == [
                ("MINGO01", "mi0126317171353", "1", "0"),
                ("MINGO02", "mi0226317171353", "0", "1"),
            ]


def test_stage0_readers_clear_stale_qa_retry_map_without_manifest_access(tmp_path):
    scripts = [
        ROOT / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_0/REPROCESSING/STEP_1/bring_reprocessing_files.sh",
        ROOT / "PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES/STAGE_0/REPROCESSING/STEP_2/unpack_reprocessing_files.sh",
    ]
    for script in scripts:
        source = script.read_text()
        match = re.search(r"^load_qa_retry_manifest_basenames\(\) \{\n.*?^\}", source, re.M | re.S)
        assert match is not None
        body = match.group()
        assert "qa_retry_manifest_csv" not in body and "qa_retry_state_csv" not in body
        result = subprocess.run(
            ["bash", "-c", "declare -A qa_retry_basenames=([stale]=1)\n"
             + body + "\nload_qa_retry_manifest_basenames\n"
             + 'test "${#qa_retry_basenames[@]}" -eq 0'],
            cwd=tmp_path, check=False, capture_output=True, text=True,
        )
        assert result.returncode == 0, (script, result.stderr)
