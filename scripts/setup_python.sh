#!/usr/bin/env bash
# Create the host Python 3.11 environment (.venv) from the pinned requirements.lock.
# macOS: brew install uv. Linux: https://docs.astral.sh/uv/getting-started/installation/
set -euo pipefail
source "$(dirname "$0")/env.sh"
command -v uv >/dev/null || { echo "ERROR: uv not found" >&2; exit 1; }
uv python install 3.11
[ -x "$WMCGRA_VENV/bin/python" ] || uv venv -p 3.11 "$WMCGRA_VENV"
uv pip sync -p "$WMCGRA_VENV/bin/python" "$WMCGRA_REPO/requirements.lock"
