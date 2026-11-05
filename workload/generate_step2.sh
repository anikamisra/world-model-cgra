#!/usr/bin/env bash
# Regenerate every Step 2 output from a trained DreamerV3 logdir (spec §6 Step 2). Repo root:
#   workload/generate_step2.sh LOGDIR
# Order: export the _core parameters, dump the imagine/observe vectors (float32, CPU), regenerate the
# directed vectors (checkpoint-independent, but their float reference fields come from the current
# golden.float_ref), check the range summary (stops if a §3.1 format trigger fires), accuracy report
# and its ablation, baseline timing (CPU and, if present, the CUDA GPU), training curve, then
# vectors/MANIFEST.md and results/step2/vector_set.* (manifest.py check). Takes a few minutes.
set -euo pipefail
source "$(dirname "$0")/../scripts/env.sh"
[ $# = 1 ] || { sed -n '2,8p' "$0"; exit 2; }
LOGDIR=$1
PY="$WMCGRA_VENV/bin/python"
cd "$WMCGRA_REPO"
"$PY" workload/export_params.py "$LOGDIR"
rm -f vectors/size1m/imagine/*.npz vectors/size1m/observe/*.npz
"$PY" workload/dump_vectors.py "$LOGDIR" --seed 0 --episodes 5 --imagine-per-episode 4 --observe-per-episode 2
"$PY" workload/directed_vectors.py
"$PY" workload/range_summary.py || { echo "a §3.1 format trigger fired: stop and report" >&2; exit 1; }
"$PY" workload/accuracy_report.py
"$PY" workload/accuracy_ablation.py
"$PY" workload/baseline_timing.py
"$PY" workload/train_curve.py "$LOGDIR"
"$PY" workload/manifest.py write --logdir "$LOGDIR"
"$PY" workload/manifest.py check   # also writes results/step2/vector_set.{json,md}
