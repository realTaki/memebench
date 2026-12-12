#!/usr/bin/env bash
set -euo pipefail
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
protocol=legacy_json_v1
args=()
while (($#)); do
  case "$1" in
    --specialist-protocol)
      (($# >= 2)) || { echo 'Missing --specialist-protocol value' >&2; exit 2; }
      protocol=$2; shift 2 ;;
    --specialist-protocol=*) protocol=${1#*=}; shift ;;
    *) args+=("$1"); shift ;;
  esac
done
case "$protocol" in
  legacy_json_v1|natural_analysis_v1|legacy_json_repair_v1) ;;
  *) echo 'Use specialist protocol legacy_json_v1, natural_analysis_v1 or legacy_json_repair_v1' >&2; exit 2 ;;
esac
export MEMEBENCH_SIMPLE_SPECIALIST_PROTOCOL="$protocol"
export PYTHON="${PYTHON:-python3}"
"${PYTHON:-python3}" "$here/../../../tasks/copy_trading/providers/step5/preflight.py" "${args[@]}"
for arg in "${args[@]}"; do
  case "$arg" in --preview|--adapter|--adapter=*|--help|-h)
    if [[ "$arg" == --help || "$arg" == -h ]]; then
      printf '%s\n' 'Step-5 Simple option: --specialist-protocol {legacy_json_v1,natural_analysis_v1,legacy_json_repair_v1}'
    fi
    exec "$PYTHON" "$here/../../../tasks/copy_trading/runtime/launch.py" "$here" "${args[@]}" ;;
  esac
done
exec "$PYTHON" "$here/../../../tasks/copy_trading/runtime/launch.py" "$here" "${args[@]}" --adapter "$here/run-adapter.sh"
