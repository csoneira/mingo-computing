"""Replay four MINGO01 calibration groups using only copies of coincidence inputs."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import yaml
import pandas as pd

STUDY = Path(__file__).resolve().parent
REPO = STUDY.parents[3]
SCRIPTS = Path("PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS")
TASK = SCRIPTS / "STAGES/STAGE_1/EVENT_DATA/STEP_1/COIN_TRIGGER/TASK_2"
STATION_TASK = Path("PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_1/EVENT_DATA/STEP_1/TASK_2")
GROUPS = (
    ("296003024", "296011747", "296021712"),
    ("305002343", "305011753", "305021731"),
    ("316001707", "316003659", "316011731"),
    ("326001716", "326010907", "326015436"),
)


def copy_file(root, rel):
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / rel, root / rel)


def main():
    with TemporaryDirectory(prefix="mingo-slewing-") as tmp:
        root = Path(tmp)
        copy_file(root, "CONTEXTUAL/CONFIG/config_paths.yaml")
        for rel in (SCRIPTS / "SUPPORT", SCRIPTS / "ANCILLARY/CALIBRATIONS_AND_LUTS"):
            shutil.copytree(REPO / rel, root / rel)
        for path in (REPO / TASK).glob("*.py"):
            copy_file(root, path.relative_to(REPO))
        # Override any configured checkout so queue and metadata writes stay local.
        paths_config = root / "CONTEXTUAL/CONFIG/config_paths.yaml"
        paths_config.write_text(yaml.safe_dump({"repo_root": str(root), "home_path": str(root)}))
        env = dict(os.environ, DATAFLOW_PATHS_CONFIG=str(paths_config), OPENBLAS_NUM_THREADS="1",
                   OMP_NUM_THREADS="1")
        config = root / SCRIPTS / "SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/TASK_2/config_task_2.yaml"
        values = yaml.safe_load(config.read_text())
        values["save_time_slewing_pair_residuals"] = True
        config.write_text(yaml.safe_dump(values))
        inbox = root / STATION_TASK / "INPUT_FILES/UNPROCESSED_DIRECTORY"
        inbox.mkdir(parents=True)
        exports = []
        fit_rows = []
        for group in GROUPS:
            files = [REPO / STATION_TASK / "INPUT_FILES/COMPLETED_DIRECTORY" /
                     f"cleaned_mi0126{stamp}.parquet" for stamp in group]
            for path in files:
                shutil.copy2(path, inbox / path.name)
            subprocess.run([sys.executable, str(root / TASK / "script_2_clean_to_cal.py"), "1"],
                           check=True, cwd=root, env=env)
            table, = (root / STATION_TASK / "ANCILLARY/TIME_SLEWING_PAIR_RESIDUALS").glob(
                f"mi0126{group[-1]}_time_slewing_pair_residuals.parquet")
            exports.append(table)
            run = f"mi0126{group[-1]}"
            metadata = pd.read_csv(root / STATION_TASK / "METADATA/task_2_metadata_calibration.csv")
            fit = metadata.loc[metadata.filename_base.eq(run)].iloc[-1]
            for plane in range(1, 5):
                for strip in range(1, 5):
                    prefix = f"P{plane}_s{strip}_T_slew_"
                    fit_rows.append({
                        "run": run, "plane": plane, "strip": strip,
                        "coefficient": fit[prefix + "coeffs__0"],
                        "basis_mean": fit[prefix + "basis_means__0"],
                        "domain_min": fit[prefix + "domain__0"],
                        "domain_max": fit[prefix + "domain__1"],
                    })
        pd.DataFrame(fit_rows).to_csv(STUDY / "calibration_slewing_fit_parameters.csv", index=False)
        subprocess.run([sys.executable, str(STUDY / "plot_calibration_slewing.py"), *exports], check=True)
    subprocess.run([sys.executable, str(STUDY / "build_telegram_report.py")], check=True)


if __name__ == "__main__":
    main()
