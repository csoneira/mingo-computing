#!/usr/bin/env bash
# Canonical Step 1 acquisition-group launcher. Requires explicit external root.
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
repo="$here"
while [[ "$repo" != / && ! -d "$repo/.git" ]]; do repo="$(dirname -- "$repo")"; done
[[ -d "$repo/.git" ]] || { echo 'Repository root unavailable' >&2; exit 2; }
export PYTHONPATH="$repo${PYTHONPATH:+:$PYTHONPATH}"
python_bin="${PYTHON_BIN:-python3}"
station='' root='' run_config='' registry='' sealed_dat='' reserve='' max_files='' step1_config='' selftrigger_calibration_file='' reference_max_age_hours='' operations_config='' confirm=false initialize=false
usage() {
  cat <<'EOF'
Usage: guide_raw_to_corrected.sh --station 0..4 --root EXTERNAL_ROOT
       [--run-config CSV | --simulation-registry JSON] --minimum-free-bytes N
       [--sealed-dat CLOSED_DAT --confirm-exclusive-source] [--max-files N]
       [--step1-config YAML] [--selftrigger-calibration-file JSON]
       [--reference-max-age-hours HOURS] [--initialize]
   or: guide_raw_to_corrected.sh -s STATION [--operations-config EXTERNAL_YAML]
Station-only invocation requires an explicit operational profile (or
MINGO_STEP1_OPERATIONS_CONFIG); no default root or activation is inferred.
Only complete acquisition groups (Tasks 0–4) are supported. A station root
must be initialized explicitly. No live queue is scanned or claimed.
EOF
}
while (($#)); do
  case "$1" in
    -s|--station) [[ -z "$station" ]] || { echo 'Duplicate station' >&2; exit 2; }; station="${2:?}"; shift 2 ;;
    [0-4]) [[ -z "$station" ]] || { echo 'Duplicate station' >&2; exit 2; }; station="$1"; shift ;;
    --operations-config) operations_config="${2:?}"; shift 2 ;;
    --root) root="${2:?}"; shift 2 ;;
    --run-config) run_config="${2:?}"; shift 2 ;;
    --simulation-registry) registry="${2:?}"; shift 2 ;;
    --minimum-free-bytes) reserve="${2:?}"; shift 2 ;;
    --max-files) max_files="${2:?}"; shift 2 ;;
    --step1-config) step1_config="${2:?}"; shift 2 ;;
    --selftrigger-calibration-file) selftrigger_calibration_file="${2:?}"; shift 2 ;;
    --reference-max-age-hours) reference_max_age_hours="${2:?}"; shift 2 ;;
    --sealed-dat) sealed_dat="${2:?}"; shift 2 ;;
    --confirm-exclusive-source) confirm=true; shift ;;
    --initialize) initialize=true; shift ;;
    -t|--task|--self-trigger|--run-anyway|-v|--verbose)
      echo 'Legacy partial, self-trigger or bypass mode is not supported by canonical Step 1' >&2; exit 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done
[[ "$station" =~ ^[0-4]$ ]] || { usage >&2; exit 2; }
# Restore the original single-station cron invocation without guessing paths.
if [[ -z "$root$run_config$registry$sealed_dat$reserve$max_files$step1_config$selftrigger_calibration_file$reference_max_age_hours" && "$confirm" == false && "$initialize" == false ]]; then
  operations_config="${operations_config:-${MINGO_STEP1_OPERATIONS_CONFIG:-}}"
  [[ -n "$operations_config" ]] || { echo 'Station-only invocation requires explicit operational profile' >&2; exit 2; }
  exec "$python_bin" -B -m PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.step1_operations --profile "$operations_config" --station "$station"
fi
[[ -z "$operations_config" ]] || { echo 'Do not mix operational profile and explicit delivery arguments' >&2; exit 2; }
[[ -n "$root" && "$reserve" =~ ^[1-9][0-9]*$ ]] || { usage >&2; exit 2; }
[[ -z "$max_files" || "$max_files" =~ ^[1-9][0-9]*$ ]] || { echo 'Require positive --max-files' >&2; exit 2; }
if [[ -n "$sealed_dat" && "$confirm" != true || -z "$sealed_dat" && "$confirm" == true ]]; then
  echo 'Sealed DAT and exclusive-source confirmation must be supplied together' >&2; exit 2
fi
if [[ "$station" == 0 ]]; then
  [[ -n "$registry" && -z "$run_config" ]] || { echo 'Station 0 requires simulation registry only' >&2; exit 2; }
  config_args=(--simulation-registry "$registry")
else
  [[ -n "$run_config" && -z "$registry" ]] || { echo 'Physical station requires run config only' >&2; exit 2; }
  config_args=(--run-config "$run_config")
fi
if [[ "$initialize" == true ]]; then
  [[ -z "$sealed_dat" ]] || { echo 'Cannot initialize and ingest together' >&2; exit 2; }
  exec "$python_bin" -B "$here/guide_step1.py" --station "$station" --root "$root" --minimum-free-bytes "$reserve" --initialize "${config_args[@]}"
fi
[[ -n "$step1_config" ]] || step1_config="$repo/PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/SUPPORT/CONFIG_FILES/STAGE_1/EVENT_DATA/STEP_1/config_step_1.yaml"
if "$python_bin" -B -c 'import sys; from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_launch_policy import station_enabled; sys.exit(0 if station_enabled(sys.argv[1],sys.argv[2]) else 10)' "$step1_config" "$station"; then
  :
else
  rc=$?
  if [[ "$rc" == 10 ]]; then echo "Step 1 station $station is disabled by run matrix"; exit 0; fi
  exit "$rc"
fi
if [[ -n "$sealed_dat" ]]; then
  [[ "$confirm" == true ]] || { echo 'Sealed source ownership confirmation required' >&2; exit 2; }
  "$python_bin" -B "$here/ingest_step1.py" --sealed-dat "$sealed_dat" --station "$station" --root "$root" --minimum-free-bytes "$reserve" "${config_args[@]}" --confirm-exclusive-source
elif [[ "$confirm" == true ]]; then
  echo 'Confirmation requires a sealed DAT' >&2; exit 2
fi
args=(--station "$station" --root "$root" --minimum-free-bytes "$reserve" --step1-config "$step1_config" "${config_args[@]}")
if [[ -n "$selftrigger_calibration_file" ]]; then args+=(--selftrigger-calibration-file "$selftrigger_calibration_file"); fi
if [[ -n "$reference_max_age_hours" ]]; then args+=(--reference-max-age-hours "$reference_max_age_hours"); fi
[[ -z "$max_files" ]] || args+=(--max-files "$max_files")
exec "$python_bin" -B "$here/guide_step1.py" "${args[@]}"
