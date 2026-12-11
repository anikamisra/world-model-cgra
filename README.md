# Accelerating DreamerV3's World-Model Step on CGRAs

*EECS 573 course project.*

DreamerV3 learns a model of its environment and plans by imagining thousands of short rollouts through it. Every imagined or observed step runs the model's recurrent core: a block-GRU update of the state h, made of eight independent 64-wide blocks. This project takes one block of that GRU step from a trained DreamerV3 agent down to hardware, on a coarse-grained reconfigurable array (CGRA). It compares two kinds of array:

- **Generic:** CGRA-ME's built-in HyCUBE, at 4×4 and 8×8.
- **Specialized:** `gru` (4×4), our own array, with fused multiply-accumulate (MAC) PEs, activation PEs that evaluate tanh and σ in one operation, and memory ports on both sides of every row.

Every step of the flow is done for real and checked:
- **Training and data:** we train the agent and record real data from it.
- **Golden model:** a bit-accurate fixed-point model of the block step.
- **Kernels:** C kernels written for CGRA-ME 2.0.1.
- **Mapping:** each kernel is mapped onto each array.
- **RTL:** the generated array is wrapped in a controller.
- **Evaluation:** the RTL is simulated bit for bit against the golden model on every test vector, then synthesized for area and timing.

## Results at a glance

| | HyCUBE 4×4 | HyCUBE 8×8 | `gru` 4×4 |
| --- | --- | --- | --- |
| Cycles per block step (with host transfers) | 48,363 | 65,919 | **19,541** |
| Speedup vs HyCUBE 4×4 | 1.00× | 0.73× | **2.47×** |
| Share of cycles spent loading configurations | 68.2% | 78.2% | 54.0% |
| Logic area (µm², Nangate45) | 170,912 | 579,471 | 186,895 |
| Slowest module path (ps) | 2311 | 1715 | 3535 |
| Area × time vs HyCUBE 4×4 | 1.00 | 3.43 | **0.68** |

Sources: `results/step5/summary.md` and `results/step5/cycles.csv`.

- **Correctness:** all three arrays are bit-exact against the golden model on every committed vector file. Over all eight blocks, 169,984 state words were checked per array, with 0 mismatches (`results/step5/regression_8blocks_*.md`).
- **Workload:**
  - The trained agent's mean episode return rose from 36.7 to 969.1 on walker-walk (`results/step2/train_curve.md`).
  - The fixed-point step meets its accuracy targets against float32: one step, and 15-step closed-loop rollouts (`results/step2/accuracy.md`).
- **What limits the CGRAs:** CGRA-ME loads every kernel's configuration through a 1-bit scan chain, which is most of every block step.
  - At its clock bound, one `gru` array needs 69.1 µs per block step.
  - A server CPU needs 9.57 µs and an H100 37.8 µs, at batch 1 (`results/step5/summary.md`).
- **A second kernel (Step 7, exploratory):** `dynhid0`, the layer that feeds the GRU, also maps on all three arrays. Its block step is estimated, composed from per-kernel RTL runs with no golden model, at:
  - 24,508 cycles on HyCUBE 4×4;
  - 29,928 cycles on HyCUBE 8×8;
  - 16,417 cycles on `gru` 4×4.

  Source: `results/step7/dynhid0_step.md`.

## Where to look

| To see | Open |
| --- | --- |
| The project in a few minutes | [`docs/slides.html`](docs/slides.html): download it and open it in a browser (arrow keys to navigate) |
| Every step and its results, briefly | [`docs/WRITEUP_CONCISE.md`](docs/WRITEUP_CONCISE.md) |
| Design decisions, deviations, rerun commands, limitations | [`docs/WRITEUP.md`](docs/WRITEUP.md) |
| The specification the work follows, and its change log | [`docs/RSSM_team_plan.md`](docs/RSSM_team_plan.md) |
| The custom `gru` architecture | [`cgra/archs/GruArch.cpp`](cgra/archs/GruArch.cpp) and the custom operations in [`cgra/ops/gen_ops.py`](cgra/ops/gen_ops.py) |
| The C kernels mapped onto the arrays | [`cgra/kernels/`](cgra/kernels/), starting with [`gru_kernel.h`](cgra/kernels/gru_kernel.h) and [`gru_mac/gru_mac.c`](cgra/kernels/gru_mac/gru_mac.c) |
| The golden model | [`golden/fixed.py`](golden/fixed.py), with its formats in [`params/gru_params.yaml`](params/gru_params.yaml) |
| The hardware around each array | [`rtl/gru_block.sv`](rtl/gru_block.sv) (controller, scan-chain loader, host port) |
| The verification | [`tb/gru_block/`](tb/gru_block/) (regression and host-protocol tests) and [`cgra/native_check.py`](cgra/native_check.py) |
| The `dynhid0` exploration | [`explore/dynhid0/README.md`](explore/dynhid0/README.md) |
| Every reported number | [`results/`](results/): machine-written by the scripts, one folder per step |

## How the project is organized

The work was done in steps, each with a `make` target that re-checks it from committed inputs:

| Step | What it does | Check | Main results |
| --- | --- | --- | --- |
| 0 | Toolchain: containers, DreamerV3 and CGRA-ME smoke tests | `make verify-step0` | `results/step0/` |
| 1 | Fixed-point golden model and its numerics | `make verify-step1` | `results/step1/numerics.md` |
| 2 | Train DreamerV3, dump test vectors, accuracy and CPU/GPU baselines | `make verify-step2` | `results/step2/accuracy.md` |
| 3 | C kernels, the `gru` architecture, mapping with CGRA-ME | `make verify-step3` | `results/step3/mapping.md` |
| 4 | RTL: each generated array wrapped in `gru_block` | `make verify-step4` | `results/step4/smoke.md` |
| 5 | Regression, cycle counts, synthesis, comparisons | `make verify-step5` | `results/step5/summary.md` |
| 6 | Write-up and one-command reproduction | `make verify-step6` | `results/step6/reproduce_fast.md` |
| 7 | Exploration: `dynhid0` mapped on the same arrays | `make verify-step7` | `results/step7/dynhid0_step.md` |

## Reproducing the results

### Requirements
- **Machine:** Linux x86_64, where the committed results were produced. macOS on Apple Silicon also runs, but CGRA-ME may map some kernels differently there (see Troubleshooting in `docs/WRITEUP.md`). Plan for 16 CPU cores and 64 GB of memory.
- **Tools:** git and [uv](https://docs.astral.sh/uv/). uv installs the pinned Python 3.11 and the packages in `requirements.lock`.
- **A container runtime:** either Docker, or, on Linux without Docker (e.g. a cluster), Singularity/Apptainer plus rootless podman. The hardware tools (CGRA-ME, LLVM, Verilator, Yosys, cocotb) all run in one image, built from `docker/Dockerfile`.
- **CGRA-ME v2.0.1 source:** its licence does not allow redistribution, so download it from the [CGRA-ME website](http://cgra-me.ece.utoronto.ca/). Unpack it next to this repository as `cgra-me-release-v2.0.1/`, or set `CGRA_ME_ROOT`. Setup copies it, applies our patch (`cgra/cgra-me.patch`), and builds it inside the container; your copy is never modified.
- **Network access once, during setup:** for packages, the container image and the Nangate45 cell library (pinned and checksummed).
- **Optional:**
  - an NVIDIA GPU, needed only to retrain DreamerV3;
  - a Gurobi licence (`~/gurobi.lic`), needed only for the reported ILP-mapper attempts. Without one, those rows are skipped with a notice.

### Set up
```sh
git clone --recurse-submodules https://github.com/anikamisra/world-model-cgra.git
cd world-model-cgra
make setup     # Python venv, DreamerV3 submodule, hardware image, CGRA-ME build, Nangate45 library
```
The first `make setup` builds the hardware image and compiles CGRA-ME, which takes a while. Each parallel compile job needs a few GB of memory, so setup picks the job count from the CPUs and the memory limit it detects; set `JOBS` to override it. Running `make setup` again is quick: CGRA-ME is rebuilt only when its source, our patch or the compiler changes.

**Linux without Docker:** source the environment file first, in every shell. It keeps the venv, artifacts and caches under `$WMCGRA_SCRATCH` and runs the hardware image with Singularity.
```sh
export WMCGRA_SCRATCH=/path/to/large/scratch/wmcgra
export WMCGRA_CONTAINER_MODULE=singularity    # only if the runtime is an environment module
source scripts/cluster_env.sh
make setup
```
**On a shared cluster, run `make setup` and the `verify` / `reproduce` targets inside a compute-node job, not on a login node.** Login nodes usually cap each user's memory at a few GB, so even setup there would be very slow. A job with 16 CPUs and 64 GB is enough for every step; only retraining DreamerV3 also needs a GPU. On SLURM, for example, from the repository folder after the exports above (add your own account and partition):
```sh
sbatch --cpus-per-task=16 --mem=64G --time=01:00:00 --wrap "source scripts/cluster_env.sh && make setup"
```

### Run
```sh
make reproduce-fast
```
This runs a setup check and then every step's check in order (`verify-step0` … `verify-step5`, then `verify-step7`), using only committed inputs: no training and no network. It takes about 30 minutes on a 16-core machine (`results/step6/reproduce_fast.md`) and ends with `reproduce --fast: PASS`. Each check regenerates its step's outputs and compares them with the committed ones. Among other things, it:
- remaps every kernel;
- reruns the RTL regression on every vector file;
- resynthesizes the arrays, requiring the cycle counts and areas to be byte-identical.


### Checking the results
Every check regenerates its step's results from committed inputs.
- **Compared without writing:** the mapping, RTL and Step 7 checks compare what they regenerate with the committed files directly.
- **Rewritten in place:** the other checks rewrite `results/stepN/`, so after a run those folders hold your run's output. The cycle counts and areas must come out byte-identical.

A check fails as soon as a result it guards differs. A clean run shows:
- `verify-stepN: PASS` for every step, and `reproduce --fast: PASS` at the end;
- `results/step6/reproduce_fast.md` rewritten with your run: one row per step, each with exit code 0 and its wall time;
- `git status` listing changes only to records of the run itself: wall times (`results/*/runtime.json`, `results/step6/reproduce_fast.*`) and Step 0's toolchain records (`results/step0/env.txt`, `*_smoke.*`, `probes/`), which hold timings, tool versions and build dates. Any other change under `results/` means a result did not reproduce; `git diff` shows which.

The files that show correctness:
- `results/step3/native_check.md`: the C kernels against the golden model;
- `results/step3/ops_check.md`: the custom operations against the golden model;
- `results/step5/regression.md` and `results/step5/regression_8blocks_*.md`: each array's RTL against the golden model, 0 mismatches.

If a step fails, its logs are in its work directory, `$WMCGRA_ARTIFACTS/work/stepN/`.

### What is in `results/`
Each step's folder holds its outputs:
- `.md` files are readable tables, and each names the script that wrote it;
- `.json` and `.csv` files hold the same data for scripts;
- `.png` files are plots;
- every folder's `runtime.json` records the check's wall time.

| Folder | Contents |
| --- | --- |
| `results/step0/` | Toolchain: tool versions (`env.txt`), the CGRA-ME and DreamerV3 smoke tests, CGRA-ME's capabilities and the limits we found (`cgrame_capabilities.md`) |
| `results/step1/` | Golden model: activation-error report (`numerics.md`), unit-test output (`tests.txt`) |
| `results/step2/` | Workload: training curve (`train_curve.png`, `.csv`, `.md`), fixed-point accuracy against float32 (`accuracy.md`, `accuracy_ablation.md`), value ranges (`range_summary.md`), CPU and GPU baselines (`baseline.md`), the test-vector set (`vector_set.md`) |
| `results/step3/` | Mapping: every kernel × array mapping with its II and utilization (`mapping.md`), attempts that failed or are only reported (`attempts.md`, `attempts_ilp.md`), where each operation is placed (`placement.md`), the analytical cycle model (`analytical.md`), native C and custom-op checks, dataflow graphs (`dfg/`) |
| `results/step4/` | RTL: lint, the shared-array check, the smoke test, the host-protocol tests |
| `results/step5/` | Evaluation: the regressions (`regression*.md`), cycle counts (`cycles.md`, `.csv`), synthesis (`synth.md`), the comparison summary (`summary.md`), plots (`cycles.png`, `area.png`, `generic_kernels.png`) |
| `results/step6/` | The reproduction record (`reproduce_fast.md`) |
| `results/step7/` | `dynhid0`: every mapping attempt (`dynhid0_map.md`), the composed block step (`dynhid0_step.md`), dataflow graphs (`dfg/`) |

Each step can also be run on its own. These are the wall times on a 16-core machine:

| Target | Time |
| --- | --- |
| `make verify-step0` | about 7 min |
| `make verify-step1` | seconds |
| `make verify-step2` | seconds |
| `make verify-step3` | about 10 min |
| `make verify-step4` | about 12 min |
| `make verify-step5` | about 5 min |
| `make verify-step7` | about 3 min |
| `make verify-step6` | about 30 min: `reproduce-fast` in a fresh clone, plus a check that every number in the write-up cites a `results/` file |

**A quick look without the hardware toolchain.** This path needs only the Python environment:
```sh
make submodules setup-python
make verify-step1 verify-step2   # golden-model tests and numerics; vector hashes, accuracy report, baselines
```

**Full regeneration.** `make reproduce-full` retrains DreamerV3 and regenerates every result from scratch. It takes hours on a GPU and asks before starting; `scripts/reproduce.sh --full --dry-run` prints the plan.

Large and regenerable files are not in git:
- the venv;
- the hardware image;
- the CGRA-ME build;
- training logs;
- work directories.

They live under `$WMCGRA_ARTIFACTS` (default `~/world-model-cgra-artifacts`).

## Repository layout

```
world-model-cgra/
├── Makefile           setup, verify-step0 … verify-step7, reproduce-fast / reproduce-full, slides
├── params/            the single source of the kernel's formats and memory map (generates Python, SystemVerilog and C)
├── golden/            fixed-point golden model, float reference, tanh table, tests
├── workload/          DreamerV3 training, parameter export, test-vector dumps, accuracy report, baselines
├── vectors/           committed test vectors (imagine / observe / directed) and their hashes
├── cgra/              C kernels, the gru architecture, custom ops, CGRA-ME patch, mapping driver
├── rtl/               gru_block controller and scratchpad; generated/<array>/ holds CGRA-ME's Verilog
├── tb/                cocotb testbenches (Verilator): CGRA-ME smoke test, custom ops, mapped kernels, gru_block
├── eval/              analytical model, cycle counts, synthesis (Yosys + Nangate45), plots
├── explore/dynhid0/   Step 7: the dynhid0 kernels, mapping sweep and composed block step
├── results/           every reported number, machine-written, one folder per step
├── scripts/           environment, container runner, setup, reproduction, slide and write-up generators
├── docker/            the hardware-toolchain image
├── third_party/       DreamerV3, a git submodule pinned to e01491f (unmodified)
└── docs/              slides, concise and full write-ups, specification
```

## Limitations

These are covered in full under Known limitations in `docs/WRITEUP.md`.
- **Configuration loading** through CGRA-ME's 1-bit scan chain dominates every block step.
- **The MAC PEs go unused for multiply-adds.** CGRA-ME's mapper never schedules the fused multiply-add, so the MAC PEs compute addresses.
- **Memories are idealized.** Areas are standard cells only, timing is a per-module bound, and power is not measured.
- **Only the size1m model (64-wide blocks)** is mapped and simulated; the larger size12m preset is modelled analytically.
- **The `dynhid0` exploration** has no golden model and is not integrated into `gru_block`.

## Third-party software
- **[CGRA-ME 2.0.1](http://cgra-me.ece.utoronto.ca/):** mapper, architecture generators and Verilog generation. It is not redistributed; `cgra/cgra-me.patch` holds our changes.
- **[DreamerV3](https://github.com/danijar/dreamerv3):** included as a submodule at commit `e01491f`, unmodified.
- **Nangate45 Open Cell Library:** downloaded at setup from OpenROAD-flow-scripts, pinned and checksummed.
