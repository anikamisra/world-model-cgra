# world-model-cgra

EECS 573 project: accelerate one forward step of the block-GRU inside DreamerV3's RSSM on a CGRA.
We compare a generic CGRA (CGRA-ME's built-in ADRES) with a workload-specialized one, and check
the RTL bit for bit against a golden model driven by real DreamerV3 data.

- Spec: [`docs/RSSM_team_plan.md`](docs/RSSM_team_plan.md)
- Write-up, results and rerun commands: [`docs/WRITEUP.md`](docs/WRITEUP.md)

## Quick start (macOS Apple Silicon or Linux)

Prerequisites: git, [uv](https://docs.astral.sh/uv/), a running Docker engine (or, on clusters
without Docker, Singularity/Apptainer plus podman), and CGRA-ME v2.0.1 unpacked next to this repo
(or `export CGRA_ME_ROOT=/path/to/cgra-me-release-v2.0.1`).

```sh
# macOS only: a Docker engine via colima
brew install uv colima docker docker-buildx
colima start --vm-type vz --arch aarch64 --cpu 6 --memory 8 --disk 60 --mount ~:w

git clone -b Chris https://github.com/anikamisra/world-model-cgra.git && cd world-model-cgra
make setup           # host venv, wmcgra-hw Docker image, CGRA-ME build
make verify-step0    # toolchain proof
```

On the UMich ARC Lighthouse server (no Docker; H100 GPUs), run everything on a compute node after
sourcing the environment file, which puts the venv, artifacts and caches on scratch:

```sh
source scripts/lighthouse_env.sh   # WMCGRA_HW_RUNNER=singularity, WMCGRA_CUDA=1, scratch paths
make setup                         # venv (+ JAX CUDA 12 plugin), SIF image via rootless podman, CGRA-ME
make verify-step0
```

Large or regenerable outputs (venv, Docker build of CGRA-ME, DreamerV3 logdirs) stay out of git;
they go to `$WMCGRA_ARTIFACTS` (default `~/world-model-cgra-artifacts`). Optional: put a Gurobi
Academic WLS license at `~/gurobi.lic` to enable CGRA-ME's ILP mappers.
