#!/usr/bin/env bash
# Optional two-lane launch of the existing, independently runnable Harbor entries.
set -euo pipefail
root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
cd "$root"
usage(){
    cat <<'EOF'
Usage: tasks/_harbor/run_shared.sh --jobs-dir NEW_OUTPUT
  --zero benchmarks/copy_trading_zeroshot/MODEL_HARNESS
  [--modeling benchmarks/copy_trading_modeling/MODEL_HARNESS
   | --zero-peer benchmarks/copy_trading_zeroshot/MODEL_HARNESS]
  --shared SHARED_RELEASE --examples TASK_RELEASE [--modeling-examples TASK_RELEASE]
  [--seed 42] [--zero-size 200] [--modeling-size 500] [--size N]
  [--paper-sample|--no-paper-sample] [--dry-run [--qualify-server-roster]]
  [--evidence-projection full|no-name-symbol|no-comments|no-derived-finance|no-basic-metadata]
  [--zero-resume EXACT_PRIOR_ZEROSHOT_JOB]

Repeat --zero, --modeling or --zero-peer to queue more configurations
sequentially in that lane. Modeling and ZeroShot peer are mutually exclusive.
At least one lane is required; an idle peer can be adopted later.
The optional --modeling-examples selects a separate read-only task release.
The seed and sampling scope apply to both lanes. ZeroShot defaults to 200
questions; Modeling defaults to 500. Explicit --size N applies to both;
the task-specific size options take precedence. Registered Q1/Q2/Q3 arms
use their own fixed paper cohort and reject conflicting explicit sizes.
--dry-run --qualify-server-roster admits actual release rosters inside the
MCP container without starting an Agent (fresh canonical or registered entries).
Repeat the normal benchmark entry for a distinct Q4 repetition.
--evidence-projection selects one registered Q1 treatment for a single fresh
canonical benchmark lane (seed42, paper cohort 200/500). It is forwarded to
the existing native entry; omitted means unchanged default behavior. It cannot
be combined with registered experiment entries, peers, resume or adoption.
The jobs share one dedicated MCP container. For an exact reviewed historical
ZeroShot rate-limit recovery, an exactly replayed undelivered read-only page,
or a distinct second read-only transport fault
after the original coordinator ended, a new solo queue may specify its
qualified --shared-image-source while no peer is available.
Exact undelivered-page replay also requires MEME_READONLY_REPLAY_PYTHON
when Harbor's Python lacks the originally pinned evaluator MCP/PyArrow.
Use the compatible interpreter with the recorded executor dependency
inventory; an incompatible or changed interpreter fails the review.

After an authorized handoff at an idle lane's arm boundary, retire the old
coordinator and adopt the still-running peer with either
--adopt-zero-pid PID, --adopt-modeling-pid PID or
--adopt-zero-peer-pid PID, plus
--shared-name NAME --shared-image-source COMMIT. Omit entries for the adopted
lane; use the same job root and release. The peer and shared container stay
alive; the replacement coordinator owns eventual cleanup.
EOF
}
die(){ printf '%s\n' "$*" >&2; usage >&2; exit 2; }
zero=() modeling=() zero_peer=() common=()
jobroot="" shared="" examples="" modeling_examples="" dry_run=0
adopt_peer="" adopt_lane="" adopt_name="" adopt_source="" zero_resume=""
seed=42 size="" zero_size="" modeling_size="" paper=1 experiments=0 qualify=0 projection=""
while (($#)); do
    case "$1" in
        --help|-h) usage; exit 0 ;;
        --zero|--modeling|--zero-peer)
            (($#>=2)) || die "Missing entry for $1"
            task=copy_trading_zeroshot
            [[ "$1" == --modeling ]] && task=copy_trading_modeling
            entry=$(realpath "$2") || die "Entry not found: $2"
            [[ -x "$entry/run.sh" ]] || die "Missing registered run.sh"
            if [[ "$(dirname "$entry")" == "$root/benchmarks/$task" ]]; then
                [[ -f "$entry/config.json" ]] || die "Missing benchmark configuration"
            else
                case "$(dirname "$entry")" in
                    "$root/experiments/Q1-mcp-ablation"|"$root/experiments/Q2-harness-comparison"|"$root/experiments/Q3-model-comparison") ;;
                    *) die "Expected a canonical benchmark or registered Q1/Q2/Q3 arm" ;;
                esac
                profile="$entry/config.json"
                [[ "$task" != copy_trading_modeling ]] || profile="$entry/modeling/config.json"
                [[ -f "$profile" ]] || die "Registered experiment has no profile for $task"
                experiments=1
            fi
            case "$1" in
                --zero) zero+=("$entry") ;;
                --modeling) modeling+=("$entry") ;;
                --zero-peer) zero_peer+=("$entry") ;;
            esac
            shift 2 ;;
        --jobs-dir) (($#>=2)) || die "Missing output directory"; jobroot=$2; shift 2 ;;
        --zero-resume) (($#>=2)) || die "Missing existing ZeroShot job"; zero_resume=$(realpath "$2") || die "Prior job not found"; shift 2 ;;
        --adopt-zero-pid|--adopt-modeling-pid|--adopt-zero-peer-pid)
            (($#>=2)) && [[ -z "$adopt_peer" ]] || die "Specify one existing peer process"
            adopt_lane=${1#--adopt-}; adopt_lane=${adopt_lane%-pid}
            adopt_peer=$2; shift 2 ;;
        --shared-name) (($#>=2)) || die "Missing shared name"; adopt_name=$2; shift 2 ;;
        --shared-image-source) (($#>=2)) || die "Missing original image source"; adopt_source=$2; shift 2 ;;
        --shared|--seed)
            (($#>=2)) || die "Missing value for $1"
            [[ "$1" == --shared ]] && shared=$2
            [[ "$1" == --seed ]] && seed=$2
            common+=("$1" "$2"); shift 2 ;;
        --examples|--modeling-examples)
            (($#>=2)) || die "Missing value for $1"
            [[ "$1" == --examples ]] && examples=$2
            [[ "$1" == --modeling-examples ]] && modeling_examples=$2
            shift 2 ;;
        --size|--zero-size|--modeling-size)
            (($#>=2)) && [[ "$2" =~ ^[1-9][0-9]*$ ]] || die "Expected positive case count for $1"
            case "$1" in
                --size) size=$2 ;;
                --zero-size) zero_size=$2 ;;
                --modeling-size) modeling_size=$2 ;;
            esac
            shift 2 ;;
        --evidence-projection)
            (($#>=2)) && [[ -z "$projection" ]] || die "Specify one evidence projection"
            case "$2" in
                full|no-name-symbol|no-comments|no-derived-finance|no-basic-metadata) projection=$2 ;;
                *) die "Unknown Q1 evidence projection" ;;
            esac
            shift 2 ;;
        --qualify-server-roster)
            qualify=1
            common+=("$1"); shift ;;
        --paper-sample|--no-paper-sample|--dry-run)
            [[ "$1" == --dry-run ]] && dry_run=1
            [[ "$1" == --paper-sample ]] && paper=1
            [[ "$1" == --no-paper-sample ]] && paper=0
            common+=("$1"); shift ;;
        *) die "Unknown option: $1" ;;
    esac
done
if ((${#modeling[@]})) || [[ "$adopt_lane" == modeling ]]; then
    [[ ${#zero_peer[@]} == 0 && "$adopt_lane" != zero-peer ]] || die "Choose Modeling or ZeroShot peer, not both"
fi
second_lane=modeling
second_task=copy_trading_modeling
if ((${#zero_peer[@]})) || [[ "$adopt_lane" == zero-peer ]]; then
    second_lane=zero-peer
    second_task=copy_trading_zeroshot
fi
if ((experiments)); then
    [[ "$seed" == 42 && "$paper" == 1 ]] || die "Registered experiments use their fixed seed-42 paper cohorts"
fi
if [[ -n "$projection" ]]; then
    (( ! experiments && ${#zero[@]} + ${#modeling[@]} == 1 && ! ${#zero_peer[@]} )) &&
        [[ -z "$adopt_peer" && -z "$zero_resume" && -z "$adopt_source" && -z "$adopt_name" ]] ||
        die "Explicit evidence projection requires a single fresh canonical benchmark lane"
    [[ "$seed" == 42 && "$paper" == 1 ]] || die "Explicit Q1 evidence projection requires the paper seed-42 cohort"
    if (( ${#zero[@]} )); then
        [[ "${zero_size:-${size:-200}}" == 200 ]] || die "Explicit Q1 ZeroShot projection requires 200 cases"
    else
        [[ "${modeling_size:-${size:-500}}" == 500 ]] || die "Explicit Q1 Modeling projection requires 500 cases"
    fi
    common+=(--evidence-projection "$projection")
fi
if ((qualify)); then
    ((dry_run)) && [[ -z "$adopt_peer" ]] &&
        [[ -z "$zero_resume" || -n "$adopt_source" ]] ||
        die "Server-roster qualification requires a fresh dry-run or an explicitly pinned reviewed solo continuation"
fi
if [[ -n "$zero_resume" ]]; then
    [[ "$adopt_lane" != zero && -f "$zero_resume/batch-plan.json" && "${zero[0]:-}" == "$root/benchmarks/copy_trading_zeroshot/"* ]] ||
        die "Resume starts with a canonical ZeroShot benchmark and named prior job"
fi
if [[ -n "$adopt_peer" ]]; then
    ((!dry_run)) || die "Adoption requires a live peer"
    if [[ "$adopt_lane" == zero ]]; then
        (( ! ${#zero[@]} && (${#modeling[@]} + ${#zero_peer[@]}) )) || die "Adopt ZeroShot and start second-lane entries"
    else
        (( ${#zero[@]} && ! ${#modeling[@]} && ! ${#zero_peer[@]} )) || die "Adopt second lane and start ZeroShot entries"
    fi
    [[ "$adopt_peer" =~ ^[0-9]+$ && "$adopt_name" =~ ^memebench-[a-z0-9-]+-mcp$ && "$adopt_source" =~ ^[a-f0-9]{40}$ ]] || die "Specify verified existing peer, MCP name and immutable image commit"
else
    ((${#zero[@]} + ${#modeling[@]} + ${#zero_peer[@]})) || die "Choose at least one entry across the two lanes"
    [[ -z "$adopt_name" ]] || die "Adoption name requires a peer PID"
    if [[ -n "$adopt_source" ]]; then
        [[ -n "$zero_resume" && ${#zero[@]} == 1 && ${#modeling[@]} == 0 && ${#zero_peer[@]} == 0 ]] ||
            die "Pinned new shared image requires an exact reviewed solo recovery"
        python3 - "$zero_resume" "$adopt_source" "${zero[0]#"$root/"}" <<'PY_CHECK'
from pathlib import Path
import json,subprocess,sys
from tasks._harbor.rate_limit_recovery import exact_original, source_equivalence, ORIGINAL_SOURCE, CLEAN_MCP_SOURCE, REASON
job=Path(sys.argv[1])
source=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
if (job/"private/provider-infrastructure-review.json").is_file():
    exact_original(job)
    review=json.loads((job/"private/provider-infrastructure-review.json").read_text())
    if (sys.argv[2]!=CLEAN_MCP_SOURCE or review.get("reason")!=REASON
        or not source_equivalence(ORIGINAL_SOURCE,source,sys.argv[3]+"/config.json")):
        raise SystemExit("Exact reviewed historical solo recovery image proof missing")
else:
    from tasks._harbor.provider_recovery import READONLY_PAGE_REPLAY, verified_continued_transport, reviewed_same_source_transport
    if (job/"private"/READONLY_PAGE_REPLAY).is_file():
        # The ordinary Harbor environment owns PyArrow and the exact input
        # validators; this host-side proof makes no model or network request.
        import shlex,shutil
        command=shlex.split(Path(shutil.which("harbor")).open().readline().removeprefix("#!").strip())
        if not command or "python" not in command[-1]:
            raise SystemExit("Harbor's Python entry point is required for exact page replay")
        subprocess.run([*command,"-c","import sys;from tasks._harbor.provider_recovery import verified_replayed_transport;verified_replayed_transport(sys.argv[1])",
                        str(job)],check=True)
    else:
        verified_continued_transport(job)
    plan=json.loads((job/"batch-plan.json").read_text())
    canonical=subprocess.check_output(["git","rev-parse","origin/main"],text=True).strip()
    if (sys.argv[2]!=plan["mcp_source_commit"] or plan["configuration"]!=sys.argv[3]+"/config.json"
        or not reviewed_same_source_transport(Path.cwd(),plan["commit"],source,sys.argv[2],canonical,continued=True)):
        raise SystemExit("Exact reviewed continuation solo recovery image proof missing")
PY_CHECK
    fi
fi
[[ -n "$jobroot" && -n "$shared" && -n "$examples" ]] || die "Supply --jobs-dir, --shared and --examples"
examples=$(realpath "$examples") || die "Task release not found"
modeling_examples=$(realpath "${modeling_examples:-$examples}") || die "Modeling task release not found"
[[ -d "$examples" && -d "$modeling_examples" ]] || die "Expected task release directories"
export MEME_SHARED_MCP_COMMON_EXAMPLES="$examples"
export MEME_SHARED_MCP_MODELING_EXAMPLES="$modeling_examples"
umask 077
mkdir -p "$jobroot"
jobroot=$(realpath "$jobroot")
export MEME_SHARED_MCP_JOB_ROOT="$jobroot"
run_source="$(git rev-parse HEAD)"
if [[ -n "$adopt_peer" ]]; then
    [[ -f "$jobroot/status.log" && -f "$jobroot/$adopt_lane.active.pid" ]] || die "Existing native queue receipts required"
    active_peer=$(cat "$jobroot/$adopt_lane.active.pid")
    [[ "$(ps -o ppid= -p "$active_peer" | tr -d ' ')" == "$adopt_peer" ]] || die "The supplied peer does not own the active worker"
    [[ "$(docker inspect --format '{{index .Config.Labels "org.memebench.shared-mcp-root"}}' "$adopt_name")" == "$jobroot" ]] || die "Shared container does not own this job root"
    export MEME_SHARED_MCP_NAME="$adopt_name"
    export MEME_SHARED_MCP_SOURCE="$adopt_source"
else
    [[ -z "$(ls -A "$jobroot")" ]] || die "Use a new or empty output directory"
    export MEME_SHARED_MCP_NAME="memebench-shared-$(date -u +%Y%m%dt%H%M%S)-$$-mcp"
    export MEME_SHARED_MCP_SOURCE="${adopt_source:-$run_source}"
fi
export PYTHONDONTWRITEBYTECODE=1
unset MEME_SHARED_MCP_COMMON_SHARED
stop="$jobroot/stop-after-current"
log(){ printf '%s %s\n' "$(date -u +%FT%TZ)" "$*" >> "$jobroot/status.log"; }
log "START source=$run_source image_source=$MEME_SHARED_MCP_SOURCE shared=$MEME_SHARED_MCP_NAME dry-run=$dry_run"
[[ -z "$adopt_peer" ]] || log "ADOPT existing $adopt_lane lane PID=$adopt_peer"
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
    local lane=$1 task=$2 n=0 entry child rc logprefix profile benchmark label requested_count lane_count lane_examples
    local -a entry_args
    if [[ "$task" == copy_trading_modeling ]]; then
        requested_count=${modeling_size:-$size}
        lane_count=${requested_count:-500}
        lane_examples=$modeling_examples
    else
        requested_count=${zero_size:-$size}
        lane_count=${requested_count:-200}
        lane_examples=$examples
    fi
    logprefix=$lane
    if [[ -n "$adopt_peer" ]]; then logprefix="$lane-adopt-$$"; fi
    shift 2
    trap stop_after_current INT TERM
    for entry in "$@"; do
        [[ ! -e "$stop" ]] || { log "STOP $lane at arm boundary"; return 130; }
        n=$((n+1))
        # Bind the actual registered experiment and its model profile, or the
        # ordinary benchmark profile; all use their existing native entry.
        profile="$entry/config.json"; label=$(basename "$entry")
        entry_args=("${common[@]}" --examples "$lane_examples" --size "$lane_count")
        benchmark="$profile"
        if [[ "$entry" == "$root/experiments/"* ]]; then
            [[ "$task" != copy_trading_modeling ]] || profile="$entry/modeling/config.json"
            if [[ -n "$requested_count" ]] &&
               [[ "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["count"])' "$profile")" != "$requested_count" ]]; then
                log "STOP $lane explicit size conflicts with registered experiment $label"
                return 1
            fi
            benchmark=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["benchmark_config"])' "$profile")
            benchmark="$root/$benchmark"
            [[ "$(dirname "$(dirname "$benchmark")")" == "$root/benchmarks/$task" && -f "$benchmark" ]] ||
                { log "STOP $lane unmatched experiment benchmark"; return 1; }
            label="$(basename "$(dirname "$entry")")/$label"
            entry_args=(--task "$task" --shared "$shared" --examples "$lane_examples")
            ((dry_run==0)) || entry_args+=(--dry-run)
            ((qualify==0)) || entry_args+=(--qualify-server-roster)
        fi
        git diff --quiet "$run_source" -- "${profile#"$root/"}" "${benchmark#"$root/"}" "tasks/$task/harbor/instruction.md" ||
            { log "STOP $lane source/profile changed before $label"; return 1; }
        log "LAUNCH $lane $label source=$(git rev-parse HEAD)"
        if [[ "$lane" == zero && "$n" == 1 && -n "$zero_resume" ]]; then entry_args+=(--resume "$zero_resume"); fi
        "$entry/run.sh" "${entry_args[@]}" --jobs-dir "$jobroot/$lane" > "$jobroot/$logprefix-$n-${label//\//_}.log" 2>&1 &
        child=$!
        printf '%s\n' "$child" > "$jobroot/$lane.active.pid"
        rc=0; wait_child "$child" || rc=$?
        if ((rc)); then log "STOP $lane $label exit=$rc; preserve native evidence"; return "$rc"; fi
        log "COMPLETE $lane $label exit=0"
    done
}
if [[ "$adopt_lane" == zero ]]; then
    zp=$adopt_peer
else
    run_lane zero copy_trading_zeroshot "${zero[@]}" & zp=$!
fi
if [[ "$adopt_lane" == "$second_lane" ]]; then
    mp=$adopt_peer
elif [[ "$second_lane" == zero-peer ]]; then
    run_lane "$second_lane" "$second_task" "${zero_peer[@]}" & mp=$!
else
    run_lane "$second_lane" "$second_task" "${modeling[@]}" & mp=$!
fi
printf '%s\n' "$zp" > "$jobroot/zero.queue.pid"
printf '%s\n' "$mp" > "$jobroot/$second_lane.queue.pid"
wait_adopted(){
    local lane=$1 pid=$2
    # Previous ownership was retired. Never signal the adopted peer.
    while [[ -r "/proc/$pid/stat" ]] && [[ "$(awk '{print $3}' "/proc/$pid/stat" 2>/dev/null || :)" != Z ]]; do sleep 3; done
    [[ "$(grep -E " (LAUNCH|COMPLETE|STOP) $lane " "$jobroot/status.log" | tail -1)" == *" COMPLETE $lane "* ]]
}
zs=0; ms=0
if [[ "$adopt_lane" == zero ]]; then wait_adopted zero "$zp" || zs=$?
else wait_child "$zp" || zs=$?; fi
if [[ "$adopt_lane" == "$second_lane" ]]; then wait_adopted "$second_lane" "$mp" || ms=$?
else wait_child "$mp" || ms=$?; fi
# Only the uniquely named MCP/anchor owned by this coordinator, after both
# native lanes have returned. Never stop or prune another benchmark.
if (( ! dry_run || qualify )); then
    docker rm -f "$MEME_SHARED_MCP_NAME" >/dev/null 2>&1 || :
    docker network rm "$MEME_SHARED_MCP_NAME-anchor" >/dev/null 2>&1 || :
fi
log "END zero=$zs $second_lane=$ms"
((zs==0 && ms==0))
