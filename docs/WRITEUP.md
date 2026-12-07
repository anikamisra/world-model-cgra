# DreamerV3 RSSM GRU step on a CGRA: write-up

The spec is `docs/RSSM_team_plan.md` (approved changes in §10). Every result number below comes from a file under `results/`, written by a committed script; `scripts/check_writeup.py` checks that each one cites its file (Step 6).

- [Overview](#overview)
- Step 0: Environment, scaffolding, toolchain proof
- Step 1: Golden model and numerics
- Step 2: Workload, vectors, accuracy report, baselines
- Step 3: CGRA kernels and mapping
- Step 4: RTL integration
- Step 5: Verification and evaluation
- Step 6: Write-up and one-command reproduction
- [Known limitations](#known-limitations), [Future work](#future-work), [Troubleshooting](#troubleshooting)

## Overview
**Goal.** DreamerV3's world model runs one recurrent step for every imagined or observed time step. At its core is the RSSM's GRU update of the deterministic state h: eight independent 64×64 blocks (size1m preset). The project takes that block step from the trained model down to a coarse-grained reconfigurable array (CGRA). It compares a generic CGRA, CGRA-ME's built-in HyCUBE, with one specialized for this workload (`gru`). Each array is mapped by CGRA-ME 2.0.1 and checked bit for bit against a fixed-point golden model in simulation of the generated RTL.

**Pipeline** (one PR per step):
- **Step 0:** the toolchain.
- **Step 1:** the fixed-point golden model (int16 with 32-bit accumulators, piecewise-linear tanh/sigmoid).
- **Step 2:** DreamerV3 trained on walker-walk, with real vectors dumped from it.
- **Step 3:** C kernels, mappings and an analytical model.
- **Step 4:** a `gru_block` RTL module per array around CGRA-ME's own array.
- **Step 5:** regression, cycles, synthesis and comparisons.
- **Step 6:** this write-up and `make reproduce-fast`.
- **Step 7:** a theoretical exploration: `dynhid0`, the layer before the GRU, mapped on the same arrays without a golden model.

**Results:**
- **Workload** (`results/step2/train_curve.md`, `accuracy.md`): the trained agent's mean training-episode return rises from 36.7 to 969.1 (first and last 10 episodes, checkpoint at env step 1,083,520). The fixed-point step is within 0.00102 of float after one step (target 2⁻⁹). Over 15-step closed-loop rollouts the median rollout error is 0.00657 and the worst 0.0236 (targets 2⁻⁶ and 2⁻⁵, spec §10 change 8).
- **Correctness** (`results/step3/native_check.md`, `results/step5/regression.md`, `regression_8blocks_gru4.md`): the C kernels are bit-exact with the golden model natively. The RTL of all three arrays is bit-exact on every committed vector file and all 8 blocks: 169,984 h words per array, 0 mismatches.
- **Cycles per block step** (`results/step5/cycles.md`): HyCUBE 4×4 48,235, HyCUBE 8×8 65,791, gru 4×4 19,413. Loading configurations through CGRA-ME's 1-bit scan chain takes 68.2%, 78.2% and 54.0% of those.
- **Area and time** (`results/step5/summary.md`, `synth.md`): the same-size specialized array takes 2.47× fewer cycles per block step than HyCUBE 4×4 when the host transfers are included (19,541 against 48,363), with 186,895 against 170,912 µm² of Nangate45 cells. Its fused multiply-add lengthens the slowest PE path (3535 against 2311 ps), so area × time is 0.68 of HyCUBE 4×4's, where area × cycles is 0.44.
- **Reference platforms** (different platform, `results/step5/summary.md`): one array at its clock bound needs at least 69.1 µs per block step (gru 4×4), against 9.57 µs on the server CPU and 37.8 µs on the H100 at batch 1. The CGRA's case would rest on area and energy, and energy is not measured.
- **A second kernel** (Step 7, `results/step7/dynhid0_step.md`): `dynhid0`, the sequence model's largest layer, maps on all three arrays as built. Its block step, composed from per-kernel RTL runs, takes 24,508, 29,928 and 16,417 cycles (HyCUBE 4×4, HyCUBE 8×8, gru 4×4). The specialized array's lead shrinks to 1.49×, and this is an estimate without a golden model.

**Reproduce:** `make setup` once, then `make reproduce-fast`. This runs a setup check and `verify-step0` … `verify-step5` and `verify-step7` from committed inputs, with no training and no network (Step 6, `results/step6/reproduce_fast.md`).

---

## Step 0: Environment, scaffolding, toolchain proof

### What and why
Before writing project code, Step 0 proves that every tool the project needs runs on this machine. It covers DreamerV3 training on CPU, CGRA-ME turning a C loop into a mapped CGRA configuration, and the CGRA-ME-generated Verilog simulating correctly. It also records what CGRA-ME can and cannot do for our kernel (`results/step0/cgrame_capabilities.md`), which shapes Steps 3–4.

### Environment design
The project runs on macOS (Apple Silicon) and Linux, in two layers. Since Step 2 the committed results come from a Linux x86_64 SLURM cluster node with an H100 GPU and no Docker (spec §10 change 7), where Steps 0–1 were re-verified. Any Linux machine with Docker or Singularity/Apptainer works the same way:

| Layer | Contents | Set up by |
| --- | --- | --- |
| Host, native | Python 3.11 venv (`$WMCGRA_VENV`, default `.venv`): DreamerV3 @ e01491f with JAX 0.4.33 (plus its CUDA 12 plugin on GPU servers, `requirements-cuda.lock`), dm_control/mujoco, torch, golden model, workload scripts | `scripts/setup_python.sh` from `requirements.lock` |
| `wmcgra-hw` image (host-native architecture) | CGRA-ME v2.0.1 build, LLVM/clang 14, g++-12, Verilator, Icarus, Yosys, cocotb, Gurobi | `scripts/setup_hw.sh` (a Docker image, or, on machines without Docker, a Singularity SIF built by rootless podman from the same `docker/Dockerfile`), `scripts/setup_cgrame.sh`; commands run through `scripts/hw.sh` |

- **CGRA-ME source:** read-only at `$CGRA_ME_ROOT`, which defaults to `../cgra-me-release-v2.0.1`. It is copied into `$WMCGRA_ARTIFACTS/cgra-me-<arch>` (default `~/world-model-cgra-artifacts`), patched there with `cgra/cgra-me.patch`, and built there.
- **What the patch does:**
  1. It fixes CGRA-ME's ASHR Verilog, which was a logical shift.
  2. It lets CMake find current Gurobi libraries.

  Later steps add to it: Step 3 (the `distributeConstants` fix, the custom opcodes, the `gru` generator) and Step 6 (an ILPMapper fix, see Step 6).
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

CGRA-ME smoke (`results/step0/cgrame_smoke.md`): `mac` on `adres` 4×4, rerun in Step 6 with the Gurobi license mounted since Step 3.

| Mapper | II | Mapped | Verilator, don't-care=0 | Verilator, don't-care=1 | Icarus, raw X (info) |
| --- | --- | --- | --- | --- | --- |
| ClusteredMapper | 1 | yes | PASS | PASS | PASS |
| ClusteredMapper | 2 | yes | PASS | PASS | FAIL (X-pessimism from don't-care bits) |
| ILPMapper | 1 | yes | PASS | PASS | FAIL (timed out) |
| ILPMapper | 2 | yes | PASS | PASS | FAIL |

Bitstream lengths, latencies, mapping times and the fill transient are in `results/step0/cgrame_smoke.json`. ILPMapper runs in its topological-order mode with this project's fix (Step 6); without a Gurobi license its rows are skipped.

**Key CGRA-ME findings** (details and source references in `results/step0/cgrame_capabilities.md`):
- **Missing ops:** no signed compare and no select in standard PEs. clang `-O3` turns branch-free saturation into `select`/`llvm.abs`, which CGRA-ME rejects, so Step 3 uses an InstCombine-free pipeline (`results/step0/probes/ir_probe.json`).
- **ASHR bug:** CGRA-ME's ASHR is a logical shift, which our patch fixes (`results/step0/probes/ashr_probe.json`).
- **Loop structure:** only innermost single-block loops are mapped, and loop-carried registers start at 0.
- **Fill transient** (`results/step0/cgrame_smoke.md`): while the pipeline fills, the loads read word 0 (their address registers' reset value) and iteration 0 can be counted twice. At II 1 the first steady-state output holds iteration 0 twice plus two products of word 0; at II 2 (ClusteredMapper), once each. Step 3 kernels therefore use dummy iterations and zero-padded iteration spaces. (Step 0 first reported only "iteration 0 counted twice", from a harness that took stray writes during configuration; corrected in Step 6.)

### Rerun from a fresh clone
```sh
git clone --recurse-submodules https://github.com/anikamisra/world-model-cgra.git && cd world-model-cgra
# macOS: brew install uv colima docker docker-buildx
#        colima start --vm-type vz --arch aarch64 --cpu 6 --memory 8 --disk 60 --mount ~:w
# Linux without Docker (e.g. an HPC cluster with Singularity/Apptainer and rootless podman):
#   uv on PATH; on a compute node (on SLURM: 1 GPU, 16 CPUs, 64 GB with your own account):
#        export WMCGRA_SCRATCH=/path/to/scratch/wmcgra    # venv, artifacts and caches go here
#        export WMCGRA_CONTAINER_MODULE=singularity       # only if the runtime is a module
#        source scripts/cluster_env.sh
make setup          # venv, wmcgra-hw image, CGRA-ME build
make verify-step0
```
Expected output ends with `verify-step0: PASS`. It took 205 s on a cluster node with 16 CPUs when the ILPMapper smoke rows were skipped (`results/step0/runtime.json`, which also has `make setup`'s time). With a Gurobi license they run, and it takes 410 s (`results/step6/reproduce_fast.md`). In that run the venv, the `wmcgra-hw` image and the CGRA-ME build already existed. A first-time image build also downloads the Ubuntu packages and the Gurobi tarball; the image size is listed in `results/step0/env.txt`. The earlier M5 results are in the git history of `results/step0/` (PR #1).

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
- **ILPMapper:** not exercised in Step 0, because there was no Gurobi license. With the WLS license mounted since Step 3, its smoke rows run (change 5); they pass since Step 6's fix (see Step 6).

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
| `params/gen_params.py` | Generates `golden/params.py` and `rtl/gru_params_pkg.sv` (and, since Step 3, `cgra/kernels/gru_params.h`); `--check` fails if they are stale |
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

**Observation** (`results/step1/numerics.md`). `tanh_fx` is non-decreasing except for two 1-LSB dips per sign. They sit at the boundaries after segments 68 and 74, where base and slope (rounded independently, as §3.1 specifies) put the end of a segment 1 LSB above the next base. `sigmoid_fx` inherits them. This is a property of the frozen table and doesn't affect the error bounds. The test asserts that the dips are at most 1 LSB and occur only at segment boundaries.

### Rerun from a fresh clone
```sh
make setup           # once (see Step 0)
make verify-step1    # gen_params --check, pytest golden/tests, numerics report
```
Expected output ends with `verify-step1: PASS`, after about 4 s (`results/step1/runtime.json`). Optional: `python -m golden.npz2hex VECTOR.npz OUT_DIR [--params CORE.npz]` writes RTL vectors for a vector file.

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

---

## Step 2: Workload, vectors, accuracy report, baselines

### What and why
Step 2 trains DreamerV3 on the target workload and records what the GRU step actually sees: real inputs, states and weights from the trained model. These vectors confirm that the frozen fixed-point formats fit real data (range summary). They show the fixed-point kernel meets the accuracy targets of spec §3.1 (accuracy report). They also give every later step committed test data that needs no checkpoint. Step 2 also times the same step on a general-purpose CPU and GPU, the reference the CGRA results are compared with in Step 5.

From this step on, the committed results come from a Linux GPU server, a SLURM cluster node with an H100 (spec §10 change 7). Training and the GPU baseline run on the H100; Steps 0–1 were re-verified there (see Step 0).

### Files added
| Path | Purpose |
| --- | --- |
| `workload/train.sh` | DreamerV3 `--configs dmc_proprio` (size1m, walker-walk, seed 0) with a capped `run.steps`, on `cpu` or `cuda` |
| `scripts/train.sbatch` | The training job on one GPU of a SLURM cluster (1.1M steps, bfloat16) |
| `workload/trial_summary.py` | Short training trials → `results/step2/train_trial.{json,md}` (picks the training dtype) |
| `workload/export_params.py` | Checkpoint → `params/size1m_core_params.npz` (every `_core` parameter, with the checkpoint SHA256) |
| `workload/dump_vectors.py` | Checkpoint + replay → `vectors/size1m/{imagine,observe}/*.npz` (spec §3.3) |
| `workload/directed_vectors.py` | Crafted edge cases → `vectors/size1m/directed/*.npz` |
| `workload/range_summary.py` | Value ranges vs the §3.1 format triggers → `results/step2/range_summary.{json,md}` |
| `workload/accuracy_report.py` | Reproduction checks and fixed-vs-float errors → `results/step2/accuracy.{json,md}` |
| `workload/accuracy_ablation.py` | Closed-loop error by quantization, and the spec's fallbacks → `results/step2/accuracy_ablation.{json,md}` |
| `workload/baseline_timing.py` | CPU and GPU timing of the block step and the full `_core` → `results/step2/baseline.{json,md}` |
| `workload/train_curve.py` | Training-episode returns → `results/step2/train_curve.{csv,png,md}` |
| `workload/manifest.py`, `vectors/MANIFEST.md` | SHA256 of every committed vector file and of the params, counts, seeds, source checkpoint; `check` mode for `verify-step2` |
| `workload/generate_step2.sh` | Regenerates every output above from a trained logdir |
| `workload/vectorlib.py` | Shared helpers for the vector set |
| `requirements-cuda.{in,lock}`, `scripts/cluster_env.sh`, `scripts/setup_hw.sh` | GPU JAX and the environment for Linux machines without Docker (see Step 0) |

### How it works
**Training.**
- DreamerV3 runs unchanged (`workload/run_dreamer.py` shims only), with `--configs dmc_proprio --seed 0`.
- Two 20k-step trials on one H100 picked the compute dtype, as spec §4 asks. The full run used the faster one.
- DreamerV3 checkpoints every 900 s (with the replay buffer), and only then; the vectors and parameters come from the last checkpoint, whose step is recorded.

**Vector dump** (`dump_vectors.py`), all in float32 on the CPU:
- DreamerV3's own `Agent` is built from the run's config and loaded from the checkpoint.
- Two wrappers record values without changing them: `RSSM._core` (inputs `deter`, `stoch`, `action`, output) and the `dyngru` `BlockLinear` (input x, output = the gate pre-activations).
- Five episodes, chosen at random (seed 0) from the replay chunks, are replayed from their first step through the encoder and `RSSM.observe` one step at a time, exactly as acting does. Two random steps per episode become `observe` files (T = 1).
- Four random posterior states per episode start 15-step imagination rollouts with the trained policy (`RSSM.imagine`, the body of the training-time scan): `imagine` files (T = 15).
- Every file carries its own W and b (spec §3.3) plus `preset`, `commit`, `task`, `seed`, `checkpoint_sha256`.

**Directed vectors** (`directed_vectors.py`, run by `workload/generate_step2.sh` with the rest of Step 2): saturated pre-activations (±16), update gate near 0 and near 1, all-zero h, extreme representable values, x = −16, and a 15-step random walk. They carry their own W, b, x and h and need no host model.

**Checks.**
- The range summary takes the largest magnitudes of x, W, b (with the −1 folded) and of every running accumulator partial sum (bias first, then each product), in float64 and in exact integers.
- The accuracy report checks (a) that `golden.float_ref` reproduces the dumped `pre` and `h_out` and `golden.host.host_f32` reproduces the dumped x; and (b) the fixed-point error. One-step error uses every dumped step. The closed loop runs `golden.fixed.rollout_fx` from `h_in[0]` with stoch and action teacher-forced (spec §3.2).

**Baselines** (`baseline_timing.py`): JAX jit in float32 with matmul precision `highest` (no TF32), on the host CPU and the H100. `block` is one GRU block step; `core` is DreamerV3's own `RSSM._core` (host part plus 8 blocks) loaded with the trained parameters. Batch 1 is acting; batch 1,024 is one imagination step over all replayed starts. Each case reports the median of 200 timed calls after 20 warm-up calls.

### Results
**Training** (`results/step2/train_trial.md`, `results/step2/train_curve.md`, plot `results/step2/train_curve.png`):

| Quantity | Value | Source |
| --- | --- | --- |
| Trial throughput on one H100, float32 / bfloat16 | 50.0 / 52.26 env steps/s (bfloat16 chosen) | `train_trial.md` |
| Training episodes in the run | 1088 | `train_curve.md` |
| Checkpoint env step (params and vectors) | 1,083,520 | `train_curve.md`, `vectors/MANIFEST.md` |
| Mean training-episode return, first 10 / last 10 episodes | 36.7 / 969.1 | `train_curve.md` |

**Vector set** (`results/step2/vector_set.md`, from `vectors/MANIFEST.md`): 20 `imagine` files (300 steps), 10 `observe` files (10 steps) and 8 `directed` files (22 steps), 16,001,124 bytes in total against the 25 MB budget. Every real file comes from checkpoint `257f228b…`.

**Range summary** (`results/step2/range_summary.md`, real data: 310 steps × 8 blocks). No §3.1 trigger fires:

| Quantity | Max magnitude | Trigger |
| --- | --- | --- |
| x: float dump / closed loop (Q4.11) | 9.6635 / 9.6641 | ≥ 16 |
| W | 2.5714 | ≥ 4 |
| b, −1 folded | 1.1213 | ≥ 4 |
| Accumulator partial sum: dumped x (float, fixed) / closed-loop x (fixed) | 20.2677, 20.2674 / 20.2821 | ≥ 128 |
| Gate pre-activation (float dump: checkpoint bias, the update gate before its −1) | 21.2079 | none; Q4.11 saturates it at 16 |

The closed-loop x is the one the RTL is driven with (§3.2: the host model on the fixed-point h).

**Accuracy** (`results/step2/accuracy.md`). All checks pass:

| Check | Measured | Target |
| --- | --- | --- |
| (a) `float_ref` reproduces `pre` / `h_out` | 2.86e-06 / 1.79e-07 | ≤ 1e-5 |
| (a) `host_f32` reproduces x | 3.81e-06 | ≤ 1e-5 |
| (b) one step, 310 steps | 0.00102 (2^-9.93) | ≤ 2⁻⁹ |
| (b) 15-step closed loop, median of 20 rollouts | 0.00657 | ≤ 2⁻⁶ |
| (b) 15-step closed loop, worst rollout | 0.0236 (2^-5.41) | ≤ 2⁻⁵ |
| (b) 15-step closed loop, 90th percentile; rollouts above 2⁻⁶ | 0.0136; 2 of 20 | reported |

**Closed-loop target (spec §10 change 8).** With the original target (every rollout ≤ 2⁻⁶), 2 of 20 rollouts fail. The ablation (`results/step2/accuracy_ablation.md`) adds the §3.1 quantizations one at a time:
- Storing h in Q0.15 alone gives a worst rollout of 0.0013.
- Quantizing only the weights to Q2.13 already gives 0.0155.
- The spec kernel (rung F5, equal to `golden.fixed` bit for bit) gives 0.0236.

Neither spec fallback helps (`accuracy_ablation.md`). 256 tanh segments gives a worst rollout of 0.0328, and Q1.14 weights are ruled out because max |W| = 2.5714. 24-bit Q2.21 weights still give 0.0169. The medians grow smoothly with each quantization (0.0003 → 0.0066), while the worst case jumps around between rungs. A few rollouts amplify any small perturbation over 15 steps. The approved target therefore bounds the median by 2⁻⁶ and every rollout by 2⁻⁵.

**Determinism fix.** The first closed-loop numbers changed with the OpenBLAS thread count on the same machine. `golden/host.py` and `golden/float_ref.py` now accumulate their float32 matrix products in a fixed order (spec §3.2), and Step 1 still passes (`results/step1/numerics.md`). The results above come from a Xeon Platinum 8468 compute node. With the fix, rerunning `workload/accuracy_report.py` on the login node (Xeon E5-2680 v3, AVX2 only) gives an identical `accuracy.json` apart from the machine name. A different CPU or NumPy build could still round `exp` or `tanh` differently, and a 15-step rollout would amplify that.

**Baselines** (`results/step2/baseline.md`, JAX 0.4.33 jit, float32, median of 200 calls):

| Platform | Kernel | Batch 1, µs per call | Batch 1,024, µs per call | Batch 1,024, µs per sample |
| --- | --- | --- | --- | --- |
| Xeon Platinum 8468 (16 CPUs) | block step | 9.6 | 117.5 | 0.115 |
| Xeon Platinum 8468 (16 CPUs) | full `_core` | 108.6 | 5392.3 | 5.266 |
| H100 (CUDA) | block step | 37.8 | 46.1 | 0.045 |
| H100 (CUDA) | full `_core` | 81.9 | 157.1 | 0.153 |

At batch 1 the per-call times (`baseline.md`) are dominated by dispatch overhead, so they set the acting-latency reference. The batch-1,024 per-sample times are the imagination-throughput reference. Step 5 compares the CGRA with both, labelled as a different platform.

### Rerun from a fresh clone
```sh
make setup             # once (see Step 0); without Docker: source scripts/cluster_env.sh first
make verify-step2      # manifest hashes, range summary, accuracy report, baseline runs
```
Expected output ends with `verify-step2: PASS` (about 10 s; wall time in `results/step2/runtime.json`). It uses only committed vectors and parameters. The baseline runs into a temporary directory, so the committed baseline numbers stay those of the recorded run.

Full regeneration (needs the GPU for several hours: 1.1M steps at the bfloat16 rate in `results/step2/train_trial.md`; Step 6's `reproduce.sh --full` asks first):
```sh
source scripts/cluster_env.sh        # with WMCGRA_SCRATCH etc. as in Step 0
mkdir -p "$WMCGRA_SCRATCH/slurm"
sbatch --account=ACCOUNT --partition=PARTITION --output="$WMCGRA_SCRATCH/slurm/train_%j.out" \
  scripts/train.sbatch                                                    # 1.1M steps at the trial rate in train_trial.md
workload/generate_step2.sh "$WMCGRA_ARTIFACTS/dreamer/dmc_proprio_seed0"  # minutes, on a GPU node
```
Without SLURM, run the job's command directly on a GPU machine: `workload/train.sh LOGDIR 1100000 bfloat16 cuda`.

### Pass criteria (spec §6 Step 2)
`make verify-step2` passes when, from committed data only:
- `workload/manifest.py check`: every listed file has its recorded size and SHA256, no vector file is unlisted, and the vector set is at most 25 MB.
- `workload/range_summary.py`: no §3.1 trigger fires on the real data (max |x| < 16, max |W| and |b − 1| < 4, every accumulator partial sum < 128).
- `workload/accuracy_report.py`: check (a) within 1e-5; fixed vs float ≤ 2⁻⁹ after one step; for the 15-step closed loop, the median over rollouts of each rollout's max error ≤ 2⁻⁶ and every rollout ≤ 2⁻⁵ (change 8); the vectors and the params come from the same checkpoint.
- `workload/baseline_timing.py` runs (its numbers are reported, not asserted).

### Deviations from the spec
Recorded in `docs/RSSM_team_plan.md` §10 (changes 7 and 8) where they change the spec:
- **Platform:** training on an H100 (CUDA JAX, bfloat16, the faster dtype in the trial) instead of the CPU; the vector dump stays float32 on the CPU.
- **Baselines:** server CPU and H100 through JAX instead of the M5 CPU and Apple GPU (PyTorch MPS); no M5 numbers are kept.
- **Training curve:** returns of training episodes. The spec says "eval-return curve", but the dmc_proprio config runs no evaluation episodes.
- **Checkpoint step:** DreamerV3 saves only every 900 s, so the vectors come from the last checkpoint before `run.steps`, not from step 1.1M exactly.
- **Closed-loop target (change 8):** median ≤ 2⁻⁶ and every rollout ≤ 2⁻⁵ instead of every rollout ≤ 2⁻⁶; the formats are unchanged (see Results).
- **`host_f32` determinism (change 8):** fixed-order float32 matrix products in `golden/`, so results don't depend on the BLAS thread count.
- **Hex files:** not generated yet. They are written for block 0 with `golden/npz2hex.py` in Steps 4–5, where the RTL tests need them.

---

## Step 3: CGRA kernels and mapping (CGRA-ME)

### What and why
Step 3 turns the fixed-point GRU block step (spec §3.1) into C that CGRA-ME 2.0.1 can map. It maps that C onto a generic CGRA (CGRA-ME's built-in HyCUBE, unmodified, at 4×4 and 8×8) and onto a CGRA specialized for this workload (`gru`, 4×4). Each GRU mapping is checked bit for bit by simulating CGRA-ME's own generated RTL, configured with its own generated bitstream. The mappings give each kernel's II, utilization and bitstream size. An analytical model turns them into cycles per block step, per full step and per 15-step rollout, plus a size12m projection; Step 5 compares these with the RTL measurements.

### Files added
| Path | Purpose |
| --- | --- |
| `cgra/kernels/gru_kernel.h`, `cgra/kernels/gru_params.h` | Branch-free fixed-point macros (spec §3.1) and the generated constants and memory map (`params/gen_params.py`, `params/gru_params.yaml` `cgra_memory`) |
| `cgra/kernels/gru_mac/`, `gru_gate/`, `gru_gate_r/`, `gru_gate_h/` | The 3-accumulator MAC (one flattened loop) and the gate epilogue (one loop, or split in two) |
| `cgra/kernels/gru_mac1/`, `gru_pre/`, `gru_act/`, `gru_rc/`, `gru_blend/` | The micro-kernel split for the generic arrays; their inputs are base addresses on IO pins |
| `cgra/kernels/native_test.c`, `cgra/native_check.py` | Native check: the same C compiled with clang, bit-exact with `golden.fixed` → `results/step3/native_check.{json,md}` |
| `cgra/archs/GruArch.cpp` | The specialized architecture's generator (`gru`) |
| `cgra/ops/gen_ops.py`, `cgra/ops/wmcgra_ops.inc`, `tb/ops/check_ops.py` | The custom FU ops `act16` and `rsat16` (Verilog and CGRA-ME op entries) and their check → `results/step3/ops_check.{json,md}` |
| `cgra/ops/gen_sched.py`, `cgra/sched/gru_supported_ops.dot` | ClusteredMapper's op-latency model for `gru` (HyCUBE's plus the custom ops) |
| `cgra/lower_ops.py` | Lowers the custom-op markers in a kernel's DFG to `act16` / `rsat16` |
| `cgra/cgra-me.patch`, `scripts/setup_cgrame.sh` | CGRA-ME changes: ASHR and Gurobi (Step 0), the `distributeConstants` fix, the custom opcodes, the `gru` generator (and, since Step 6, an ILPMapper fix) |
| `cgra/map.py`, `cgra/mappings.yaml` | Mapping driver and job list → `results/step3/mapping.{csv,md}`, `results/step3/dfg/` |
| `cgra/placement.py` | Added after Step 6: where each scheduled kernel's ops run on its array, per PE, memory port and context, and the placed dataflow edges (the slides trace one `gru_mac` iteration) → `results/step3/placement.{json,md}` |
| `cgra/attempts.yaml`, `cgra/attempts_ilp.yaml` | Configurations tried but not required to map → `results/step3/attempts.{csv,md}`, `results/step3/attempts_ilp.{csv,md}` |
| `tb/cgra_kernel/` | Functional testbench of one mapped kernel: configurator, array, region-typed RAM, cocotb on Verilator |
| `eval/generic_kernels/atax/` | ATAX port; GEMV and FIR are CGRA-ME's bundled `matrixmultiply` and `conv3` DFGs |
| `eval/analytical_model.py` | Cycles per block step, full step and rollout, plus the size12m projection → `results/step3/analytical.{json,md}` |
| `scripts/cluster_env.sh`, `scripts/train.sbatch` | Renamed from the Step 2 scripts and made machine-agnostic (change 10) |

### How it works
**Kernel C.** CGRA-ME maps one innermost loop with no branches, so the kernels follow rules found while mapping (`cgra/kernels/gru_kernel.h`):
- **Addresses:** memory is a byte-addressed array, accessed through integer addresses (`LD16`, `LD32`, `ST16`, `ST32`) from the fixed memory map in `params/gru_params.yaml`. Array indexing would cost a multiply and an add per access.
- **32-bit rounding:** `RND` adds half an LSB in 32 bits, so the generic kernels round the accumulator exactly only up to 2³¹ − 2¹² − 1, just short of the Q7.24 bound of 128. `golden/npz2hex.py` and `cgra/native_check.py` refuse a vector beyond that (`golden.fixed.check_hw_acc_range`). gru's `rsat16` rounds in 33 bits.
- **No branches:** min, max and saturation are branch-free (`MIN_C`, `MAX_C`, `SAT16`); constants are subtracted as `v + (-c)`, because HyCUBE's latency model has no const→sub edge.
- **Recurrences:** ClusteredMapper's scheduler only handles single-op loop-carried recurrences (`s += ...`). So the MAC keeps three running sums S_g that are never reset and stores them every iteration. Each gate pre-activation is the 32-bit wraparound difference S_g[j+1] − S_g[j], which is exact.
- **No trip count:** a CGRA-ME array has no loop exit, and its pipeline fill can issue the first iteration twice. So every kernel starts with a dummy iteration (the MAC with one dummy block), and writes past the end land in padded regions. The testbench stops at the first store to a drain-marker address.
- **Inputs:** a kernel's arguments become IO pins. The micro-kernels take full base addresses, combined directly with loop-variant offsets, so LICM keeps them as plain named inputs.

**Splits.** The MAC is one loop of (B + 1)·B = 4160 iterations computing the three gates' dot products. The gate epilogue is one loop of B + 1 = 65 iterations. Neither the whole gate nor (on the 4×4 generic array) the 3-accumulator MAC maps (`attempts.md`), so the kernels are split per array:
- **Generic arrays (micro-kernels):** `gru_mac1` (one gate's dot products) ×3, `gru_pre` (pre-activation) ×3, `gru_act` (tanh, or sigmoid as tanh(x/2)) for r and u, `gru_rc` (r·pre_c), `gru_act` (tanh), `gru_blend`. They pass intermediate vectors through scratch slots.
- **Specialized array:** `gru_mac` (all three gates in one loop on the MAC PEs), `gru_gate_r` (r and r·pre_c, six loads) and `gru_gate_h` (u, tanh and the blend, five loads). CGRA-ME's scheduler is not resource-aware, so a kernel whose loads all become ready together must not need more than the array's eight memory ports. The unsplit gate fails exactly that way (`attempts.md`).

**Custom ops.** The specialized array has two FU ops (`cgra/ops/gen_ops.py`): `act16(v, mode)` is the §3.1 piecewise-linear tanh (mode 0) or sigmoid (mode 1), with the 128-segment table as a ROM inside the unit; `rsat16(v, k)` is sat16(rnd(v >> k)). The kernel C stays one source. With `-DGRU_CUSTOM_OPS`, `TANH_FX`, `SIGMOID_FX`, `RSAT_FX` and `SAT16` compile to a marker `v ^ 0x5A57xxxx`, which `cgra/lower_ops.py` rewrites in the DFG to the custom op with its mode or shift as a constant operand. `tb/ops/check_ops.py` checks the ops' Verilog against `golden/fixed.py`.

**Specialized architecture** (`cgra/archs/GruArch.cpp`, registered as `gru`): HyCUBE's PE and crossbar interconnect, built from CGRA-ME's own modules, with the spec's changes:
- **Fused MAC PEs** (the left column, next to the memory ports): a multiplier on the PE's two operand registers feeds the ALU, and a third operand register feeds the ALU's other input, so one PE computes s + x·w per cycle.
- **Activation PEs** (the right column): an `act16`/`rsat16` unit beside the ALU, with its own result register.
- **Local storage bandwidth:** memory ports on both sides of every row (eight on the 4×4, against HyCUBE's four). CGRA-ME has no on-array memory primitive, so this is the closest expressible form of local h_k and W_k storage (see Deviations).
- **Interconnect:** HyCUBE's reconfigurable crossbar, kept.

ClusteredMapper's clustering (TMPack) does not support heterogeneous PEs, so the `gru` jobs run with `cluster=false`.

**Mapping** (`cgra/map.py`, inside the `wmcgra-hw` container), per job of `cgra/mappings.yaml`:
1. The DFG goes through CGRA-ME's C→DFG flow with the InstCombine-free pipeline of Step 0 (or, for GEMV and FIR, CGRA-ME's shipped DFG).
2. The mapper runs (ClusteredMapper with seed 10), followed by Verilog and bitstream generation.
3. Utilization is computed against the MRRG over all II contexts: ALU slots, memory-port slots and routing nodes used.
4. For the GRU kernels, the functional testbench runs.

`cgra/attempts.yaml` holds ClusteredMapper configurations that were tried and are reported but not required to map: the next-lower II of every listed mapping, the unsplit kernels, ADRES and the homogeneous `gru4h`. `cgra/attempts_ilp.yaml` holds the ILP mappers, Gurobi with the WLS license.

**Functional testbench** (`tb/cgra_kernel/`, extending change 4):
- **Configuration:** CGRA-ME's generated `CGRA_configurator` shifts the generated bitstream into the array's scan chain.
- **Memory:** a byte-addressed RAM sits behind every memory port, with 32-bit words in the running-sum region and sign-extended 16-bit values elsewhere.
- **Inputs:** each kernel's IO-pin inputs are driven with the test case's base addresses.
- **Check:** the array is released, runs until the first drain-marker store, and drains. The checked outputs (accumulator differences, scratch slot, rc or h) are then compared bit for bit with the native kernel run on the same memory image. The image is block 0, step 0 of the first committed `imagine` vector, with the preceding kernels of the schedule run natively. Nothing saturates on that image; the saturating paths are checked in Step 5, where the directed vectors run through the whole block on every array.
- **Simulation fixes:** three are needed to simulate CGRA-ME's RTL faithfully:
  - **Don't-care bits:** CGRA-ME's don't-care configuration bits are pinned to 0, because its mappings rely on unused selects being 0.
  - **Write gating:** the RAM accepts writes only while the array is enabled. The memory ports' write requests are configuration bits, so they toggle while the bitstream shifts in.
  - **Configuration hold:** the simulated copy of the array holds every configuration cell's output at 0 while the array is in reset. Intermediate scan-chain states close crossbar routing rings, which never settle in a zero-delay simulation (Verilator: "Active region did not converge"). A memory system around the array (Step 4) must gate writes the same way.

**Analytical model** (`eval/analytical_model.py`), per array, from the schedules in `cgra/mappings.yaml` and the II and bitstream size in `mapping.csv`:
- **Block step:** the sum over the schedule's kernel runs of II × trip count, plus, at each change of kernel, one serial load (1 bit per cycle) of the array's whole scan chain, its length taken from `rtl/generated/<arch>/manifest.json` (Step 4 review; before it, each kernel's own bitstream).
- **Full step and rollout:** a full step is 8 block runs, one per array instance with its block's weights resident (spec §3.4), so it is 8 × the block step. A rollout is 15 steps, with the configurations reloaded every block step.
- **size12m projection:** B = 256 with the same kernels and IIs. W (384 KB per block) no longer fits on-array and is streamed at 1 word per cycle, so a MAC iteration costs max(II, W words per iteration).
- **Measured cycles:** the testbench-measured cycles of each run are summed alongside the II × trip count, to show the pipeline fill.

### Results
**Native check** (`results/step3/native_check.md`): bit-exact. Each of the three splits (full, split, micro) was run on 38 vector files × 8 blocks, 2656 block-steps in all, with h kept in memory across the closed-loop steps. There were 0 mismatches.

**Custom ops** (`results/step3/ops_check.md`): bit-exact. `act16` was checked on every 16-bit input in both modes (65536 each) and `rsat16` on 340000 edge and random cases, with 0 mismatches.

**Mappings** (`results/step3/mapping.md`): all 24 listed mappings succeed with ClusteredMapper, and the functional testbench of every GRU kernel (14 mappings) passes bit for bit. The GRU kernels:

| Array | Kernel | II | ALU / mem / routing util | Bitstream bits | Kernel cycles (testbench) |
| --- | --- | --- | --- | --- | --- |
| HyCUBE 4×4 | `gru_mac1` | 1 | 81.2% / 75.0% / 30.8% | 1097 | 4169 |
| | `gru_pre` | 2 | 68.8% / 50.0% / 22.7% | 2194 | 146 |
| | `gru_act` | 5 | 42.5% / 20.0% / 15.2% | 5484 | 346 |
| | `gru_rc` | 2 | 93.8% / 37.5% / 29.6% | 2194 | 157 |
| | `gru_blend` | 3 | 66.7% / 33.3% / 21.8% | 3291 | 221 |
| HyCUBE 8×8 | `gru_mac1` | 1 | 20.3% / 37.5% / 7.6% | 4289 | 4169 |
| | `gru_pre` | 1 | 34.4% / 50.0% / 14.9% | 4289 | 83 |
| | `gru_act` | 2 | 26.6% / 25.0% / 14.3% | 8578 | 157 |
| | `gru_rc` | 1 | 46.9% / 37.5% / 20.1% | 4289 | 94 |
| | `gru_blend` | 2 | 25.0% / 25.0% / 10.3% | 8578 | 158 |
| | `gru_mac` (3 accumulators) | 2 | 17.2% / 43.8% / 7.1% | 8578 | 8329 |
| gru 4×4 (specialized) | `gru_mac` (3 accumulators) | 2 | 45.8% / 43.8% / 22.7% | 2330 | 8329 |
| | `gru_gate_r_x` | 3 | 31.9% / 29.2% / 12.4% | 3495 | 202 |
| | `gru_gate_h_x` | 2 | 45.8% / 37.5% / 22.4% | 2330 | 142 |

The generic-kernel set maps on both kinds of array (`mapping.md`):
- **HyCUBE 4×4:** GEMV, FIR and ATAX at II 1, 2 and 1.
- **HyCUBE 8×8 and gru 4×4:** all three at II 1.
- **ADRES 4×4:** GEMV at II 2.

**Analytical model** (`results/step3/analytical.md`), cycles. Since Step 5 (Step 4 review), each configuration load costs the shared array's whole scan chain (Step 4), not the kernel's own bitstream; the configuration columns below are the updated model.

| Array | Kernel runs / config loads per block | Block: kernel (measured) | Block: config | Full step: kernel | Full step: with config | 15-step rollout: with config | size12m block: kernel |
| --- | --- | --- | --- | --- | --- | --- | --- |
| HyCUBE 4×4 | 11 / 6 | 14170 (14361) | 32898 | 113360 | 376544 | 5648160 | 204058 |
| HyCUBE 8×8 | 11 / 6 | 13260 (13479) | 51462 | 106080 | 517776 | 7766640 | 200460 |
| gru 4×4 | 3 / 3 | 8645 (8673) | 10482 | 69160 | 153016 | 2295240 | 198661 |

Against HyCUBE 4×4, the same-size specialized array is 1.64× faster per full step in kernel cycles and 2.46× faster with configuration loads. HyCUBE 8×8 is 1.07× faster in kernel cycles but 0.73× with configuration loads (`analytical.md`). In summary:
- **The MAC dominates:** the generic arrays run one gate's dot products per iteration at II 1. The specialized array's fused MAC PEs run all three per iteration at II 2.
- **Configuration loads are as large as the computation:** the micro-kernel split needs six scan-chain loads per block. The specialized array's custom ops fit the gate into two kernels, so it needs three loads, with smaller bitstreams.
- **The larger generic array doesn't help:** it lowers the gate kernels' II, but its bitstreams are larger (4289 against 1097 bits for `gru_mac1` at II 1).
- **size12m is bandwidth-bound:** streaming W at 1 word per cycle bounds every array (all within 1.03×).

**Attempts** (`results/step3/attempts.md`, ClusteredMapper, 600 s each):
- **Next-lower II:** every listed mapping above II 1 fails one II lower. Some fail at placement ("Impossible to place op"): `gru_pre`, `gru_rc` and `gru_blend` on HyCUBE 4×4, and `gru_mac` and `gru_gate_h_x` on gru 4×4. `gru_act` fails at routing (HyCUBE 4×4 at II 4, 8×8 at II 1). The rest time out: `gru_blend` and `gru_mac` on HyCUBE 8×8 at II 1, `gru_gate_r_x` on gru 4×4 at II 2, and FIR on HyCUBE 4×4 at II 1. GEMV on ADRES 4×4 fails at II 1.
- **Unsplit kernels:** the 3-accumulator MAC fails at routing on HyCUBE 4×4 (II 2). The whole gate fails to place its loads on HyCUBE 8×8 (II 3; 212 ops, 17 memory ops) and, with the custom ops, on gru 4×4 (II 3; 49 ops, 11 memory ops).
- **ADRES 4×4:** `gru_mac1` (II 2), `gru_pre`, FIR and ATAX (II 3) all fail.
- **Homogeneous `gru4h`** (every PE with the MAC and activation units): the 3-accumulator MAC maps at II 2 and passes, with a 2722-bit bitstream against gru 4×4's 2330.

**ILP mappers** (`results/step3/attempts_ilp.md`, Gurobi WLS, 600 s each, at the ClusteredMapper's II):
- **ILPHeuristicMapper:** maps `gru_mac1` at II 1 on both HyCUBEs, and both testbenches pass. It also maps GEMV, FIR and ATAX on all three arrays. It fails on every other GRU kernel.
- **ILPMapper (exact,** in topological-order mode with the Step 6 fix**):** maps GEMV on HyCUBE 4×4, and times out on `gru_mac1`, FIR and ATAX.
- **Overall:** neither ILP mapper maps a GRU kernel that ClusteredMapper does not.

### Rerun from a fresh clone
```sh
make setup             # once (see Step 0): venv, wmcgra-hw image, CGRA-ME build with cgra/cgra-me.patch
make verify-step3      # 603 s on a 16-core node (results/step3/runtime.json)
```
Expected output ends with `verify-step3: PASS`. It needs no network: without a Gurobi license, the ILP rows are skipped with a notice (change 5). After changing `cgra/archs/`, `cgra/ops/` or the patch, rebuild CGRA-ME with `make setup-cgrame`.

Regenerating the committed results:
```sh
scripts/hw.sh python3 cgra/map.py                                      # results/step3/mapping.{csv,md}, dfg/
scripts/hw.sh python3 cgra/map.py --jobs-file cgra/attempts.yaml       # results/step3/attempts.{csv,md}
scripts/hw.sh python3 cgra/map.py --jobs-file cgra/attempts_ilp.yaml   # results/step3/attempts_ilp.{csv,md} (Gurobi license)
.venv/bin/python eval/analytical_model.py                              # results/step3/analytical.{json,md}
```
The attempts files take much longer than the listed mappings: many of their mappings run to the 600 s timeout (map times in `results/step3/attempts.md` and `attempts_ilp.md`).

### Pass criteria (spec §6 Step 3)
`make verify-step3` passes when:
- **Generated files:** `params/gen_params.py`, `cgra/ops/gen_ops.py` and `cgra/ops/gen_sched.py` outputs are up to date.
- **Native C:** bit-exact with `golden.fixed` on every committed vector, block and closed-loop step, for all three kernel splits (`native_check.py`).
- **Custom ops:** the ops' Verilog is bit-exact with the golden functions (`check_ops.py`).
- **Mappings:** every mapping in `cgra/mappings.yaml` maps, and every GRU kernel's testbench passes.
- **Regeneration:** a regenerated `mapping.csv` and the DFGs match the committed ones, ignoring mapping time (`map.py --check`).
- **Analytical model:** `eval/analytical_model.py` runs, and `analytical.json` reproduces (final audit).
- **Placement:** `results/step3/placement.*` is what the mappings give (`cgra/placement.py --check`; added after Step 6).

### Deviations from the spec
Recorded in `docs/RSSM_team_plan.md` §10 where approved (changes 9 and 10); the rest are proposed in the Step 3 PR:
- **Generic architecture (change 9):** HyCUBE, unmodified, at 4×4 and 8×8, plus ADRES where it maps (GEMV on the 4×4).
- **Local storage (proposed):** CGRA-ME has no on-array memory primitive: memory ports are its only storage interface. The closest expressible form of "local storage for h_k and W_k" is more memory bandwidth next to the compute: memory ports on both sides of every row (eight on the 4×4, against HyCUBE's four).
- **Kernel split (proposed):** the spec's example split is `gru_mac` + `gru_gate`. The whole gate maps on neither kind of array, so the generic arrays run five micro-kernels (11 runs per block) and the specialized array runs `gru_mac`, `gru_gate_r` and `gru_gate_h` (`attempts.md`). All splits are bit-exact natively.
- **Testbench definition (proposed, extends change 4):**
  - don't-care configuration bits are 0;
  - RAM writes are accepted only while the array is enabled;
  - the simulated array's configuration cells output 0 while it is in reset (see How it works).

  The generic kernels (GEMV, FIR, ATAX) have no functional testbench: CGRA-ME's bundled DFGs come without a memory image, and the spec asks for testbenches "where supported".
- **Mappers (proposed):** `mapping.csv` lists ClusteredMapper rows only. The ILP mappers ran with the Gurobi WLS license and are reported in `attempts_ilp.md`. ILPHeuristicMapper maps `gru_mac1` and the generic kernels, but its outcome is not reproducible with the same options: an exploratory rerun of `gru_mac1` on HyCUBE 4×4 failed. Listing it would make the regeneration check of `make verify-step3` flaky. The spec asks for one row per kernel × architecture × mapper.
- **Clustering:** the `gru` jobs run ClusteredMapper with `cluster=false`, because TMPack does not support heterogeneous PEs.
- **CGRA-ME patch:** three additions beside Step 0's ASHR fix:
  - a fix for a use-after-free in `distributeConstants` (it crashed on the larger DFGs). It is a tool bug fix and applies to both arrays, like change 6;
  - the `act16` and `rsat16` opcodes (used only by `gru`);
  - the `gru` generator's registration.

---

## Step 4: RTL integration

### What and why
Step 4 wraps CGRA-ME's own generated array of each architecture in `gru_block`, the hardware interface of spec §3.4:
- a host port onto a scratchpad;
- `start`/`busy`/`done`;
- h updated in place.

A controller loads each kernel's configuration through CGRA-ME's scan chain and runs the array's kernel schedule from Step 3. The datapath is entirely CGRA-ME's array; the wrapper only adds memory and sequencing. Step 5 runs the full regression and measures cycles and area on this RTL.

### Files added
| Path | Purpose |
| --- | --- |
| `rtl/gru_block.sv` | Top module (§3.4): host port, scratchpad, configuration loader and run controller |
| `rtl/gru_scratchpad.sv` | The kernels' memory map behind every array memory port, plus the host port with the §3.4 word map |
| `rtl/gen_rtl.py` | Writes `rtl/generated/<arch>/` from the listed mappings; `--check` regenerates and compares |
| `rtl/generated/<arch>/` | Per array: `cgrame.v` (CGRA-ME's array, unmodified), `gru_array.sv` (port wrapper), `gru_cgra_cfg_pkg.sv` (bitstreams, run table), `manifest.json` |
| `cgra/schedule.py` | Expands a schedule into runs: kernel, IO-pin inputs, drain-marker address |
| `rtl/check_shared_array.py` | Every scheduled kernel's Step 3 testbench on the shared array → `results/step4/shared_array.{json,md}` |
| `rtl/lint.py`, `rtl/lint.vlt` | `verilator --lint-only -Wall` per array, with the waivers for CGRA-ME's generated code → `results/step4/lint.{json,md}` |
| `tb/gru_block/` | cocotb smoke test of `gru_block` → `results/step4/smoke.{json,md}` |

### How it works
**One array per architecture.** CGRA-ME generates an array for a number of contexts (the II), and its bitstream holds II contexts per configuration cell. An array's kernels have different IIs (HyCUBE 4×4: 1 to 5). But CGRA-ME's context counters wrap at a `ContextsUsed` configuration cell, so an array generated with more contexts runs a smaller-II mapping unchanged. `rtl/gen_rtl.py` therefore does the following per array:
- **Contexts:** takes CGRA-ME's Verilog at CONTEXTS = the schedule's largest II (HyCUBE 4×4: 5, HyCUBE 8×8: 2, gru 4×4: 3).
- **Bitstreams:** maps every scheduled kernel with its listed Step 3 job and re-packs its bitstream to that array's scan chain, cell by cell. The mapping's II contexts are kept, the unused contexts are zero, and `ContextsUsed` = II − 1 is added (II 1 bitstreams have no such cell).
- **Run table:** writes, per run, the kernel, its IO-pin input values (the micro-kernels' base addresses, from `cgra/schedule.py` and the mapping's pin assignment), its drain-marker address and its tail.
- **Drain-tail check:** a kernel's dummy iteration and drain tail store outside its outputs; at II 1 the tail runs past the end of its scratch slot into the next. `cgra/schedule.py` `check_drain_tails` walks two block steps of the schedule and fails if any run reads such a byte before a real output has rewritten it, or if h holds one when the host reads it.

`rtl/check_shared_array.py` runs every kernel's Step 3 testbench on the shared array with its re-packed bitstream. Each still passes, with the same cycle count.

**Scratchpad** (`rtl/gru_scratchpad.sv`): the byte-addressed memory map of the Step 3 kernels.
- **Access widths:** CGRA-ME's memory ports carry no access width, so the running-sum region holds 32-bit words and every other region sign-extended 16-bit values, as in the Step 3 testbench RAM. The storage is 16-bit words over every region and its pads.
- **Ports:** each array memory port reads every cycle (data the next cycle) and writes only while the array runs (change 14).
- **Host port:** translates a §3.4 word address into the kernels' byte address of the same value. Host writes are ignored while `busy` is high; reads return the current contents. Addresses past the map read 0 and are not written.

**Controller** (`rtl/gru_block.sv`), for each run of the table:
1. **Load:** unless the run's kernel is already the configuration in the array, its bitstream is shifted into CGRA-ME's scan chain, one bit per cycle on a glitch-free gated `Config_Clock`, while the array is held in reset. CGRA-ME's configuration interface is used as generated (Step 3 review).
2. **Run:** the run's IO-pin inputs are driven and the array is released. CGRA-ME has no trip count, so the kernel runs on into its padded iteration space. Its first store to the drain-marker address marks the first padded iteration.
3. **Tail:** 8·II + 64 more cycles let the last real iteration's stores land, as validated in the Step 3 testbench.
4. **Stop:** the array is held in reset for a cycle, which clears its registers and context counters but keeps the configuration. Then the next run starts, or `done` pulses.

A configuration persists across steps, so a step whose first kernel is the one loaded last skips that load. In every schedule here the first and last kernels differ.

**Simulation and lint:**
- **Simulation:** the array is simulated from a copy of `cgrame.v` whose configuration cells output 0 during reset (change 14).
- **Lint:** `rtl/lint.vlt` waives seven rules in CGRA-ME's generated `cgrame.v` only, each justified in the file (template ports and parameters, an unused register's initializer, multi-module files, unnamed generate blocks, the crossbars' structural loops). Our own files are lint-clean apart from three inline waivers, listed in `rtl/lint.vlt`: two array outputs no mapping uses (`gru_block.sv`) and the unused parameters of the two constants packages.
- **`act16` fix:** lint found an implicit 16→32-bit extension in the `act16` unit's Verilog (`cgra/ops/gen_ops.py`). It is now explicit; the result is unchanged (`results/step3/ops_check.md`).

### Results
**Shared array** (`results/step4/shared_array.md`): all 13 scheduled kernels pass their Step 3 testbench on the shared array, bit-exact, with the same kernel cycles as on their own-II arrays.

| Array | Contexts | Scan-chain bits per load | Kernels (II) |
| --- | --- | --- | --- |
| HyCUBE 4×4 | 5 | 5483 | `gru_mac1` (1), `gru_pre` (2), `gru_act` (5), `gru_rc` (2), `gru_blend` (3) |
| HyCUBE 8×8 | 2 | 8577 | `gru_mac1` (1), `gru_pre` (1), `gru_act` (2), `gru_rc` (1), `gru_blend` (2) |
| gru 4×4 | 3 | 3494 | `gru_mac` (2), `gru_gate_r_x` (3), `gru_gate_h_x` (2) |

**Lint** (`results/step4/lint.md`): 0 warnings on every array with the waivers of `rtl/lint.vlt`. All warnings it waives are in CGRA-ME's generated `cgrame.v`.

**Smoke test** (`results/step4/smoke.md`): `gru_block` is bit-exact on every array (`vectors/size1m/directed/0_random_walk.npz`, block 0, one step, 64 h words, 0 mismatches). Cycles from `start` to `done`, including the configuration loads (Step 5 measures and compares them with the analytical model):

| Array | Cycles per block step |
| --- | --- |
| HyCUBE 4×4 | 48235 |
| HyCUBE 8×8 | 65791 |
| gru 4×4 | 19413 |

**Host protocol** (`results/step4/protocol.md`, `tb/gru_block/test_protocol.py`, on `0_random_walk.npz`, block 0): every check passes on every array. A second `start` and host writes to h and W while `busy` is high are ignored, and that step is bit-exact in the regression's cycle count. `done` is a one-cycle pulse. A reset during the first configuration load returns to idle without touching h, and a fresh `start` then completes the step bit-exact, again in the regression's cycle count. Addresses past the map read 0 and do not alias into it.

### Rerun from a fresh clone
```sh
make setup             # once (see Step 0); after changing cgra/ops/ or the patch: make setup-cgrame
make verify-step4      # 732 s on a 16-core node (results/step4/runtime.json)
```
Expected output ends with `verify-step4: PASS`. `rtl/gen_rtl.py --check` re-maps every scheduled kernel; the slowest, `gru_gate_h_x` on gru 4×4, takes about 540 s (map time in `results/step3/mapping.md`). To regenerate `rtl/generated/` after changing a mapping: `scripts/hw.sh python3 rtl/gen_rtl.py`.

### Pass criteria (spec §6 Step 4)
`make verify-step4` passes when:
- **Generated files:** the generated parameter files are up to date, and `rtl/generated/` is what `rtl/gen_rtl.py` writes from the listed mappings (whose schedules pass the drain-tail check).
- **Lint:** `verilator --lint-only -Wall` is clean for every array, with only the waivers listed and justified in `rtl/lint.vlt`.
- **Shared array:** every scheduled kernel's Step 3 testbench passes on the shared array, with the same kernel cycles as in Step 3.
- **Smoke test:** bit-exact on every array (one directed vector, one step, block 0).
- **Host protocol:** every edge-case check of `tb/gru_block/test_protocol.py` passes on every array (added in the final audit).

### Deviations from the spec
The Step 3 review approvals are recorded in `docs/RSSM_team_plan.md` §10 (changes 11–14). Proposed in the Step 4 PR:
- **Arrays:** `gru_block` is built for all three arrays: HyCUBE 4×4 and 8×8 (the generic baseline has two sizes) and gru 4×4. The spec says "both arrays".
- **One array per architecture:** CGRA-ME's array is generated with CONTEXTS = the schedule's largest II, and smaller-II kernels run with `ContextsUsed` = II − 1. Every configuration load therefore shifts the whole chain: 5483 bits on HyCUBE 4×4, 8577 on HyCUBE 8×8 and 3494 on gru 4×4 (`results/step4/shared_array.md`). Step 3's analytical model first counted each kernel's own bitstream, for example 1097 bits for `gru_mac1` on HyCUBE 4×4 (`results/step3/mapping.csv`); since the Step 4 review it charges the whole chain.
- **Sequencing:** the spec's controller "sequences the MAC and gating phases over j". With CGRA-ME a kernel loops over its whole iteration space by itself. So the controller sequences kernel runs, and detects each run's end by its drain-marker store plus a fixed tail.
- **Scratchpad ports:** CGRA-ME's memory model lets every memory port reach the whole memory in every cycle. The scratchpad is therefore a behavioural multi-ported memory: 4 array ports plus the host on HyCUBE 4×4, and 8 plus the host on the other two.
- **Parameter B:** fixed by the generated configurations; any other value is an elaboration error.

---

## Step 5: Verification and evaluation

### What and why
Step 5 produces the report's results on the Step 4 RTL:
- **Verification:** a regression over every committed vector file;
- **Cycles:** cycle counts against the analytical model;
- **Synthesis:** standard-cell area and a timing bound;
- **Comparisons:** the comparisons the spec asks for.

The three arrays are HyCUBE 4×4 and 8×8 (generic) and gru 4×4 (specialized).

### Files added
| Path | Purpose |
| --- | --- |
| `tb/gru_block/run_regression.py`, `tb/gru_block/gru_block_tb.sv` | cocotb regression of `gru_block` on every array → `results/step5/regression.{json,md}` |
| `eval/cycles.py` | RTL cycles per block step against the analytical model, with a breakdown → `results/step5/cycles.{csv,md}` |
| `eval/synth.py` | Yosys + Nangate45 area and timing bound per array → `results/step5/synth.{json,md}` |
| `eval/plots.py` | `results/step5/{cycles,area,generic_kernels}.png` and `results/step5/summary.md` |
| `scripts/setup_pdk.sh` | The Nangate45 liberty (OpenROAD-flow-scripts, pinned commit, SHA256-checked), `make setup-pdk` |
| `rtl/gru_cfg_rom.sv` | The configuration memory, split out of `gru_block.sv` so the synthesis reports it as ROM |

### How it works
**Regression.**
- **Inputs:** every committed vector file (8 directed, 20 imagine, 10 observe) on every array, block 0. `golden/npz2hex.py` writes the hex files, with expected h from the closed-loop golden model.
- **Protocol:** each file runs as one rollout. The host loads the tanh table, W, b and h0 once, then per step writes x, pulses `start`, waits for `done` and compares all 64 h words. h is never rewritten (§3.4).
- **Speed:** the clock is generated in the simulator (`gru_block_tb.sv`, Verilator `--timing`), so cocotb only wakes for host transfers and `done`.

**Cycles.** The RTL's start-to-done count of every regression step is compared with the analytical model. As approved in the Step 4 review, the model now charges every configuration load the shared array's whole scan chain. The difference is broken down into configuration loads, kernel runs and the controller's per-run overhead.

**Synthesis** (`eval/synth.py`):
- **Tools:** Yosys 0.33 with ABC and the Nangate45 typical-corner library.
- **What is synthesized:** CGRA-ME's array (each PE, memory port and IO type kept as a module and timed whole) and the controller. The scratchpad (SRAM) and the configuration memory (ROM) are reported by size, not synthesized (Step 4 review).
- **Area:** standard cells only, with no wiring, placement or clock tree.
- **Timing:** ABC's longest path inside one module. This is a lower bound on the clock period, because HyCUBE-style routing can pass through several PEs' crossbars in one cycle.
- **Power:** not measured; no power flow is installed (Step 5 decision).

To be readable by Yosys 0.33, the RTL keeps to the SystemVerilog subset it reads: flat vectors, no `import`, no `return`, untyped string parameters. Verilator lint, the Step 4 checks and the regression all pass on the same files.

### Results
**Regression** (`results/step5/regression.md`, block 0): bit-exact on every array. 38 vector files, 332 block-steps and 21,248 h words per array, 0 mismatches. Each array's start-to-done count is the same in every step: HyCUBE 4×4 48235, HyCUBE 8×8 65791, gru 4×4 19413 cycles. All 8 blocks (`results/step5/regression_8blocks_{gru4,hycube4,hycube8}.md`): 304 file-block runs, 2,656 block-steps and 169,984 h words per array, 0 mismatches on every array.

**Cycles** (`results/step5/cycles.md`), per block step:

| Array | RTL: start to done | Model: kernel + config | RTL / model | RTL with host transfers | Full step (8 block runs) | 15-step rollout |
| --- | --- | --- | --- | --- | --- | --- |
| HyCUBE 4×4 | 48235 | 14170 + 32898 = 47068 | 1.025 | 48363 | 386904 | 5803560 |
| HyCUBE 8×8 | 65791 | 13260 + 51462 = 64722 | 1.016 | 65919 | 527352 | 7910280 |
| gru 4×4 | 19413 | 8645 + 10482 = 19127 | 1.015 | 19541 | 156328 | 2344920 |

The RTL's cycles are accounted for exactly (residual 0): configuration loads (loads × chain bits), plus each run's Step 3 testbench cycles, plus a per-run overhead of II + the drain tail + one stop cycle. The model omits the pipeline fill and the drain tails, so it underestimates the RTL by 1.5–2.5%. Its configuration term takes the chain length from the RTL's own manifest, so the agreement tests the kernel part of the model, not the configuration part. A full step is 8 block runs, one per array instance (spec §3.4), so its columns are 8 × the block step with host transfers; one instance running the 8 blocks in turn would also reload each block's W, b and h, which is not counted. Configuration loads take 68.2% (HyCUBE 4×4) and 78.2% (HyCUBE 8×8) of the generic arrays' block step, and 54.0% of gru's (`cycles.md`, `cycles.png`).

**Synthesis** (`results/step5/synth.md`, Nangate45, standard cells only):

| Array | Array (um²) | Controller (um²) | Slowest module path (ps) | Scratchpad (SRAM) | Configuration memory (ROM) |
| --- | --- | --- | --- | --- | --- |
| HyCUBE 4×4 | 170162 | 750 | 2311 (PE) | 43136 B, 5 ports | 27415 bits |
| HyCUBE 8×8 | 578626 | 845 | 1715 (PE) | 43136 B, 9 ports | 42885 bits |
| gru 4×4 | 186245 | 650 | 3535 (MAC PE) | 43136 B, 9 ports | 10482 bits |

**Comparisons** (`results/step5/summary.md`; plots `cycles.png`, `area.png`, `generic_kernels.png`):
- **GRU step, gru 4×4 vs HyCUBE 4×4:** 2.47× fewer cycles per block step (with host transfers) for 186,895 against 170,912 µm² of logic. Area × cycles is 0.44 of HyCUBE 4×4's.
- **Cycle time:** the fused multiply-add lengthens gru's slowest PE path from 2311 to 3535 ps. At those bounds, area × time is 0.68 of HyCUBE 4×4's, so gru still wins, by less than its cycle count suggests.
- **HyCUBE 8×8:** 579,471 µm² of logic, and 0.73× the 4×4's speed per block step. Its larger bitstreams cost more configuration cycles than its lower IIs save.
- **Generic kernels:** GEMV, FIR and ATAX run at II 1 on HyCUBE 8×8 and gru 4×4. On HyCUBE 4×4 FIR needs II 2. gru's extra memory ports and PEs do not cost the generic kernels any II.
- **Reference platforms** (different platform, float32, `results/step2/baseline.md`): the Xeon takes 9.57 µs per block step at batch 1, and the H100 37.8 µs (0.045 µs per sample at batch 1,024). One CGRA array at its timing bound needs at least 69.1 µs (gru 4×4) or 111.8 µs (HyCUBE 4×4). It runs one block step at a time with configuration reloads; its advantage would have to come from area and energy, and energy is not measured.
- **Power and energy:** not measured.

### Rerun from a fresh clone
```sh
make setup             # once (see Step 0); includes make setup-pdk (the Nangate45 liberty, needs network once)
make verify-step5      # 310 s on a 16-core node (results/step5/runtime.json)
```
Expected output ends with `verify-step5: PASS`. It re-runs the block-0 regression, the cycle counts and the synthesis, and checks that `regression.json`, `cycles.csv` and `synth.json` are byte-identical to the committed ones. It then regenerates the plots. The 8-block regression (`results/step5/regression_8blocks_<arch>.md`) runs per array:
```sh
scripts/hw.sh python3 tb/gru_block/run_regression.py --arch gru4 --blocks 0 1 2 3 4 5 6 7 --out regression_8blocks_gru4
```

### Pass criteria (spec §6 Step 5)
`make verify-step5` passes when:
- **Regression:** passes on every array (block 0, every committed vector file).
- **Cycle counts:** `regression.json` and `cycles.csv` reproduce exactly.
- **Synthesis:** the areas (`synth.json`) reproduce, with the same tool versions (the `wmcgra-hw` image, the pinned liberty).
- **Plots:** regenerate.

### Deviations from the spec
- **Arrays:** all three are evaluated (the generic baseline has two sizes).
- **Synthesis scope (Step 4 review):** the array and the controller are synthesized. The scratchpad is reported as SRAM, and so is the configuration memory (`rtl/gru_cfg_rom.sv`): as logic, its constant-indexed read did not finish synthesizing on HyCUBE 4×4 within a 30-minute job.
- **Timing:** without a static timing analyzer, the timing figure is ABC's longest path inside one module, a lower bound on the clock period. Paths that cross several PEs in one cycle are not included.
- **Power:** not measured, as the spec allows when no power flow is available (Step 5 decision).
- **RTL style:** the Step 4 RTL was rewritten into the SystemVerilog subset Yosys 0.33 reads: flat vectors, no `import`, no `return`, untyped string parameters, and the configuration memory as its own module. The behavior is unchanged; the Step 4 checks and the regression pass on the rewritten files.

---

## Step 6: Write-up and one-command reproduction

### What and why
Step 6 makes the project checkable in one command and finishes this write-up: the overview, known limitations, future work and troubleshooting. `make reproduce-fast` re-runs every step's verification from committed inputs. `make verify-step6` checks that it passes in a fresh clone, and that every result number here cites the `results/` file it comes from.

### Files added
| Path | Purpose |
| --- | --- |
| `scripts/reproduce.sh` | `--fast`: setup check, then `make verify-step0` … `verify-step5` and `verify-step7` (since Step 7); `--full`: retrain and regenerate everything, then `--fast` (asks first; `--dry-run` prints the plan) |
| `scripts/reproduce_report.py` | `--fast`'s per-step exit codes and wall times → `results/step6/reproduce_fast.{json,md}` |
| `scripts/verify_fresh_clone.sh` | `make reproduce-fast` in a fresh clone of the current commit |
| `scripts/check_writeup.py` | Every result number in this file cites a `results/` file |
| `scripts/make_slides.py`, `scripts/make_checkin_slides.py`, `scripts/make_writeup_concise.py` | Added after Step 6: `docs/checkin_slides.html` (a 9-slide check-in deck), `docs/slides.html` (a slide deck) and `docs/WRITEUP_CONCISE.md` (this write-up, briefly), generated from `results/`; `make slides`, `make writeup-concise`, `make summaries-check` |
| `results/step2/vector_set.{json,md}`, `results/step1/numerics.md` (new section) | Results that were quoted here but not yet written to `results/`: the vector set's sizes (`workload/manifest.py check`) and the `tanh_fx` monotonicity dips (`golden/numerics.py`) |

### How it works
- **`make reproduce-fast`** (`scripts/reproduce.sh --fast`): checks that `make setup` has run (the venv, the DreamerV3 submodule, CGRA-ME's source, the hardware image, CGRA-ME's build and the liberty). It then runs `make verify-step0` … `verify-step5` in order, and since Step 7 also `verify-step7`, and stops at the first failure. `verify-step4` reuses the mappings `verify-step3` has just regenerated and checked, instead of re-mapping the same kernels (`rtl/gen_rtl.py --check --reuse-work`).
- **`make reproduce-full`** (`--full`):
  1. retrains DreamerV3 (`workload/train.sh`, 1.1M env steps);
  2. regenerates the parameters, vectors and Step 2 results (`workload/generate_step2.sh`);
  3. re-runs every Step 3–5 generator, including the mapping attempts and the 8-block regression;
  4. runs `--fast`.

  It asks before starting, because it takes hours, and the new files replace the committed ones (the numbers in this write-up then no longer apply).
- **`make verify-step6`:** runs `make summaries-check` (the slides and the concise write-up are what the committed results produce), then `scripts/verify_fresh_clone.sh`, then `scripts/check_writeup.py`. The fresh clone is of the current commit. It shares this checkout's setup artifacts, takes DreamerV3 from the local submodule (no network), and runs `make reproduce-fast`.
- **The number check:** it covers the parts of this file that report results: the Overview, every Results and Rerun section, Findings while verifying, and Known limitations. There, each paragraph, bullet or table with a number must cite a file under `results/` (a table or list may be cited by the paragraph that introduces it). Anywhere in the file, every cited file must exist, and a bare file name must name exactly one file under `results/`. The other sections hold design parameters and spec targets, sourced from `params/gru_params.yaml` and the spec. Step, section and change references, array sizes, versions and names with digits are not counted as numbers.

### Findings while verifying
Running `make reproduce-fast` in a fresh clone failed at first in `verify-step0`. The CGRA-ME smoke test's ILPMapper rows had always been skipped (no Gurobi license until Step 3); now they ran and the II 2 one failed (both pass now, `results/step0/cgrame_smoke.md`). Investigating it turned up two bugs, now fixed:
- **Smoke harness RAM:** `tb/cgrame_smoke/smoke_top.sv` accepted memory writes while the bitstream shifted in, the bug Step 3 found and fixed in its own testbench (change 14). The stray writes zeroed address 0, which hid half of the fill transient: while the pipeline fills, both loads also read the address registers' reset value (address 0), so the first output holds products of word 0 as well as iteration 0 counted twice. Step 0 had reported only the latter. The RAM now accepts writes only while the array runs, and the smoke test decomposes the first output (`results/step0/cgrame_smoke.md`).
- **CGRA-ME's ILPMapper:**
  - **Symptom:** at II 2 the `mac` mapping computed Σ a[k]·b[k−1]. A cycle trace showed the index reaching b's address arithmetic two cycles late.
  - **Cause:** the mapping's route for it read a register-file output in a cycle where, in CGRA-ME's own model, that output holds the previous iteration's value. The route was disconnected from its source. ILPMapper's default formulation leaves out the constraints that forbid such routes (topological ordering, edge usage). Its topological-order mode adds them but drops multiplexer exclusivity, which yields mappings the bitstream generator rejects.
  - **Fix:** `cgra/cgra-me.patch` now keeps multiplexer exclusivity in topological-order mode. ILPMapper runs in that mode (`tb/cgrame_smoke/run_smoke.py`, `cgra/mappings.yaml`), and both smoke rows pass. The Step 3 ILP attempts were re-run with it (`results/step3/attempts_ilp.md`). ClusteredMapper, which every listed mapping uses, is unaffected.

**Final audit.** Every step's code was then read against the spec and its edge cases tested. No committed result was wrong, and the fixes below change no fixed-point, RTL, cycle or area result: `make verify-step5` still finds `results/step5/regression.json`, `cycles.csv` and `synth.json` byte-identical.
- **Accumulator range (Steps 1, 3):** the generic kernels' 32-bit rounding add wraps in the top 2⁻¹² of the Q7.24 range, and the golden model, exact in int64, never checked the 32-bit range. Vectors beyond the range the hardware computes exactly are now refused (Step 3, How it works). The real data peaks at 20.28 of 128 (`results/step2/range_summary.md`).
- **Range summary (Step 2):** it measured the partial sums on the dumped float x only. It now also measures them on the closed-loop x that drives the RTL, and labels the pre-activation row as the float dump's, with the checkpoint bias (`results/step2/range_summary.md`).
- **Directed vectors (Step 2):** their float reference fields predated change 8's fixed-order float reference (within the 1e-5 reproduction tolerance), and `workload/generate_step2.sh` never regenerated them. It does now, and they were regenerated. Their x, W, b and h are unchanged, so every fixed-point and RTL result stands (`results/step2/accuracy.md`, `vectors/MANIFEST.md`).
- **Drain tails (Step 4):** at II 1 a drain tail runs into the next scratch slot. The schedules were safe only because a later run rewrites that slot first; `rtl/gen_rtl.py` now checks it (Step 4, How it works).
- **Host protocol (Step 4):** the edge cases of §3.4 are now tested on every array (`results/step4/protocol.md`, in `make verify-step4`). The RTL's comment said all host accesses were ignored while busy; only writes are.
- **Full step (Steps 3, 5):** the write-up and `cycles.md` described the 8 block runs of a step as one array running them in turn, against spec §3.4's one instance per block. Only the labels change (`results/step5/cycles.md`).
- **`cgra/map.py` (Step 3):** the MRRG cache could race between parallel workers and was never invalidated (it is now per run and written atomically); `--only` wrote DFGs into `results/` and `--check --only` compared nothing; a mapping whose Verilog or bitstream generation failed counted as a success.
- **Scripts:** `scripts/hw.sh` and `scripts/reproduce.sh` expanded empty arrays under `set -u`, which fails in macOS's bash 3.2; `scripts/setup_pdk.sh` needed GNU `sha256sum`; the Step 0 smoke test could leave Icarus's `vvp` running after a timeout; the Step 0 IR probe's pass condition ignored its own unsupported-op flag; `workload/baseline_timing.py` tried CUDA whenever `nvidia-smi` found a GPU, even without JAX's CUDA plugin.
- **Checks tightened:** `make verify-step3` checks that `analytical.json` reproduces; the Step 2 ablation compares every step of its fixed-point anchor; the regression testbench checks its vector lengths; `gen_rtl.py` checks the schedule's inputs against the mapping's in both directions; the MAC kernels assert B = 64 at compile time; the number check now also covers this section and requires bare file names to be unique.
- **Documentation:** the fill transient (above); the inline lint waivers (Step 4); the files `gen_params.py` writes; the training trials' step count (`workload/trial_summary.py`); the toolchain versions the image pins (Known limitations).

### Results
**Fresh clone** (`results/step6/reproduce_fast.md`): `make reproduce-fast` passes in a fresh clone of commit `faf59b0` (Step 7, after the final audit, the team summaries and the placement check), and every verify target exits 0 in 1707 s:

| Target | Wall time (s) |
| --- | --- |
| `verify-step0` | 409 |
| `verify-step1` | 5 |
| `verify-step2` | 11 |
| `verify-step3` (with the placement check) | 593 |
| `verify-step4` (reusing Step 3's mappings; with the host-protocol test) | 184 |
| `verify-step5` | 310 |
| `verify-step7` (Step 7's mapped rows and composition) | 195 |

`make verify-step6` takes 1714 s in all (`results/step6/runtime.json`), including the summaries check.

**Number check** (`scripts/check_writeup.py`, run by `make verify-step6`): every result block cites a `results/` file, every cited file exists, and every bare file name names one file under `results/`.

### Rerun from a fresh clone
```sh
make setup             # once (see Step 0)
make reproduce-fast    # the setup check, then verify-step0 ... verify-step5, verify-step7
make verify-step6      # the number check, then reproduce-fast in a fresh clone of this commit
```
Expected output ends with `reproduce --fast: PASS`, and for `verify-step6` with `verify-step6: PASS`. Per-step wall times are in `results/step6/reproduce_fast.md`. `scripts/reproduce.sh --full --dry-run` prints the full regeneration plan without running it.

### Pass criteria (spec §6 Step 6)
`make verify-step6` passes when:
- **Fresh clone:** `make reproduce-fast` passes end to end in a fresh clone of the commit.
- **Number check:** every result number in this write-up links to a file in `results/` (`scripts/check_writeup.py`).
- **Summaries:** `docs/slides.html` and `docs/WRITEUP_CONCISE.md` are what the committed results produce (`make summaries-check`; added after Step 6).

### Deviations from the spec
- **Scope of the number check:** it covers the result-reporting parts of this file (see How it works), not design parameters or spec targets in the other sections.
- **Clone source:** `verify-step6` clones the current commit rather than `Chris`, so a PR can be checked before it is merged. After the merge they are the same.
- **Shared mappings:** inside `reproduce-fast`, `verify-step4` reuses `verify-step3`'s freshly checked mappings. `make verify-step4` on its own still re-maps.

---

## Step 7: Theoretical exploration: dynhid0 on the same arrays

### What and why
Steps 0–6 accelerate one kernel, the GRU block step. Step 7 asks whether the design's arrays serve more than that kernel, without changing them. The test case is the sequence model's next kernel, `dynhid0`: the layer just before the GRU, which per block maps 256 inputs to 64 outputs and is then normalized (RMSNorm over all 8 blocks) and passed through SiLU (spec §2). Its output is the GRU's input x. It is the sequence model's largest layer.

Step 7 is an exploration, not a verified implementation (spec §6 Step 7, §10 change 15):
- **Measured:** each kernel's mapping on HyCUBE 4×4, HyCUBE 8×8 and gru 4×4, and its simulation on the RTL CGRA-ME generates for that mapping.
- **Composed:** the cycles of one block step, from those kernel runs.
- **Not done, by design:** a fixed-point golden model of the layer, real-data vectors, the reduction across the 8 blocks, and an RTL run through `gru_block`.

The kernels, job list and composition come from Jiyoon Han's `dynhid0-mapping` branch. They were moved into this layout with their behaviour unchanged.

### Files added
| Path | Purpose |
| --- | --- |
| `explore/dynhid0/kernels/wm_mac<U>.c`, `gen_mac.py` | Dense layer: U outputs per run share the input vector (U = 3 … 7; generated) |
| `explore/dynhid0/kernels/wm_pre.c` | Sums + bias → 16-bit pre-activations; the sum and the sum of squares on output pins |
| `explore/dynhid0/kernels/wm_normact.c` | Scale by the reciprocal RMS and the learned gain, then y · sigmoid(y) from a piecewise-linear table (SiLU) |
| `explore/dynhid0/kernels/wm_native.c`, `wm_kernel.h` | The same C compiled natively (the RTL tests' reference); reuses `cgra/kernels/gru_kernel.h` |
| `explore/dynhid0/jobs.yaml` | The kernels, the three arrays (Step 3's architecture options) and every mapping attempt |
| `explore/dynhid0/explore.py` | Runs the jobs through `cgra/map.py`'s flow → `results/step7/dynhid0_map.{csv,md}`, `results/step7/dfg/`; `--check` re-runs the mapped rows |
| `explore/dynhid0/run_tb.py`, `test_wm_kernel.py` | RTL test of one mapping (Verilator + cocotb) |
| `explore/dynhid0/compose.py` | The composed block step → `results/step7/dynhid0_step.{json,md}` |

### How it works
**Kernels.** They follow Step 3's rules for CGRA-ME's C flow (byte addresses, branch-free arithmetic, single-add recurrences), with two differences:
- Every base address is a kernel input (an IO pin), so one bitstream serves any layer of this shape.
- Reductions leave the loop on output pins instead of as running sums in memory, so a multiply-add costs one load per weight and no store. The dense kernel computes U outputs per run, sharing each input load.

On gru 4×4 the pre-activation and normalize kernels use the custom ops `rsat16` and `act16` (`_x` jobs).

**Mapping and RTL tests** (`explore/dynhid0/explore.py`):
- **Mapper:** Step 3's flow and ClusteredMapper (seed 10), on each array exactly as Step 4 generates it.
- **Failures are results:** a job that fails or times out is reported, not an error. A job with `ii: auto` tries each II upward from its resource bound until one maps.
- **RTL test:** every mapping is simulated on the RTL CGRA-ME generates for its II, on random operands, against the same C compiled natively. Memory regions and output pins are compared bit for bit, and the test measures the cycles until the result is complete.

**Composition** (`explore/dynhid0/compose.py`). One block step is:
- ⌈64 / U⌉ dense runs of 257 iterations;
- one pre-activation run;
- one normalize + SiLU run.

The array uses the passing mapping with the most multiply-adds per cycle, or the smallest II. Each part is charged as Step 5 counts the GRU step:
- **Runs:** II × iterations, plus the pipeline fill measured in the RTL test.
- **Controller:** main's per-run overhead.
- **Configuration:** three loads of the array's scan chain as built.

`compose.py` checks that its overhead formula reproduces Step 5's measured GRU-step overhead on all three arrays.

The reduction across blocks is left to the host: it would compute the reciprocal RMS from the 8 blocks' sums of squares, between the pre-activation and normalize runs.

### Results
**Mappings** (`results/step7/dynhid0_map.md`): every kernel maps on every array within the contexts the array was built with, and every mapping used passes its RTL test. One mapping maps but computes wrong results: `wm_pre` at II 1 on HyCUBE 8×8 fails its RTL test (both sums wrong), so II 2 is used. This is a second case, after Step 6's ILPMapper finding, where a successful mapping alone was not enough.

**Composed block step** (`results/step7/dynhid0_step.md`, with Step 5's GRU numbers from `results/step5/cycles.md` for comparison):

| | HyCUBE 4×4 | HyCUBE 8×8 | gru 4×4 |
| --- | --- | --- | --- |
| Dense kernel: outputs per iteration, II | 3, II 1 | 6, II 1 | 4, II 1 |
| Pre-activation, normalize + SiLU: II | 2, 4 | 2, 2 | 2, 3 |
| Block step, composed (cycles) | 24,508 | 29,928 | 16,417 |
| Configuration share | 67.1% | 86.0% | 63.8% |
| Speed vs HyCUBE 4×4 (GRU block step) | 1.00× (1.00×) | 0.82× (0.73×) | 1.49× (2.47×) |
| Area × time vs HyCUBE 4×4 (GRU block step) | 1.00 (1.00) | 3.07 (3.43) | 1.12 (0.68) |

What this shows (`results/step7/dynhid0_step.md`):
- **The arrays run more than the GRU.** The largest layer of the sequence model maps on all three arrays without changing them.
- **The specialized array's advantage shrinks.** `gru` still takes the fewest cycles, but its custom units fit this layer less well than the GRU's gates. At its longer clock period, its area × time is slightly worse than HyCUBE 4×4's.
- **Configuration still dominates.** It is 64–86% of the composed step, as for the GRU in Step 5.

### Rerun from a fresh clone
```sh
make verify-step7                                      # the mapped rows again + the composition
```
Expected output ends with `verify-step7: PASS`, after 194 s on a 16-core node (`results/step7/runtime.json`). It checks that the dense kernels are what `gen_mac.py` writes and that every DFG is unchanged. It re-maps every committed mapped row at its II, re-runs its RTL test, and compares each row with the committed CSV, map time aside. Finally it recomputes the composition. Failed and timed-out attempts are not re-run, because they depend on the time limit and the machine. `make reproduce-full` re-runs the whole sweep:
```sh
scripts/hw.sh python3 explore/dynhid0/explore.py       # every job; rewrites results/step7/dynhid0_map.*
$WMCGRA_VENV/bin/python explore/dynhid0/compose.py     # rewrites results/step7/dynhid0_step.*
```

### Pass criteria (spec §6 Step 7)
- [x] The generated dense kernels are current.
- [x] Every committed mapped row maps again with the same result and the same RTL-test outcome.
- [x] The composed block step reproduces from the mappings and Step 5's results.

### What Step 7 does not show
- **Correctness of the layer:** the RTL tests compare the mapped array with the C, not the C with DreamerV3. There is no fixed-point specification of this layer, and the normalize kernel's gate table is its own, not Step 1's tanh table.
- **The step in hardware:** `gru_block`'s controller drives IO pins but does not sample them. Running these kernels in sequence would need a controller that stores the dense runs' output pins in the scratchpad, plus a host round trip for the reciprocal RMS.
- **Shared array:** each mapping is simulated on the array generated for its own II. Step 4's check that a bitstream runs on the shared array with more contexts (`rtl/check_shared_array.py`) is not repeated here.

## Known limitations
- **Configuration dominates** (`results/step5/cycles.md`): CGRA-ME's configuration is a 1-bit scan chain, reloaded at every kernel change, and the array is held idle while it shifts. That is 68.2% of a block step on HyCUBE 4×4, 78.2% on HyCUBE 8×8 and 54.0% on gru 4×4.
- **One block per array, no batching** (`results/step5/summary.md`): an array instance holds one block's weights and runs one block step at a time. A full step is 8 such runs, one per instance (spec §3.4), and the full-step figures are 8 × the block step. The CGRA cannot use the batch parallelism that makes the H100 fast at batch 1,024.
- **Memories are idealized** (`results/step5/synth.md`): the scratchpad gives every memory port the whole memory every cycle (5 or 9 ports on 43,136 bytes), and neither it nor the configuration memory is synthesized. The areas are standard cells only, with no wiring, placement, clock tree or SRAM.
- **Timing is a bound** (`results/step5/synth.md`): the clock figure is ABC's slowest path inside one module. HyCUBE-style routing can chain several PEs' crossbars in one cycle, so the real period is longer. Power and energy are not measured.
- **Mapping quality** (`results/step3/attempts.md`, `attempts_ilp.md`): ClusteredMapper is not resource-aware and only schedules single-op recurrences. The kernels are written around that (running sums, splits, dummy iterations), and each II is the smallest that mapped, not a proven minimum. ILPHeuristicMapper's results are not reproducible run to run, and the ILP mappers time out on the larger kernels. ILPMapper's default formulation can produce wrong mappings (routes detached from their source); it runs in its topological-order mode with this project's patch (Step 6).
- **Simulation rules** (spec §10 change 14): the simulated array holds its configuration at 0 during reset. Otherwise the zero-delay simulation of intermediate scan-chain states does not converge. Hardware needs no such rule, but the equivalence is argued, not shown.
- **Accumulator headroom on the generic arrays** (`results/step2/range_summary.md`): their kernels round the accumulator with a 32-bit add, exact up to 2⁻¹² below the spec's bound of 128; vectors beyond it are refused when their hex files are written. The real data peaks at 20.28.
- **Kernel testbench coverage** (`results/step3/mapping.md`, `results/step5/regression.md`): Step 3's per-kernel testbench uses one memory image, on which nothing saturates. The saturating paths of the mapped kernels are checked by Step 5's directed vectors, through the whole block on every array.
- **Generic kernels:** GEMV, FIR and ATAX are mapped (`results/step3/mapping.md`) but not simulated, because CGRA-ME's bundled DFGs carry no memory image.
- **size12m is analytical** (`results/step3/analytical.md`): only the 64-wide preset is mapped and simulated. At size12m the projection is bound by weight streaming at 1 word per cycle.
- **Accuracy target** (`results/step2/accuracy_ablation.md`): the closed-loop target was relaxed to the median rollout (spec §10 change 8), because a few chaotic rollouts amplify any quantization error over 15 steps. The fixed-point formats are unchanged.
- **Toolchain pinning** (`results/step0/env.txt`): the `wmcgra-hw` image pins its Ubuntu base image by digest, Gurobi and the Python packages (CGRA-ME is v2.0.1 with `cgra/cgra-me.patch`), but installs clang, Verilator, Icarus and Yosys from Ubuntu's archive without pinning their package versions. A later rebuild may pick up Ubuntu's package updates; the versions used are recorded in `env.txt`.
- **Portability** (`results/step0/env.txt`): the committed Step 3–5 results were generated on Linux x86_64. CGRA-ME's mapper can choose differently on arm64 (Step 0's smoke mapping did), so on a Mac the regeneration checks of `verify-step3` … `verify-step5` may report differences (see Troubleshooting).

## Future work
- **Cheaper configuration** (the largest cost above):
  - a wider configuration port, loading several chain bits per cycle;
  - double-buffered or resident configurations, so the next kernel's bitstream shifts in while the current one runs;
  - CGRA-ME's own multi-context cells used across kernels as well as within one II.

  The schedules would also favour fewer kernel changes: the specialized array's three kernels already need half the generic split's loads.
- **Batching blocks:** running each kernel over all 8 blocks before switching would amortize each configuration load 8 times, at the cost of 8 blocks' weights in the scratchpad.
- **Physical design:** place-and-route of the arrays, with real SRAM macros for the scratchpad and the configuration memory, would give the clock period and the energy that this evaluation lacks.
- **size12m:** mapping and simulating the 256-wide preset, with weights streamed from off-array memory.

## Troubleshooting
**macOS (Apple Silicon):**
- **Docker:** the hardware tools run in Docker; with Homebrew, `brew install uv colima docker docker-buildx`. colima must mount your home directory writable and have enough memory for the CGRA-ME build: `colima start --vm-type vz --arch aarch64 --cpu 6 --memory 8 --disk 60 --mount ~:w` (Step 0). `scripts/hw.sh` fails if the repo is outside the mounted path.
- **Image architecture:** the image is linux/arm64 on a Mac (the host's native architecture). After a Docker or colima reset, `make setup-hw` rebuilds it; the tag is a hash of `docker/`.
- **No GPU:** set `WMCGRA_CUDA=0` (the default on macOS). DreamerV3 and the baselines then run on the CPU; `workload/baseline_timing.py` reports the CPU only. Retraining (`make reproduce-full`) on a CPU takes far longer than on the H100 the committed run used.
- **EGL:** DreamerV3 needs `MUJOCO_GL=disable`, which `workload/run_dreamer.py` sets, because macOS has no EGL.
- **Regeneration checks:** `make verify-step3`, `verify-step4` and `verify-step5` compare regenerated mappings, RTL, cycles and areas with the committed x86_64 results. On arm64, CGRA-ME may map differently and the image's Yosys build may differ, so these checks can report differences without anything being wrong. Regenerate there with the commands in each step's Rerun section, and compare like with like.

**Linux without Docker (HPC clusters):**
- **Environment:** set `WMCGRA_SCRATCH` to a large writable directory and, if Singularity/Apptainer is an environment module, `WMCGRA_CONTAINER_MODULE`, then `source scripts/cluster_env.sh` (README).
- **Runtime stub:** some clusters ship a `singularity` stub that only prints how to load the module; set `WMCGRA_CONTAINER_MODULE` then.
- **Image build:** it needs rootless podman with a single UID mapping (no `/etc/subuid` is required). `scripts/setup_hw.sh` builds a Docker archive and converts it to a SIF.
- **SLURM:** run heavy targets (setup, `verify-step3` … `verify-step6`, training) on a compute node, with `--output` on a shared file system. A login node's `/tmp` is not visible from compute nodes.
- **Gurobi:** the ILP mappers need a Gurobi license file (a WLS license needs network); without one their rows are skipped, and no verify target needs them.
