#!/usr/bin/env bash
# Train DreamerV3 (third_party/dreamerv3 @ e01491f) with --configs dmc_proprio (size1m,
# dmc_walker_walk, proprioceptive inputs) on the CPU or an NVIDIA GPU.
#
# Usage (repo root): workload/train.sh LOGDIR STEPS DTYPE PLATFORM [extra DreamerV3 flags ...]
#   DTYPE: float32 or bfloat16 (jax.compute_dtype). PLATFORM: cpu or cuda (jax.platform; cuda
#   needs the requirements-cuda.lock packages). Everything else is the dmc_proprio config; only
#   run.steps is capped. Resuming: rerun with the same LOGDIR.
set -euo pipefail
source "$(dirname "$0")/../scripts/env.sh"
if [ $# -lt 4 ]; then sed -n '2,9p' "$0"; exit 2; fi
LOGDIR=$1; STEPS=$2; DTYPE=$3; PLATFORM=$4; shift 4
case "$PLATFORM" in cpu|cuda) ;; *) echo "PLATFORM must be cpu or cuda" >&2; exit 2 ;; esac
exec "$WMCGRA_VENV/bin/python" "$WMCGRA_REPO/workload/run_dreamer.py" \
  --logdir "$LOGDIR" --configs dmc_proprio --seed 0 \
  --jax.platform "$PLATFORM" --jax.compute_dtype "$DTYPE" \
  --run.steps "$STEPS" --run.usage.nvsmi False "$@"
