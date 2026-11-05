#!/usr/bin/env bash
# Entry point for the wmcgra-hw container: points the CGRA-ME environment variables at the
# build in the artifacts volume (built by scripts/setup_cgrame.sh), then runs the command.
set -e
export HOME="${HOME:-/tmp/home}"
mkdir -p "$HOME" 2>/dev/null || true
CGRAME_BUILD="${CGRAME_BUILD:-/artifacts/cgra-me-$(uname -m)}"
export CGRAME_BUILD
export CGRA_ME_ROOTDIR="$CGRAME_BUILD/"
export CGRA_ME_BINDIR="$CGRAME_BUILD/build/bin/"
export CGRA_ME_LIBDIR="$CGRAME_BUILD/build/lib/"
export CGRA_ME_SCRIPTSDIR="$CGRAME_BUILD/build/script/"
export CGRA_ME_DEVSCRIPTSDIR="$CGRAME_BUILD/src/devscripts/"
export CGRA_ME_BENCHMARKDIR="$CGRAME_BUILD/benchmarks/"
export CGRA_ME_PERFMODELDIR="$CGRAME_BUILD/performance_models"
export CGRA_MAPPER=cgrame
export PATH="$CGRA_ME_SCRIPTSDIR:$CGRA_ME_BINDIR:$CGRA_ME_DEVSCRIPTSDIR:$PATH"
export LD_LIBRARY_PATH="$CGRA_ME_LIBDIR:${LD_LIBRARY_PATH:-}"
exec "$@"
