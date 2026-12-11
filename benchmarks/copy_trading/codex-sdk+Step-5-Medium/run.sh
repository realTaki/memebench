#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
"${PYTHON:-python3}" "$here/../step5-preflight.py" "$@"
for arg in "$@"; do
  case "$arg" in --preview|--adapter|--adapter=*|--help|-h)
    exec "${PYTHON:-python3}" "$here/../launch.py" "$here" "$@";;
  esac
done
exec "${PYTHON:-python3}" "$here/../launch.py" "$here" "$@" --adapter "$here/../codex-sdk+GPT-6-Luna-Medium/agent/run.mjs"
