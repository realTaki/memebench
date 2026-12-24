#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
for arg in "$@"; do
  case "$arg" in --preview|--adapter|--adapter=*|--help|-h)
    exec "${PYTHON:-python3}" "$here/../../../tasks/copy_trading_zeroshot/runtime/launch.py" "$here" "$@";;
  esac
done
[ "${MEMEBENCH_CODEX_AUTH:-oauth}" = oauth ] || exit 64
node "$here/../codex-sdk+GPT-6-Luna-Medium/agent/auth.mjs"
exec "${PYTHON:-python3}" "$here/../../../tasks/copy_trading_zeroshot/runtime/launch.py" "$here" "$@" --adapter "$here/../codex-sdk+GPT-6-Luna-Medium/agent/run.mjs"
