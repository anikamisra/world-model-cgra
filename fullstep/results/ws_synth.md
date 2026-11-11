# Weight-stationary GRU block: synthesis and comparison with gru 4x4

<!-- Written by fullstep/eval/ws_synth.py. Do not edit. -->

Yosys 0.33 (git sha1 2584903a060), ABC, NangateOpenCellLibrary_typical.lib (main's flow and library). Standard cells only; memories are black boxes.

| module | what | instances | area per instance (µm²) | area (µm²) | ABC delay (ps) |
|---|---|---|---|---|---|
| ws_pe | MAC PE: w register, 16x16 multiplier as two 16x8 halves, product register, 3-entry accumulator ring, 96-bit drain | 16 | 3,672 | 58,754 | 1343.9 |
| ws_gate | gating unit, without its 3 tanh PWL units | 1 | 7,950 | 7,950 | 1221.8 |
| ws_pwl | tanh PWL unit (ROM, 15x7 multiplier) | 3 | 1,565 | 4,696 | 1265.3 |
| ws_gru_block | top only: controller, host decode and read mux, drain counter, x broadcast register | 1 | 509 | 509 | 400.3 |

Total logic area: **71,909 µm²**. Clock bound: **1344 ps** (ws_pe).

| memory | count | words × bits | ports |
|---|---|---|---|
| banks | 16 | 780 × 16 | 1 RW |
| x | 1 | 64 × 16 | 1 RW |
| h | 1 | 64 × 16 | 1 R + 1 W |

SRAM: 201,728 bits.

## One GRU block step vs gru 4x4 (both measured RTL + same synthesis flow)

| | start to done (cycles) | with host I/O (cycles) | clock bound (ps) | time (µs) | logic area (µm²) | SRAM bits | config ROM bits |
|---|---|---|---|---|---|---|---|
| gru 4x4 (main) | 19,413 | 19,541 | 3535 | 69.07 | 186,895 | 345,088 | 10,482 |
| weight-stationary 4x4 | 817 | 945 | 1344 | 1.27 | 71,909 | 201,728 | 0 |

Speedup: **54.4×** in time (20.7× in cycles); gru 4x4 has 2.6× the logic area, so performance per logic area is 141.4×. A full GRU step (8 blocks): 1.27 µs with 8 arrays, 10.16 µs on one array holding all 8 blocks' weights (gru 4x4: 69.07 / 552.58 µs). Host I/O is main's convention (2B words at 1 word per cycle, not overlapped).
