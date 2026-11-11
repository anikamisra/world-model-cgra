# Step 1 (branch `jiyoon`): the design on `main`, and the kernels of a full acting step

Before changing anything, this step answers two questions with data:

1. What exactly does the design on `main` do, what can be reused, and what limits it?
2. Which kernels make up one DreamerV3 acting step (observation → action), and which of them does
   `main` already cover?

Numbers cite the committed file that produced them: `results/step*/` on `main`, and
`fullstep/results/` for this branch. Two scripts were added for this step:

| script | output | what it does |
|---|---|---|
| `fullstep/eval/kernel_inventory.py` | `fullstep/results/kernel_inventory.{md,json}` | traces DreamerV3's own `Agent.policy` to a jaxpr and attributes every primitive to a source line and a kernel class |
| `fullstep/eval/cgrame_projection.py` | `fullstep/results/cgrame_projection.{md,json}` | projects the full step onto `main`'s arrays from their measured GRU throughput |

---

## 1. The design on `main`

### 1.1 Scope
`main` accelerates **one block of `dyngru` plus the GRU gating** (`docs/RSSM_team_plan.md` §2):
`g = x_k·W_k + b_k`, `r = σ(g_r)`, `c = tanh(r ⊙ g_c)`, `u = σ(g_u − 1)`, `h_k ← h_k + u ⊙ (c − h_k)`,
with B = 64 (size1m). One array instance holds one block's weights; a full GRU step is 8 instances.
Everything else stays on the host in float32: `dynin0/1/2`, `dynhid0` and its cross-block RMSNorm,
the encoder, the posterior and its sampling, and the actor (team plan §2, "Outside the kernel").

### 1.2 Flow
`params/gru_params.yaml` (formats, memory map) → `golden/fixed.py` (bit-exact integer model) →
DreamerV3 training and vector dumps (`workload/`, `vectors/`) → C kernels written to CGRA-ME's rules
(`cgra/kernels/`) → ClusteredMapper → CGRA-ME's Verilog and bitstreams → `rtl/gru_block.sv`
(scratchpad, scan-chain loader, run controller) → cocotb + Verilator regression → Yosys + Nangate45.

### 1.3 Arrays and kernels (`results/step3/mapping.csv`, `results/step5/cycles.csv`)

| array | PEs | memory ports | kernels per block step (II) | runs / config loads | chain bits per load |
|---|---|---|---|---|---|
| HyCUBE 4×4 | 16 ALU | 4 | `gru_mac1`×3 (1), `gru_pre`×3 (2), `gru_act`×3 (5), `gru_rc` (2), `gru_blend` (3) | 11 / 6 | 5,483 |
| HyCUBE 8×8 | 64 ALU | 8 | same kernels, II 1–2 | 11 / 6 | 8,577 |
| `gru` 4×4 | 4 MAC + 4 act + 8 ALU | 8 | `gru_mac` (2), `gru_gate_r_x` (3), `gru_gate_h_x` (2) | 3 / 3 | 3,494 |

`gru` 4×4 adds fused multiply-add PEs (left column), `act16` (tanh/sigmoid with the 128-segment table
as a ROM) and `rsat16` (round, shift, saturate) PEs (right column), and memory ports on both sides
of every row (`cgra/archs/GruArch.cpp`).

| per block step (`results/step5/cycles.csv`, `synth.json`) | HyCUBE 4×4 | HyCUBE 8×8 | `gru` 4×4 |
|---|---|---|---|
| cycles, start to done | 48,235 | 65,791 | 19,413 |
| configuration share | 68.2% | 78.2% | 54.0% |
| slowest module path | 2,311 ps | 1,715 ps | 3,535 ps |
| all 8 blocks with host transfers | 386,904 | 527,352 | 156,328 |

### 1.4 What carries over to a full-step design
- **Numerics and golden model**: the Q formats, the tanh table, `kernel_fx`. The new branch's
  golden model reuses `golden/fixed.py` directly, so its GRU stays bit-exact with `main`.
- **Data and references**: the trained checkpoint pipeline, `params/size1m_core_params.npz`, the
  vector sets, the bf16/fp32 references.
- **Verification and evaluation flow**: cocotb + Verilator against the golden model, the Yosys +
  Nangate45 synthesis, and the rule that every number comes from a committed script.
- **The custom-op mechanism** (`act16`, `rsat16`): a nonlinear function as one FU op with its table
  in a ROM. The full step needs more of these (§3).

### 1.5 What limits it, with evidence
1. **Configuration.** Every kernel change shifts the whole scan chain, 1 bit per cycle, with the
   array idle: 54–78% of a block step (`results/step5/cycles.csv`).
2. **MAC throughput.** `gru_mac` does 3 MACs per iteration at II 2: 12,288 MACs in 8,329 cycles,
   1.48 MACs per cycle on 16 PEs (`results/step3/mapping.csv`). ClusteredMapper puts only 1 of
   `gru_mac`'s 4 multiplies on a MAC PE and is not resource-aware, so the memory ports bound the
   loads per iteration (`results/step3/placement.md`, `docs/WRITEUP.md` Step 3).
3. **What a kernel may contain** (`results/step0/cgrame_capabilities.md`): one innermost loop, no
   select or signed compare (so min, max, saturation, argmax must be branch-free arithmetic), only
   single-op loop-carried recurrences (hence the running sums), no trip count (dummy iterations,
   padded regions, drain markers).
4. **Kernel shapes are fixed to B = 64** (`gru_mac.c` has `#error` for other B; addresses come from
   `params/gru_params.yaml`).
5. **One block per array instance.** Only `dynhid0` and `dyngru` are block-diagonal. `dynin0`,
   `obs0` and the actor's first layer read the whole 512-wide h, and `dynhid0`'s RMSNorm reduces
   over all 8 blocks, so eight independent instances would need cross-instance data paths.
6. **Memories are idealized**: every port reaches the whole scratchpad every cycle
   (`docs/WRITEUP.md`, Known limitations).

---

## 2. Kernels of one acting step

### 2.1 Method
`kernel_inventory.py` builds DreamerV3's own `Agent.policy` (e01491f, size1m + `dmc_proprio`,
walker-walk spaces, float32, batch 1, DreamerV3's own samplers), traces it with `jax.make_jaxpr`,
flattens every nested call, and attributes each of the **443 primitives** to the model source line
that issued it and the library function that implements it. Every primitive is assigned to exactly
one kernel class; the script fails if one is left over. This is the inventory of the real code,
not of our reading of it.

### 2.2 The step as layers
```
obs (24) ─symlog─► enc/mlp0..2 ─────────────────────────────────────────────► tokens (64)
h (512), z (32×4 one-hot), a_prev (6) ── reset masks ──►
   dynin0(h) │ dynin1(z) │ dynin2(clip a_prev)                        (Linear → RMSNorm → SiLU, 64 each)
   per block k: [h_k, x0, x1, x2] (256) ─dynhid0─► RMSNorm over all 512 ─► SiLU ─► xg (8×64)
   per block k: xg_k ─dyngru (64→192)─► GRU gating with h_k ──────────────────► h' (512)
[h', tokens] (576) ─obs0─► obslogit (64→128) ─► unimix softmax ─► sample ─► z' (32×4)
[h', z'] (640) ─pol/linear0..2─► mean, stddev (6 each) ─► tanh, std ─► a = tanh(m) + std·ε
```

### 2.3 Kernel classes found in the code (`fullstep/results/kernel_inventory.md`)

| kernel class | where | size per step |
|---|---|---|
| **GEMV** (Linear, 13 layers) | encoder 3, `dynin0/1/2`, `obs0`, `obslogit`, actor 3, 2 heads | 146,048 MACs |
| **block GEMV** (BlockLinear) | `dynhid0` (8 × 256→64), `dyngru` (8 × 64→192) | 229,376 MACs |
| bias add | after every Linear | 2,828 adds |
| **RMSNorm** | after 11 of the 15 Linears; length 64 (10×) and 512 (`dynhid0`, all blocks) | 11 rsqrt, 1,152 squares |
| **SiLU** | after every RMSNorm | 1,152 sigmoid + mul |
| **GRU gating** | after `dyngru` | 1,024 sigmoid, 512 tanh, blend |
| **posterior distribution** | after `obslogit` | 32 groups × 4: max, 128 exp, sum, divide, unimix, 128 log |
| **posterior sample** | Gumbel-max: 256 log, argmax over 4, one-hot | 32 samples |
| **action head + sample** | after the heads | 6 tanh, 6 sigmoid, 6 erfinv |
| symlog | observation | 24 log1p |
| action clip `a / max(1, \|a\|)` | `dynin2` input | 6 |
| reset / availability masks | `is_first` zeroes h, z, a_prev | 712 selects |
| RNG (threefry2x32) | key splits and random bits for both samples | 134 random words |
| data movement | concat, repeat ×8, reshape, split | addressing only |
| *isfinite diagnostics* | `out['finite']` in `Agent.policy` | not needed in hardware |
| *minent / maxent entropies* | computed by `bounded_normal`, unused when acting | dead code |

Three facts the inventory makes concrete:
- **One fused pattern covers almost everything**: Linear → RMSNorm → SiLU is 11 of the 15 Linear
  layers. The other four end in the GRU gating (`dyngru`), the posterior sampler (`obslogit`) and
  the action head (the two heads).
- **MACs are about 95% of the arithmetic** (375,424 MACs against about 21 k other element
  operations), **but the nonlinear kernels are what `main` lacks**: rsqrt,
  exp, log/log1p, erfinv, a max/argmax over classes, and a random-number source.
- **Some of the traced work is not needed at inference**: the straight-through term of the one-hot
  sample (`onehot + p − sg(p)`: 128 exp, a sum and 128 divides whose value is exactly zero), the
  isfinite checks, and the entropies. DreamerV3's Gumbel-max draws 128 random numbers for 32
  samples; inverse-CDF sampling from the same distribution needs 32.

### 2.4 Linear layers (`fullstep/results/kernel_inventory.md`)

| layer | K | N | blocks | MACs | then |
|---|---|---|---|---|---|
| enc/mlp0 | 24 | 64 | 1 | 1,536 | RMSNorm(64), SiLU |
| enc/mlp1, mlp2 | 64 | 64 | 1 | 4,096 each | RMSNorm(64), SiLU |
| dyn/dynin0 | 512 | 64 | 1 | 32,768 | RMSNorm(64), SiLU |
| dyn/dynin1 | 128 (one-hot, 32 active) | 64 | 1 | 8,192 | RMSNorm(64), SiLU |
| dyn/dynin2 | 6 | 64 | 1 | 384 | RMSNorm(64), SiLU |
| dyn/dynhid0 | 256 | 64 | 8 | 131,072 | RMSNorm(512, across blocks), SiLU |
| dyn/dyngru | 64 | 192 | 8 | 98,304 | GRU gating |
| dyn/obs0 | 576 | 64 | 1 | 36,864 | RMSNorm(64), SiLU |
| dyn/obslogit | 64 | 128 | 1 | 8,192 | unimix categorical sample |
| pol/mlp/linear0 | 640 (128 one-hot) | 64 | 1 | 40,960 | RMSNorm(64), SiLU |
| pol/mlp/linear1, linear2 | 64 | 64 | 1 | 4,096 each | RMSNorm(64), SiLU |
| pol/head/action/mean, stddev | 64 | 6 | 1 | 384 each | tanh / sigmoid(+2), Gaussian sample |
| **total** | | | | **375,424** | |

`main` covers `dyngru` + gating: 98,304 MACs, **26%** of the step's MACs, and none of its other
kernel classes.

---

## 3. The kernels against `main`

| kernel | on `main`? | what the CGRA-ME path would need |
|---|---|---|
| GEMV, any K × N | `gru_mac1` / `gru_mac` for 64×64 / 64×192 only | K, N and base addresses as IO pins; K up to 640 |
| block GEMV | `dyngru` only | `dynhid0` (K = 256) as a block GEMV |
| one-hot GEMV | no | indexed loads (`base + idx·stride`), or dense at 4× the MACs |
| RMSNorm | no | a reduction kernel (Σx², a single-op recurrence: maps), an rsqrt op (new custom op), an apply kernel; `dynhid0`'s norm spans all 8 blocks |
| SiLU | sigmoid exists (`act16`) | one more multiply in the apply kernel |
| GRU gating | **yes** (`gru_gate_r_x`, `gru_gate_h_x`) | — |
| unimix softmax + sample | no | branch-free max, an exp op, a running sum, compare-and-select as arithmetic |
| action head + Gaussian sample | tanh, sigmoid exist | an inverse-CDF / erfinv op |
| symlog, clip, reset masks | clip expressible with `MIN_C`/`MAX_C` | a log op; masks as multiplies |
| RNG | no | an LFSR/xorshift state update is a multi-op recurrence, which ClusteredMapper does not schedule: a fixed-function unit or host-supplied noise |

### 3.1 What the full step would cost on `main`'s arrays (`fullstep/results/cgrame_projection.md`)
A projection, optimistic for CGRA-ME on purpose: every Linear runs at the MAC rate measured on the
GRU, every elementwise kernel at the gate kernels' measured cost per element, blocks are batched
per configuration, and the new custom ops cost nothing. The step then needs 44 kernel runs and 44
configuration loads.

| | `gru` 4×4 | HyCUBE 4×4 |
|---|---|---|
| MACs per cycle (measured on the GRU) | 1.48 | 0.98 |
| MAC cycles | 254,468 | 382,115 |
| configuration cycles (44 loads) | 153,736 | 241,252 |
| total cycles, one array | 421,803 | 639,682 |
| per acting step at the slowest module path | ≈ 1.5 ms | ≈ 1.5 ms |
| eight arrays (work split 8 ways, loads not) | ≈ 0.67 ms | ≈ 0.68 ms |

For scale, DreamerV3's whole jitted acting step takes 422 µs on this session's 2-vCPU cloud VM
(`fullstep/results/baseline.md`), and `RSSM._core` alone takes 108.6 µs on the team's Xeon
Platinum 8468 server (`results/step2/baseline.md`).

Two costs dominate, and both are structural to the CGRA-ME flow rather than to one kernel:
**MAC throughput per array** (~1.5 MACs per cycle on 16 PEs) and **configuration reloads** (one
whole scan chain per kernel change, at least 3 changes per normalized layer).

---

## 4. What this means for the `jiyoon` design
The direction has to fix those two costs; the kernel list above is what it must support. Three
ways to get there:

| | A. extend `main`'s CGRA-ME flow | B. custom array (rc_cgra lineage) | C. hybrid |
|---|---|---|---|
| idea | new C kernels and custom ops for §3; wider / multi-context / double-buffered configuration | MAC lanes with private weight banks, layer descriptors instead of bitstreams, fixed-function norm / sampler units | CGRA-ME array for the MACs, fixed-function units beside it |
| reuses | the whole toolchain, verification flow, `gru` arch | golden model, vectors, verification and synthesis flow | most of `main` |
| must solve | ~1.5 MAC/cycle and configuration reloads inside CGRA-ME | writing and verifying the RTL and a small compiler | both interfaces |

`fullstep/docs/ARCH.md` (v0.1) is a first sketch of option B. It came before this analysis and
will be revised against it; its golden model (`fullstep/golden/`) already implements every kernel
in §2.3 bit-exactly and is usable whichever option is chosen.

## 5. Next step
Pick the direction (A, B or C), then specify each kernel of §2.3 for it: its operand shapes, the
unit or kernel that runs it, its number formats, and its golden function (most already exist in
`fullstep/golden/fixed.py` and `sfu.py`).
