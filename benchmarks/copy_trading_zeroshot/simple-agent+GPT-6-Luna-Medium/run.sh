#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
for arg in "$@"; do
  case "$arg" in
    --shared|--shared=*|--examples|--examples=*|--size|--size=*|--dry-run)
      exec "${PYTHON:-python3}" "$here/../../../tasks/_harbor/run.py" --entry "$here/config.json" "$@" ;;
  esac
done
export PYTHON="${PYTHON:-python3}"
for arg in "$@"; do
  case "$arg" in
    --preview|--adapter|--adapter=*|-h|--help) exec "$PYTHON" "$here/../../../tasks/copy_trading_zeroshot/runtime/launch.py" "$here" "$@" ;;
  esac
done
exec "$PYTHON" "$here/../../../tasks/copy_trading_zeroshot/runtime/launch.py" "$here" --adapter "$here/agent/run.sh" "$@"
