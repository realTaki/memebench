#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
"${PYTHON:-python3}" "$here/../step5-preflight.py" "$@"
for arg in "$@"; do
  case "$arg" in
    --preview|--adapter|--adapter=*|-h|--help) exec "${PYTHON:-python3}" "$here/../launch.py" "$here" "$@" ;;
  esac
done
exec "${PYTHON:-python3}" "$here/../launch.py" "$here" --adapter "$here/../pi-agent-session+GPT-6-Luna-Medium/adapter.mjs" "$@"
