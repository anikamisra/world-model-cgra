# A CGRA for DreamerV3's full acting step: architecture spec v0.1

Branch `jiyoon`. Status: **spec + bit-exact golden model + analytical model** (this milestone).
RTL is the next milestone. Every number about this design cites the `fullstep/results/` file that
a committed script writes. Numbers about `main`'s arrays cite `results/step*/`; numbers about
`rc_cgra` come from its own Steps 3b–4 report (project_v1, not in this repository).

| | |
|---|---|
| Golden model (what the RTL must match) | `fullstep/golden/fixed.py`, `fullstep/golden/sfu.py` |
| Float references | `fullstep/golden/dreamer_ref.py` (DreamerV3 itself), `fullstep/golden/float_ref.py` (NumPy port) |
| Accuracy | `fullstep/eval/accuracy.py` → `fullstep/results/accuracy.md` |
| Cycles, memory, energy | `fullstep/eval/cycle_model.py` → `fullstep/results/cycles.md` |
| CPU baseline | `fullstep/eval/baseline.py` → `fullstep/results/baseline.md` |
| Tests | `fullstep/tests/` (30 tests) |

---

## 1. Goal and scope

The designs on `main` (CGRA-ME HyCUBE 4×4/8×8 and `gru` 4×4) and the custom `rc_cgra` accelerate
one piece of DreamerV3: the block-GRU update `dyngru`. Everything else in an acting step stays on a
host CPU, and the host and the array exchange the GRU's input and state every step.

This design runs **the whole acting step** of a trained agent on the array: the host writes an
observation and reads an action.

```
obs ──symlog──► enc/mlp0..2 ─────────────────────────────────────────────► tokens
h, z, a_prev ─(is_first clears)─► dynin0(h) │ dynin1(z) │ dynin2(clip a_prev)
per block k: [h_k, x0, x1, x2] ─dynhid0─► RMSNorm over all 8 blocks, SiLU ─► xg
per block k: xg_k ─dyngru─► GRU gates with h_k ─────────────────────────────► h'
[h', tokens] ─obs0─► obslogit ─► unimix categorical sample ─────────────────► z'
[h', onehot z'] ─pol/linear0..2─► mean, stddev ─► a = tanh(mean) + std·ε ───► action
```

Every Linear is followed by RMSNorm and SiLU except `dyngru` (GRU gates), `obslogit` (sampler) and
the two action heads. Source: `Agent.policy` at DreamerV3 `e01491f`; `fullstep/golden/model.py`
lists the layers.

**Why the GRU alone is not enough** (size1m, walker-walk, `fullstep/results/cycles.md` per-layer table):

| part | useful MACs per step | share |
|---|---|---|
| `dyngru` (what the existing arrays run) | 98,304 | 27.1% |
| `dynhid0` (BlockLinear + cross-block RMSNorm) | 131,072 | 36.1% |
| `dynin0/1/2` | 35,200 | 9.7% |
| encoder (3 layers) | 9,728 | 2.7% |
| posterior (`obs0`, `obslogit`) | 45,056 | 12.4% |
| actor (3 layers + heads) | 43,776 | 12.1% |
| **total** | **363,136** | |

(`dynin1` and the z part of `pol/linear0` take a one-hot input; the array reads only the 32 active
rows, so they count 32 × 64 MACs each.)

A GRU-only accelerator leaves 73% of the MACs, all normalizations and both samplers on the host, and
moves 512 words in and 512 words out per step. Here the host moves 24 observation words in and 3
action words out.

Out of scope for v0.1: training, the image (CNN) encoder, imagination (prior + reward/continue/value
heads). The prior and the heads are the same operation types (Linear + RMSNorm + SiLU, categorical
sampling), so §7 lists imagination as an extension, not a redesign.

## 2. What changes compared with the designs on `main` and `rc_cgra`

| | `main`: HyCUBE / `gru` (CGRA-ME) | `rc_cgra` (project_v1) | this design |
|---|---|---|---|
| work on the array | one GRU block | `dyngru` (8 blocks) | whole acting step |
| reconfiguration | 1-bit scan chain, 3,494–8,577 bits per kernel, 54–78% of the cycles (`results/step5/cycles.csv`) | config registers | one layer descriptor per layer (~2 cycles) |
| layers | `dyngru` | `dyngru` + RAW BlockLinear | all 14 layers of the step (dense, block, one-hot gather) |
| normalization | host | host | on chip: block-floating RMSNorm (§5.3) |
| sampling | host | host | on chip: exact-integer unimix categorical (§5.5), Gaussian ICDF (§5.6) |
| host I/O per step | x, h: 2 × 512 words | 2 × 512 words | obs 24 words in, action 3 words out |

The PE, the row-per-block mapping and the GRU gating unit are taken from `rc_cgra` unchanged (it was
verified bit-exact against a GRU golden model built from the same team spec). The new parts are the operand streamer, the
normalization SFU, the global reduction/scalar unit, the sampler, the action unit and the
descriptor controller.

## 3. Architecture

```
                 host port (32-bit): params (once), descriptors (once), obs, is_first, start → action
                                │
  ┌─────────────────────────────┴───────────────────────────────────────────────────────────┐
  │ controller: descriptor RAM + sequencer   RNG (xorshift64)   symlog front end            │
  │                                                                                          │
  │ ABUF (activation buffer, banked per row): obs, tokens, x0..x2, xg, h (Q0.15), o, p0..p2, │
  │       z index list, a_prev                                                               │
  │        │ operand streamer: GLOBAL / PER_ROW / GATHER segments, Q0.15→Q4.11 on the fly    │
  │        ▼                                                                                 │
  │  row 0: x reg ─► PE PE PE PE PE PE PE PE ─► drain ─► row SFU 0 (GRU gate │ NORM │ RAW)   │
  │  row 1: x reg ─► PE PE PE PE PE PE PE PE ─► drain ─► row SFU 1                          │
  │   ...                     (R rows × L lanes, default 8 × 8)                     ...      │
  │  row 7: x reg ─► PE PE PE PE PE PE PE PE ─► drain ─► row SFU 7                          │
  │                                                         │                                │
  │        reduction tree (OR of |acc|, Σp²) ─► scalar unit (shift, rsqrt) ─► broadcast back │
  │        sampler (C-wide exp, inverse CDF) ─► z' into ABUF;  action unit ─► action out      │
  └──────────────────────────────────────────────────────────────────────────────────────────┘
```

### 3.1 PE (from `rc_cgra`)
Private weight bank (16-bit words), 16×16 signed multiplier, **four** 32-bit accumulators (rc_cgra
had three: r, c, u), 4-stage pipeline, 1 MAC per cycle, 32-bit two's-complement wrap. The fourth
accumulator lets partial sums survive across descriptors (§4.4) and double-buffers dense layers.

### 3.2 Operand delivery
- **ABUF**: ≈ 2 K × 16-bit words for size1m, banked by row so every row can read its own block.
- **Operand streamer**: a descriptor gives up to 4 segments; each segment is
  - `GLOBAL`: one element per cycle broadcast to every row (dense layers, shared parts of
    `dynhid0`'s input);
  - `PER_ROW`: row r reads element i of its own block (`dynhid0`'s h_k, `dyngru`'s xg_k);
  - `GATHER`: walks the z index list and issues only the active one-hot rows with x = 1.0 (the
    weight-bank address is `group·C + class`). `fullstep/tests/test_step.py::test_gather_equals_dense`
    checks that this gives the dense accumulator bit for bit;
  - format conversion: h is stored Q0.15 (the GRU needs it) and streamed as `rnd_shift(h, 4)` (Q4.11).
- The streamer can start a layer while the previous layer's normalization is still writing ABUF
  (it consumes 1 element/cycle, the SFUs produce R/cycle).

### 3.3 Drain and row SFUs
Each row latches its L accumulators and serializes them to its SFU (1 element per cycle per row).
A row SFU has three datapaths:
- **GATE**: the `rc_cgra` GRU gating unit (12-stage pipeline, overlapped with the next MAC tile).
- **NORM**: pass 2 (`p = sat16(rnd(acc >> sh))`, `p²`), pass 3 (`g = p·rs`, `y = g·s`, sigmoid PWL,
  `y·σ(y)`), with a per-row output buffer (OBUF) holding the row's 32-bit accumulators between passes.
- **RAW / QUANT**: logits to the sampler, head outputs to the action unit.

### 3.4 Global units
- **Reduction tree** over the rows: OR of |acc| (gives the block-floating shift directly: the bit
  length of the maximum equals the bit length of the OR) and Σp² (≤ 2⁴¹, 48-bit adders).
- **Scalar unit** (once per normalized layer): eps add (52-bit), leading-one detector, rsqrt PWL,
  shift computation.
- **Sampler**: per stochastic group, max over C logits, 2^-f PWL on C lanes, integer inverse CDF.
- **Action unit**: tanh (finer input), sigmoid, Gaussian ICDF, multiply-add, clip.
- **RNG**: xorshift64, one 32-bit word per cycle; the host can replace the words (verification mode).
- **symlog front end**: leading-one detector + log2 PWL for the 24 observation words.

### 3.5 Controller and descriptors
A layer descriptor (~6 × 32-bit words) holds: mode (DENSE / BLOCK), up to 4 operand segments (ABUF
base, length, kind, format), N, K-split, weight-bank base, accumulator slot and clear flag,
epilogue (NORM_SILU / GRU / RAW_SAMPLE / ACTION), wf, bs, sf, and the ABUF destination.
The acting step is a fixed program of 16 descriptors (the 14 layers, with `obs0` and `pol/linear0`
split in two, §4.4). Loading the next layer costs about 2 cycles, against a full scan-chain load per
kernel on the CGRA-ME arrays.

### 3.6 Host interface
Once: weights, biases and norm scales into the banks; the descriptor program; the RNG seed.
Per step: write 24 observation words (int32 Q15.16) and `is_first`, pulse `start`, wait for `done`,
read 6 action values (int16 Q4.11, 3 words). The state (h, z, a_prev) never leaves the chip.
Optional: write the step's 38 noise words (verification against references, §5.8).

## 4. Mapping and schedule

### 4.1 Dense layers (output-stationary)
Output n goes to PE n mod P (P = R·L). The x elements stream past all PEs; each PE reads one weight
per cycle and accumulates. Cycles per pass = K_eff + 1 (bias). N > P takes ⌈N/P⌉ passes (drain of
pass j overlaps the MAC of pass j + 1); N < P splits K across row groups and the reduction tree adds
the partial sums.

### 4.2 Block layers (row = block)
`dynhid0` and `dyngru` are block-diagonal with 8 blocks, so row r runs block r with its own operand
stream. `dyngru` uses the `rc_cgra` tiling (tile t → gate t mod 3; the gating unit drains (r, c, u)
of one output while the next tile accumulates).

### 4.3 Per-layer cycles (size1m, 8×8; `fullstep/results/cycles.md`)
Every layer except the heads keeps ≥ 86% of the PEs busy during its MACs; `dynhid0` (2,056 cycles)
and `dyngru` (1,560) are 63% of the 5,723 MAC cycles.

### 4.4 Step schedule
Two schedules bracket what the controller will achieve:
- **in-order**: layers back to back, every epilogue exposed (simplest controller);
- **overlapped**: a list schedule of the layer DAG on the array, the row SFUs, the sampler and the
  action unit. Independent layers hide each other's epilogues (the encoder runs in the gaps of the
  RSSM chain), consumers stream from the producer's first normalized element, and two layers are
  split: `obs0 = W_t·tokens + W_h·h'` (the tokens half does not wait for h') and
  `pol/linear0 = W_h·h' + W_z·z'` (the h' half runs before the sample exists), with partial sums kept
  in spare PE accumulators (four per PE cover this schedule). The resulting timeline is in
  `fullstep/results/cycles.md`.

Unit latencies (scalar unit 10, NORM pass 3 6, sampler 8, action unit 12 cycles) are design targets
in `cycle_model.py`; the RTL will replace them.

## 5. Numerics (the bit-exact specification)

`fullstep/golden/fixed.py` is normative; this section explains it. Rounding is round-half-up
(`rnd_shift`), saturation is to the signed range, as in `golden/fixed.py` on `main`.

### 5.1 Formats

| quantity | format |
|---|---|
| observation (host input) | int32 Q15.16 |
| every MAC operand x (activations, symlog(obs), one-hot = 2048, a_prev) | int16 Q4.11 |
| state h | int16 Q0.15 (streamed as Q4.11) |
| weights | int16, wf fractional bits per layer (13–20 on the provisional parameters) |
| bias | int16 with wf − bs fractional bits; enters as `acc0 = b << (11 + bs)` |
| accumulator | int32, wrap, LSB 2^-(11+wf) |
| RMSNorm scale | int16, sf fractional bits per layer |
| r, c, u, tanh, sigmoid | Q0.15 (the 128-segment table of `main`) |
| action mean pre-activation | Q4.15 (20 bits) |
| ε | Q3.12 |
| action out | int16 Q4.11; next step's a_prev = clip(action, ±1.0) |

### 5.2 MAC and per-layer weight formats
`acc = (b << (11 + bs)) + Σ x·W`, exact, wrapped to 32 bits. Wrap (not saturation) keeps the result
independent of the summation order whenever the final sum fits.
wf is the largest value such that max|W| fits 16 bits **and** the accumulator range seen on a
separate calibration episode, times 4, fits int32 (`fixed.calibrate`, `fixed.acc_frac_limit`).
This matters for the actor heads (initialized with `outscale = 0.01`): a fixed Q0.15 would leave
their weights about 7 bits; they get wf = 20 on the provisional parameters. `dyngru`
lands on wf = 13, so its accumulator equals the `main` golden model's; the epilogue is
`golden.fixed.kernel_fx` with the shift generalized (`test_gru_matches_teammate_kernel`).

### 5.3 RMSNorm + SiLU: block floating point
RMSNorm is scale-invariant, so a fixed pre-norm format would either saturate or lose the small
vectors. The unit normalizes by the data instead:

```
sh = max(0, bitlen(max_i |acc_i|) − 15)        # OR tree gives bitlen(max) directly
p  = sat16(rnd_shift(acc, sh))                  # 16-bit mantissas, common exponent
ss = Σ p²                                       # mean(acc²) = ss · 2^-F, F = 2(11 + wf − sh) + log2 N
V  = ss + rshift(round(1e-4 · 2^62), 62 − F)    # + eps
a  = bitlen(V) − 1 − F;  q = ⌊a/2⌋              # V·2^-F = t · 4^q, t ∈ [1, 4)
rs = rsqrt_pwl(⌊V · 2^(16 − F − 2q)⌋)           # Q1.15, 96 segments, |err| < 1e-4
g  = rnd_shift(p · rs, 15)                      # 17 bits
y  = sat16(rshift(g · s, wf + sf + q − sh))     # Q4.11
out = rnd_shift(y · sigmoid(y), 15)             # SiLU, Q4.11
```
Widths: 16×16 and 17×16 multipliers per row; one 52-bit adder and leading-one detector in the
scalar unit. N must be a power of two (true for size1m/12m). Scaling every accumulator by 2^k moves
the output by at most 1 LSB (`test_norm_scale_invariance`).

### 5.4 GRU
Unchanged from `main` (`golden/fixed.py: kernel_fx`): `pre = sat16(rnd(acc, wf))`, `r = σ(pre_r)`,
`c = tanh(sat16(rnd(r·pre_c, 15)))`, `u = σ(pre_u)` with the −1 folded into the bias,
`h' = sat16(h + rnd(u·(c − h), 15))`.

### 5.5 Posterior sampler (exact unimix inverse CDF)
DreamerV3 samples p = 0.99·softmax(l) + 0.01/C. Per group:
```
d  = acc − max_k acc                    (≤ 0)
dq = max(rshift(d, wf − 4), −16·2^15)   (logit difference, 2^-15 units)
e_k = exp_pwl(dq_k)                     (Q1.15: 2^-f table, 32 segments, then a shift)
Z = Σ e_k;  R_k = Σ_{j≤k} (99·C·e_j + Z)
z = first k with  U·100·C·Z < 2^16·R_k   (U = 16-bit uniform)
```
Integers only, no division: the chosen class is exactly the inverse CDF of the unimix distribution
built from e (`test_categorical_exact_inverse_cdf` checks it with rational arithmetic).

### 5.6 Action head
`m = tanh_fine(sat20(rshift(acc_mean, wf − 4)), 15)`: the same tanh table read with a Q4.15
input, because the head's pre-activations are small and a Q4.11 input alone exceeded bf16's error.
`s = 3277 + rnd(29491·σ(sat16(pre_std + 2.0)), 15)` (0.1 + 0.9σ). ε = Gaussian ICDF of a 32-bit
word: sign bit, then the leading zeros of the 31-bit tail word pick an octave and 4 more bits a
segment (28 octaves × 16 segments, |err| < 5e-4 for |ε| < 4.5, tail truncated at about 5.9σ).
`a = sat16(rnd((m << 12) + s·ε, 16))`.

### 5.7 symlog
`v = |x| + 1.0` (Q15.16), `k = bitlen(v) − 17`, 16-bit mantissa fraction, log2 PWL (64 segments),
`y = rnd((k·2^15 + log2m)·ln2, 20)` with the sign restored; |err| < 4e-4 (`test_symlog`).

### 5.8 Randomness
One xorshift64 stream; per step 32 words for z (top 16 bits each) then 6 words for ε. The float
references sample from the same words (`fullstep/golden/noise.py`), which keeps DreamerV3's
distributions exactly and lets every implementation be compared on the same random draws.

### 5.9 Function tables
| table | entries | used by | max error (`fullstep/tests/test_sfu.py`) |
|---|---|---|---|
| tanh (from `main`) | 128 × 2 | GRU, SiLU, std, action mean | 3.9e-4 |
| rsqrt | 96 × 2 | RMSNorm scalar unit | < 1e-4 |
| 2^-f | 32 × 2 | sampler | < 1e-4 |
| log2 | 64 × 2 | symlog | < 4e-4 (end to end) |
| Gaussian ICDF | 448 × 2 | action noise | < 5e-4 for \|ε\| < 4.5 |

New tables are fitted "minimax-offset" (each segment's secant shifted by half its largest
deviation), which halves the error of a plain secant table at no hardware cost.

## 6. Results so far

### 6.1 Golden model checks
- The NumPy float32 port matches DreamerV3's own `Agent.policy` (same noise) to about 1e-6 on h,
  the posterior probabilities and the action (`fullstep/results/accuracy.md`, "numpy fp32" column;
  `fullstep/tests/test_step.py`).
- 30 unit tests pass (`fullstep/tests`).

### 6.2 Accuracy: the bf16 criterion (`fullstep/results/accuracy.md`)
Criterion (unchanged from the GRU work): a format passes if its error against fp32 is no larger
than stock bf16's error against fp32, on the same inputs and the same noise. Data: two walker-walk
episodes of 500 steps driven by the fp32 policy; formats calibrated on a third episode.

| metric (T1: one step from the fp32 state) | fixed | bf16 budget |
|---|---|---|
| h' max abs error | 4.5e-3 | 1.2e-2 |
| h' RMS error | 1.8e-4 | 1.1e-3 |
| posterior total variation, mean | 1.9e-4 | 1.5e-3 |
| z samples that differ (same u) | 0.028% | 0.24% |
| action max abs error (same z, same ε) | 5.9e-4 | 2.2e-2 |

T2 (15-step windows, own h fed back): the fixed model stays below bf16 at every step; worst 0.016
against 0.20. **All graded metrics pass.**

**Caveat:** these use *provisional* parameters: DreamerV3's initialization for the encoder,
posterior and actor, with the trained `_core` of the Step 2 checkpoint. Bit-exactness does not depend
on the weights, but the error figures and the chosen formats must be redone on a trained checkpoint
(`python -m fullstep.eval.accuracy --ckpt …/agent.pkl`), which also makes T3 (episode return in the
environment) meaningful.

### 6.3 Speed, memory, energy (`fullstep/results/cycles.md`, `fullstep/results/baseline.md`)

| size1m | cycles per acting step | at 500 MHz |
|---|---|---|
| 8×8, in-order | 6,587 | 13.2 µs |
| 8×8, overlapped | 6,168 (92% MAC use) | 12.3 µs |
| 16×16, overlapped | 2,030 | 4.1 µs |
| MAC lower bound, 8×8 | 5,674 | |

- Weights: 378 k 16-bit words, 5.8 Mbit, 5,915 words per PE bank on 8×8 (≈ 3.6 mm² at the assumed
  0.6 µm²/bit). Logic ≈ 0.65 mm² (Nangate45; PE and gating unit synthesized for `rc_cgra`, the new
  units estimated).
- Energy ≈ 1.2–4.0 µJ per step, dominated by weight-bank reads (Horowitz 45 nm per-op energies).
- CPU: DreamerV3's jitted acting step takes 422 µs (median) at batch 1 on this session's 2-vCPU cloud VM
  (`fullstep/results/baseline.md`, provisional: rerun on the Lighthouse node). For scale, the
  `RSSM._core` alone (a subset of this work) takes 108.6 µs on the Xeon Platinum 8468 server and
  81.9 µs on the H100 (`results/step2/baseline.md`).
- For comparison, `dyngru` alone (8 blocks) takes 156,328 cycles on `gru` 4×4 with host transfers
  (`results/step5/cycles.csv`, `full_step_rtl_with_host`) and 1,585 cycles on `rc_cgra`.
- size12m needs 91 Mbit of weights: not an on-chip design; it would need streamed weights.

## 7. Open decisions for the team
1. **Trained checkpoint**: rerun accuracy and format calibration on the walker-walk checkpoint
   (`agent.pkl`), then freeze the per-layer formats.
2. **Array shape**: 8×8 (12.3 µs, ≈ 0.65 mm² logic) or 16×8 / 16×16 (6.7 / 4.1 µs). Same SRAM; the
   weight bandwidth bound is weights / P.
3. **Calibrated wf with a 4× margin** vs **wider (40-bit) accumulators**: wider accumulators remove
   the calibration step and cost about 25% of the PE adder.
4. **h as a Q4.11 operand** (4 bits dropped when streamed): inside the budget today; the alternative
   is a per-segment product shift in the PE.
5. **RNG**: xorshift64 (cheap, adequate for exploration noise) vs a stronger generator.
6. **SRAM**: 64 banks of ~6 K words; real SRAM macros decide the bank size and the clock.
7. **Imagination**: adding `prior0/1` + `priorlogit` and the reward/continue/value heads is three
   more descriptor sequences on the same hardware; worth doing once acting is in RTL.

## 8. Next milestone: RTL
1. Start from the `rc_cgra` PE, row and gating unit (needs `project_v1/step3/custom_cgra`).
2. New RTL: operand streamer, NORM row datapath + scalar unit, sampler, action unit, RNG, symlog,
   descriptor controller; table ROMs generated from `fullstep/golden/sfu.py`.
3. A descriptor compiler that turns `fullstep/golden/model.py` + the quantized parameters into the
   bank images and the 16-descriptor program.
4. cocotb + Verilator: unit tests per SFU against `sfu.py` (exhaustive where the input is ≤ 20 bits),
   then whole steps against `fixed.step_fx` in closed loop with the environment.
5. Yosys + Nangate45 synthesis with the same flow as `eval/synth.py`, then replace the estimated
   latencies and areas in `cycle_model.py` with measured ones.
