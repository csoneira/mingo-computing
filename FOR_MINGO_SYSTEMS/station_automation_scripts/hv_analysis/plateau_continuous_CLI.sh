#!/usr/bin/env bash
# LIP HV scan with uninterrupted DAQ; same exclusive lock as plateau_CLI.sh.
set -Eeuo pipefail
export LC_ALL=C
START=5.600
END=6.050
STEP=0.050
MINUTES=1440
SETTLE=300
SAFE=''
APPROVED_MAX=''
DRY=0
YES=0
TOUCHED=0
COMPLETE=0
HV_DIR="${PLATEAU_HV_DIR:-/home/rpcuser/bin/HV}"
HV_BINARY="${PLATEAU_HV_BINARY:-$HV_DIR/hv}"
LOCK=/tmp/plateau_CLI.lock
usage() {
    cat <<'HELP'
Continuous LIP HV plateau scan (does not start, stop or signal DABC).
  -s, --start KV          First voltage (default 5.600)
  -e, --end KV            Last voltage (default 6.050)
  -i, --step KV           Increment (default 0.050)
  -t, --time MIN          Measurement minutes per point (default 1440)
  -w, --settle SEC        Settling seconds per point (default 300)
  -f, --safe KV           Independently approved restoration voltage
      --approved-max KV   Independently approved upper limit; required for live runs
  -n, --dry-run           Plan only: no controller, DAQ, lock or sleep
  -y, --yes               Skip interactive confirmation
  -h, --help              Show this help
Live operation requires station-approved limits and active independent HV
voltage/current protections and monitoring. This program does not read them.
HELP
}
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
log() { printf '%s %s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$*"; }
need() { (( $# >= 2 )) || die "Missing value for $1"; }
while (( $# )); do
    case "$1" in
        -s|--start) need "$@"; START=$2; shift 2;;
        -e|--end) need "$@"; END=$2; shift 2;;
        -i|--step) need "$@"; STEP=$2; shift 2;;
        -t|--time) need "$@"; MINUTES=$2; shift 2;;
        -w|--settle) need "$@"; SETTLE=$2; shift 2;;
        -f|--safe) need "$@"; SAFE=$2; shift 2;;
        --approved-max) need "$@"; APPROVED_MAX=$2; shift 2;;
        -n|--dry-run) DRY=1; shift;;
        -y|--yes) YES=1; shift;;
        -h|--help) usage; exit 0;;
        *) die "Unknown option: $1";;
    esac
done
volts() {
    local whole frac value
    [[ $1 =~ ^([0-9]{1,3})(\.([0-9]{1,3}))?$ ]] || return 1
    whole=${BASH_REMATCH[1]}; frac=${BASH_REMATCH[3]:-0}
    frac=${frac}000; frac=${frac:0:3}
    value=$((10#$whole * 1000 + 10#$frac))
    (( value > 0 )) || return 1
    printf '%d\n' "$value"
}
kv() { printf '%d.%03d' "$(( $1 / 1000 ))" "$(( $1 % 1000 ))"; }
start_v=$(volts "$START") || die 'Invalid start voltage'
end_v=$(volts "$END") || die 'Invalid end voltage'
step_v=$(volts "$STEP") || die 'Invalid step voltage'
(( end_v >= start_v )) || die 'End must be >= start'
(( (end_v-start_v) % step_v == 0 )) || die 'End must lie on the requested voltage grid'
[[ $MINUTES =~ ^[0-9]{1,6}$ && $SETTLE =~ ^[0-9]{1,6}$ ]] || die 'Invalid timing'
MINUTES=$((10#$MINUTES)); SETTLE=$((10#$SETTLE))
(( MINUTES > 0 )) || die 'Measurement duration must be positive'
points=$(( (end_v-start_v)/step_v+1 ))
(( points <= 1000 )) || die 'Too many points'
[[ -n $SAFE ]] || die 'Specify the approved restoration voltage with --safe'
safe_v=$(volts "$SAFE") || die 'Invalid restoration voltage'
if [[ -n $APPROVED_MAX ]]; then
    max_v=$(volts "$APPROVED_MAX") || die 'Invalid approved upper limit'
    (( end_v <= max_v && safe_v <= max_v )) || die 'Scan or restoration exceeds approved limit'
elif (( !DRY )); then
    die 'Live scan requires independently approved --approved-max'
fi
printf 'Mode: continuous DAQ (no stop/start/signal)\nPoints: %d\nDwell: %d min\nSettling: %d s\nRestoration: %s kV\n' \
    "$points" "$MINUTES" "$SETTLE" "$(kv "$safe_v")"
printf 'Planned duration, excluding controller overhead: %d seconds\n' "$((points*(MINUTES*60+SETTLE)))"
if (( DRY )); then
    for (( v=start_v; v<=end_v; v+=step_v )); do
        printf 'DRY RUN: set %s kV; settle %d s; measure %d min\n' "$(kv "$v")" "$SETTLE" "$MINUTES"
    done
    printf 'DRY RUN: restore %s kV; no hardware commands executed\n' "$(kv "$safe_v")"
    exit 0
fi
[[ -d $HV_DIR && -x $HV_BINARY ]] || die 'LIP controller missing'
command -v flock >/dev/null && command -v pgrep >/dev/null || die 'Required tools missing'
[[ ! -L $LOCK ]] || die 'Unexpected lock symlink'
exec 9>>"$LOCK"
flock -n 9 || die "Existing LIP plateau lock held ($LOCK); do not bypass or remove it"
pgrep -x dabc_exe >/dev/null || die 'DABC is not running; no HV changed'
if (( !YES )); then
    read -r -p 'Confirm approved HV limits and live independent protections/monitoring (yes/no): ' answer
    [[ $answer == yes ]] || { log 'CANCELLED'; exit 0; }
fi
set_hv() {
    local voltage
    voltage=$(kv "$1")
    log "HV_REQUEST kV=$voltage"
    if (cd "$HV_DIR" && "$HV_BINARY" -b 0 -I 1 -V "$voltage" -on) 9>&-; then
        log "HV_COMMAND_OK kV=$voltage (setpoint command, not measured readback)"
    else
        log "HV_COMMAND_FAILED kV=$voltage"
        return 1
    fi
}
restore() {
    local rc=$?
    trap - EXIT INT TERM HUP
    if (( TOUCHED && !COMPLETE )); then
        log 'SCAN_ABORTED; requesting approved restoration voltage'
        if ! set_hv "$safe_v"; then
            log 'RESTORATION_FAILED; station operator intervention required'
            rc=1
        fi
    fi
    exit "$rc"
}
trap restore EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP
for (( v=start_v; v<=end_v; v+=step_v )); do
    pgrep -x dabc_exe >/dev/null || die 'DABC not running; aborting scan'
    TOUCHED=1
    set_hv "$v" || die 'LIP controller command failed'
    log "SETTLING_START kV=$(kv "$v") seconds=$SETTLE"
    sleep "$SETTLE" 9>&-
    pgrep -x dabc_exe >/dev/null || die 'DABC not running after settling'
    log "MEASUREMENT_START kV=$(kv "$v")"
    sleep "$((MINUTES*60))" 9>&-
    pgrep -x dabc_exe >/dev/null || die 'DABC not running at end of measurement'
    log "MEASUREMENT_END kV=$(kv "$v")"
done
set_hv "$safe_v" || die 'Restoration command failed'
COMPLETE=1
log 'SCAN_COMPLETE; no DAQ stop/start/signal was issued'
