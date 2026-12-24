#!/bin/sh
set -eu
d=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec python3 "$d/../../run.py" --entry "$d/config.json" "$@"
