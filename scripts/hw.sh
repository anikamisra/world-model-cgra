#!/usr/bin/env bash
# Run a command inside the wmcgra-hw container.
#   scripts/hw.sh <command> [args...]      e.g. scripts/hw.sh verilator --version
# Mounts: repo -> /work (rw), $WMCGRA_ARTIFACTS -> /artifacts (rw),
#         $CGRA_ME_ROOT -> /cgra-me-src (ro), Gurobi license -> /opt/gurobi/gurobi.lic (ro, if present).
# Runs as the host user so files written to the mounts keep the host owner.
# Runner ($WMCGRA_HW_RUNNER, see scripts/env.sh): docker, or singularity for clusters without
# Docker. Both run the image built from docker/Dockerfile with the same mounts and entry point.
set -euo pipefail
source "$(dirname "$0")/env.sh"
mkdir -p "$WMCGRA_ARTIFACTS"
pass_env=()
for v in WMCGRA_FAST CGRAME_BUILD JOBS; do
  if [ -n "${!v:-}" ]; then pass_env+=("$v=${!v}"); fi
done

case "$WMCGRA_HW_RUNNER" in
docker)
  args=(--rm --init -i --user "$(id -u):$(id -g)" -e HOME=/tmp/home
        -v "$WMCGRA_REPO:/work" -v "$WMCGRA_ARTIFACTS:/artifacts" -w /work)
  if [ -t 0 ] && [ -t 1 ]; then args+=(-t); fi
  if [ -d "$CGRA_ME_ROOT" ]; then args+=(-v "$CGRA_ME_ROOT:/cgra-me-src:ro"); fi
  if [ -f "$WMCGRA_GRB_LICENSE" ]; then args+=(-v "$WMCGRA_GRB_LICENSE:/opt/gurobi/gurobi.lic:ro"); fi
  for e in ${pass_env[@]+"${pass_env[@]}"}; do args+=(-e "$e"); done  # empty-array safe on bash 3.2
  exec docker run "${args[@]}" "$WMCGRA_HW_IMAGE" "$@"
  ;;
singularity)
  sing=$(command -v singularity || command -v apptainer) \
    || { echo "ERROR: singularity/apptainer not found (see scripts/cluster_env.sh)" >&2; exit 1; }
  [ -f "$WMCGRA_HW_SIF" ] || { echo "ERROR: $WMCGRA_HW_SIF missing; run: make setup-hw" >&2; exit 1; }
  # Behave like `docker run`: only the image's environment (--cleanenv), no host home or /tmp
  # (--contain); the container's /tmp and its HOME=/tmp/home are fresh per-run host directories.
  work="${TMPDIR:-/tmp}/wmcgra-hw-$$"
  mkdir -p "$work/home"
  trap 'rm -rf "$work" 2>/dev/null || true' EXIT
  args=(exec --cleanenv --contain --workdir "$work" --home "$work/home:/tmp/home" --pwd /work
        --bind "$WMCGRA_REPO:/work" --bind "$WMCGRA_ARTIFACTS:/artifacts")
  if [ -d "$CGRA_ME_ROOT" ]; then args+=(--bind "$CGRA_ME_ROOT:/cgra-me-src:ro"); fi
  if [ -f "$WMCGRA_GRB_LICENSE" ]; then args+=(--bind "$WMCGRA_GRB_LICENSE:/opt/gurobi/gurobi.lic:ro"); fi
  for e in ${pass_env[@]+"${pass_env[@]}"}; do args+=(--env "$e"); done
  "$sing" "${args[@]}" "$WMCGRA_HW_SIF" /usr/local/bin/wmcgra-entrypoint "$@"
  ;;
*)
  echo "ERROR: unknown WMCGRA_HW_RUNNER=$WMCGRA_HW_RUNNER (docker | singularity)" >&2; exit 1 ;;
esac
