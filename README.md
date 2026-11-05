# world-model-cgra

EECS 573 project: accelerate one forward step of the block-GRU inside DreamerV3's RSSM on a CGRA.
We compare a generic CGRA (CGRA-ME's built-in HyCUBE, 4x4 and 8x8) with a workload-specialized
one (`gru`, 4x4), mapped with CGRA-ME 2.0.1, and check the generated RTL bit for bit against a
fixed-point golden model driven by real DreamerV3 data. Results and their sources: the overview of
[`docs/WRITEUP.md`](docs/WRITEUP.md).

- Spec: [`docs/RSSM_team_plan.md`](docs/RSSM_team_plan.md)
- Write-up, results and rerun commands: [`docs/WRITEUP.md`](docs/WRITEUP.md)
- Concise write-up, each step and its results: [`docs/WRITEUP_CONCISE.md`](docs/WRITEUP_CONCISE.md)
- Slides for a team walk-through: [`docs/slides.html`](docs/slides.html) (open in a browser; arrow keys to move)

## Quick start (macOS Apple Silicon or Linux)

Prerequisites: git, [uv](https://docs.astral.sh/uv/), a running Docker engine (or, on clusters
without Docker, Singularity/Apptainer plus podman), and CGRA-ME v2.0.1 unpacked next to this repo
(or `export CGRA_ME_ROOT=/path/to/cgra-me-release-v2.0.1`).

```sh
# macOS only: a Docker engine via colima
brew install uv colima docker docker-buildx
colima start --vm-type vz --arch aarch64 --cpu 6 --memory 8 --disk 60 --mount ~:w

git clone -b Chris https://github.com/anikamisra/world-model-cgra.git && cd world-model-cgra
make setup           # host venv, wmcgra-hw Docker image, CGRA-ME build, Nangate45 liberty (network once)
make verify-step0    # toolchain proof
make reproduce-fast  # every step's checks from committed inputs (results/step6/reproduce_fast.md)
```

On a Linux machine without Docker (for example an HPC cluster node with Singularity or Apptainer,
rootless podman and an NVIDIA GPU), source the environment file first. It puts the venv, artifacts
and caches under `$WMCGRA_SCRATCH` and runs the hardware tools from a Singularity image:

```sh
export WMCGRA_SCRATCH=/path/to/large/scratch/wmcgra   # default ~/wmcgra-scratch
export WMCGRA_CONTAINER_MODULE=singularity            # only if the runtime is an environment module
export WMCGRA_CUDA=0                                  # only on a machine without an NVIDIA GPU
source scripts/cluster_env.sh      # WMCGRA_HW_RUNNER=singularity, WMCGRA_CUDA, scratch paths
make setup                         # venv (+ JAX CUDA 12 plugin), SIF image via rootless podman, CGRA-ME
make reproduce-fast                # setup check, then verify-step0 ... verify-step5
```

On a SLURM cluster, run these on a compute node (1 GPU, 16 CPUs and 64 GB is enough for every
step), with your own account and partition.

Large or regenerable outputs (venv, Docker build of CGRA-ME, DreamerV3 logdirs) stay out of git;
they go to `$WMCGRA_ARTIFACTS` (default `~/world-model-cgra-artifacts`). Optional: put a Gurobi
Academic WLS license at `~/gurobi.lic` to enable CGRA-ME's ILP mappers (no verify target needs it).
`make reproduce-full` retrains DreamerV3 and regenerates everything (hours on one GPU; it asks
first). Troubleshooting for macOS and clusters: the end of [`docs/WRITEUP.md`](docs/WRITEUP.md).
