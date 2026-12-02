#!/usr/bin/env bash
# Move the MINGO01 unpacker workspace to the external data disk.
set -euo pipefail

step_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
repo_root="$(git -C "$step_dir" rev-parse --show-toplevel)"
workspace="$(dirname -- "$step_dir")/UNPACKER_ZERO_STAGE_FILES/system/devices/TRB3/mingo01/data/daqData"
mount=/home/data
destination="$mount/mingo/UNPACKER_WORKSPACES/MINGO01/daqData"
retired="${workspace}.pre-offload"
lock="$repo_root/CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/LOCKS/cron/unpacker_workspace_mingo01.lock"
semaphore=rawData/dat/semaphore

if ! mountpoint -q "$mount"; then
    printf 'External data disk is unavailable at %s.\n' "$mount" >&2
    exit 1
fi

mkdir -p -- "$(dirname -- "$lock")"
# Serialize retries independently of the workspace lock so preseeding can run live.
exec {migration_fd}>>"${lock}.migration"
flock -n "$migration_fd" || exit 1
exec {workspace_fd}>>"$lock"

if [[ -L "$workspace" ]]; then
    [[ "$(readlink -- "$workspace")" == "$destination" && -d "$workspace" ]]
    flock -x "$workspace_fd"
    if [[ -d "$retired" && ! -L "$retired" ]]; then
        rm -rf --one-file-system -- "$retired"
    fi
    printf 'MINGO01 workspace already uses %s.\n' "$destination"
    exit 0
fi

if [[ -d "$retired" && ! -e "$workspace" ]]; then
    flock -x "$workspace_fd"
    mv -T -- "$retired" "$workspace"
    flock -u "$workspace_fd"
fi
[[ -d "$workspace" && ! -e "$retired" ]]
mkdir -p -- "$destination"
if [[ "$(realpath -- "$destination")" != "$destination" ]] ||
   [[ "$(findmnt -n -o TARGET --target "$destination")" != "$mount" ]]; then
    printf 'Unexpected mount or link for %s.\n' "$destination" >&2
    exit 1
fi

# Preseed without removing anything from the live tree. A file can vanish if
# the unpacker hands it off while this pass is reading the workspace.
printf 'Preseeding %s while the unpacker remains available.\n' "$destination"
rsync -aH --bwlimit=18000 -- "$workspace/" "$destination/" || {
    status=$?
    (( status == 24 )) || exit "$status"
}

printf 'Waiting for running unpackers to finish.\n'
flock -x "$workspace_fd"
mountpoint -q "$mount"
if [[ -e "$workspace/$semaphore" ]]; then
    printf 'The unpacker semaphore still exists. Leaving the live workspace in place.\n' >&2
    exit 1
fi

# Reconcile changes since preseeding and compare content under the cutover lock.
rsync -aH --checksum --delete --stats -- "$workspace/" "$destination/"
[[ "$(findmnt -n -o TARGET --target "$destination")" == "$mount" ]]
link_dir="$(mktemp -d -- "${workspace}.link.XXXXXX")"
cleanup() {
    if [[ ! -e "$workspace" && ! -L "$workspace" && -d "$retired" ]]; then
        mv -T -- "$retired" "$workspace"
    fi
    rm -f -- "$link_dir/workspace"
    rmdir -- "$link_dir"
}
trap cleanup EXIT
ln -s -- "$destination" "$link_dir/workspace"
mv -T -- "$workspace" "$retired"
mv -T -- "$link_dir/workspace" "$workspace"
[[ "$workspace" -ef "$destination" ]]
printf 'MINGO01 workspace now uses %s.\n' "$destination"
flock -u "$workspace_fd"
# The live path is now external and the retired copy has no writers.
rm -rf --one-file-system -- "$retired"
