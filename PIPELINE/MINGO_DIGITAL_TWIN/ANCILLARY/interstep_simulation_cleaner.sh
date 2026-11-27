#!/usr/bin/env bash
# Preview or remove the Digital Twin INTERSTEPS tree after confirming it is no longer needed.

set -euo pipefail

usage() {
  cat <<'USAGE'
Usage: interstep_simulation_cleaner.sh [--apply] [--help]

By default, report the target without changing files. Pass --apply to remove the
complete SIMULATION_OUTPUTS/INTERSTEPS tree.
USAGE
}

apply=false
while (($#)); do
  case "$1" in
    --apply)
      apply=true
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
  shift
done

if [[ -z "${DATAFLOW_ROOT:-}" ]]; then
  repo_probe="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
  while [[ "$repo_probe" != "/" && ! -f "$repo_probe/CONTEXTUAL/CONFIG/CONTENTS/environment/dataflow.sh" ]]; do
    repo_probe="$(dirname -- "$repo_probe")"
  done
  if [[ ! -f "$repo_probe/CONTEXTUAL/CONFIG/CONTENTS/environment/dataflow.sh" ]]; then
    echo "Could not locate repository root from ${BASH_SOURCE[0]}" >&2
    exit 2
  fi
  # shellcheck source=/dev/null
  source "$repo_probe/CONTEXTUAL/CONFIG/CONTENTS/environment/dataflow.sh"
fi

ROOT="$(realpath -e -- "$DATAFLOW_ROOT")"
if [[ ! -f "$ROOT/CONTEXTUAL/CONFIG/CONTENTS/environment/dataflow.sh" ]]; then
  echo "DATAFLOW_ROOT does not identify this repository: $ROOT" >&2
  exit 2
fi

EXPECTED_PARENT="$ROOT/PIPELINE/MINGO_DIGITAL_TWIN/SIMULATION_OUTPUTS"
BASE="$EXPECTED_PARENT/INTERSTEPS"
if [[ -L "$BASE" ]]; then
  echo "Refusing to clean a symlinked INTERSTEPS directory: $BASE" >&2
  exit 2
fi
if [[ -e "$BASE" ]]; then
  actual_parent="$(realpath -e -- "$(dirname -- "$BASE")")"
  if [[ "$actual_parent" != "$EXPECTED_PARENT" ]]; then
    echo "Refusing unexpected INTERSTEPS target: $BASE" >&2
    exit 2
  fi
fi

if [[ ! -d "$BASE" ]]; then
  echo "INTERSTEPS directory does not exist. Nothing to remove: $BASE"
  exit 0
fi

printf 'Target: %s\n' "$BASE"
printf 'Action: %s\n' "$([[ "$apply" == true ]] && printf 'remove complete tree' || printf 'dry run; no files changed')"

if [[ "$apply" != true ]]; then
  echo "Pass --apply to remove this directory and all its contents."
  exit 0
fi

rm -rf --one-file-system -- "$BASE"
echo "Removed: $BASE"
