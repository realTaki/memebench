#!/usr/bin/env bash
# Optional two-lane launch of the existing, independently runnable Harbor entries.
set -euo pipefail
root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
cd "$root"
usage(){
    cat <<'EOF'
Usage: tasks/_harbor/run_shared.sh --jobs-dir NEW_OUTPUT
  --zero benchmarks/copy_trading_zeroshot/MODEL_HARNESS
  --modeling benchmarks/copy_trading_modeling/MODEL_HARNESS
  --shared SHARED_RELEASE --examples TASK_RELEASE
  [--seed 42] [--size 200] [--paper-sample|--no-paper-sample] [--dry-run]

Repeat --zero or --modeling to queue more configurations sequentially in
that lane. The same seeded task parameters apply to both lanes. Each uses
its normal run.sh; the jobs share one dedicated MCP container.
EOF
}
die(){ printf '%s\n' "$*" >&2; usage >&2; exit 2; }
zero=() modeling=() common=()
jobroot="" shared="" examples="" dry_run=0
while (($#)); do
    case "$1" in
        --help|-h) usage; exit 0 ;;
        --zero|--modeling)
            (($#>=2)) || die "Missing entry for $1"
            task=copy_trading_zeroshot
            [[ "$1" == --modeling ]] && task=copy_trading_modeling
            entry=$(realpath "$2") || die "Entry not found: $2"
            [[ "$(dirname "$entry")" == "$root/benchmarks/$task" && -x "$entry/run.sh" && -f "$entry/config.json" ]] ||
                die "Expected an existing model/Harness configuration in benchmarks/$task"
            if [[ "$1" == --zero ]]; then zero+=("$entry"); else modeling+=("$entry"); fi
            shift 2 ;;
        --jobs-dir) (($#>=2)) || die "Missing output directory"; jobroot=$2; shift 2 ;;
        --shared|--examples|--seed|--size)
            (($#>=2)) || die "Missing value for $1"
            [[ "$1" == --shared ]] && shared=$2
            [[ "$1" == --examples ]] && examples=$2
            common+=("$1" "$2"); shift 2 ;;
        --paper-sample|--no-paper-sample|--dry-run)
            [[ "$1" == --dry-run ]] && dry_run=1
            common+=("$1"); shift ;;
        *) die "Unknown option: $1" ;;
    esac
done
((${#zero[@]} && ${#modeling[@]})) || die "Choose at least one entry in each lane"
[[ -n "$jobroot" && -n "$shared" && -n "$examples" ]] || die "Supply --jobs-dir, --shared and --examples"
umask 077
mkdir -p "$jobroot"
jobroot=$(realpath "$jobroot")
[[ -z "$(ls -A "$jobroot")" ]] || die "Use a new or empty output directory"
export MEME_SHARED_MCP_JOB_ROOT="$jobroot"
export MEME_SHARED_MCP_NAME="memebench-shared-$(date -u +%Y%m%dT%H%M%S)-$$-mcp"
export MEME_SHARED_MCP_SOURCE="$(git rev-parse HEAD)"
export PYTHONDONTWRITEBYTECODE=1
unset MEME_SHARED_MCP_COMMON_SHARED
stop="$jobroot/stop-after-current"
log(){ printf '%s %s\n' "$(date -u +%FT%TZ)" "$*" >> "$jobroot/status.log"; }
log "START source=$MEME_SHARED_MCP_SOURCE shared=$MEME_SHARED_MCP_NAME dry-run=$dry_run"
printf '%s\n' "$$" > "$jobroot/coordinator.pid"
stop_after_current(){ touch "$stop"; log "Stop requested; finish currently active native arms"; }
trap stop_after_current INT TERM
# A signal may interrupt Bash wait without ending its child; continue waiting.
wait_child(){
    local pid=$1 rc
    while :; do
        rc=0; wait "$pid" || rc=$?
        kill -0 "$pid" 2>/dev/null || return "$rc"
    done
}
run_lane(){
    local lane=$1 task=$2 n=0 entry child rc
    shift 2
    trap stop_after_current INT TERM
    for entry in "$@"; do
        [[ ! -e "$stop" ]] || { log "STOP $lane at arm boundary"; return 130; }
        n=$((n+1))
        # Do not silently change the selected profile or common task instruction
        # during a queue. Native plans record the actual execution commit.
        git diff --quiet "$MEME_SHARED_MCP_SOURCE" -- "${entry#"$root/"}/config.json" "tasks/$task/harbor/instruction.md" ||
            { log "STOP $lane source/profile changed before $(basename "$entry")"; return 1; }
        log "LAUNCH $lane $(basename "$entry") source=$(git rev-parse HEAD)"
        "$entry/run.sh" "${common[@]}" --jobs-dir "$jobroot/$lane" > "$jobroot/$lane-$n-$(basename "$entry").log" 2>&1 &
        child=$!
        printf '%s\n' "$child" > "$jobroot/$lane.active.pid"
        rc=0; wait_child "$child" || rc=$?
        if ((rc)); then log "STOP $lane $(basename "$entry") exit=$rc; preserve native evidence"; return "$rc"; fi
        log "COMPLETE $lane $(basename "$entry") exit=0"
    done
}
run_lane zero copy_trading_zeroshot "${zero[@]}" & zp=$!
run_lane modeling copy_trading_modeling "${modeling[@]}" & mp=$!
zs=0; ms=0
wait_child "$zp" || zs=$?
wait_child "$mp" || ms=$?
# Only the uniquely named MCP/anchor owned by this coordinator, after both
# native lanes have returned. Never stop or prune another benchmark.
if (( ! dry_run )); then
    docker rm -f "$MEME_SHARED_MCP_NAME" >/dev/null 2>&1 || :
    docker network rm "$MEME_SHARED_MCP_NAME-anchor" >/dev/null 2>&1 || :
fi
log "END zero=$zs modeling=$ms"
((zs==0 && ms==0))
