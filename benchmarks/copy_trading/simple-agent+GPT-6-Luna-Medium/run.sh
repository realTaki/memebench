#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export PYTHON="${PYTHON:-python3}"
for arg in "$@"; do
  case "$arg" in
    --preview|--adapter|--adapter=*|-h|--help) exec "$PYTHON" "$here/../launch.py" "$here" "$@" ;;
  esac
done
exec "$PYTHON" "$here/../launch.py" "$here" --adapter "$here/agent/run.sh" "$@"
