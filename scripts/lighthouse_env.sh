# Environment for UMich ARC Lighthouse (SLURM, H100 nodes, no Docker). Source it from the repo
# root before any make target, on the login node or inside a job:
#   source scripts/lighthouse_env.sh
# Nothing here edits dotfiles. Everything large goes to scratch ($WMCGRA_SCRATCH):
#   venv/       host Python venv (WMCGRA_VENV)          artifacts/  WMCGRA_ARTIFACTS (logdirs,
#   python/     uv-managed Python 3.11                              CGRA-ME build, SIF image)
#   cache/      uv, XDG and Singularity caches           tmp/        TMPDIR on the login node
# Scratch is purged by ARC when files go unused; back up the final DreamerV3 checkpoint.
WMCGRA_SCRATCH="${WMCGRA_SCRATCH:-/scratch/ramanvr_root/ramanvr/$USER/wmcgra}"
export WMCGRA_SCRATCH
export WMCGRA_ARTIFACTS="$WMCGRA_SCRATCH/artifacts"
export WMCGRA_VENV="$WMCGRA_SCRATCH/venv"
export WMCGRA_HW_RUNNER=singularity
export WMCGRA_CUDA=1                      # setup_python.sh also installs requirements-cuda.lock
export UV_CACHE_DIR="$WMCGRA_SCRATCH/cache/uv"
export UV_PYTHON_INSTALL_DIR="$WMCGRA_SCRATCH/python"
export XDG_CACHE_HOME="$WMCGRA_SCRATCH/cache/xdg"
export SINGULARITY_CACHEDIR="$WMCGRA_SCRATCH/cache/singularity"
export APPTAINER_CACHEDIR="$SINGULARITY_CACHEDIR"
# Temporary files: the node-local disk inside a SLURM job (large and fast; image builds don't
# work well on NFS), scratch on the login node (its /tmp is small and shared).
if [ -n "${SLURM_JOB_ID:-}" ]; then
  export TMPDIR="/tmp/$USER-wmcgra-$SLURM_JOB_ID"
else
  export TMPDIR="$WMCGRA_SCRATCH/tmp"
fi
export SINGULARITY_TMPDIR="$TMPDIR" APPTAINER_TMPDIR="$TMPDIR"
mkdir -p "$WMCGRA_ARTIFACTS" "$UV_CACHE_DIR" "$UV_PYTHON_INSTALL_DIR" "$XDG_CACHE_HOME" \
  "$SINGULARITY_CACHEDIR" "$TMPDIR"
module load singularity/4.4.1 2>/dev/null || echo "lighthouse_env: 'module load singularity' failed" >&2
