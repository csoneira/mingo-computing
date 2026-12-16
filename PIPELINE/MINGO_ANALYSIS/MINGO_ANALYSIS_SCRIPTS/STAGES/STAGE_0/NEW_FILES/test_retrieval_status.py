"""Offline regression for retrieval status and conservative arrival accounting."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().with_name("bring_data_and_config_files.sh")
REL = Path("PIPELINE/MINGO_ANALYSIS")
NAME = "mi0126350000000.dat"


class RetrievalTests(unittest.TestCase):
    def run_case(self, mode):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            raw = root / REL / "MINGO_ANALYSIS_STATIONS/MINGO01/STAGE_0_TO_1"
            raw.mkdir(parents=True)
            meta = raw.parent / "STAGE_0/NEW_FILES/METADATA/raw_files_brought.csv"
            config = root / REL / "MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_0/ONLINE_RUN_DICTIONARY/STATION_1/input_file_mingo01.csv"
            bindir = root / "bin"
            bindir.mkdir()
            stubs = {
                "ssh": """#!/bin/bash
if [[ "$*" == *" true" ]]; then
  [[ "$MODE" != ssh_fail ]] || { echo "ssh: fixture failure" >&2; exit 255; }
elif [[ "$*" == *"find ."* ]]; then
  [[ "$MODE" != listing_fail ]] || exit 255
  [[ "$MODE" == empty || "$MODE" == logbook_fail ]] || printf '%s\\0' "$NAME"
else
  exit 99
fi
exit 0
""",
                "rsync": """#!/bin/bash
printf 'closed fixture\\n' > "$RAW/$NAME"
[[ "$MODE" != rsync_fail ]] || exit 23
exit 0
""",
                "yq": "#!/bin/bash\nprintf '123\\n'\n",
                "wget": """#!/bin/bash
[[ "$MODE" != logbook_fail ]] || exit 4
while (($#)); do
  if [[ "$1" == -O ]]; then printf 'fixture,config\\n' > "$2"; exit 0; fi
  shift
done
exit 99
""",
            }
            for name, body in stubs.items():
                p = bindir / name
                p.write_text(body)
                p.chmod(0o700)
            if mode == "existing":
                (raw / NAME).write_text("unregistered fixture")
            env = dict(os.environ, DATAFLOW_ROOT=str(root), DATAFLOW_RUNTIME_ROOT=str(root/"runtime"),
                       PATH=str(bindir)+":"+os.environ["PATH"], MODE=mode, RAW=str(raw), NAME=NAME)
            env.pop("PYTHONPATH", None)
            env["HOME"] = str(root)
            result = subprocess.run(["bash", str(SCRIPT), "1"], cwd=root, env=env,
                                    text=True, capture_output=True, timeout=15)
            return result, meta.read_text(), config.exists()

    def test_outcomes(self):
        for mode, expected, registered in (
            ("ssh_fail", 1, False), ("listing_fail", 1, False), ("rsync_fail", 1, False),
            ("existing", 1, False), ("empty", 0, False), ("logbook_fail", 1, False),
            ("success", 0, True),
        ):
            with self.subTest(mode=mode):
                result, ledger, config = self.run_case(mode)
                self.assertEqual(result.returncode, expected, result.stdout+result.stderr)
                self.assertEqual(NAME in ledger, registered, ledger)
                self.assertEqual(config, mode != "logbook_fail")


if __name__ == "__main__":
    unittest.main()
