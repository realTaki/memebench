#!/bin/sh
# Host-side entry for an authorized Docker/Harbor executor with two dataset mounts.
# Reuse the existing native taskset; no additional runner or task implementation.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=$(CDPATH= cd -- "$here/../../.." && pwd)
: "${MEME_SHARED:?Path to mounted takiwang/memebench version 1 root}"
: "${MEME_EXAMPLES:?Path to mounted takiwang/memebench-copytrading-task version 1 root}"
if [ "$#" -lt 3 ]; then
    echo "Usage: run.sh ENTRY_CONFIG SEED N [--dry-run] [native runner options]" >&2
    exit 2
fi
entry=$1 seed=$2 size=$3
shift 3
exec "${PYTHON:-python3}" "$root/tasks/_harbor/run.py" \
    --entry "$entry" --shared "$MEME_SHARED" --examples "$MEME_EXAMPLES" \
    --seed "$seed" --size "$size" "$@"
