#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
umask 077
unset OPENAI_API_KEY CODEX_API_KEY
export PYTHON="${PYTHON:-python3}" PYTHONDONTWRITEBYTECODE=1
exec "$PYTHON" "$here/run.py" "$@"
