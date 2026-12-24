#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
"${PYTHON:-python3}" "$here/../_shared/step5/preflight.py" "$@"
for arg in "$@"; do
  case "$arg" in
    --preview|--adapter|--adapter=*|-h|--help) exec "${PYTHON:-python3}" "$here/../../../tasks/copy_trading_zeroshot/runtime/launch.py" "$here" "$@" --expected-auth-mode api_key ;;
  esac
done
exec "${PYTHON:-python3}" "$here/../../../tasks/copy_trading_zeroshot/runtime/launch.py" "$here" --adapter "$here/../pi-agent-session+GPT-6-Luna-Medium/adapter.mjs" "$@" --expected-auth-mode api_key
