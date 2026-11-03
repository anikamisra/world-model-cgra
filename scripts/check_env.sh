#!/usr/bin/env bash
# Check that every tool the project needs is present, on the host and in the wmcgra-hw container.
# Prints one line per tool (status, name, version, architecture) and exits non-zero if a required
# tool is missing. Works on macOS and Linux. Usage: scripts/check_env.sh
set -uo pipefail
source "$(dirname "$0")/env.sh"
fail=0
host_arch="$(uname -m)"   # arm64 on Apple Silicon, x86_64/aarch64 on Linux

bin_arch() {  # architecture of an executable (resolves symlinks)
  local p; p="$(command -v "$1" 2>/dev/null)" || return
  if [ "$(uname)" = Darwin ]; then
    file -L "$p" | grep -oE 'arm64|x86_64' | sort -u | tr '\n' ' '
  else
    file -L "$p" | grep -oE 'x86-64|aarch64|ARM aarch64' | head -1
  fi
}
report() {  # status name version arch
  printf '%-8s %-22s %-40s %s\n' "$1" "$2" "$3" "$4"
}
need() {  # name version-command [required=1]
  local name=$1 cmd=$2 req=${3:-1} ver
  if command -v "$name" >/dev/null 2>&1; then
    ver="$(eval "$cmd" 2>&1 | head -1)"
    report OK "$name" "$ver" "$(bin_arch "$name")"
  elif [ "$req" = 1 ]; then
    report MISSING "$name" "-" "-"; fail=1
  else
    report OPTIONAL "$name" "not installed" "-"
  fi
}

echo "== host: $(uname -s) $host_arch"
need git "git --version"
need uv "uv --version"
need gh "gh --version" 0
report INFO "hw runner" "$WMCGRA_HW_RUNNER" ""
if [ "$WMCGRA_HW_RUNNER" = docker ]; then
  need docker "docker --version"
  if docker info >/dev/null 2>&1; then
    report OK "docker engine" "$(docker info --format '{{.ServerVersion}} {{.OSType}}/{{.Architecture}}')" ""
  else
    report MISSING "docker engine" "not running (macOS: colima start)" "-"; fail=1
  fi
else
  sing=$(command -v singularity || command -v apptainer || echo singularity)
  need "$(basename "$sing")" "$sing --version"
fi
if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L >/dev/null 2>&1; then
  report INFO "nvidia gpu" "$(nvidia-smi --query-gpu=name,driver_version --format=csv,noheader | head -1) (x$(nvidia-smi -L | wc -l))" ""
fi
if [ -x "$WMCGRA_VENV/bin/python" ]; then
  report OK "venv python" "$("$WMCGRA_VENV/bin/python" --version 2>&1)" \
    "$("$WMCGRA_VENV/bin/python" -c 'import platform; print(platform.machine())')"
  pkgs="$("$WMCGRA_VENV/bin/python" - <<'PY' 2>&1
import importlib
mods = ['jax', 'jaxlib', 'numpy', 'ninjax', 'elements', 'mujoco', 'dm_control', 'torch', 'yaml', 'pytest', 'matplotlib']
bad = []
out = []
for m in mods:
    try:
        out.append(f"{m}={getattr(importlib.import_module(m), '__version__', '?')}")
    except Exception as e:
        bad.append(m)
print(' '.join(out) + (' MISSING:' + ','.join(bad) if bad else ''))
PY
)"
  case "$pkgs" in *MISSING*) report MISSING "venv packages" "$pkgs" ""; fail=1 ;;
                  *) report OK "venv packages" "$pkgs" "" ;; esac
else
  report MISSING "venv python" "run: make setup" "-"; fail=1
fi
[ -f "$WMCGRA_REPO/third_party/dreamerv3/dreamerv3/rssm.py" ] \
  && report OK "dreamerv3 submodule" "$(git -C "$WMCGRA_REPO/third_party/dreamerv3" rev-parse --short=12 HEAD)" "" \
  || { report MISSING "dreamerv3 submodule" "git submodule update --init" "-"; fail=1; }
[ -d "$CGRA_ME_ROOT/src" ] && report OK "CGRA-ME source" "$CGRA_ME_ROOT" "" \
  || { report MISSING "CGRA-ME source" "set CGRA_ME_ROOT (now $CGRA_ME_ROOT)" "-"; fail=1; }

echo "== container: $WMCGRA_HW_IMAGE"
image_ok=0
if [ "$WMCGRA_HW_RUNNER" = docker ] && docker image inspect "$WMCGRA_HW_IMAGE" >/dev/null 2>&1; then
  size_mb=$(( $(docker image inspect "$WMCGRA_HW_IMAGE" --format '{{.Size}}') / 1000000 ))
  report OK "hw image" "$WMCGRA_HW_IMAGE (${size_mb} MB)" \
    "$(docker image inspect "$WMCGRA_HW_IMAGE" --format '{{.Os}}/{{.Architecture}}')"
  image_ok=1
elif [ "$WMCGRA_HW_RUNNER" = singularity ] && [ -f "$WMCGRA_HW_SIF" ]; then
  size_mb=$(( $(stat -c %s "$WMCGRA_HW_SIF") / 1000000 ))
  report OK "hw image" "$(basename "$WMCGRA_HW_SIF") (${size_mb} MB, SIF)" "linux/$host_arch"
  image_ok=1
fi
if [ $image_ok = 1 ]; then
  "$WMCGRA_REPO/scripts/hw.sh" bash -s <<'EOF_IN' || fail=1
fail=0
arch=$(uname -m)
chk() {  # name version-command
  if command -v "$1" >/dev/null 2>&1; then
    printf '%-8s %-22s %-40s %s\n' OK "$1" "$(eval "$2" 2>&1 | head -1)" "$(file -L "$(command -v "$1")" | grep -oE 'aarch64|x86-64' | head -1)"
  else printf '%-8s %-22s\n' MISSING "$1"; fail=1; fi
}
chk clang "clang --version"
chk opt "opt --version | grep -i 'llvm version'"
chk llvm-config "llvm-config --version"
chk g++-12 "g++-12 --version"
chk cmake "cmake --version"
chk verilator "verilator --version"
chk iverilog "iverilog -V 2>&1 | head -1"
chk yosys "yosys -V"
chk python3 "python3 --version"
python3 -c "import cocotb; print(f'{\"OK\":<8} {\"cocotb\":<22} {cocotb.__version__}')" || { echo "MISSING  cocotb"; fail=1; }
grb=$(ls /opt/gurobi-platform/lib/libgurobi.so.* 2>/dev/null | head -1)
[ -n "$grb" ] && printf '%-8s %-22s %s\n' OK gurobi "$(basename "$grb")" || { echo "MISSING  gurobi"; fail=1; }
[ -f "$GRB_LICENSE_FILE" ] && printf '%-8s %-22s %s\n' OK "gurobi license" "$GRB_LICENSE_FILE" \
  || printf '%-8s %-22s %s\n' OPTIONAL "gurobi license" "none mounted (ILPMapper unavailable)"
if [ -x "$CGRA_ME_BINDIR/cgrame" ]; then
  printf '%-8s %-22s %s\n' OK cgrame "$CGRAME_BUILD ($(ls "$CGRA_ME_LIBDIR" | grep -c .) libs)"
else printf '%-8s %-22s %s\n' MISSING cgrame "run: make setup"; fail=1; fi
printf '%-8s %-22s %s\n' INFO "container arch" "$arch"
exit $fail
EOF_IN
else
  report MISSING "$WMCGRA_HW_IMAGE" "run: make setup" "-"; fail=1
fi
[ $fail = 0 ] && echo "check_env: PASS" || echo "check_env: FAIL"
exit $fail
