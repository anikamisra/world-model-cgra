#!/usr/bin/env bash
# One-command reproduction (spec §6 Step 6). Run from the repo root after `make setup`.
#
#   scripts/reproduce.sh --fast   setup check, then make verify-step0 ... verify-step5 and verify-step7
#                                 (the dynhid0 exploration): every check from committed inputs, no
#                                 training and no network. Per-step exit codes and wall times go to
#                                 results/step6/reproduce_fast.{json,md}.
#   scripts/reproduce.sh --full   retrain DreamerV3, regenerate the vectors and every result of
#                                 Steps 2-5 and 7 from the new checkpoint, then --fast. Hours on one GPU
#                                 (results/step2/train_trial.md); it asks first. The regenerated
#                                 files replace the committed ones, so the numbers in
#                                 docs/WRITEUP.md no longer apply until it is updated.
#   options: --yes (do not ask), --dry-run (print the commands only),
#            --logdir DIR (--full: training logdir, default $WMCGRA_ARTIFACTS/dreamer/reproduce).
# Inside --fast, verify-step4 reuses the mappings verify-step3 has just regenerated and checked
# (rtl/gen_rtl.py --check --reuse-work); `make verify-step4` on its own re-maps them.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/env.sh
PY="$WMCGRA_VENV/bin/python"
HW=scripts/hw.sh

mode='' yes=0 dry=0 logdir="$WMCGRA_ARTIFACTS/dreamer/reproduce"
while [ $# -gt 0 ]; do
  case "$1" in
    --fast|--full) mode="${1#--}" ;;
    --yes) yes=1 ;;
    --dry-run) dry=1 ;;
    --logdir) logdir="$2"; shift ;;
    *) echo "usage: scripts/reproduce.sh --fast|--full [--yes] [--dry-run] [--logdir DIR]" >&2; exit 2 ;;
  esac
  shift
done
[ -n "$mode" ] || { echo "usage: scripts/reproduce.sh --fast|--full [--yes] [--dry-run] [--logdir DIR]" >&2; exit 2; }

run() {  # print, then run unless --dry-run
  echo "+ $*"
  [ "$dry" = 1 ] || "$@"
}

setup_check() {
  local missing=()
  [ -x "$PY" ] || missing+=("host venv $WMCGRA_VENV (make setup-python)")
  [ -f third_party/dreamerv3/dreamerv3/main.py ] || missing+=("DreamerV3 submodule (make submodules)")
  [ -d "$CGRA_ME_ROOT" ] || missing+=("CGRA-ME source at CGRA_ME_ROOT=$CGRA_ME_ROOT")
  if [ "$WMCGRA_HW_RUNNER" = docker ]; then
    docker image inspect "$WMCGRA_HW_IMAGE" >/dev/null 2>&1 || missing+=("image $WMCGRA_HW_IMAGE (make setup-hw)")
  else
    [ -f "$WMCGRA_HW_SIF" ] || missing+=("image $WMCGRA_HW_SIF (make setup-hw)")
  fi
  ls "$WMCGRA_ARTIFACTS"/cgra-me-*/build/bin/cgrame >/dev/null 2>&1 || missing+=("CGRA-ME build (make setup-cgrame)")
  scripts/setup_pdk.sh --check >/dev/null 2>&1 || missing+=("Nangate45 liberty (make setup-pdk)")
  if [ ${#missing[@]} -gt 0 ]; then
    printf 'reproduce: setup incomplete; run make setup first. Missing:\n' >&2
    printf '  - %s\n' "${missing[@]}" >&2
    exit 1
  fi
  echo "reproduce: setup check passed (runner $WMCGRA_HW_RUNNER, artifacts $WMCGRA_ARTIFACTS)"
}

fast() {
  setup_check
  local log=results/step6/reproduce_fast.tsv
  mkdir -p results/step6
  [ "$dry" = 1 ] || printf 'step\texit_code\twall_s\n' > "$log"
  local failed=0
  for s in 0 1 2 3 4 5 7; do
    local extra=()
    [ "$s" = 4 ] && extra=(GEN_RTL_CHECK_ARGS=--reuse-work)
    local t0 rc=0
    t0=$(date +%s)
    run make --no-print-directory verify-step$s ${extra[@]+"${extra[@]}"} || rc=$?  # empty-array safe on bash 3.2
    [ "$dry" = 1 ] || printf 'verify-step%s\t%s\t%s\n' "$s" "$rc" "$(( $(date +%s) - t0 ))" >> "$log"
    [ "$rc" = 0 ] || { failed=1; echo "reproduce: verify-step$s FAILED (exit $rc)" >&2; break; }
  done
  [ "$dry" = 1 ] || "$PY" scripts/reproduce_report.py "$log"
  if [ "$dry" = 1 ]; then echo "reproduce --fast: dry run (nothing executed)"; elif [ "$failed" = 0 ]; then echo "reproduce --fast: PASS"; fi
  return "$failed"
}

full() {
  if [ "$yes" != 1 ] && [ "$dry" != 1 ]; then
    cat <<EOF
reproduce --full retrains DreamerV3 (1.1M env steps: hours on one GPU, far longer on a CPU), regenerates
the vectors and parameters, and re-runs every Step 2-5 generator (mapping attempts alone take about an
hour). The new results overwrite the committed ones in this checkout. Training logdir: $logdir
EOF
    read -r -p "Continue? [y/N] " answer
    [ "$answer" = y ] || [ "$answer" = Y ] || { echo "reproduce --full: cancelled"; exit 1; }
  fi
  setup_check
  local platform=cpu
  [ "${WMCGRA_CUDA:-0}" = 1 ] && platform=cuda
  # Step 2: train, export params and vectors, step-2 results (workload/generate_step2.sh).
  run workload/train.sh "$logdir" 1100000 bfloat16 "$platform"
  run workload/generate_step2.sh "$logdir"
  # Step 3: kernels, custom ops, mappings, attempts, analytical model.
  run "$HW" python3 cgra/native_check.py
  run "$HW" python3 tb/ops/check_ops.py
  run "$HW" python3 cgra/map.py
  run "$HW" python3 cgra/map.py --jobs-file cgra/attempts.yaml
  run "$HW" python3 cgra/map.py --jobs-file cgra/attempts_ilp.yaml
  # Step 4: per-array RTL and its checks.
  run "$HW" python3 rtl/gen_rtl.py
  run "$HW" python3 rtl/lint.py
  run "$HW" python3 rtl/check_shared_array.py
  run "$HW" python3 tb/gru_block/run_smoke.py
  run "$HW" python3 cgra/placement.py   # needs the Step 3 mappings and rtl/generated/
  # Step 5: regression (block 0, then all 8 blocks per array), cycles, synthesis, plots.
  run "$HW" python3 tb/gru_block/run_regression.py
  for a in hycube4 hycube8 gru4; do
    run "$HW" python3 tb/gru_block/run_regression.py --arch "$a" --blocks 0 1 2 3 4 5 6 7 --out "regression_8blocks_$a"
  done
  run "$PY" eval/analytical_model.py
  run "$PY" eval/cycles.py
  run "$HW" python3 eval/synth.py
  run "$PY" eval/plots.py
  # Step 7: the dynhid0 exploration (every job of explore/dynhid0/jobs.yaml), then its composed step,
  # which reads the Step 5 results above.
  run "$HW" python3 explore/dynhid0/explore.py
  run "$PY" explore/dynhid0/compose.py
  # The team summaries quote the results above.
  run "$PY" scripts/make_slides.py
  run "$PY" scripts/make_writeup_concise.py
  fast
}

"$mode"
