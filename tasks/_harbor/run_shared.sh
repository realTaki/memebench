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
  [--zero-resume EXACT_PRIOR_ZEROSHOT_JOB]

Repeat --zero or --modeling to queue more configurations sequentially in
that lane. The same seeded task parameters apply to both lanes. Each uses
its normal run.sh; the jobs share one dedicated MCP container.

For an authorized live Modeling-only source update, after retiring the old
owner and Modeling lane, adopt its still-running ZeroShot lane with
--adopt-zero-pid PID --shared-name NAME --shared-image-source COMMIT
instead of --zero. Use the same job root and release. The original peer and
container stay alive; the replacement coordinator owns eventual cleanup.
EOF
}
die(){ printf '%s\n' "$*" >&2; usage >&2; exit 2; }
zero=() modeling=() common=()
jobroot="" shared="" examples="" dry_run=0
adopt_peer="" adopt_name="" adopt_source="" zero_resume=""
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
        --zero-resume) (($#>=2)) || die "Missing existing ZeroShot job"; zero_resume=$(realpath "$2") || die "Prior job not found"; shift 2 ;;
        --adopt-zero-pid) (($#>=2)) || die "Missing peer process"; adopt_peer=$2; shift 2 ;;
        --shared-name) (($#>=2)) || die "Missing shared name"; adopt_name=$2; shift 2 ;;
        --shared-image-source) (($#>=2)) || die "Missing original image source"; adopt_source=$2; shift 2 ;;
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
if [[ -n "$zero_resume" ]]; then
    [[ -z "$adopt_peer" && -f "$zero_resume/batch-plan.json" ]] || die "Resume requires a named prior ZeroShot job and a new shared queue"
fi
if [[ -n "$adopt_peer" ]]; then
    (( ! dry_run && ! ${#zero[@]} && ${#modeling[@]} )) || die "Adopt only a live ZeroShot peer and start Modeling entries"
    [[ "$adopt_peer" =~ ^[0-9]+$ && "$adopt_name" =~ ^memebench-[a-z0-9-]+-mcp$ && "$adopt_source" =~ ^[a-f0-9]{40}$ ]] || die "Specify verified existing peer, MCP name and immutable image commit"
else
    ((${#zero[@]} && ${#modeling[@]})) || die "Choose at least one entry in each lane"
    [[ -z "$adopt_name$adopt_source" ]] || die "Adoption options require --adopt-zero-pid"
fi
[[ -n "$jobroot" && -n "$shared" && -n "$examples" ]] || die "Supply --jobs-dir, --shared and --examples"
umask 077
mkdir -p "$jobroot"
jobroot=$(realpath "$jobroot")
export MEME_SHARED_MCP_JOB_ROOT="$jobroot"
run_source="$(git rev-parse HEAD)"
if [[ -n "$adopt_peer" ]]; then
    [[ -f "$jobroot/status.log" && -f "$jobroot/zero.active.pid" ]] || die "Existing native queue receipts required"
    active_zero=$(cat "$jobroot/zero.active.pid")
    [[ "$(ps -o ppid= -p "$active_zero" | tr -d ' ')" == "$adopt_peer" ]] || die "The supplied peer does not own the active ZeroShot worker"
    [[ "$(docker inspect --format '{{index .Config.Labels "org.memebench.shared-mcp-root"}}' "$adopt_name")" == "$jobroot" ]] || die "Shared container does not own this job root"
    export MEME_SHARED_MCP_NAME="$adopt_name"
    export MEME_SHARED_MCP_SOURCE="$adopt_source"
else
    [[ -z "$(ls -A "$jobroot")" ]] || die "Use a new or empty output directory"
    export MEME_SHARED_MCP_NAME="memebench-shared-$(date -u +%Y%m%dt%H%M%S)-$$-mcp"
    export MEME_SHARED_MCP_SOURCE="$run_source"
fi
export PYTHONDONTWRITEBYTECODE=1
unset MEME_SHARED_MCP_COMMON_SHARED
stop="$jobroot/stop-after-current"
log(){ printf '%s %s\n' "$(date -u +%FT%TZ)" "$*" >> "$jobroot/status.log"; }
log "START source=$run_source image_source=$MEME_SHARED_MCP_SOURCE shared=$MEME_SHARED_MCP_NAME dry-run=$dry_run"
[[ -z "$adopt_peer" ]] || log "ADOPT existing ZeroShot lane PID=$adopt_peer"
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
    local lane=$1 task=$2 n=0 entry child rc logprefix
    local -a entry_args
    logprefix=$lane
    if [[ -n "$adopt_peer" && "$lane" == modeling ]]; then logprefix="modeling-dynamic"; fi
    shift 2
    trap stop_after_current INT TERM
    for entry in "$@"; do
        [[ ! -e "$stop" ]] || { log "STOP $lane at arm boundary"; return 130; }
        n=$((n+1))
        # Do not silently change the selected profile or common task instruction
        # during a queue. Native plans record the actual execution commit.
        git diff --quiet "$run_source" -- "${entry#"$root/"}/config.json" "tasks/$task/harbor/instruction.md" ||
            { log "STOP $lane source/profile changed before $(basename "$entry")"; return 1; }
        log "LAUNCH $lane $(basename "$entry") source=$(git rev-parse HEAD)"
        entry_args=("${common[@]}")
        if [[ "$lane" == zero && "$n" == 1 && -n "$zero_resume" ]]; then entry_args+=(--resume "$zero_resume"); fi
        "$entry/run.sh" "${entry_args[@]}" --jobs-dir "$jobroot/$lane" > "$jobroot/$logprefix-$n-$(basename "$entry").log" 2>&1 &
        child=$!
        printf '%s\n' "$child" > "$jobroot/$lane.active.pid"
        rc=0; wait_child "$child" || rc=$?
        if ((rc)); then log "STOP $lane $(basename "$entry") exit=$rc; preserve native evidence"; return "$rc"; fi
        log "COMPLETE $lane $(basename "$entry") exit=0"
    done
}
if [[ -n "$adopt_peer" ]]; then
    zp=$adopt_peer
else
    run_lane zero copy_trading_zeroshot "${zero[@]}" & zp=$!
fi
run_lane modeling copy_trading_modeling "${modeling[@]}" & mp=$!
printf '%s\n' "$zp" > "$jobroot/zero.queue.pid"
printf '%s\n' "$mp" > "$jobroot/modeling.queue.pid"
zs=0; ms=0
if [[ -n "$adopt_peer" ]]; then
    # The previous owner was retired; this peer is not a shell child. Wait for
    # its actual termination and inspect its own durable status, never signal it.
    while [[ -r "/proc/$zp/stat" ]] && [[ "$(awk '{print $3}' "/proc/$zp/stat" 2>/dev/null || :)" != Z ]]; do sleep 3; done
    [[ "$(grep -E ' (LAUNCH|COMPLETE|STOP) zero ' "$jobroot/status.log" | tail -1)" == *" COMPLETE zero "* ]] || zs=1
else
    wait_child "$zp" || zs=$?
fi
wait_child "$mp" || ms=$?
# Only the uniquely named MCP/anchor owned by this coordinator, after both
# native lanes have returned. Never stop or prune another benchmark.
if (( ! dry_run )); then
    docker rm -f "$MEME_SHARED_MCP_NAME" >/dev/null 2>&1 || :
    docker network rm "$MEME_SHARED_MCP_NAME-anchor" >/dev/null 2>&1 || :
fi
log "END zero=$zs modeling=$ms"
((zs==0 && ms==0))
