#!/bin/sh
set -eu
d=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec python3 "$d/../../../tasks/_harbor/run.py" --entry "$d/config.json" "$@"
