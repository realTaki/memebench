#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec "${PYTHON:-python3}" "$here/../../../tasks/_harbor/run.py" --entry "$here/config.json" "$@"
