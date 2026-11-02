#!/usr/bin/env bash
# Run a command inside the wmcgra-hw container.
#   scripts/hw.sh <command> [args...]      e.g. scripts/hw.sh verilator --version
# Mounts: repo -> /work (rw), $WMCGRA_ARTIFACTS -> /artifacts (rw),
#         $CGRA_ME_ROOT -> /cgra-me-src (ro), Gurobi license -> /opt/gurobi/gurobi.lic (ro, if present).
# Runs as the host user so files written to the mounts keep the host owner.
set -euo pipefail
source "$(dirname "$0")/env.sh"
mkdir -p "$WMCGRA_ARTIFACTS"
args=(--rm --init -i --user "$(id -u):$(id -g)" -e HOME=/tmp/home
      -v "$WMCGRA_REPO:/work" -v "$WMCGRA_ARTIFACTS:/artifacts" -w /work)
if [ -t 0 ] && [ -t 1 ]; then args+=(-t); fi
if [ -d "$CGRA_ME_ROOT" ]; then args+=(-v "$CGRA_ME_ROOT:/cgra-me-src:ro"); fi
if [ -f "$WMCGRA_GRB_LICENSE" ]; then args+=(-v "$WMCGRA_GRB_LICENSE:/opt/gurobi/gurobi.lic:ro"); fi
for v in WMCGRA_FAST CGRAME_BUILD; do
  if [ -n "${!v:-}" ]; then args+=(-e "$v=${!v}"); fi
done
exec docker run "${args[@]}" "$WMCGRA_HW_IMAGE" "$@"
