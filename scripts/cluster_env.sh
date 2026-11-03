# Environment for a Linux server or HPC cluster without Docker: the hardware container runs under
# Singularity/Apptainer, the host venv gets CUDA JAX for an NVIDIA GPU, and everything large goes to
# a scratch directory. Source it from the repo root before any make target (login node or job):
#   export WMCGRA_SCRATCH=/path/to/large/scratch/wmcgra    # default ~/wmcgra-scratch
#   export WMCGRA_CONTAINER_MODULE=singularity             # only if the runtime is an environment module
#   source scripts/cluster_env.sh
# Nothing here edits dotfiles. Layout of $WMCGRA_SCRATCH:
#   venv/       host Python venv (WMCGRA_VENV)          artifacts/  WMCGRA_ARTIFACTS (logdirs,
#   python/     uv-managed Python 3.11                              CGRA-ME build, SIF image)
#   cache/      uv, XDG and Singularity caches           tmp/        TMPDIR outside a SLURM job
# Set WMCGRA_CUDA=0 first on a machine without an NVIDIA GPU. Cluster scratch file systems are
# often purged when files go unused: back up the final DreamerV3 checkpoint.
WMCGRA_SCRATCH="${WMCGRA_SCRATCH:-$HOME/wmcgra-scratch}"
export WMCGRA_SCRATCH
export WMCGRA_ARTIFACTS="$WMCGRA_SCRATCH/artifacts"
export WMCGRA_VENV="$WMCGRA_SCRATCH/venv"
export WMCGRA_HW_RUNNER=singularity       # scripts/hw.sh uses singularity or apptainer, whichever exists
export WMCGRA_CUDA="${WMCGRA_CUDA:-1}"    # 1: setup_python.sh also installs requirements-cuda.lock
export UV_CACHE_DIR="$WMCGRA_SCRATCH/cache/uv"
export UV_PYTHON_INSTALL_DIR="$WMCGRA_SCRATCH/python"
export XDG_CACHE_HOME="$WMCGRA_SCRATCH/cache/xdg"
export SINGULARITY_CACHEDIR="$WMCGRA_SCRATCH/cache/singularity"
export APPTAINER_CACHEDIR="$SINGULARITY_CACHEDIR"
# Temporary files: the node-local disk inside a SLURM job (large and fast; image builds don't
# work well on NFS), scratch elsewhere (a login node's /tmp is often small and shared).
if [ -n "${SLURM_JOB_ID:-}" ]; then
  export TMPDIR="/tmp/$USER-wmcgra-$SLURM_JOB_ID"
else
  export TMPDIR="$WMCGRA_SCRATCH/tmp"
fi
export SINGULARITY_TMPDIR="$TMPDIR" APPTAINER_TMPDIR="$TMPDIR"
mkdir -p "$WMCGRA_ARTIFACTS" "$UV_CACHE_DIR" "$UV_PYTHON_INSTALL_DIR" "$XDG_CACHE_HOME" \
  "$SINGULARITY_CACHEDIR" "$TMPDIR"
if [ -n "${WMCGRA_CONTAINER_MODULE:-}" ]; then
  module load "$WMCGRA_CONTAINER_MODULE" 2>/dev/null \
    || echo "cluster_env: 'module load $WMCGRA_CONTAINER_MODULE' failed" >&2
fi
