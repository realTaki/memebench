#!/usr/bin/env bash
set -euo pipefail
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export PYTHON="${PYTHON:-python3}"
"${PYTHON:-python3}" "$here/../_shared/step5/preflight.py" "$@"
for arg in "$@"; do
  case "$arg" in --preview|--adapter|--adapter=*|--help|-h)
    exec "$PYTHON" "$here/../../../tasks/copy_trading_zeroshot/runtime/launch.py" "$here" "$@" --expected-auth-mode api_key ;;
  esac
done
exec "$PYTHON" "$here/../../../tasks/copy_trading_zeroshot/runtime/launch.py" "$here" "$@" --expected-auth-mode api_key --adapter "$here/run-adapter.sh"
