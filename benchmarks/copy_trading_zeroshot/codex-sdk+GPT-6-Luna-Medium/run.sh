#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
for arg in "$@"; do
  case "$arg" in
    --shared|--shared=*|--examples|--examples=*|--size|--size=*|--dry-run)
      exec "${PYTHON:-python3}" "$here/../../../tasks/_harbor/run.py" --entry "$here/config.json" "$@" ;;
  esac
done
for arg in "$@"; do
  case "$arg" in --preview|--adapter|--adapter=*|--help|-h)
    exec "${PYTHON:-python3}" "$here/../../../tasks/copy_trading_zeroshot/runtime/launch.py" "$here" "$@";;
  esac
done
node "$here/agent/auth.mjs"
exec "${PYTHON:-python3}" "$here/../../../tasks/copy_trading_zeroshot/runtime/launch.py" "$here" "$@" --adapter "$here/agent/run.mjs"
