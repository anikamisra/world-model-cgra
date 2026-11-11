# gru 4×4 (main): analysis and improvements, size1m

Branch `jiyoon`, Nov 11 2026. Scope: the dyngru block step that Chris' gru 4×4 runs on main (one 64-wide block:
x·W for the r, c, u gates, 12,288 MACs, then GRU gating). All numbers are reproduced by
`python -m fullstep.eval.gru4_improve` → `fullstep/results/gru4_improve.{md,json}`. A0 is main's measured RTL
(`results/step5/cycles.csv`, `results/step5/synth.json`, `results/step3/mapping.csv`, `results/step3/dfg/gru_mac.dot`);
A1–A4 are model points anchored on those measurements (§6 lists the assumptions).

## 1. Summary

- A block step takes **19,541 cycles = 69.1 µs** at gru 4×4's 3,535 ps path. **54% is configuration** (a 3,494-bit scan
  chain shifted 1 bit per cycle, three times per block step), 43% is the MAC kernel, which runs at **1.48 MAC/cycle**
  on 16 PEs.
- The MAC kernel maps at II 2 because its loop body has **29 ops for 10 ops of dot product**: 11 address ops,
  7 running-sum ops (4 address, 3 stores) and 1 loop op. The 22 non-memory ops do not fit on 16 PEs at II 1.
- **Removing the running sums is clearly worth it**, but not enough by itself: it leaves 18 non-memory ops (still
  II 2). Address generators on the memory ports remove another 12, so the body becomes 4 loads + 3 MACs at II 1.
  The running sums also cost 12,480 32-bit stores per block step (192 results are needed) and two extra loads and a
  subtract per gate in the epilogue.
- **Configuration can be made almost free at no area cost.** The three bitstreams already sit in an on-chip ROM
  and are the same for every block and every step. A 32-bit config bus cuts 10,482 → 330 cycles. After the kernel
  changes above, the MAC kernel needs 1 context and a fused gate kernel 2, which is the same 3 context slots each PE
  already has, so both kernels can stay resident and switch in one cycle.
- The clock is set by the MAC PE's combinational 32×32 multiply → ALU path (3,535 ps vs 2,437 ps for a plain PE).
  An accumulator register after the multiplier fixes it, and 16×16 multipliers suffice for 16-bit operands.
- Cumulative design points (one block step; full table in §5):

| | change | cycles | clock | time | speedup |
|---|---|---|---|---|---|
| A0 | gru 4×4 on main (measured) | 19,541 | 283 MHz | 69.07 µs | 1× |
| A1 | + resident configurations, hardware trip counts | 8,677 | 283 MHz | 30.67 µs | 2.3× |
| A2 | + address generators, accumulators instead of running sums, fused gate | 4,379 | 410 MHz | 10.67 µs | 6.5× |
| A3 | + two 16-bit weights per 32-bit word, two-lane MAC PEs | 2,331 | 410 MHz | 5.68 µs | 12.2× |
| A4 | weight-stationary 4×4 (a weight bank per PE, gating unit overlapped) | 942 | 699 MHz | 1.35 µs | 51.3× |

A1–A3 keep a programmable 4×4 mesh with our own configuration format and mapper; A4 is project_v1's rc_cgra
organization at 4×4.

## 2. What gru 4×4 is

- **Array** (`cgra/archs/GruArch.cpp`): HyCUBE-style 4×4 mesh, 32-bit datapath, a crossbar per PE. Column 0 is MAC
  PEs (32×32 multiplier feeding the ALU combinationally), column 3 is activation PEs (`act16` tanh/sigmoid PWL,
  `rsat16` round-saturate), columns 1–2 are plain PEs. **Every ALU also has a 32×32 multiplier.** Eight 32-bit
  memory ports, each shared by the 4 PEs of an edge column.
- **Configuration**: 3 contexts (max II), 3,494-bit scan chain. All three kernels' bitstreams (10,482 bits) sit in a
  config ROM and are shifted in 1 bit per cycle before each kernel run.
- **Controller** (`rtl/gru_block.sv`): S_IDLE → S_LOAD (shift the chain) → S_RUN → S_TAIL → S_STOP per kernel. CGRA-ME
  kernels have no trip count, so a run ends when a store hits a drain-marker address, then a fixed tail
  (80/88/80 cycles, `rtl/generated/gru4/manifest.json`) lets the pipeline empty.
- **Scratchpad**: 21,568 16-bit words (43 KB) per array, 9 ports (8 array + host).
- **Kernels per block step** (`cgra/kernels/`):

| kernel | what it computes | iterations | II | cycles |
|---|---|---|---|---|
| `gru_mac` | one flat loop k = 0 … 65·64−1: S_g += x[i]·W[i][g·64 + j] for g = r, c, u, and store S_g every iteration | 4,160 (one dummy block) | 2 | 8,329 |
| `gru_gate_r` | pre_r, pre_c from running-sum differences + bias; rc = sat(σ(pre_r)·pre_c) | 65 (one dummy) | 3 | 202 |
| `gru_gate_h` | pre_u likewise; h = blend(h, σ(pre_u), tanh(rc)) | 65 (one dummy) | 2 | 142 |

  The gate epilogue is split in two only because one fused kernel needs more than 8 memory ports and CGRA-ME's
  scheduler is not resource-aware (comment in `gru_gate_r.c`).
- **Synthesis** (Nangate45, `results/step5/synth.json`): array 186,895 µm²; plain PE 9,180 µm², activation PE
  12,061 µm², MAC PE 13,775 µm²; critical path 3,535 ps in the MAC PE.
- A full dyngru step is 8 block steps: 156,328 cycles on one array, or 19,541 cycles with one array per block (8 arrays).

## 3. Where the 19,541 cycles go

| part | cycles | share | cause |
|---|---|---|---|
| configuration | 10,482 | 54% | 3 kernel runs × 3,494-bit chain at 1 bit/cycle |
| MAC kernel | 8,329 | 43% | 4,160 iterations at II 2 (+9 fill) |
| gate kernels | 344 | 2% | 65 iterations at II 3 and II 2 (+ fills) |
| run overhead | 258 | 1% | drain tails and run start/stop |
| host I/O | 128 | 1% | x in, h out, 1 word/cycle |
| **total** | **19,541** | | 12,288 MACs → 0.63 MAC/cycle overall, 1.48 in the MAC kernel |

### 3.1 Configuration

The chain is reloaded at every kernel switch although nothing in it changes between blocks or steps. The data needed
is already on chip (config ROM), so this is purely a loader bandwidth problem.

### 3.2 The MAC kernel: 29 ops for 10 ops of work

Ops of the mapped `gru_mac` loop body by role (from the DFG's dataflow edges):

| role | ops |
|---|---|
| address generation for loads (i, j from k; x and W addresses) | 11 |
| datapath: loads (x, three W) | 4 |
| running sums: store addresses | 4 |
| running sums: stores | 3 |
| datapath: multiplies | 3 |
| datapath: accumulates | 3 |
| loop control | 1 |
| **total** | **29** |

II is bounded by compute ops / PEs: 22 non-memory ops on 16 PEs → II ≥ 2.

| what is removed | non-memory ops | II bound |
|---|---|---|
| nothing (main) | 22 | 2 |
| running sums | 18 | 2 |
| running sums + address generation and loop control (to the ports) | 6 (or 3 fused MACs) | 1 |

Placement (`results/step3/placement.md`) also shows that only 1 of the 4 multiplies (3 data, 1 address) uses a MAC
PE's multiplier; the others run on ALU multipliers in the plain and activation columns, so the "MAC column" does not
make the kernel a MAC pipeline.

### 3.3 Running sums: why they exist and what they cost

CGRA-ME maps one flat loop, its mapper schedules only single-op loop-carried recurrences, and there is no select. So
the accumulator cannot be cleared at each output: `gru_mac` keeps one ever-growing 32-bit sum per gate, stores it after
every iteration, and the gate kernels recover output j as S_g[j + 1] − S_g[j] (`PRE_FX` in `gru_kernel.h`; wraparound
makes the difference exact).

Cost per block step:

- 3 stores and 4 store-address ops in every MAC iteration: **12,480 32-bit stores** where 192 results are needed.
- In the epilogue, two 32-bit loads and a subtract per gate pre-activation. That is why `gru_gate_r` has 6 loads and
  maps at II 3, and why the epilogue had to be split into two kernels.
- A dummy block (64 iterations) absorbs the pipeline-fill transient, and drain markers and tails detect the end.

An accumulator per gate in the MAC PE with clear-and-preload (load the bias, shifted, when an output starts) replaces
all of this with one 32-bit register and a preload mux in each of the 3 MAC PEs in use. Stores drop from 12,480 to 192 (+64 for h), and the bias
add disappears from the epilogue.

### 3.4 Clock and datapath width

- Critical path: MAC PE 3,535 ps (32×32 multiplier → ALU, combinational), activation PE 3,300 ps, plain PE 2,437 ps.
  Registering the multiplier output, which is what an accumulator stage does, brings the MAC PE down to the plain-PE
  bound (2,437 ps, 410 MHz in the model).
- Operands are 16-bit (Q4.11 x, Q0.15 h, 16-bit weights) but every PE has a 32×32 multiplier and a 32-bit datapath. A
  32×32 multiplier is roughly four 16×16 ones; it is likely the largest block in each 9–14k µm² PE (not measured
  separately).

### 3.5 Memory traffic

- 8 ports, one 16-bit value per access. The MAC body uses 4 loads + 3 stores per iteration and reloads x every
  iteration (4,160 x loads for 64 values).
- Lower bound from the weight stream alone: 12,288 weights / 8 ports = 1,536 cycles, or 768 with two weights per
  32-bit word. Below that, weights must live next to the MACs (A4).
- Per block step: 29,965 scratchpad accesses on main; 8,704 at A3; 12,672 bank reads at A4. SRAM reads dominated
  energy in the project_v1 estimate.

## 4. Improvements, in order

| # | change | removes | hardware cost |
|---|---|---|---|
| I1 | **Cheaper configuration**: 32-bit config bus from the existing ROM (330 cycles), or resident kernels switched by the context sequencer (1 cycle per switch) | 54% of cycles | Bus: 32 parallel chain segments, no new storage. Resident with main's kernels: 7 context slots instead of 3 (≈ +4,700 config bits). Resident after I3: **0 extra bits** (MAC 1 + fused gate 2 = 3 slots) |
| I2 | **Hardware trip counts** in the loop controller | dummy iterations, drain markers, tails (258 → 6 cycles, MAC 8,329 → 8,201) | a counter and comparator per run |
| I3 | **Address generators per memory port + accumulator registers** (bias preload, clear per output) **+ one fused gate kernel** | running sums, 19 of 29 MAC-body ops; MAC II 2 → 1; epilogue 344 → 140 cycles; 12,480 → 192 stores; clock 283 → 410 MHz | a base/stride/wrap counter per port (8); in each MAC PE a 32-bit accumulator with bias preload, double-buffered so one output drains while the next starts; a register after the multiplier |
| I4 | **Two 16-bit weights per 32-bit word, two-lane 16×16 MAC** in each MAC PE | half the MAC iterations (4,105 → 2,057 cycles) | two 16×16 multipliers replace one 32×32 (smaller); twice the accumulators |
| I5 | **Narrow the rest of the datapath**: 16×16 multipliers only where needed, 16-bit data with 32-bit accumulators | area (not cycles) | saves area |
| I6 | **Weight-stationary banks** (A4): a private weight bank and a 16×16 MAC in all 16 PEs, x broadcast, pipelined gating unit overlapped with the MACs | the 8-port weight-stream bound; 942 cycles at 1,430 ps | 16 banks × 780 × 16 bit = 200 kbit per block (main's scratchpad: 345 kbit per array); mesh routing replaced by broadcast and a drain bus, so less general |
| I7 | **Overlap host I/O** (double-buffer x and h, or 2 values per word) | 128 cycles, 14% of A4 | a second x/h buffer |

Notes:

- I1 is the cheapest large win. With main's kernels unchanged, a 32-bit bus alone takes the block step from 19,541 to
  about 9,400 cycles (2.1×).
- I3 is the change asked about (removing running sums). It only pays off fully together with the address
  generators: running sums alone leave the MAC kernel at II 2.
- The fused gate kernel has 4 loads (accumulators r, c, u; h) and 1 store. Its 8 activation and round-saturate ops
  on the 4 activation PEs give II 2. A round-saturate stage on the accumulator output, or a second activation column,
  would give II 1 (64 cycles saved, not modeled).
- I3 and I4 are general: the same accumulate-and-drain MAC kernel runs every GEMV and BlockLinear layer of the
  acting step with different trip counts. dyngru is only 26% of the step's 375,424 MACs.

## 5. Design points (one block step, cycles)

| | config | MAC | gates | overhead | host | **total** | MAC/cycle | MAC II | path (ps) | time (µs) | speedup | SRAM accesses | 8 blocks, one array |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A0 | 10,482 | 8,329 | 344 | 258 | 128 | **19,541** | 1.48 | 2 | 3,535 | 69.07 | 1.0× | 29,965 | 156,328 |
| A1 | 3 | 8,201 | 339 | 6 | 128 | **8,677** | 1.50 | 2 | 3,535 | 30.67 | 2.3× | 29,504 | 69,416 |
| A2 | 2 | 4,105 | 140 | 4 | 128 | **4,379** | 2.99 | 1 | 2,437 | 10.67 | 6.5× | 16,896 | 35,032 |
| A3 | 2 | 2,057 | 140 | 4 | 128 | **2,331** | 5.97 | 1 | 2,437 | 5.68 | 12.2× | 8,704 | 18,648 |
| A4 | 0 | 784 | 28 | 2 | 128 | **942** | 15.67 | 1 | 1,430 | 1.35 | 51.3× | 12,672 | 7,536 |

For a full dyngru step (8 blocks), with one array per block the latency equals one block step. One array that holds
all 8 blocks' weights takes the last column (A4 then needs 8 × 200 kbit of banks). project_v1's rc_cgra 8×8 (64 PEs,
8 gating units) does all 8 blocks in 1,585 cycles.

Area: A0 is 186,895 µm² (measured). An A4 4×4 is roughly 16 × 4,264 µm² (rc_cgra PE) + 11,711 µm² (gating unit)
≈ 80,000 µm² of logic plus x buffer and control (project_v1 Step 4 parts, same library). A1–A3 change main's PEs in
ways that are not synthesized yet; I3–I5 should shrink the PEs (fewer 32×32 multipliers) while adding address
generators and accumulators.

## 6. Model assumptions

- Kernel cycles = II × trip count + the pipeline fill measured on main for the same kernel (fills 9 / 7 / 12 cycles).
- A1: resident configurations switch in 1 cycle; a run with a hardware trip count starts and stops in 2 cycles.
- A2: the 3-MAC body (4 loads from 4 ports, 3 fused MACs) maps at II 1 on the 4×4. This is plausible (6 ops on 16 PEs,
  4 of 8 ports) but not yet shown by a mapper. The fused gate kernel maps at II 2 with gate_h's fill.
- A2–A3 path = main's measured plain PE (2,437 ps), assuming the MAC PE's multiplier output is registered.
- A3: weights for output columns j and j + 1 are adjacent in main's W layout (W[i][g·64 + j]), so one 32-bit load
  fetches both.
- A4: 16 PEs × 12 outputs × 65 rows (a bias row per output) + 4 pipeline cycles; the gating unit (12 stages)
  overlaps the MACs and drains the last 16 outputs at 1 per cycle; path = rc_cgra's synthesized critical path
  (project_v1 Step 4, Nangate45, 1.43 ns).
- Host I/O stays at 128 cycles per block step everywhere (main's convention), so it is not overlapped in any point.

## 7. Next decision

1. Evolve Chris' array (A1 → A3): keep the 4×4 programmable mesh, write our own configuration format and loader,
   address generators, accumulators and the controller, and hand-map or write a small mapper for the 2 kernels. This is
   about 12× and keeps generality.
2. Go to weight-stationary (A4, rc_cgra lineage): about 51× per block, the largest gain, and the organization
   ARCH.md v0.1 already assumes for the full acting step; less general mesh routing.

A reasonable path is to implement A2 first on main's RTL (it is where most of the latency goes and it validates the
accumulator/AGU design bit-exactly against `golden.fixed`), then decide between A3 and A4 for the full-step array.
