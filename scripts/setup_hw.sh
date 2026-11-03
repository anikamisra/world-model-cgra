#!/usr/bin/env bash
# Build the wmcgra-hw image (docker/Dockerfile) for the host's native architecture if it doesn't
# exist yet, with the runner scripts/hw.sh uses ($WMCGRA_HW_RUNNER, see scripts/env.sh):
#   docker       -> image $WMCGRA_HW_IMAGE in the local Docker engine
#   singularity  -> SIF file $WMCGRA_HW_SIF, built rootless from the same Dockerfile: rootless
#                   podman builds it (single UID mapping: no /etc/subuid needed), then
#                   `singularity build` converts the saved archive without privileges.
#                   Run it on a compute node: the podman store and archive go to $TMPDIR.
# Usage: scripts/setup_hw.sh [--force]
set -euo pipefail
source "$(dirname "$0")/env.sh"
force=0; [ "${1:-}" = "--force" ] && force=1

case "$WMCGRA_HW_RUNNER" in
docker)
  if ! docker info >/dev/null 2>&1; then
    echo "ERROR: docker is not running (on macOS: 'colima start')." >&2; exit 1
  fi
  if [ $force = 0 ] && docker image inspect "$WMCGRA_HW_IMAGE" >/dev/null 2>&1; then
    echo "image $WMCGRA_HW_IMAGE already present"; exit 0
  fi
  echo "building $WMCGRA_HW_IMAGE (once; ~10-20 min)"
  wmcgra_buildx build --load -t "$WMCGRA_HW_IMAGE" -t wmcgra-hw:latest "$WMCGRA_REPO/docker"
  ;;
singularity)
  sing=$(command -v singularity || command -v apptainer) \
    || { echo "ERROR: singularity/apptainer not found (Lighthouse: source scripts/lighthouse_env.sh)" >&2; exit 1; }
  command -v podman >/dev/null || { echo "ERROR: podman not found (needed to build the image)" >&2; exit 1; }
  if [ $force = 0 ] && [ -f "$WMCGRA_HW_SIF" ]; then
    echo "image $WMCGRA_HW_SIF already present"; exit 0
  fi
  mkdir -p "$(dirname "$WMCGRA_HW_SIF")"
  echo "building $WMCGRA_HW_SIF (once; ~15-25 min)"
  work="${TMPDIR:-/tmp}/wmcgra-podman-$$"
  run="/tmp/wmpod-$(id -u)-$$"     # podman wants a run root of at most 50 characters
  mkdir -p "$work/root" "$run"
  export XDG_RUNTIME_DIR="$run"
  # Rootless podman without /etc/subuid ranges: one UID mapped, so chown to other IDs is ignored,
  # apt can't drop privileges (APT_SANDBOX_USER=root), and there is no systemd cgroup or CNI bridge.
  # All podman state (store, run root, libpod tmp) stays in $work and $run, removed on exit.
  pod=(podman --root "$work/root" --runroot "$run" --tmpdir "$run/libpod" --cgroup-manager=cgroupfs
       --storage-opt overlay.ignore_chown_errors=true)
  cleanup() {  # must succeed: an EXIT trap's last status becomes the script's exit status
    "${pod[@]}" unshare rm -rf "$work/root" >/dev/null 2>&1 || true  # image files may be read-only
    "${pod[@]}" system migrate >/dev/null 2>&1 || true              # stops podman's pause process
    rm -rf "$work" "$run" 2>/dev/null || true
  }
  trap cleanup EXIT
  "${pod[@]}" build --isolation=oci --cgroupns=host --network=host \
    --build-arg APT_SANDBOX_USER=root -t "$WMCGRA_HW_IMAGE" "$WMCGRA_REPO/docker"
  "${pod[@]}" save --format docker-archive -o "$work/image.tar" "$WMCGRA_HW_IMAGE"
  "$sing" build --force "$WMCGRA_HW_SIF.partial" "docker-archive://$work/image.tar"
  mv -f "$WMCGRA_HW_SIF.partial" "$WMCGRA_HW_SIF"
  ;;
*)
  echo "ERROR: unknown WMCGRA_HW_RUNNER=$WMCGRA_HW_RUNNER (docker | singularity)" >&2; exit 1 ;;
esac
