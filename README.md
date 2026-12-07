# world-model-cgra

EECS 573 project: accelerate one forward step of the block-GRU inside DreamerV3's world model (the
RSSM) on a coarse-grained reconfigurable array (CGRA). We compare a generic CGRA (CGRA-ME's built-in
HyCUBE, 4×4 and 8×8) with one specialized for this workload (`gru`, 4×4). Each is mapped with
CGRA-ME 2.0.1, and the generated RTL is checked bit for bit against a fixed-point golden model
driven by data from a trained DreamerV3 agent.

**Start here:**
- [`docs/slides.html`](docs/slides.html): the slide deck. Open it in a browser and use the arrow keys.
- [`docs/checkin_slides.html`](docs/checkin_slides.html): a 9-slide version for a 10-minute check-in (DreamerV3, the RSSM step, why the GRU, kernels, arrays, results, next steps).
- [`docs/WRITEUP_CONCISE.md`](docs/WRITEUP_CONCISE.md): each step in a few paragraphs, with its results.
- [`docs/WRITEUP.md`](docs/WRITEUP.md): the full write-up, covering every design decision, deviation from the spec, rerun command, known limitations and troubleshooting.
- [`docs/RSSM_team_plan.md`](docs/RSSM_team_plan.md): the spec the work follows. Its §10 records every approved change.

**Headline results.** The specialized 4×4 array takes 2.47× fewer cycles per block step than
HyCUBE 4×4, for about 9% more logic area. All three arrays are bit-exact on every committed test
vector. Loading configurations through CGRA-ME's 1-bit scan chain dominates the cycle count. All of
this comes from `results/step5/summary.md` and `results/step5/cycles.md`.

---

## Repository layout

The work was done in seven steps (0–6, `docs/RSSM_team_plan.md` §6), plus Step 7, a theoretical
exploration that maps a second kernel (`dynhid0`, the layer before the GRU) onto the same arrays.
Most directories belong to one step, and every reported number is written to `results/stepN/` by a
committed script.

```
world-model-cgra/
├── Makefile                setup, verify-step0 … verify-step7, reproduce-fast/-full, slides (see below)
├── README.md
├── params/                 Step 1. The single source of truth for the kernel
│   ├── gru_params.yaml       block size B, fixed-point formats, shifts, CGRA memory map
│   ├── gen_params.py         generates golden/params.py, rtl/gru_params_pkg.sv, cgra/kernels/gru_params.h
│   └── size1m_core_params.npz  trained DreamerV3 parameters (exported in Step 2)
├── golden/                 Step 1. Bit-accurate reference
│   ├── fixed.py              the fixed-point block step everything must match (int64 NumPy)
│   ├── float_ref.py, host.py float reference; host model that builds x from h (DreamerV3's layers)
│   ├── tanh_table.py/.hex    the 128-segment piecewise-linear tanh table
│   ├── npz2hex.py            vector .npz → RTL hex files with the expected h
│   ├── numerics.py           activation-error report → results/step1/numerics.*
│   └── tests/                pytest unit tests (make test)
├── workload/               Step 2. DreamerV3 training and test data
│   ├── train.sh, run_dreamer.py   train the pinned DreamerV3 (walker-walk)
│   ├── export_params.py, dump_vectors.py, directed_vectors.py   parameters and vectors
│   ├── accuracy_report.py, accuracy_ablation.py, range_summary.py, baseline_timing.py
│   ├── generate_step2.sh     regenerates every Step 2 output from a training logdir
│   └── manifest.py           vectors/MANIFEST.md (hashes); `check` verifies them
├── vectors/                Step 2. Committed test vectors: size1m/{imagine,observe,directed}/*.npz, MANIFEST.md
├── cgra/                   Step 3. Kernels, architecture and mapping
│   ├── kernels/              the C kernels, one directory each (gru_mac/, gru_gate_r/, gru_mac1/, …),
│   │                         gru_kernel.h (fixed-point macros), native_test.c (host build of the same C)
│   ├── archs/GruArch.cpp     the specialized `gru` architecture (copied into CGRA-ME by make setup-cgrame)
│   ├── ops/                  custom ops act16/rsat16 (gen_ops.py → wmcgra_ops.inc) and the scheduler model (gen_sched.py)
│   ├── sched/                gru_supported_ops.dot, the latency model ClusteredMapper reads for `gru`
│   ├── cgra-me.patch         our changes to CGRA-ME 2.0.1: ASHR fix, `gru` registration, custom ops,
│   │                         constant-distribution fix, ILPMapper fix
│   ├── mappings.yaml         the mapping jobs in use (kernel × array × mapper × II) and each array's kernel schedule
│   ├── attempts.yaml, attempts_ilp.yaml   configurations tried and reported, not required to map
│   ├── map.py                mapping driver → results/step3/mapping.*, DFGs, kernel testbenches
│   ├── schedule.py           each kernel run's inputs and drain marker; the drain-tail safety check
│   ├── lower_ops.py          rewrites custom-op markers in the DFG into act16/rsat16
│   ├── native_check.py       the C, compiled natively, against the golden model
│   └── placement.py          which PE and context each op uses → results/step3/placement.*
├── rtl/                    Step 4. The hardware around CGRA-ME's array
│   ├── gru_block.sv          top module: controller (load / run / tail / stop), scan-chain loader, host port
│   ├── gru_scratchpad.sv, gru_cfg_rom.sv, gru_params_pkg.sv (generated by params/gen_params.py)
│   ├── gen_rtl.py            writes rtl/generated/<arch>/ from the mappings
│   ├── generated/<arch>/     hycube4, hycube8, gru4: CGRA-ME's array Verilog, configuration package, wrapper, manifest
│   └── lint.py, lint.vlt, check_shared_array.py
├── tb/                     cocotb testbenches (Verilator)
│   ├── cgrame_smoke/         Step 0: a MAC loop through the whole CGRA-ME flow, plus probes
│   ├── ops/                  the custom ops' Verilog against the golden functions
│   ├── cgra_kernel/          Step 3: one mapped kernel on CGRA-ME's RTL
│   └── gru_block/            Steps 4–5: smoke test, host-protocol test, full regression
├── eval/                   Step 5. analytical_model.py (Step 3), cycles.py, synth.py (Yosys + Nangate45), plots.py
├── explore/dynhid0/        Step 7. dynhid0 on the same arrays: C kernels, mapping sweep (explore.py), per-kernel
│                           RTL tests, composed block step (compose.py); no golden model (see its README)
├── results/step0 … step7/  every reported number, machine-written (never edit by hand)
├── scripts/                environment (env.sh, cluster_env.sh), container runner (hw.sh), setup_*.sh,
│                           reproduce.sh, check_writeup.py, make_slides.py, make_checkin_slides.py, make_writeup_concise.py
├── docker/                 the wmcgra-hw hardware-toolchain image (Dockerfile, pinned Python packages)
├── third_party/dreamerv3/  DreamerV3, a git submodule pinned to e01491f (never edited)
└── docs/                   spec, write-ups, slides, HANDOFF.md (development notes; machine-specific parts won't apply to you)
```

Not in git: the Python venv, the hardware image, the CGRA-ME build, DreamerV3 logdirs and every
work directory. They live under `$WMCGRA_ARTIFACTS` (default `~/world-model-cgra-artifacts`).

---

## Setting up on your machine

### What you need
- **git** and **[uv](https://docs.astral.sh/uv/)**. uv installs the pinned Python 3.11 and packages from `requirements.lock`.
- **A container runtime**, either of:
  - Docker (Linux, or macOS through colima);
  - on Linux without Docker (e.g. an HPC cluster), Singularity or Apptainer, plus rootless podman to build the image.
- **CGRA-ME v2.0.1 source.** Its licence doesn't allow redistribution, so it isn't in this repo: each person downloads it from the [CGRA-ME website](http://cgra-me.ece.utoronto.ca/). Unpack it next to this repo as `cgra-me-release-v2.0.1/`, or point `CGRA_ME_ROOT` at it. Setup copies it, applies `cgra/cgra-me.patch` and builds it inside the container. Your copy is never modified.
- **Network access once,** during setup: packages, the container image, and the Nangate45 cell library (`scripts/setup_pdk.sh`, pinned and SHA256-checked).
- **Optional:**
  - **NVIDIA GPU:** only needed to retrain DreamerV3, or to time the GPU baseline.
  - **Gurobi Academic WLS licence** at `~/gurobi.lic` (or `GRB_LICENSE_FILE`): enables CGRA-ME's ILP mappers. Without it, those rows are skipped with a notice and every check still passes.

### Clone and set up
```sh
git clone --recurse-submodules https://github.com/anikamisra/world-model-cgra.git
cd world-model-cgra
git checkout -b my-feature           # work on your own branch off main
```

**Linux or macOS with Docker:**
```sh
# macOS only: a Docker engine through colima
brew install uv colima docker docker-buildx
colima start --vm-type vz --arch aarch64 --cpu 6 --memory 8 --disk 60 --mount ~:w

make setup           # submodules, Python venv, wmcgra-hw image, CGRA-ME build, Nangate45 liberty
make verify-step0    # toolchain proof: environment report, DreamerV3 smoke test, CGRA-ME smoke test
```

**Linux without Docker (e.g. a cluster):** source the environment file first, in every new shell
and every job script. It puts the venv, artifacts and caches under `$WMCGRA_SCRATCH`, and runs the
hardware tools from a Singularity image built from the same `docker/Dockerfile`.
```sh
export WMCGRA_SCRATCH=/path/to/large/scratch/wmcgra   # default ~/wmcgra-scratch
export WMCGRA_CONTAINER_MODULE=singularity            # only if the runtime is an environment module
export WMCGRA_CUDA=0                                  # only if the machine has no NVIDIA GPU
source scripts/cluster_env.sh
make setup
```
On SLURM, run heavy targets on a compute node, with your own account and partition: 16 CPUs and
64 GB are enough for every step, plus 1 GPU for training. Scratch file systems are often purged, so
back up anything you train.

After changing `cgra/cgra-me.patch`, `cgra/archs/`, `cgra/sched/` or `cgra/ops/wmcgra_ops.inc`,
rebuild CGRA-ME with `make setup-cgrame`; rebuilds are incremental. `make check-env` prints the tool
inventory of the host and the container (and rewrites `results/step0/env.txt`).

### Environment variables
All are optional. `scripts/env.sh` sets the defaults, and every script and make target sources it.

| Variable | Default | Meaning |
| --- | --- | --- |
| `WMCGRA_ARTIFACTS` | `~/world-model-cgra-artifacts` | everything large and regenerable: CGRA-ME build, images, logdirs, work directories |
| `WMCGRA_VENV` | `.venv` | the host Python environment |
| `CGRA_ME_ROOT` | `../cgra-me-release-v2.0.1` | your CGRA-ME v2.0.1 source (read-only) |
| `WMCGRA_HW_RUNNER` | `docker` if installed, else `singularity` | how `scripts/hw.sh` runs the hardware image |
| `GRB_LICENSE_FILE` | `~/gurobi.lic` | Gurobi licence, mounted into the container if present |
| `WMCGRA_SCRATCH`, `WMCGRA_CONTAINER_MODULE`, `WMCGRA_CUDA` | see `scripts/cluster_env.sh` | machines without Docker |

---

## Running things

### Make targets
| Target | What it does | Wall time on a 16-core node |
| --- | --- | --- |
| `make setup` | everything above (once) | |
| `make verify-step0` | environment report, DreamerV3 smoke test, CGRA-ME smoke test | about 7 min |
| `make verify-step1` | generated parameter files current; golden-model unit tests; numerics report | seconds |
| `make verify-step2` | vector hashes, range summary, accuracy report, baseline timing runs | seconds |
| `make verify-step3` | native C check, custom-op check, every mapping regenerated, simulated and compared; analytical model and placement reproduce | about 10 min |
| `make verify-step4` | RTL regenerated and compared, lint, shared-array check, smoke and host-protocol tests | about 12 min (re-maps; 3 min inside `reproduce-fast`) |
| `make verify-step5` | regression of every vector file (block 0) on every array; cycle counts and synthesis reproduce exactly; plots | about 5 min |
| `make verify-step7` | Step 7: every mapped `dynhid0` kernel re-mapped and re-simulated, compared with the committed rows; composition reproduces | about 3 min |
| `make reproduce-fast` | setup check, then `verify-step0` … `verify-step5` and `verify-step7` in order, from committed inputs (no training, no network) | about 25 min |
| `make verify-step6` | summaries check, `reproduce-fast` in a fresh clone, write-up number check | about 25 min |
| `make reproduce-full` | retrain DreamerV3 and regenerate every result (asks first; `scripts/reproduce.sh --full --dry-run` prints the plan) | hours (GPU) |
| `make test` | golden-model unit tests only | seconds |
| `make slides`, `make writeup-concise`, `make summaries-check` | regenerate or check the two decks and `docs/WRITEUP_CONCISE.md` from `results/` | seconds |

The times come from `results/stepN/runtime.json` and `results/step6/reproduce_fast.md`. Every
target ends with `… PASS`, or stops at the first failure.

### Running one script
- **Host Python scripts** (workload, golden, eval): `source scripts/env.sh`, then `$WMCGRA_VENV/bin/python <script>`.
- **Anything that needs CGRA-ME, Verilator, Yosys or cocotb:** run it in the container with `scripts/hw.sh python3 <script>`. Inside, the repo is at `/work` and `$WMCGRA_ARTIFACTS` at `/artifacts`. For example:
  ```sh
  scripts/hw.sh python3 cgra/map.py --only 'gru_mac__gru4'        # map one job (writes nothing to results/)
  scripts/hw.sh python3 rtl/gen_rtl.py --check                     # is rtl/generated/ current?
  scripts/hw.sh python3 tb/gru_block/run_regression.py --arch gru4 # regression on one array
  ```
- **Work directories:** mapping jobs go to `$WMCGRA_ARTIFACTS/work/step3/<job>/`, with `mapping.dot`, `map.log`, the generated Verilog and the testbench output. Steps 4–5 use `work/step4/` and `work/step5/`, Step 7 `work/step7/`. Look there when something fails.

---

## Doing further work

### Ground rules the existing checks rely on
- **`results/` is machine-written.** Change the script that writes a file and rerun it; never edit a result by hand. Every number in `docs/WRITEUP.md` must cite its `results/` file, and `scripts/check_writeup.py` (in `make verify-step6`) enforces it.
- **Generated files:** don't edit them; edit their source and regenerate.

  | Generated file | Source | Regenerate with |
  | --- | --- | --- |
  | `golden/params.py`, `rtl/gru_params_pkg.sv`, `cgra/kernels/gru_params.h` | `params/gru_params.yaml` | `params/gen_params.py` |
  | `rtl/generated/` | the mappings | `rtl/gen_rtl.py` |
  | `cgra/ops/wmcgra_ops.inc` | the custom ops | `cgra/ops/gen_ops.py` |
  | `cgra/sched/gru_supported_ops.dot` | CGRA-ME's HyCUBE model | `cgra/ops/gen_sched.py` |
  | `explore/dynhid0/kernels/wm_mac*.c` | the dense-kernel template | `explore/dynhid0/kernels/gen_mac.py` |
  | `docs/slides.html`, `docs/checkin_slides.html`, `docs/WRITEUP_CONCISE.md` | `results/` | `make slides writeup-concise` |

  Each generator has a `--check` mode, which the verify targets use.
- **Before merging:** run the verify targets of every step you touched and of the steps downstream of it, then `make verify-step6`. Check targets compare regenerated outputs with the committed ones, so a change that alters a result must commit the regenerated files too.
- **Mappings are deterministic** (ClusteredMapper with a fixed seed, `cgra/mappings.yaml`). On the same platform a regeneration reproduces the committed mapping exactly. On macOS arm64, CGRA-ME can choose differently, so regeneration checks may report differences (see Troubleshooting in `docs/WRITEUP.md`).

### Common changes
- **A number format, the block size or the memory map:**
  1. Edit `params/gru_params.yaml`.
  2. Run `params/gen_params.py`, then `make verify-step1`.
  3. Then follow the effect downstream: kernels, mappings, RTL, regression.
  - The MAC kernels assume B = 64 (they `#error` otherwise).
- **A C kernel (new or changed):**
  1. Write it in `cgra/kernels/<name>/<name>.c` with the macros of `gru_kernel.h`, keeping to CGRA-ME's rules (below).
  2. Add it to `cgra/kernels/native_test.c` and check it with `scripts/hw.sh python3 cgra/native_check.py`.
  3. Add its jobs and schedule entries to `cgra/mappings.yaml`, its inputs and drain address to `cgra/schedule.py`, and its testbench case to `tb/cgra_kernel/run_tb.py`.
  4. Map it with `cgra/map.py --only …`.
  5. Then regenerate the RTL (`rtl/gen_rtl.py`) and rerun Steps 4–5.
  - `gen_rtl.py` checks that no kernel's drain-tail stores clobber data a later kernel reads.
- **The specialized architecture:**
  1. Edit `cgra/archs/GruArch.cpp`. For new custom ops, also edit `cgra/ops/gen_ops.py`, `cgra/lower_ops.py` and the marker macros in `cgra/kernels/gru_kernel.h`, then regenerate with `gen_ops.py` and `gen_sched.py`.
  2. Run `make setup-cgrame`, then `scripts/hw.sh python3 tb/ops/check_ops.py`, then re-map (`make verify-step3`).
- **A different II, mapper or array size:** add a job to `cgra/attempts.yaml` (reported, not required) or to `cgra/mappings.yaml` (required to map and pass). Mapper options must be prefixed `<Mapper>.` or CGRA-ME silently ignores them; `map.py` does this for you.
- **New training run or vectors:** `workload/train.sh LOGDIR …`, then `workload/generate_step2.sh LOGDIR`, or `make reproduce-full` for everything. Either replaces the committed results, so `docs/WRITEUP.md`'s numbers then need updating.

### CGRA-ME rules the kernels follow
Found in Step 0 (`results/step0/cgrame_capabilities.md`):
- **One innermost loop per kernel:** no nested loops, branches, selects or signed compares, so saturation, min and max are branch-free (`MIN_C`, `MAX_C`, `SAT16`).
- **Recurrences:** loop-carried values must be a single add feeding itself, which is why the MAC keeps running sums instead of resetting accumulators.
- **No trip count:** the pipeline fill repeats the first iteration and reads address 0, so every kernel starts with a dummy iteration, writes past its end land in padded regions, and the controller stops a run at its first store into padding.
- **Constants:** write `v + (-c)`, never `v - c`.
- **Scheduler limits:** ClusteredMapper isn't resource-aware, so keep a kernel's simultaneous loads within the array's memory ports. `gru` needs `cluster=false`.
- **32-bit rounding:** the generic kernels round the accumulator with a 32-bit add. `golden/npz2hex.py` refuses vectors whose accumulators would wrap.

### Where the open problems are
From `docs/WRITEUP.md`, Known limitations and Future work:
- **Configuration loading** is most of every block step (`results/step5/cycles.md`). Fixes include a wider configuration port, double-buffered bitstreams, or running each kernel over all 8 blocks before switching.
- **The MAC PEs are under-used:** ClusteredMapper places the x·W multiplies on ALUs and doesn't seek out the fused multiply-add (`results/step3/placement.md`). A mapper or DFG change could use them.
- **Address arithmetic:** most of each MAC iteration's operations compute addresses. Hardware address generation or unrolling across columns would raise the multiply-adds per cycle.
- **Physical design:** place and route with real SRAM would give a real clock period and energy. Today the memories are idealized, timing is a per-module bound, and power isn't measured.
- **The larger size12m preset** is only modelled analytically.
