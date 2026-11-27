#!/usr/bin/env bash
# Purpose: Kill running bash/python scripts referenced in the managed analysis-PC cron template without touching unrelated processes.

# Kill running bash/python scripts referenced in the managed analysis-PC cron template without touching unrelated processes.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$SCRIPT_DIR"
while [[ "$REPO_ROOT" != "/" && ! -f "$REPO_ROOT/CONTEXTUAL/CONFIG/CONTENTS/cron/analysis_pc.crontab" ]]; do
  REPO_ROOT="$(dirname "$REPO_ROOT")"
done

if [[ "$REPO_ROOT" == "/" ]]; then
  echo "Unable to locate repository root from: $SCRIPT_DIR" >&2
  exit 1
fi

CRON_FILE="$REPO_ROOT/CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/SETUP/analysis_pc.crontab"
this_pid=$$

if [[ ! -f "$CRON_FILE" ]]; then
  echo "Cron file not found: $CRON_FILE" >&2
  exit 1
fi

strip_cron_fields() {
  awk '{ $1=$2=$3=$4=$5=""; sub(/^ +/,""); print }' <<<"$1"
}

clean_token() {
  local token="$1"
  token="${token//$'\r'/}"
  token="${token#\"}"
  token="${token%\"}"
  token="${token#\'}"
  token="${token%\'}"
  while [[ "$token" == [\(\[\{]* ]]; do
    token="${token:1}"
  done
  while [[ "$token" == *[\)\]\}\,\;] ]]; do
    token="${token%?}"
  done
  printf '%s' "$token"
}

expand_path_token() {
  local token="$1"
  local expanded="$token"
  local variable value braced_reference plain_reference
  # Expand only known cron environment variables. Never evaluate cron text as shell.
  for variable in DATAFLOW_ROOT MASTER_STAGE_ROOT PYTHON_BIN HOME PATH SHELL; do
    value="${!variable-}"
    [[ -n "$value" ]] || continue
    braced_reference="\${${variable}}"
    plain_reference="\$${variable}"
    expanded="${expanded//"$braced_reference"/$value}"
    expanded="${expanded//"$plain_reference"/$value}"
  done
  if [[ "$expanded" != /* && "$expanded" == */* ]]; then
    expanded="$REPO_ROOT/$expanded"
  fi
  printf '%s' "$expanded"
}

declare -A scripts=()

while IFS= read -r line; do
  trimmed="${line#"${line%%[![:space:]]*}"}"
  [[ -z "$trimmed" || "$trimmed" == \#* ]] && continue

  if [[ "$trimmed" =~ ^([A-Za-z_][A-Za-z0-9_]*)=(.*)$ ]]; then
    assignment_name="${BASH_REMATCH[1]}"
    assignment_value="${BASH_REMATCH[2]}"
    if [[ "${assignment_value:0:1}" == '"' && "${assignment_value: -1}" == '"' ]]; then
      assignment_value="${assignment_value:1:${#assignment_value}-2}"
    elif [[ "${assignment_value:0:1}" == "'" && "${assignment_value: -1}" == "'" ]]; then
      assignment_value="${assignment_value:1:${#assignment_value}-2}"
    fi
    if [[ "$assignment_value" == *'$'* || "$assignment_value" == *'`'* ]]; then
      echo "Skipping non-literal cron environment assignment: $assignment_name" >&2
      continue
    fi
    export "$assignment_name=$assignment_value"
    continue
  fi

  command="$(strip_cron_fields "$trimmed")"
  [[ -z "$command" ]] && continue

  read -ra parts <<<"$command"
  for part in "${parts[@]}"; do
    token="$(clean_token "$part")"
    [[ -z "$token" ]] && continue
    if [[ "$token" != *.sh && "$token" != *.py ]]; then
      continue
    fi
    expanded="$(expand_path_token "$token")"
    [[ "$expanded" != *'$'* ]] || continue
    [[ "$expanded" == /* ]] || continue
    scripts["$expanded"]=1
  done
done < "$CRON_FILE"

if (( ${#scripts[@]} == 0 )); then
  echo "No target scripts found in $CRON_FILE."
  exit 0
fi

declare -A kill_list=()
while read -r pid cmdline; do
  [[ -z "$pid" || "$pid" == "$this_pid" ]] && continue
  for script in "${!scripts[@]}"; do
    if [[ "$cmdline" == *"$script"* ]]; then
      kill_list["$pid"]="$script"
      break
    fi
  done
done < <(ps -eo pid=,args=)

if (( ${#kill_list[@]} == 0 )); then
  echo "No matching processes found for scripts in $CRON_FILE."
  exit 0
fi

for pid in "${!kill_list[@]}"; do
  script="${kill_list[$pid]}"
  if kill "$pid" 2>/dev/null; then
    echo "Sent SIGTERM to PID $pid (script match: $script)"
  else
    echo "Failed to kill PID $pid (script match: $script)" >&2
  fi
done
