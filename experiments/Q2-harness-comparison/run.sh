#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if [ "$#" -lt 2 ] || [ "$1" = "--help" ]; then
  echo "Usage: $0 ARM DATASET [--preview] [--offset N] [--stop-offset N]"
  echo "Arms: simple-agent pi-agent-session codex-sdk"
  exit 0
fi
export MEMEBENCH_SIMPLE_AUTH=oauth MEMEBENCH_PI_AUTH_MODE=oauth MEMEBENCH_CODEX_AUTH=oauth
case "$1" in
  simple-agent|pi-agent-session|codex-sdk) arm="$1+GPT-6-Luna-Medium" ;;
  *) echo "Unknown Q2 harness arm" >&2; exit 64 ;;
esac
data="$2"
shift 2
mode=live
while [ "$#" -gt 0 ]; do
  case "$1" in
    --preview) mode=preview; shift ;;
    --offset|--stop-offset) break ;;
    *) echo "Unknown Q2 option: $1" >&2; exit 64 ;;
  esac
done
# Only permit queue slicing, never protocol/model/auth overrides.
n=1
for arg in "$@"; do
    if [ "$((n % 2))" = 1 ]; then
        case "$arg" in --offset|--stop-offset) ;; *) exit 64;; esac
    else
        case "$arg" in ''|*[!0-9]*) exit 64;; esac
    fi
    n=$((n+1))
done
[ "$((n % 2))" = 1 ] || exit 64
export PYTHON="${PYTHON:-python3}"
export PYTHONDONTWRITEBYTECODE=1
unset OPENAI_API_KEY CODEX_API_KEY
canonical="$here/../../benchmarks/copy_trading_zeroshot/$arm/run.sh"
if [ "$mode" = preview ]; then
    exec "$canonical" --dataset "$data" --seed 42 --count 200 --paper-only --case-timeout 300 --preview "$@"
fi
exec "$canonical" --dataset "$data" --seed 42 --count 200 --paper-only --case-timeout 300 --local-trace --chart-diagnostics "$@"
