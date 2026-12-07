#!/usr/bin/env python3
"""Stage 1 Step 2 Task 7: efficiency characterization."""
from pathlib import Path
import sys

ROOT = next(p for p in Path(__file__).resolve().parents if p.name == "MINGO_ANALYSIS_SCRIPTS").parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.stage1_step2_driver import main

if __name__ == "__main__":
    sys.exit(main(7, "efficiency"))
