#!/usr/bin/env bash
# Build CGRA-ME v2.0.1 with this repo's changes. Runs INSIDE the wmcgra-hw container:
#   scripts/hw.sh scripts/setup_cgrame.sh
#
# 1. Copy the pristine, read-only source (/cgra-me-src = $CGRA_ME_ROOT) to the artifacts
#    volume ($CGRAME_BUILD, default /artifacts/cgra-me-<arch>). The original is never modified.
# 2. Apply cgra/cgra-me.patch and copy in cgra/archs/* and cgra/sched/*.
# 3. Configure with CMake (LLVM 14, Gurobi) and build with make. Rebuilds are incremental.
set -euo pipefail
SRC=/cgra-me-src
DST="${CGRAME_BUILD:-/artifacts/cgra-me-$(uname -m)}"
REPO=/work
JOBS="${JOBS:-$(nproc)}"

[ -f "$SRC/CMakeLists.txt" ] || { echo "ERROR: CGRA-ME source not mounted at $SRC (set CGRA_ME_ROOT)"; exit 1; }
mkdir -p "$DST"

# --checksum restores any file our patch touched last time; build outputs are kept.
rsync -a --checksum --exclude /build/ "$SRC/" "$DST/"
patch -d "$DST" -p1 --forward --silent < "$REPO/cgra/cgra-me.patch"
for f in "$REPO"/cgra/archs/*; do [ -e "$f" ] && cp "$f" "$DST/src/archs/"; done
for f in "$REPO"/cgra/sched/*; do [ -e "$f" ] && cp "$f" "$DST/src/sched/"; done

cmake -S "$DST" -B "$DST/build" \
  -DCMAKE_BUILD_TYPE=Release \
  -DBUILD_LLVM_PASSES=ON \
  -DLLVM_DIR=/usr/lib/llvm-14/lib/cmake/llvm \
  -DGUROBI_HOME=/opt/gurobi-home \
  -DCGRAME_CXX_FLAGS= \
  > "$DST/cmake_configure.log"
grep -E "Gurobi|LLVM config|GUROBI" "$DST/cmake_configure.log" || true
make -C "$DST/build" -j"$JOBS" all > "$DST/build.log" 2>&1 || { tail -40 "$DST/build.log"; exit 1; }

echo "CGRA-ME built in $DST"
ls "$DST/build/bin" "$DST/build/lib"
