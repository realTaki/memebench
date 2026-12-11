#!/bin/sh
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
exec "${MEMEBENCH_AGY_PYTHON:?Start from run.sh}" "$here/adapter.py"
