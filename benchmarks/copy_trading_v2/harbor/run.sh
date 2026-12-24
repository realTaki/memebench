#!/bin/sh
set -eu
exec python3 "$(dirname "$0")/../../../kaggle-kit/harbor/run.py" copy_trading_v2 "$@"
