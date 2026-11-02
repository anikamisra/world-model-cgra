#!/usr/bin/env bash
# Build the wmcgra-hw image for the host's native architecture if it doesn't exist yet.
# Usage: scripts/setup_docker.sh [--force]
set -euo pipefail
source "$(dirname "$0")/env.sh"
if ! docker info >/dev/null 2>&1; then
  echo "ERROR: docker is not running (on macOS: 'colima start')." >&2; exit 1
fi
if [ "${1:-}" != "--force" ] && docker image inspect "$WMCGRA_HW_IMAGE" >/dev/null 2>&1; then
  echo "image $WMCGRA_HW_IMAGE already present"; exit 0
fi
echo "building $WMCGRA_HW_IMAGE (once; ~10-20 min)"
wmcgra_buildx build --load -t "$WMCGRA_HW_IMAGE" -t wmcgra-hw:latest "$WMCGRA_REPO/docker"
