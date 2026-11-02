# DreamerV3 RSSM GRU step on a CGRA: write-up

Living document. Each step's PR adds or updates its own section. The spec is `docs/RSSM_team_plan.md`, and every number below comes from a file under `results/`.

- **Overview:** to be completed in Step 6.
- Step 0: Environment, scaffolding, toolchain proof
- Step 1: Golden model and numerics
- Step 2: Workload, vectors, accuracy report, baselines (pending)
- Step 3: CGRA kernels and mapping (pending)
- Step 4: RTL integration (pending)
- Step 5: Verification and evaluation (pending)
- Step 6: Write-up and one-command reproduction (pending)

---

## Step 0: Environment, scaffolding, toolchain proof

### What and why
Before writing project code, Step 0 proves that every tool the project needs runs on this machine. It covers DreamerV3 training on CPU, CGRA-ME turning a C loop into a mapped CGRA configuration, and the CGRA-ME-generated Verilog simulating correctly. It also records what CGRA-ME can and cannot do for our kernel (`results/step0/cgrame_capabilities.md`), which shapes Steps 3–4.

### Environment design
The project runs on macOS (Apple Silicon) and Linux, in two layers. Since Step 2 it runs on the UMich ARC Lighthouse server (Linux x86_64, H100 GPUs, no Docker; spec §10 change 7), where Steps 0–1 were re-verified:

| Layer | Contents | Set up by |
| --- | --- | --- |
| Host, native | Python 3.11 venv (`$WMCGRA_VENV`, default `.venv`): DreamerV3 @ e01491f with JAX 0.4.33 (plus its CUDA 12 plugin on GPU servers, `requirements-cuda.lock`), dm_control/mujoco, torch, golden model, workload scripts | `scripts/setup_python.sh` from `requirements.lock` |
| `wmcgra-hw` image (host-native architecture) | CGRA-ME v2.0.1 build, LLVM/clang 14, g++-12, Verilator, Icarus, Yosys, cocotb, Gurobi | `scripts/setup_hw.sh` (a Docker image, or on Lighthouse a Singularity SIF built by rootless podman from the same `docker/Dockerfile`), `scripts/setup_cgrame.sh`; commands run through `scripts/hw.sh` |

- **CGRA-ME source:** read-only at `$CGRA_ME_ROOT`, which defaults to `../cgra-me-release-v2.0.1`. It is copied into `$WMCGRA_ARTIFACTS/cgra-me-<arch>` (default `~/world-model-cgra-artifacts`), patched there with `cgra/cgra-me.patch`, and built there.
- **What the patch does:**
  1. It fixes CGRA-ME's ASHR Verilog, which was a logical shift.
  2. It lets CMake find current Gurobi libraries.
- **Tool versions and architectures:** see `results/step0/env.txt`.

### Files added
| Path | Purpose |
| --- | --- |
| `Makefile` | `setup`, `check-env`, `verify-step0` … `verify-step6` (later steps are stubs) |
| `requirements.in`, `requirements.lock` | Host Python pins (universal lock for macOS and Linux) |
| `third_party/dreamerv3` | DreamerV3 submodule pinned to e01491f (never edited) |
| `docker/Dockerfile`, `docker/requirements-hw.txt`, `docker/entrypoint.sh` | Hardware-toolchain image |
| `scripts/env.sh`, `hw.sh`, `setup_python.sh`, `setup_hw.sh` (was `setup_docker.sh`), `setup_cgrame.sh`, `check_env.sh` | Setup and environment checks |
| `scripts/dreamer_smoke.py`, `scripts/timeit.py` | DreamerV3 smoke run; wall-time recorder for `make` targets |
| `workload/run_dreamer.py` | DreamerV3 launcher with two portability shims (below) |
| `cgra/cgra-me.patch` | Changes applied to the CGRA-ME copy |
| `tb/cgrame_smoke/` | Smoke harness (`smoke_top.sv`, `test_cgrame_smoke.py`, `run_smoke.py`) and capability probes (`probes.py`, `probe_src/`) |
| `docs/RSSM_team_plan.md` | The spec, with approved changes in its §10 |
| `results/step0/` | `env.txt`, `dreamer_smoke.{json,md}`, `cgrame_smoke.{json,md}`, `cgrame_capabilities.md`, `probes/` |

### How it works
**DreamerV3 smoke run** (`scripts/dreamer_smoke.py`):
- It trains the pinned DreamerV3 with `--configs dmc_proprio debug --jax.platform cpu --jax.compute_dtype float32 --run.steps 20000`.
- It then checks that:
  1. the process exits 0 within 600 s;
  2. a checkpoint is written;
  3. `metrics.jsonl` contains training losses and episode scores.
- `workload/run_dreamer.py` applies two shims by monkeypatching, without editing `third_party/`:
  - It sets `MUJOCO_GL=disable`. Otherwise DreamerV3 picks EGL, which macOS doesn't have (and Linux would need a GPU/EGL stack for).
  - For proprioceptive-only configs, it returns a blank frame for the logging-only `log/image` key instead of rendering. Agents drop `log/*` keys, so the model never sees it.

**CGRA-ME smoke run** (`tb/cgrame_smoke/run_smoke.py`, inside the container):
1. CGRA-ME's bundled `microbench/mac` (`sum += a[i]*b[i]`) goes through CGRA-ME's own C→DFG flow.
2. It is mapped onto the built-in `adres` 4×4 at II = 1 and II = 2.
3. `--gen-verilog` produces the array and `--gen-testbench` produces the bitstream configurator.
4. `smoke_top.sv` wires the array to that configurator and to a RAM.
5. The cocotb test shifts the bitstream into the scan chain, runs the array, and checks that the output pin advances by exactly `a[k]*b[k]` every II cycles after a fixed latency.

Verilator is the required simulator. It runs twice, with CGRA-ME's don't-care configuration bits pinned to 0 and then to 1. Icarus also runs on the raw 4-state bitstream, for information only.

**Capability probes** (`tb/cgrame_smoke/probes.py`) record:
- the mapper and architecture lists;
- what clang 14 does to branch-free clamp/abs code;
- a check that the DFG pass accepts that code under an InstCombine-free pipeline;
- a before/after simulation of the ASHR fix.

### Results
DreamerV3 smoke (`results/step0/dreamer_smoke.md`):

| Check | Result |
| --- | --- |
| Exit code 0 in under 600 s, checkpoint saved, losses and scores logged | PASS (wall time and step counts in `results/step0/dreamer_smoke.json`) |

CGRA-ME smoke (`results/step0/cgrame_smoke.md`): `mac` on `adres` 4×4 with ClusteredMapper.

| II | Mapped | Verilator, don't-care=0 | Verilator, don't-care=1 | Icarus, raw X (info) |
| --- | --- | --- | --- | --- |
| 1 | yes | PASS | PASS | PASS |
| 2 | yes | PASS | PASS | FAIL (X-pessimism from don't-care bits) |

Bitstream lengths, latencies and mapping times are in `results/step0/cgrame_smoke.json`. ILPMapper rows are skipped until a Gurobi license is mounted.

**Key CGRA-ME findings** (details and source references in `results/step0/cgrame_capabilities.md`):
- **Missing ops:** no signed compare and no select in standard PEs. clang `-O3` turns branch-free saturation into `select`/`llvm.abs`, which CGRA-ME rejects, so Step 3 uses an InstCombine-free pipeline (`results/step0/probes/ir_probe.json`).
- **ASHR bug:** CGRA-ME's ASHR is a logical shift, which our patch fixes (`results/step0/probes/ashr_probe.json`).
- **Loop structure:** only innermost single-block loops are mapped, and loop-carried registers start at 0.
- **Fill transient:** pipeline fill can repeat an iteration. Step 3 kernels therefore use zero-padded iteration spaces.

### Rerun from a fresh clone
```sh
git clone -b Chris https://github.com/anikamisra/world-model-cgra.git && cd world-model-cgra
# macOS: brew install uv colima docker docker-buildx
#        colima start --vm-type vz --arch aarch64 --cpu 6 --memory 8 --disk 60 --mount ~:w
# Lighthouse (no Docker): uv in ~/.local/bin; then, on a compute node
#   (salloc --account=ramanvr --partition=ramanvr --gpus=1 --cpus-per-task=16 --mem=64G ...):
#        source scripts/lighthouse_env.sh     # venv, artifacts and caches on scratch
make setup          # venv, wmcgra-hw image, CGRA-ME build
make verify-step0
```
Expected output ends with `verify-step0: PASS`. Wall times of both targets, last measured on a Lighthouse compute node (16 CPUs), are in `results/step0/runtime.json`. In that run the venv, the `wmcgra-hw` image and the CGRA-ME build already existed. A first-time image build also downloads the Ubuntu packages and the Gurobi tarball; the image size is listed in `results/step0/env.txt`. The earlier M5 results are in the git history of `results/step0/` (PR #1).

### Pass criteria
- `check_env.sh` passes, on the host and in the container.
- JAX lists a CPU device.
- The DreamerV3 smoke run passes all checks.
- The CGRA-ME probes pass: the DFG pass accepts the branch-free loop, and the patched ASHR is correct.
- The CGRA-ME smoke run passes on every required Verilator run.

### Deviations from the spec
These are recorded in `docs/RSSM_team_plan.md` §10.
- **Hardware toolchain in Docker:** it runs in the `wmcgra-hw` image instead of Homebrew, so the project also runs on Linux.
- **CGRA-ME location:** `CGRA_ME_ROOT` defaults to the folder next to the repo.
- **Testbench check:** "the testbench passes" means our cocotb harness around CGRA-ME's generated configurator. CGRA-ME doesn't generate a self-checking testbench.
- **ILPMapper:** not exercised yet; it needs a Gurobi WLS license to be mounted.

---

## Step 1: Golden model and numerics

### What and why
Step 1 builds the reference that every later step is checked against:
- a float32 port of the GRU step and of the host-side part of DreamerV3's `RSSM._core`;
- a bit-accurate integer model of the fixed-point kernel in spec §3.1, including closed-loop rollouts (§3.2);
- the hex-vector writer that the RTL testbenches load (§3.3).

The C kernel (Step 3) and the RTL (Steps 4–5) must match `golden/fixed.py` bit for bit.

### Files added
| Path | Purpose |
| --- | --- |
| `params/gru_params.yaml` | Single source of truth: B, blocks, Q formats, tanh segmentation, host address map |
| `params/gen_params.py` | Generates `golden/params.py` and `rtl/gru_params_pkg.sv`; `--check` fails if they are stale |
| `golden/float_ref.py` | `gru_block_step(x, h, W, b)`: rssm.py lines 152–158 in float32 |
| `golden/host.py` | `host_f32`: float32 port of rssm.py lines 136–151; `core_step`: the whole `_core` for all 8 blocks |
| `golden/fixed.py` | Integer model: `rnd_shift`, `sat`, `quantize`, `tanh_fx`, `sigmoid_fx`, `kernel_fx`, `rollout_fx` |
| `golden/tanh_table.py`, `golden/tanh_table.hex` | The 256-word tanh table (128 bases, then 128 slopes) |
| `golden/npz2hex.py` | Vector `.npz` → `W/b/x/h0/h_expect.hex` per block, plus `tanh_table.hex` |
| `golden/dreamer_ref.py` | Builds the real `RSSM._core` through ninjax (size1m settings, float32) |
| `golden/numerics.py` | Step 1 checks and the report `results/step1/numerics.{json,md}` |
| `golden/tests/` | pytest suite (see "Pass criteria") |

### How it works
**Parameters.**
- `gen_params.py` derives every constant from `params/gru_params.yaml`: formats, shifts (bias `<< 11`, accumulator `>> 13`, `r·c >> 15`, blend `>> 15`), the tanh segment shift and mask, and the address map.
- Python and SystemVerilog therefore can't drift apart. The generated address map equals the §3.4 table (checked in `golden/tests/test_params_fresh.py`).

**Float model.**
- `host.host_f32` follows `_core` operation by operation, in float32:
  1. the action soft-clip;
  2. `dynin0/1/2` (Linear → RMSNorm with eps 1e-4 and scale only → SiLU);
  3. concatenation with each block's own `deter` slice;
  4. `dynhid0` (BlockLinear → RMSNorm over all 512 outputs → SiLU).
- `float_ref.gru_block_step` is the GRU step. The gates are interleaved per block, so W_k is `dyngru/kernel[k]` (columns: reset | candidate | update), and b_k is `dyngru/bias[k·3B:(k+1)·3B]`.

**Integer model.**
- All arithmetic is int64, with explicit rounding (add half an LSB, then arithmetic shift, so ties round toward +∞) and saturation at every narrowing.
- `kernel_fx` follows §3.1:
  1. the accumulator `(b << 11) + Σ x·W`;
  2. pre-activations `sat16(rnd(acc >> 13))`;
  3. `r = sigmoid(pre_r)` and `c = tanh(sat16(rnd(r·pre_c >> 15)))`, then `u = sigmoid(pre_u)` (the −1 is folded into the update bias before quantizing);
  4. the blend `h + rnd(u·(c − h) >> 15)`.
- `tanh_fx` takes |x| in int64, so x = −16 doesn't overflow.
- `rollout_fx` runs the closed loop of §3.2: the host model consumes the dequantized fixed-point h of the previous step.

**Hex writer.**
- `npz2hex.py` writes one 16-bit two's-complement word per line in address-map order: W row-major (`i·3B + j`), and x and h step-major.
- The expected outputs come from `rollout_fx`, not from the float dump.

### Results
From `results/step1/numerics.md` (all values machine-written):

| Check | Source |
| --- | --- |
| `float_ref` + `host.core_step` vs the real `RSSM._core`, 8 blocks, random init and inputs: max abs difference is under the 1e-5 limit | `results/step1/numerics.json` → `dreamer_core` |
| tanh over all 65,536 Q4.11 inputs: max error is under the 4.0e-4 limit | `results/step1/numerics.json` → `activations.tanh_max_err` |
| sigmoid over all 65,536 Q4.11 inputs: max error is under the 3.1e-4 limit | `results/step1/numerics.json` → `activations.sigmoid_max_err` |
| One-step fixed vs float error on synthetic inputs at realistic scales: under the 2⁻⁹ limit | `results/step1/numerics.json` → `one_step_synthetic` |
| pytest suite | `results/step1/tests.txt` |

The measured values are in `results/step1/numerics.md`.

**Observation.** `tanh_fx` is non-decreasing except for two 1-LSB dips per sign. They sit at the boundaries after segments 68 and 74, where base and slope (rounded independently, as §3.1 specifies) put the end of a segment 1 LSB above the next base. `sigmoid_fx` inherits them. This is a property of the frozen table and doesn't affect the error bounds. The test asserts that the dips are at most 1 LSB and occur only at segment boundaries.

### Rerun from a fresh clone
```sh
make setup           # once (see Step 0)
make verify-step1    # gen_params --check, pytest golden/tests, numerics report
```
Expected output ends with `verify-step1: PASS`. Wall time is recorded in `results/step1/runtime.json`. Optional: `python -m golden.npz2hex VECTOR.npz OUT_DIR [--params CORE.npz]` writes RTL vectors for a vector file.

### Pass criteria (spec §6 Step 1)
- `test_vs_dreamer.py`: `host.core_step` equals `RSSM._core` within 1e-5 on all 8 blocks. RSSM is instantiated through ninjax with size1m values, float32 compute, random init and inputs. Swapping two gates must break the match.
- `test_activations.py`: tanh ≤ 4.0e-4 and sigmoid ≤ 3.1e-4 over all 65,536 inputs; the table definition is correct; the committed `golden/tanh_table.hex` is fresh.
- `test_fixed_units.py`:
  - rounding, including ties;
  - saturation;
  - float quantization;
  - |−16| computed without overflow;
  - the update bias folded before quantizing;
  - the blend form, with h staying between h and c and so in Q0.15;
  - the accumulator, requantization and gates, step by step.
- `test_fixed_smoke.py`: synthetic one-step error ≤ 2⁻⁹ for 8 seeds.
- `test_npz2hex.py`:
  - hex round-trips to the same integers in address-map order;
  - directed files use their own x;
  - real-data files go through the host model in a closed loop.
- `test_params_fresh.py`: the generated files are fresh, and the address map equals §3.4.

### Deviations from the spec
None in the kernel or the numerics. Two definitions the spec leaves open:
- **Float → fixed quantization** uses the same round-half-up rule as every other narrowing, `sat(floor(x·2^frac + 0.5))`, computed in float64.
- **Folding the −1** into the update bias happens in float64, before quantizing.
