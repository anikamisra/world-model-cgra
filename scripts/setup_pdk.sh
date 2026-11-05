#!/usr/bin/env bash
# Download the standard-cell library for the Step 5 synthesis into $WMCGRA_ARTIFACTS/pdk (outside git):
# the Nangate45 FreePDK45 Open Cell Library liberty, typical corner, as shipped by
# OpenROAD-flow-scripts (pinned commit), checked against its SHA256. Needs network once.
# In the container it is /artifacts/pdk/nangate45/NangateOpenCellLibrary_typical.lib.
# --check: only verify that it is present (no download).
set -euo pipefail
source "$(dirname "$0")/env.sh"
COMMIT=6c6fc7e21b2d0b5b88b1a52d0a5860ea4d88e9e5
FILE=NangateOpenCellLibrary_typical.lib
SHA256=8d540a4d4cf6d09d27c87ad067857a9c0c2eeb023ab7a56e058cd3113db4e9b1
URL="https://raw.githubusercontent.com/The-OpenROAD-Project/OpenROAD-flow-scripts/$COMMIT/flow/platforms/nangate45/lib/$FILE"
DST="$WMCGRA_ARTIFACTS/pdk/nangate45"
mkdir -p "$DST"
sha256() { if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi; }  # macOS: shasum
check() { [ -f "$DST/$FILE" ] && [ "$(sha256 "$DST/$FILE" | cut -d" " -f1)" = "$SHA256" ]; }
if check; then echo "setup_pdk: $DST/$FILE present (SHA256 ok)"; exit 0; fi
if [ "${1:-}" = --check ]; then echo "setup_pdk: $DST/$FILE missing or changed (run make setup-pdk)" >&2; exit 1; fi
curl -sSfL -o "$DST/$FILE.part" "$URL"
mv "$DST/$FILE.part" "$DST/$FILE"
check || { echo "ERROR: $FILE SHA256 mismatch" >&2; exit 1; }
echo "setup_pdk: downloaded $DST/$FILE (SHA256 ok)"
