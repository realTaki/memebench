#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
umask 077
export PYTHONDONTWRITEBYTECODE=1
exec "${PYTHON:-python3}" "$here/../native_entry.py" "Q2-harness-comparison" "$@"
