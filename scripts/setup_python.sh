#!/usr/bin/env bash
# Create the host Python 3.11 environment ($WMCGRA_VENV, default .venv) from the pinned locks:
#   requirements.lock        always (CPU JAX; the universal lock for macOS and Linux)
#   requirements-cuda.lock   also, when WMCGRA_CUDA=1 (Linux x86_64 with an NVIDIA GPU):
#                            the jax[cuda12]==0.4.33 plugin, as upstream DreamerV3 pins it
# macOS: brew install uv. Linux: https://docs.astral.sh/uv/getting-started/installation/
set -euo pipefail
source "$(dirname "$0")/env.sh"
command -v uv >/dev/null || { echo "ERROR: uv not found" >&2; exit 1; }
uv python install 3.11
[ -x "$WMCGRA_VENV/bin/python" ] || uv venv -p 3.11 "$WMCGRA_VENV"
locks=("$WMCGRA_REPO/requirements.lock")
if [ "${WMCGRA_CUDA:-0}" = 1 ]; then locks+=("$WMCGRA_REPO/requirements-cuda.lock"); fi
uv pip sync -p "$WMCGRA_VENV/bin/python" "${locks[@]}"
