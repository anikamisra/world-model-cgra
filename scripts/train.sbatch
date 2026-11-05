#!/bin/bash
# Step 2 DreamerV3 training run on one NVIDIA GPU of a SLURM cluster (spec §6 Step 2, §10 change 7).
# Submit from the repo root, with your own account and partition (set up scripts/cluster_env.sh's
# variables first, as for make setup):
#   source scripts/cluster_env.sh
#   mkdir -p "$WMCGRA_SCRATCH/slurm"
#   sbatch --account=ACCOUNT --partition=PARTITION --output="$WMCGRA_SCRATCH/slurm/train_%j.out" \
#     scripts/train.sbatch [LOGDIR] [STEPS]
# Defaults: LOGDIR=$WMCGRA_ARTIFACTS/dreamer/dmc_proprio_seed0, STEPS=1100000 (the dmc_proprio
# config's own run.steps). bfloat16 is the faster training dtype on the H100 used for the committed
# results (results/step2/train_trial.md); vectors are dumped in float32 afterwards. Rerunning with
# the same LOGDIR resumes from its latest checkpoint (saved every run.save_every = 900 s).
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --gpus=1
#SBATCH --mem=64G
#SBATCH --time=07:30:00
#SBATCH --job-name=wmcgra-train
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
source scripts/cluster_env.sh
LOGDIR="${1:-$WMCGRA_ARTIFACTS/dreamer/dmc_proprio_seed0}"
STEPS="${2:-1100000}"
echo "job $SLURM_JOB_ID on $(hostname), $(nvidia-smi --query-gpu=name --format=csv,noheader), logdir $LOGDIR, steps $STEPS"
echo "repo commit $(git rev-parse HEAD)"
workload/train.sh "$LOGDIR" "$STEPS" bfloat16 cuda
