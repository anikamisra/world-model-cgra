# Shared environment for world-model-cgra scripts. Source it; don't execute it.
# Works with bash on macOS and Linux.
WMCGRA_REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export WMCGRA_REPO
export WMCGRA_ARTIFACTS="${WMCGRA_ARTIFACTS:-$HOME/world-model-cgra-artifacts}"
# CGRA-ME v2.0.1 source tree (read-only input). Default: next to the repo.
export CGRA_ME_ROOT="${CGRA_ME_ROOT:-$WMCGRA_REPO/../cgra-me-release-v2.0.1}"
if [ -d "$CGRA_ME_ROOT" ]; then CGRA_ME_ROOT="$(cd "$CGRA_ME_ROOT" && pwd)"; fi
# Gurobi license for the container (Academic WLS). Optional.
export WMCGRA_GRB_LICENSE="${GRB_LICENSE_FILE:-$HOME/gurobi.lic}"
# Hardware-toolchain image tag: content hash of docker/ so a Dockerfile change forces a rebuild.
WMCGRA_HW_IMAGE="wmcgra-hw:$(cat "$WMCGRA_REPO"/docker/Dockerfile "$WMCGRA_REPO"/docker/requirements-hw.txt \
  "$WMCGRA_REPO"/docker/entrypoint.sh | cksum | cut -d' ' -f1)"
export WMCGRA_HW_IMAGE
export WMCGRA_VENV="$WMCGRA_REPO/.venv"
export PYTHONPATH="$WMCGRA_REPO:$WMCGRA_REPO/third_party/dreamerv3${PYTHONPATH:+:$PYTHONPATH}"

# Run `docker buildx` even when the CLI plugin is not registered in ~/.docker/config.json
# (Homebrew installs it under <prefix>/lib/docker/cli-plugins).
wmcgra_buildx() {
  if docker buildx version >/dev/null 2>&1; then docker buildx "$@"; return; fi
  for p in /opt/homebrew/lib/docker/cli-plugins/docker-buildx /usr/local/lib/docker/cli-plugins/docker-buildx \
           /usr/libexec/docker/cli-plugins/docker-buildx /usr/lib/docker/cli-plugins/docker-buildx; do
    if [ -x "$p" ]; then "$p" "$@"; return; fi
  done
  echo "docker buildx not found" >&2; return 1
}
