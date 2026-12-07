# RSSM GRU Step on CGRA: Kernel Spec and Implementation Plan

Spec version: 2026-11-02. Adapted from the team's shared plan doc for implementation by Claude Code.
`prompt.md` defines the process (plan mode, permissions, one PR per step). This file defines **what** to build and **how each step is verified**.
Approved changes since the original version are listed in §10 (Change log).

**Goal:** accelerate one forward step of the block-GRU inside DreamerV3's RSSM sequence model on a CGRA. Compare a generic CGRA against a workload-specialized one, and verify the RTL bit for bit against a golden model driven by real DreamerV3 data.

Contents: 1 Background · 2 The kernel · 3 Frozen decisions · 4 Platform · 5 Repo layout and conventions · 6 Steps · 7 Risks · 8 Schedule · 9 Sources · 10 Change log

---

## 1. Background

DreamerV3's world model (the RSSM) keeps a deterministic recurrent state **h** (`deter` numbers, split into 8 blocks) and a stochastic state **z** (categorical variables). Each world-model step has three parts:

1. **Sequence model:** h_t = f(h_{t-1}, z_{t-1}, a_{t-1}). Runs on every step. **Our kernel lives here.**
2. **Encoder (posterior):** z_t from h_t and the real observation. Used only when an observation exists.
3. **Dynamics predictor (prior):** z_t from h_t alone. Used during imagination.

The sequence model ends in a GRU: a candidate value c, a reset gate r, and an update gate u, with h_new = u·c + (1 - u)·h_old. DreamerV3's GRU is **block-diagonal** (block k's gate layer reads only block k), uses **one fused matrix-vector product** for all three gates (reset applied after the multiply), and biases the update gate with σ(u - 1).

**Why forward inference.** The step runs on every acting step and every step of the 15-step imagination rollouts used to train the actor and critic. Those rollouts are forward-only (the actor uses REINFORCE and imagination stop-gradients the state). During a rollout the weights are fixed and stay resident, and h is loop-carried, so it can stay on-chip. The inner loop is a small dataflow graph that modulo-schedules cleanly. Training (backprop through time, optimizer updates, large batches) is out of scope.

## 2. The kernel

The kernel is the `dyngru` block matrix-vector product plus the GRU gating, for **one block k and one step**.

- Source: [danijar/dreamerv3 @ e01491f](https://github.com/danijar/dreamerv3/blob/e01491fad6434b2245a3b8ca201dd7faedcc458c/dreamerv3/rssm.py#L135-L159), `dreamerv3/rssm.py`, `RSSM._core`, lines 152–158.
- The multiply runs in `embodied/jax/nets.py`, `class BlockLinear` (line 254). It is a single einsum, `'...ki,kio->...ko'`, over a kernel of shape `(blocks, in/blocks, out/blocks)`, with a flat bias.

```
g   = x_k · W_k + b_k                  (x_k: 1×B, W_k: B×3B)
r   = σ(g[0:B])
c   = tanh(r ⊙ g[B:2B])
u   = σ(g[2B:3B] - 1)
h_k ← u ⊙ c + (1 - u) ⊙ h_k
```

B = `deter` / 8, the block size.

| Operand | Shape | Where it comes from in the code |
| --- | --- | --- |
| x_k (input) | B | Output of `dynhid0` → RMSNorm → SiLU (lines 150–151), elements [kB, (k+1)B) |
| W_k (weights) | B × 3B | `dyngru` kernel[k]: columns 0:B reset, B:2B candidate, 2B:3B update |
| b_k (bias) | 3B | `dyngru` bias, elements [k·3B, (k+1)·3B) |
| h_k (state in and out) | B | `deter`, elements [kB, (k+1)B); the output feeds back as the next step's input |

The gates are **interleaved per block**: block k's reset, candidate and update values sit together in one contiguous 3B chunk. Slice checkpoint weights accordingly.

Float reference (the fixed-point version follows §3.1):

```c
// One block, one step. W is B x 3B; row i = input element, column = output.
for (int j = 0; j < B; j++) {
  float r = b[j], c = b[B + j], u = b[2*B + j] - 1.0f;  // -1 folded into bias
  for (int i = 0; i < B; i++) {          // inner MAC loop
    r += x[i] * W[i][j];
    c += x[i] * W[i][B + j];
    u += x[i] * W[i][2*B + j];
  }
  r = sigmoid(r);
  c = tanhf(r * c);
  u = sigmoid(u);
  h[j] = u * c + (1.0f - u) * h[j];      // h is read only here, so in-place is safe
}
```

| Preset (`configs.yaml`) | `deter` | B | Weights per block | 16-bit storage per block | MACs per block step |
| --- | --- | --- | --- | --- | --- |
| `size1m` (**primary target**) | 512 | 64 | 12,288 | 24 KB | 12,288 |
| `size12m` (scaling point, analytical only) | 2,048 | 256 | 196,608 | 384 KB | 196,608 |

**Where the kernel sits in one sequence-model step:**

```
HOST (float32: NumPy/JAX)                                   CGRA (our kernel, block k)
h_{t-1} (all 8 blocks), z_{t-1}, a_{t-1}
  └─ dynin0/1/2: Linear + RMSNorm + SiLU   (mixes all 8 blocks)
  └─ concat x0,x1,x2, copy to 8 blocks, append each block's own h slice  (4B per block)
  └─ dynhid0: block Linear + RMSNorm (over all 8 blocks) + SiLU ──x_k──▶ dyngru: x_k·W_k + b_k  (W_k resident)
                                                                         gating: σ, tanh, blend   (h_k kept on-chip)
  ◀──────────────────────────────── new h_k (joins the full h for the next step) ──────────────────┘
```

**Outside the kernel** (host, float32): `dynin0/1/2`, `dynhid0` and its RMSNorm (a cross-block reduction), the dynamics predictor, categorical sampling, and the encoder. Moving `dynhid0` onto the array is a stretch goal only. Step 7 explores how its kernels would map, without a golden model or RTL integration (change 15).

**Code facts that matter for a faithful port** (verify against the pinned commit):

- RMSNorm (`Norm`, impl `rms`): x · rsqrt(mean(x²) + 1e-4) · scale, computed in float32; there is no shift term for `rms`.
- `_core` normalizes the action first: a / max(1, |a|) elementwise.
- `configs.yaml` sets the RSSM `act: silu` and `norm: rms`.
- The default compute dtype is **bfloat16** (`jax.compute_dtype`). Generate all vectors with `--jax.compute_dtype float32`.
- `--configs dmc_proprio` already selects `size1m` and `dmc_walker_walk` with proprioceptive inputs only.
- Imagination starts from every replayed posterior state (batch 16 × length 64 = 1,024 trajectories) and runs `imag_length: 15` steps (`agent.py` lines 190–193).

---

## 3. Frozen decisions

Decided 2026-11-02. Change a decision only when its trigger fires, with data and the user's approval, and update this file in the same PR.

### 3.1 Numerics

| Quantity | Format (signed) | Range | Why, and when to revisit |
| --- | --- | --- | --- |
| State h_k | Q0.15, 16-bit | [-1, 1) | h blends a tanh output with the old h, starting from 0, so it never leaves (-1, 1). |
| Input x_k | Q4.11, 16-bit | [-16, 16) | Revisit if the range summary shows magnitudes of 16 or more. |
| Weights W_k, bias b_k | Q2.13, 16-bit | [-4, 4) | The -1 is folded into the update bias **before** quantizing. Revisit if any value reaches 4 in magnitude. |
| Accumulator | Q7.24, 32-bit | [-128, 128) | x·W already has 24 fractional bits: plain 16×16→32 multiply and 32-bit add, no per-product shift. The bias enters shifted left by 11. Revisit if a partial sum reaches 128. |
| Gate pre-activations | Q4.11, 16-bit | [-16, 16) | Requantized from the accumulator (shift right 13) before the activations. |
| r, c, u | Q0.15, 16-bit | [-1, 1) | Outputs of sigmoid and tanh. |

- **Rounding:** round to nearest (add half an LSB, then arithmetic shift right) at every narrowing, and saturate on overflow. No truncation anywhere.
- **tanh:** piecewise linear over [0, 8) in **128 segments of width 1/16**, odd symmetry for negative inputs, saturating to ±(1 - 2⁻¹⁵) at 8 and above.
  - Table (256 words, Q0.15): `base[i] = round(tanh(i/16)·2¹⁵)` and `slope[i] = round((tanh((i+1)/16) - tanh(i/16))·16·2¹⁵)`, both clamped to 32767.
  - Evaluation in Q4.11: a = |x| (computed in at least 17 bits, because x = -16 overflows 16 bits); i = a >> 7; off = a & 0x7F. If i ≥ 128 the output is 32767, otherwise base[i] + round((slope[i]·off) >> 11). Then saturate and restore the sign.
  - Checked over every 16-bit input, the maximum error is **3.9 × 10⁻⁴**.
- **sigmoid:** sigmoid(v) = 0.5·tanh(v/2) + 0.5, reusing the tanh unit. In integers: t = round(v >> 1), y = tanh(t), s = sat(round(y >> 1) + 16384). The maximum error is **3.0 × 10⁻⁴** over every 16-bit input.
- **r ⊙ c:** r (Q0.15) × c_pre (Q4.11), rounded right shift by 15 → Q4.11, then tanh.
- **Blend:** compute **h_new = h + u·(c - h)**: one multiply instead of two. (c - h) needs 17 bits; keep it in a 32-bit intermediate. The golden model, C kernel and RTL must all use this exact form.
- **Accuracy targets** (fixed vs float32, measured in Step 2): max error in h at most **2⁻⁹** (about 0.002) after one step. For 15-step closed-loop rollouts (§3.2), a rollout's error is its max error in h over its 15 steps; the **median over rollouts** must be at most **2⁻⁶** (about 0.016), and **every rollout** at most **2⁻⁵** (about 0.031) (change 8). If missed, first try 256 tanh segments of width 1/32, then Q1.14 weights if every weight is below 2 in magnitude.

### 3.2 Closed-loop rollouts *(added for implementation)*

The host part of each step depends on the previous h, so multi-step fixed-point results must be generated in a closed loop:

1. Start from the dumped float start state: h⁽fx⁾₀ = Q0.15(h_in[0]) for all 8 blocks.
2. For t = 1..T: x_t = `host_f32`(dequant(h⁽fx⁾_{t-1}), stoch[t], action[t]) for all 8 blocks. The stochastic state and action are **teacher-forced** from the float dump, so the comparison is deterministic.
3. Compute x⁽q⁾_t = Q4.11(x_t) and h⁽fx⁾_t = `kernel_fx`(x⁽q⁾_t, h⁽fx⁾_{t-1}, W, b) per block.
4. The accuracy report compares dequant(h⁽fx⁾_t) with the dumped float h_out[t].
5. `x.hex` stores x⁽q⁾_t and `h_expect.hex` stores h⁽fx⁾_t. The RTL replays these without needing the host model, and a 15-step test still exercises the on-chip feedback of h.

`host_f32` is a float32 NumPy port of `_core` lines 136–151 with a fixed operation order, so it is deterministic on one machine. Its matrix products accumulate over the input index in a fixed order instead of through BLAS, whose result depends on the thread count (change 8).

### 3.3 Vector files

Step 2 dumps float32 `.npz` files to `vectors/<preset>/<source>/<seed>_<id>.npz`, where source is `imagine`, `observe` or `directed`.

| Array | Shape | Contents |
| --- | --- | --- |
| `x` | [T, 8, B] | `dynhid0` output after RMSNorm and SiLU |
| `h_in` | [T, 8, B] | h before the step |
| `h_out` | [T, 8, B] | h after the step |
| `pre` | [T, 8, 3B] | Gate pre-activations |
| `W` | [8, B, 3B] | `BlockLinear` kernel layout: [block][input i][output j], with j = reset, candidate, update |
| `b` | [8, 3B] | As stored in the checkpoint, **without** the -1 |
| `stoch` | [T, stoch·classes] | z_{t-1} as passed to `_core` (flattened one-hot) *(added)* |
| `action` | [T, A] | a_{t-1} as passed to `_core`, before its normalization *(added)* |

- T is 15 for `imagine` and 1 for `observe`. `directed` files may have T = 1 or a short synthetic sequence; they carry their own crafted W, b, x and h, and need no host model.
- Each file also records `preset`, `commit`, `task`, `seed` and `checkpoint_sha256`.
- `params/size1m_core_params.npz` *(added)* holds every `_core` parameter from the checkpoint (dynin0/1/2, dynhid0, dyngru, and the norm scales) for `host_f32`.
- **Range summary:** with the first dump, Step 2 publishes the largest magnitude of x, W, b (with the -1 folded) and the accumulator partial sums. This confirms the formats or fires their triggers.
- **Hex:** `golden/npz2hex.py` writes, per test and block, `W.hex`, `b.hex`, `x.hex`, `h0.hex` and `h_expect.hex`, plus one shared `tanh_table.hex`. Each line is one 16-bit two's-complement word as 4 hex digits, in address-map order, loadable with `$readmemh`.
- **Expected RTL outputs come from the fixed-point golden model** (closed loop, §3.2), not from the float dump. The float dump is only for the accuracy targets.

### 3.4 Kernel hardware interface

One array instance runs one block. A full sequence-model step is 8 block runs of identical cost, so the RTL measures block 0 and reports per-step numbers as 8 times that.

- **Top module:** `gru_block`, with `clk`, a synchronous active-high `rst`, and parameter `B` (64 for `size1m`).
- **Host port:** word-addressed 16-bit words on `host_addr`, `host_wdata`, `host_we` and `host_rdata`. Read data is valid one cycle after the address.
- **Control:** `start` is a one-cycle pulse, accepted only while `busy` is low. `busy` stays high until `done`, a one-cycle pulse after every h word is written. The host does not touch the buffers while `busy` is high.

| Region | Base address | Words | Range at B = 64 |
| --- | --- | --- | --- |
| W_k, row-major: address = i·3B + j | 0 | 3B² | 0x0000–0x2FFF |
| b_k (update bias already includes the -1) | 3B² | 3B | 0x3000–0x30BF |
| x_k | 3B² + 3B | B | 0x30C0–0x30FF |
| h_k | 3B² + 4B | B | 0x3100–0x313F |
| tanh table (128 bases, then 128 slopes) | 3B² + 5B | 256 | 0x3140–0x323F |

At B = 64 the total is 12,864 words, about 25 KB.

- **Rollout protocol:** load the tanh table, W_k, b_k and h0 once. Then, for each step, write x_t, pulse `start`, wait for `done`, and read h. The kernel updates h in place and the host never rewrites it mid-rollout.
- **One source of truth:** B, the address map and the Q formats live in `params/gru_params.yaml`. `params/gen_params.py` generates `golden/params.py` and `rtl/gru_params_pkg.sv`. A check fails if the generated files are stale.

---

## 4. Platform: Linux GPU server; also macOS arm64

Since change 7 (§10) the committed results come from a Linux x86_64 SLURM cluster node (2× Xeon Platinum 8468, H100 GPUs; one node at a time). Steps 0–1 were first done on an Apple M5 Mac, which stays supported. Reproduction instructions are machine-agnostic (change 10): any Linux machine with Docker, or with Singularity/Apptainer and rootless podman, and an NVIDIA GPU for training; on SLURM, with the reader's own account and partition.

The project must also run on Linux machines (change 2, §10). It is split into two layers:

- **Host** (macOS arm64 or Linux, native): Python 3.11 venv with DreamerV3/JAX, the golden model, workload scripts and baselines.
- **Hardware container** `wmcgra-hw` (Docker; linux/arm64 on the Mac, the host's native architecture on Linux): CGRA-ME and its LLVM 14 C-to-DFG flow, Verilator, Icarus, Yosys, cocotb and Gurobi. `scripts/hw.sh` runs commands in it; `docker/Dockerfile` pins the versions.

- Native arm64 for everything on the Mac by default (the container is linux/arm64). Homebrew lives in `/opt/homebrew`.
- Python 3.11 in a project virtualenv `.venv/` (via `uv` or Homebrew `python@3.11`), with pinned versions.
- **DreamerV3:** its `requirements.txt` pins `jax[cuda12]==0.4.33` and NVIDIA packages. On macOS, install CPU JAX instead (a jax/jaxlib version with macOS arm64 wheels that works with the pinned commit; start with 0.4.33). Also install `dm_control` and `mujoco` for DMC. ALE, autorom, minerl and DMLab are not needed. Run with `--jax.platform cpu`.
- **Compute dtype:** vectors are generated in float32 (`--jax.compute_dtype float32`). For training, use whichever of bfloat16 or float32 is faster on this CPU, based on a short trial.
- **GPU baseline:** NVIDIA H100 through JAX CUDA, and the server CPU through JAX, labelled as such (change 7). DreamerV3 trains on the H100 (`--jax.platform cuda`, `requirements-cuda.lock`); vectors are still generated in float32 on the CPU.
- **Hardware container without Docker** (as on the cluster used for the results): rootless podman builds the image from the same `docker/Dockerfile`, and Singularity/Apptainer runs it (`WMCGRA_HW_RUNNER=singularity`, `scripts/cluster_env.sh`).
- **HDL tools:** Verilator, Yosys, Icarus Verilog, LLVM 14 and CMake in the `wmcgra-hw` container; cocotb from pip inside it.
- **CGRA-ME 2.0.1** is at `../cgra-me-release-v2.0.1` next to the repo by default (`$CGRA_ME_ROOT`, read-only). `scripts/setup_cgrame.sh` copies it into `$WMCGRA_ARTIFACTS/cgra-me-<arch>`, applies `cgra/cgra-me.patch`, and builds it inside the container.
- Ask before installing anything (see `prompt.md`).

## 5. Repository layout and conventions

Suggested layout; adapt if there is a good reason and say why in the PR.

```
world-model-cgra/
├── Makefile            # setup, verify-step0 … verify-step6, reproduce-fast, reproduce-full
├── README.md
├── docs/
│   ├── RSSM_team_plan.md   # this spec (copied in Step 0; keep in sync with approved changes)
│   └── WRITEUP.md          # one section per step, grown by each PR
├── docker/             # Dockerfile for the wmcgra-hw hardware-toolchain image
├── scripts/            # env.sh, hw.sh, check_env.sh, setup_python.sh, setup_docker.sh, setup_cgrame.sh, reproduce.sh
├── third_party/dreamerv3/  # git submodule pinned to e01491f; never edited
├── params/             # gru_params.yaml, gen_params.py, size1m_core_params.npz
├── golden/             # float_ref.py, host.py, fixed.py, tanh_table.py, npz2hex.py, tests/
├── workload/           # train.sh, export_params.py, dump_vectors.py, range_summary.py,
│                       # accuracy_report.py, baseline_timing.py
├── vectors/size1m/{imagine,observe,directed}/  + vectors/MANIFEST.md (sha256, counts, seeds)
├── cgra/               # kernels/ (CGRA-ME userbench C), archs/ (C++ generators),
│                       # cgra-me.patch, map.py
├── rtl/                # generated/<arch>/ (CGRA-ME Verilog), gru_block.sv, gru_params_pkg.sv
├── tb/                 # cocotb tests
├── eval/               # synth/, generic_kernels/, analytical_model.py, plots.py
└── results/step0 … step6/  # machine-written outputs referenced by WRITEUP.md and PRs
```

- **Not in git:** `.venv/`, the DreamerV3 logdir and checkpoints, and CGRA-ME builds. Keep them under `$WMCGRA_ARTIFACTS` (default `~/world-model-cgra-artifacts`) and record their SHA256 in `vectors/MANIFEST.md`.
- **In git:** the curated vector set (at most 25 MB in total), `params/size1m_core_params.npz`, generated hex files, and all results. Later steps must verify without the checkpoint.
- **Independence:** `make verify-stepN` passes from a fresh clone of `Chris` after `make setup`, using only committed inputs and CGRA-ME at `$CGRA_ME_ROOT`. No verify target retrains DreamerV3. A running Docker engine is required (on Lighthouse: Singularity and podman, change 7).
- **Determinism:** fixed seeds everywhere, including the simulated-annealing mappers.

---

## 6. Steps

Each step is one PR into `Chris` and has its own `make verify-stepN`.

| Step | Name | Builds on | Team-doc equivalent |
| --- | --- | --- | --- |
| 0 | Environment, scaffolding, toolchain proof | none | (new) |
| 1 | Golden model and numerics | 0 | Step 1 |
| 2 | Workload, vectors, accuracy report, baselines | 0, 1 | Step 2 |
| 3 | CGRA kernels and mapping (CGRA-ME) | 0–2 | Step 3, mapping half |
| 4 | RTL integration | 0–3 | Step 3, RTL half |
| 5 | Verification and evaluation | 0–4 | Step 4 |
| 6 | Write-up and one-command reproduction | 0–5 | (new) |
| 7 | Theoretical exploration: `dynhid0` on the same arrays (change 15) | 3, 5 | (new) |

### Step 0: Environment, scaffolding, toolchain proof

**Goal:** prove that every tool the project needs runs on this Mac before writing project code.

- Install missing tools (with permission): host tools (git, gh, uv, a Docker engine — colima on the Mac), Python 3.11 with the project dependencies (macOS/Linux-compatible DreamerV3 dependencies, dm_control, mujoco, numpy, pyyaml, pytest, matplotlib, torch for MPS), and the `wmcgra-hw` image (LLVM 14, Verilator, Yosys, Icarus, cocotb, Gurobi).
- `scripts/check_env.sh`: prints every tool's version and architecture (all arm64) and exits non-zero if anything is missing.
- Add DreamerV3 as a submodule pinned to `e01491fad6434b2245a3b8ca201dd7faedcc458c`.
- Build CGRA-ME with `scripts/setup_cgrame.sh`, which records the exact steps. Map one bundled benchmark onto a built-in architecture with `--gen-testbench`, and run the generated testbench if a simulator is available.
- Write `results/step0/cgrame_capabilities.md`. It covers: the available mappers and whether any need Gurobi; the FuncUnit opcodes (MUL, ADD, SUB, shifts, compare, select, load/store); how loop-carried values, nested loops and memory accesses are handled; how II relates to multi-context; how to add an op or a PE; what Verilog is emitted; how configuration is loaded; and which simulator runs the testbench. These findings drive Steps 3–4.
- Scaffolding: the layout above, `.gitignore`, the Makefile with all verify targets (stubs allowed for later steps), `docs/RSSM_team_plan.md`, and a `docs/WRITEUP.md` skeleton with the Step 0 section.

**Verify, `make verify-step0` passes when:**

- `check_env.sh` passes.
- JAX imports and lists a CPU device.
- A DreamerV3 smoke run exits 0 in under 10 minutes: `--configs dmc_proprio debug --jax.platform cpu --jax.compute_dtype float32` with a small `--run.steps`.
- The CGRA-ME example maps successfully, and its testbench passes if supported. CGRA-ME's `--gen-testbench` emits only a bitstream configurator, so the check is a cocotb harness that loads the generated bitstream through it and checks the array's output bit for bit (change 4, §10).

**PR title:** `Step 0: Environment, scaffolding, toolchain proof`

### Step 1: Golden model and numerics

**Goal:** a bit-accurate reference for everything downstream.

- `params/gru_params.yaml` and `params/gen_params.py`, generating `golden/params.py` and `rtl/gru_params_pkg.sv`.
- `golden/float_ref.py`: `gru_block_step(x, h, W, b)` in float32, exactly lines 152–158.
- `golden/host.py`: `host_f32`, a float32 NumPy port of lines 136–151, plus `core_step(h, z, a, params)` covering all 8 blocks.
- `golden/fixed.py`: the integer model of §3.1, using NumPy int64 with explicit rounding and saturation, including tanh and sigmoid. It also runs closed-loop rollouts (§3.2).
- `golden/tanh_table.py`: generates the table and `tanh_table.hex`.
- `golden/npz2hex.py`: the hex writer of §3.3.

**Verify, `make verify-step1` passes when:**

- `float_ref` plus `host.core_step` match the real `RSSM._core` from the pinned DreamerV3 within 1e-5 max absolute difference. The test uses `size1m` shapes, random init, float32 compute and random inputs, and checks all 8 blocks. Instantiate the module through ninjax.
- An exhaustive sweep of all 65,536 Q4.11 inputs shows tanh max error ≤ 4.0e-4 and sigmoid max error ≤ 3.1e-4.
- Unit tests pass for: rounding (including ties), saturation, the x = -16 absolute-value case, h staying in Q0.15, and the blend form.
- On synthetic inputs at realistic scales, fixed vs float one-step error is ≤ 2⁻⁹ (a smoke check; the real check is in Step 2).
- `npz2hex` round-trips a synthetic `.npz` to the same integers in address-map order.
- The generated parameter files are up to date.

**PR title:** `Step 1: Golden model and numerics`

### Step 2: Workload, vectors, accuracy report, baselines

**Goal:** real DreamerV3 data and the evidence that our numerics are good enough.

- `workload/train.sh`: train `--configs dmc_proprio` on the H100 (`size1m`, walker-walk; CPU also supported) with a capped `--run.steps`. Estimate the time from a short trial and ask before any run over 30 minutes. Save the eval-return curve to `results/step2/`.
- `workload/export_params.py`: checkpoint → `params/size1m_core_params.npz`, recording the checkpoint SHA256.
- `workload/dump_vectors.py`: loads the checkpoint with float32 compute and dumps per §3.3:
  - 15-step imagination rollouts from replayed posterior starts, using the trained policy;
  - acting steps from `observe`;
  - synthesized directed cases: saturated pre-activations, update gate near 0 and near 1, all-zero h, extreme representable values, and x = -16.
  
  Use wrappers or monkeypatching only; never edit `third_party/`. Commit a curated subset of at most 25 MB, with `vectors/MANIFEST.md`.
- `workload/range_summary.py` → `results/step2/range_summary.{json,md}`. If any format trigger fires, stop and report.
- `workload/accuracy_report.py` → `results/step2/accuracy.{json,md}`, covering:
  - (a) float golden reproduces the dumped `pre` and `h_out`, and `host_f32` reproduces the dumped `x`, all within 1e-5;
  - (b) fixed vs float one-step and 15-step closed-loop errors against the §3.1 targets.
- `workload/baseline_timing.py` → `results/step2/baseline.{json,md}`: µs per block step and per full `_core` step on the server CPU (JAX jit, float32) and the H100 GPU (JAX jit, CUDA, float32), at batch 1 and batch 1,024 (change 7). Report the median of at least 100 runs after warm-up.

**Verify, `make verify-step2` passes when** (committed vectors only, no training):

- The manifest hashes match.
- Check (a) passes.
- The range summary is within all triggers.
- The accuracy targets are met.
- The baseline script runs. Its numbers are reported, not asserted.

**PR title:** `Step 2: Workload, vectors, accuracy report, baselines`

### Step 3: CGRA kernels and mapping (CGRA-ME)

**Goal:** the kernel mapped onto a generic and a specialized CGRA, with metrics.

- **Fixed-point C kernel** in CGRA-ME's userbench format, following §3.1 exactly. Split it into loops CGRA-ME can map (based on the Step 0 findings), for example `gru_mac` (inner MAC loop, three 32-bit accumulators) and `gru_gate` (per-output epilogue: requantize, sigmoid/tanh via table loads, blend). Document the restructuring.
- **Native check:** `cgra/kernels/native_test.c` compiles the same C with clang and runs it on the committed vectors. It must match the golden fixed-point model bit for bit on every directed case and every closed-loop step.
- **Generic architecture:** a built-in CGRA-ME architecture, unmodified, at one or two sizes (4×4 and 8×8 suggested).
- **Specialized architecture:** a C++ generator in `cgra/archs/`, applied to CGRA-ME by `scripts/setup_cgrame.sh` through a tracked patch. It makes the proposal's workload-driven changes:
  - a fused PE for the dominant op chain (a three-accumulator MAC, or multiply-add);
  - activation support (a tanh table near the gating FUs, or a custom op);
  - local storage for h_k and W_k;
  - a reconfigurable interconnect, kept.
  
  If CGRA-ME cannot express one of these, propose the closest expressible alternative in the PR and get approval.
- **`cgra/map.py`** → `results/step3/mapping.csv`, one row per kernel × architecture × mapper: success, II/contexts, FU utilization, routing utilization, mapping time, and the CGRA-ME testbench result.
- **Generic-kernel set** on both architectures, using CGRA-ME's bundled benchmarks closest to GEMV, ATAX and FIR (or small ports), into the same CSV.
- **`eval/analytical_model.py`** → `results/step3/analytical.md`: cycles per block step (II × trip counts), ×8 per full step, per 15-step rollout, plus a `size12m` projection that includes the weight-streaming bandwidth.

**Verify, `make verify-step3` passes when:**

- The native C is bit-exact.
- Every listed mapping succeeds.
- CGRA-ME's generated testbenches pass, where supported.
- A regenerated `mapping.csv` matches the committed one, ignoring mapping time.

**PR title:** `Step 3: CGRA kernels and mapping`

### Step 4: RTL integration

**Goal:** a `gru_block` module per architecture that implements §3.4.

- Verilog for both arrays and the configurations of both kernels, generated by CGRA-ME into `rtl/generated/<arch>/`.
- `rtl/gru_block.sv`:
  - the host port, with scratchpads at the address map;
  - a control FSM that loads configurations however CGRA-ME requires (e.g. a scan chain), sequences the MAC and gating phases over j, and drives start/busy/done;
  - h updated in place.
- Parameters come from `rtl/gru_params_pkg.sv`.
- If wrapping CGRA-ME's array this way is infeasible, stop and propose an alternative. Do not write a substitute datapath: a hand-written datapath would not be a CGRA result.

**Verify, `make verify-step4` passes when:**

- `verilator --lint-only -Wall` is clean for both arrays, with any waivers listed and justified.
- A cocotb smoke test (one directed vector, one step, block 0) is bit-exact on both arrays.

**PR title:** `Step 4: RTL integration`

### Step 5: Verification and evaluation

**Goal:** the results for the report.

- **cocotb regression** in `tb/`: every directed case and every committed closed-loop rollout (block 0; all 8 blocks if runtime allows), 15 steps without rewriting h, bit-exact against `h_expect.hex`, on both arrays.
- **Cycle counts:** kernel-only (start to done) and per step including the host transfers of x in and h out (2B words at 1 word/cycle) → `results/step5/cycles.csv`, compared with the Step 3 analytical model.
- **Synthesis:** Yosys with an open standard-cell library (e.g. Nangate45 or sky130; ask before downloading) → area per array, and a timing estimate if available. Measure power only if a flow that runs on Apple Silicon works (e.g. OpenSTA with VCD from Verilator); otherwise report "not measured".
- **Comparisons:**
  - generic vs specialized on the GRU kernel and on the generic kernels (cycles, utilization, area, and energy if available);
  - the server CPU and H100 GPU reference from Step 2, clearly labelled as a different platform.
- **`eval/plots.py`** → `results/step5/*.png`, plus `results/step5/summary.md`.

**Verify, `make verify-step5` passes when:**

- The regression passes on both arrays.
- The cycle counts reproduce exactly.
- The synthesis area reproduces with the same tool versions.
- The plots regenerate.

**PR title:** `Step 5: Verification and evaluation`

### Step 6: Write-up and one-command reproduction

- Finish `docs/WRITEUP.md` with:
  - an overview;
  - a section per step (purpose, files, how it works, results citing `results/` files, rerun commands with expected runtime and output, pass criteria, deviations);
  - known limitations;
  - macOS troubleshooting.
- Add the reproduction script: `scripts/reproduce.sh --fast` (setup check, then `verify-step0` … `verify-step5` from committed inputs; since change 15 also `verify-step7`) and `--full` (also retrains and regenerates the vectors; long, so it asks first).

**Verify, `make verify-step6` passes when:**

- In a fresh clone of `Chris`, `make reproduce-fast` passes end to end.
- Every number in `WRITEUP.md` links to a file in `results/`.

**PR title:** `Step 6: Write-up and one-command reproduction`

### Step 7: Theoretical exploration: `dynhid0` on the same arrays *(added, change 15)*

**Goal:** show that the design is not limited to the GRU. Map the sequence model's next kernel, one block of `dynhid0` (256 inputs → 64 outputs, then RMSNorm and SiLU; §2), on the three arrays exactly as Step 4 generates them, and estimate one block step.

- Kernels in the C that CGRA-ME maps (`explore/dynhid0/kernels/`): a dense kernel with U outputs per run, a pre-activation kernel that also returns the sums RMSNorm needs, and a normalize + SiLU kernel.
- Every job of `explore/dynhid0/jobs.yaml` is mapped with ClusteredMapper; a failed or timed-out job is a reported result. Every mapping is simulated on the RTL CGRA-ME generates for it, against the same C compiled natively, on random operands.
- The block step's cycles are composed from those runs in Step 5's accounting.
- Out of scope, by design: a fixed-point golden model of the layer, real-data vectors, the cross-block reduction, and an RTL run through `gru_block`. The frozen decisions of §3 do not apply to it.

**Verify, `make verify-step7` passes when:**

- `explore/dynhid0/kernels/wm_mac*.c` are what `gen_mac.py` writes.
- Every committed mapped row maps again at its II, and its RTL test gives the committed result (map time ignored).
- The composed block step reproduces `results/step7/dynhid0_step.{json,md}` from the mappings and the Step 5 results.

**PR title:** `Step 7: Theoretical exploration: dynhid0 on the same arrays`

---

## 7. Risks and how we handle them

| Risk | Handling | Step |
| --- | --- | --- |
| CGRA-ME may not build natively on macOS arm64 | Resolved: CGRA-ME builds in the `wmcgra-hw` Linux container (change 2). The recipe is `scripts/setup_cgrame.sh`. | 0 |
| ILP mappers may need Gurobi | Use AnnealMapper or ClusteredMapper unless ILP is required; ask before installing or licensing Gurobi. | 0, 3 |
| Formats wrong for real data | The range summary confirms the formats or fires their triggers. | 2 |
| Error grows over rollouts | The accuracy report checks the §3.1 targets; fallbacks are listed there. | 2 |
| CPU training too slow | Estimate from a short trial, cap `--run.steps`, ask before long runs. | 2 |
| Mapper lacks tanh, select or custom-op support | Generic array: table loads plus compare/select. Specialized array: a custom op or a table memory near the gating FUs. Propose an alternative if neither is possible. | 0, 3 |
| Weights fit on-chip only at `size1m` | RTL targets `size1m` with one block resident; `size12m` gets mapping plus an analytical model only. | 3, 4 |
| Integrating CGRA-ME's RTL (configuration loading) is hard | Study the generated RTL in Step 0; propose alternatives before substituting anything. | 0, 4 |
| Host round-trips hide the speedup | Report kernel-only and per-step-with-transfers numbers separately. | 5 |
| Power not measurable on macOS | Report area and cycles; measure power only if a working flow exists. | 5 |

## 8. Schedule context

Milestones from the project proposal: architecture design by about Oct 30; **RTL implementation and evaluation by about Nov 20**; comparison and final report by about Dec 4. Steps 0–2 should land well before Nov 20.

## 9. Sources

- DreamerV3 reference: [`rssm.py` `RSSM._core`](https://github.com/danijar/dreamerv3/blob/e01491fad6434b2245a3b8ca201dd7faedcc458c/dreamerv3/rssm.py#L135-L159), [`nets.py` `BlockLinear`](https://github.com/danijar/dreamerv3/blob/e01491fad6434b2245a3b8ca201dd7faedcc458c/embodied/jax/nets.py#L254), [`configs.yaml`](https://github.com/danijar/dreamerv3/blob/e01491fad6434b2245a3b8ca201dd7faedcc458c/dreamerv3/configs.yaml), [`agent.py`](https://github.com/danijar/dreamerv3/blob/e01491fad6434b2245a3b8ca201dd7faedcc458c/dreamerv3/agent.py)
- DreamerV3 paper: [Mastering Diverse Domains through World Models](https://arxiv.org/abs/2301.04104)
- CGRA-ME documentation: [Getting started](https://cgra-me.ece.utoronto.ca/docs), [User's guide](https://cgra-me.ece.utoronto.ca/docs/userguide/), [Mappers](https://cgra-me.ece.utoronto.ca/docs/features/mapping-support/), [Release notes](https://cgra-me.ece.utoronto.ca/docs/releasenotes/)

## 10. Change log

Changes approved by the user, with the PR that applied them.

| # | Date | Change | Why | PR |
| --- | --- | --- | --- | --- |
| 1 | 2026-11-02 | The repo lives in `.../EECS573/Project/world-model-cgra`; `CGRA_ME_ROOT` defaults to `../cgra-me-release-v2.0.1` (next to the repo). CGRA-ME is never modified in place: it is copied into `$WMCGRA_ARTIFACTS` and patched there. | `/world-model-cgra` and `/cgra-me-release-v2.0.1` don't exist on this machine. | Step 0 |
| 2 | 2026-11-02 | The hardware toolchain (CGRA-ME, LLVM 14, Verilator, Yosys, Icarus, cocotb, Gurobi) runs in the `wmcgra-hw` Docker image instead of Homebrew; DreamerV3 and the golden model stay native. | The project must also run on Linux; CGRA-ME doesn't run natively on macOS without source patches. | Step 0 |
| 3 | 2026-11-02 | CGRA-ME usage per the v2.0.1 source (the docs differ): kernels include `benchmarks/rules.mk`; the loop tag is `//DFGLoop: <tag>`; there is no AnnealMapper (ClusteredMapper needs no ILP solver; ILPMapper/ILPHeuristicMapper and the default composite mapper need Gurobi). `cgra/cgra-me.patch` fixes CGRA-ME's ASHR Verilog (`a >>> b` on unsigned ports is a logical shift; now `$signed(a) >>> b`) and its Gurobi library lookup. | Findings in `results/step0/cgrame_capabilities.md`. | Step 0 |
| 4 | 2026-11-02 | "The generated testbench passes" means: our cocotb harness loads CGRA-ME's generated bitstream through its generated `CGRA_configurator` and checks the array's outputs bit for bit. | `--gen-testbench` only emits the configurator; CGRA-ME's own harnesses are hand-written for ModelSim. | Step 0 |
| 5 | 2026-11-02 | ILPMapper rows (and other Gurobi-dependent checks) are verified only when a Gurobi Academic WLS license is mounted; otherwise they are skipped with a notice. | Gurobi WLS needs network access at run time, which verify targets may not use. Approved on PR #1. | Step 1 |
| 6 | 2026-11-02 | The ASHR fix in `cgra/cgra-me.patch` is a tool bug fix and applies to both arrays; the generic architecture's generator and PE stay unmodified. | Without it no right shift of a negative value is correct on any CGRA-ME array. Approved on PR #1. | Step 1 |
| 7 | 2026-11-02 | The project moves to the UMich ARC Lighthouse server (Linux x86_64; SLURM, one node at a time; 2× Xeon 8468, 8× H100). Lighthouse has no Docker: `scripts/hw.sh` gets a runner switch (docker \| singularity), and on Lighthouse rootless podman builds the image from the same `docker/Dockerfile` (one build-arg for apt's sandbox user) and Singularity runs it as a SIF. The venv, artifacts and caches live on scratch (`scripts/lighthouse_env.sh`). DreamerV3 trains on an H100 with upstream's `jax[cuda12]==0.4.33` (`requirements-cuda.lock`); vectors are still dumped in float32 on the CPU. The GPU baseline is the H100 through JAX CUDA, and the CPU baseline the server's Xeon through JAX; they replace the M5 CPU and MPS numbers, which are not kept. Steps 0–1 are re-verified on the server. | The user moved the project to the GPU server. Lighthouse has neither Docker nor `/etc/subuid` mappings, so Singularity's own `--fakeroot` builds fail. | Step 2 |
| 8 | 2026-11-03 | The 15-step closed-loop accuracy target (§3.1) becomes: median over rollouts of each rollout's max error ≤ 2⁻⁶, and every rollout ≤ 2⁻⁵ (was: max ≤ 2⁻⁶ over all rollouts). The §3.1 formats are unchanged. `golden/host.py` and `golden/float_ref.py` accumulate their float32 matrix products in a fixed order (§3.2). | On the real data the spec kernel met the one-step target and every range trigger, but 2 of 20 rollouts exceeded 2⁻⁶ in the worst case. Neither fallback helps: 256 tanh segments still exceeds it, and Q1.14 is ruled out because max \|W\| = 2.57. Quantizing only the weights already puts the worst rollout at the threshold; the worst case is dominated by chaotic amplification in a few rollouts (`results/step2/accuracy_ablation.md`). BLAS thread counts changed the closed-loop numbers on one machine, against §3.2. Approved by the user. | Step 2 |
| 9 | 2026-11-03 | The generic architecture is CGRA-ME's built-in HyCUBE (crossbar interconnect), unmodified, at 4×4 and 8×8; ADRES rows are listed where ADRES maps (GEMV on the 4×4). | ClusteredMapper maps the GRU kernels, which all store to memory, on HyCUBE; on ADRES it fails on them (`results/step3/attempts.md`). The user chose HyCUBE with ADRES where it maps. | Step 3 |
| 10 | 2026-11-03 | Reproduction instructions are machine-agnostic: `scripts/lighthouse_env.sh` → `scripts/cluster_env.sh` and `scripts/lighthouse_train.sbatch` → `scripts/train.sbatch`, with the scratch path, container module and SLURM account taken from the reader's environment; README and WRITEUP describe any Linux machine with Docker, or with Singularity/Apptainer, instead of the cluster the results were measured on. | Only the user has access to that cluster, so instructions naming it are of no use to other readers (user request). | Step 3 |
| 11 | 2026-11-03 | Specialized architecture, "local storage for h_k and W_k": memory ports on both sides of every row (eight on the 4×4 `gru` array, against HyCUBE's four), next to the MAC and activation columns. | CGRA-ME has no on-array memory primitive; memory ports are its only storage interface, so more port bandwidth next to the compute is the closest expressible form (approved in the Step 3 review). | Step 3 (PR #4) |
| 12 | 2026-11-03 | Kernel split per array: the generic arrays run the micro-kernels `gru_mac1` ×3, `gru_pre` ×3, `gru_act` ×3, `gru_rc`, `gru_blend`; the specialized array runs `gru_mac` (three accumulators), `gru_gate_r` and `gru_gate_h` with the custom ops (instead of the example `gru_mac` + `gru_gate`). | The whole gate maps on neither kind of array, and the 3-accumulator MAC not on HyCUBE 4×4 (`results/step3/attempts.md`); every split is bit-exact natively (approved in the Step 3 review). | Step 3 (PR #4) |
| 13 | 2026-11-03 | `results/step3/mapping.csv` lists ClusteredMapper rows only; the ILP mappers' results are reported in `results/step3/attempts_ilp.md`. | ILPHeuristicMapper's outcome is not reproducible run to run, and `make verify-step3` checks that the regenerated CSV matches (approved in the Step 3 review: keep the build stable). | Step 3 (PR #4) |
| 14 | 2026-11-03 | Kernel testbench definition (extends change 4): CGRA-ME's don't-care configuration bits are 0; the memory accepts writes only while the array is enabled (memory-port write requests are configuration bits and toggle while a bitstream shifts in); in simulation, CGRA-ME's configuration cells output 0 while the array is in reset (intermediate scan-chain states close crossbar rings that never settle in zero-delay simulation). The same rules hold for the Step 4 RTL. | Needed to simulate CGRA-ME's generated RTL faithfully (approved in the Step 3 review). | Step 3 (PR #4) |
| 15 | 2026-12-07 | Step 7 is added: a theoretical exploration of `dynhid0` on the three arrays as built (per-kernel CGRA-ME mapping and RTL simulation against the native C; composed block-step cycles). It is not held to the kernel's criteria (no golden model, no real-data vectors, no RTL integration). `make reproduce-fast` runs `verify-step7` after `verify-step5`, and `make reproduce-full` re-runs every Step 7 job. | To show the design's potential beyond the GRU kernel; from Jiyoon Han's `dynhid0-mapping` branch (user request). | Step 7 |
