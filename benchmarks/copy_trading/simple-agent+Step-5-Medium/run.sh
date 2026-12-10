#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
for arg in "$@"; do
  case "$arg" in --preview|--adapter|--adapter=*|--help|-h)
    exec "${PYTHON:-python3}" "$here/../launch.py" "$here" "$@";;
  esac
done
exec "${PYTHON:-python3}" "$here/../launch.py" "$here" "$@" --adapter "$here/../step5-simple.sh"
