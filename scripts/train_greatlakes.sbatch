#!/bin/bash
# Train DreamerV3 (size1m, DMC walker-walk, proprioceptive) on U-M Great Lakes.
# Produces LOGDIR/ckpt/<latest>/agent.pkl with the full enc/ + dyn/ + pol/ weights
# that fullstep/ needs (encoder, RSSM core, posterior, actor).
#
# RESUMABLE: re-submitting with the SAME LOGDIR continues from LOGDIR/ckpt.
# So if the job hits the time limit or is preempted, just `sbatch` it again.
#
# ---- EDIT THESE (discover with `my_accounts` / `sacctmgr` on a GL login node) ----
#SBATCH --account=REPLACE_ACCOUNT       # e.g. ramanvr0  (your GPU-hour allocation)
#SBATCH --partition=spgpu               # GL GPU partitions: gpu | spgpu | gpu_mig40
# --------------------------------------------------------------------------------
#SBATCH --job-name=dreamer-ww
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=24:00:00                 # 1.1M steps is "hours"; 24h leaves slack + auto-resume
#SBATCH --output=logs/train_%j.out
#SBATCH --error=logs/train_%j.err
#SBATCH --mail-type=END,FAIL
#SBATCH --mail-user=hanjyoon@umich.edu

set -euo pipefail

# ---- where the clone and artifacts live ON GREAT LAKES (not the AFS path) ----
REPO="${REPO:-$HOME/world-model-cgra}"
export WMCGRA_SCRATCH="${WMCGRA_SCRATCH:-/scratch/REPLACE_ACCOUNT/$USER/wmcgra}"
export WMCGRA_CUDA=1                        # use the CUDA JAX stack (requirements-cuda.lock)
export WMCGRA_CONTAINER_MODULE=singularity  # GL has no Docker (only matters for HW steps, not training)

cd "$REPO"
# cluster_env.sh points venv / artifacts / caches at $WMCGRA_SCRATCH and sources env.sh
source scripts/cluster_env.sh

# ---- preflight: fail fast with a clear message rather than halfway through ----
if [ ! -e third_party/dreamerv3/dreamerv3/main.py ]; then
  echo "ERROR: DreamerV3 submodule not checked out. On a login node run:" >&2
  echo "       git -C \"$REPO\" submodule update --init third_party/dreamerv3" >&2
  exit 1
fi
if [ ! -x "$WMCGRA_VENV/bin/python" ]; then
  echo "ERROR: venv missing at $WMCGRA_VENV. Build it once on a login node:" >&2
  echo "       WMCGRA_CUDA=1 make setup   (or scripts/setup_python.sh)" >&2
  exit 1
fi

# ---- GPU sanity ----
nvidia-smi || { echo "ERROR: no GPU visible to the job" >&2; exit 1; }

# ---- training target ----
LOGDIR="${LOGDIR:-$WMCGRA_ARTIFACTS/logdirs/dmc_proprio_seed0}"
STEPS="${STEPS:-1100000}"                   # full walker-walk run (matches reproduce-full)
mkdir -p "$LOGDIR" logs

echo "=== $(date) ==="
echo "repo=$REPO"
echo "logdir=$LOGDIR  steps=$STEPS"
echo "venv=$WMCGRA_VENV"
echo "gpu=$(nvidia-smi --query-gpu=name --format=csv,noheader | head -1)"
if [ -f "$LOGDIR/ckpt/latest" ]; then
  echo "resuming from checkpoint: $(cat "$LOGDIR/ckpt/latest")"
fi

# workload/train.sh LOGDIR STEPS DTYPE PLATFORM
#   -> run_dreamer.py --configs dmc_proprio --jax.platform cuda --jax.compute_dtype bfloat16 --run.steps STEPS
workload/train.sh "$LOGDIR" "$STEPS" bfloat16 cuda

# ---- report the artifact fullstep needs ----
LATEST="$(cat "$LOGDIR/ckpt/latest" 2>/dev/null || true)"
echo "=== DONE $(date) ==="
echo "agent.pkl -> $LOGDIR/ckpt/$LATEST/agent.pkl"
echo "Back this up off /scratch (it is purged). fullstep uses it via:"
echo "  \$WMCGRA_VENV/bin/python -m fullstep.eval.accuracy --ckpt $LOGDIR/ckpt/$LATEST/agent.pkl"

# Optional: also refresh the committed _core export + Step 2 outputs from this run.
# Leave commented unless you intend to replace committed results (then WRITEUP numbers change).
# workload/generate_step2.sh "$LOGDIR"
