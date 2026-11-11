# gru 4x4: where a block step goes, and what each change buys (size1m)

<!-- Written by fullstep/eval/gru4_improve.py. Do not edit. -->

## gru_mac ops by role (results/step3/dfg/gru_mac.dot)

| role | ops |
|---|---|
| address generation (loads) | 11 |
| datapath: load (x or W) | 4 |
| running sums: address | 4 |
| running sums: store | 3 |
| datapath: multiply | 3 |
| datapath: accumulate | 3 |
| loop control | 1 |
| **mapped ops** | **29** |

## Configuration options, per block step

| option | cycles | context slots per PE | extra config bits (approx.) |
|---|---|---|---|
| 1-bit scan chain, reloaded at every kernel switch (main) | 10,482 | 3 | 0 |
| 32-bit config bus from the same on-chip ROM | 330 | 3 | 0 |
| main's 3 kernels resident (II 2+3+2 = 7 context slots), switched by the context sequencer | 3 | 7 | 4,659 |
| A2's 2 kernels resident (MAC II 1 + fused gate II 2 = 3 slots, as today) | 2 | 3 | 0 |

Chain: 3,494 bits for 3 contexts; extra bits scale the chain by the added context slots (an approximation: some chain bits are not per context).

## Design points, one block step (cycles)

| | change | config | MAC | gates | run overhead | host | **total** | MAC/cycle | MAC II | path (ps) | time (µs) | speedup (time) | SRAM accesses | 8 blocks on one array |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A0 | gru 4x4 on main (measured) | 10,482 | 8,329 | 344 | 258 | 128 | **19,541** | 1.48 | 2 | 3535 | 69.07 | 1.0× | 29,965 | 156,328 |
| A1 | + resident configurations, hardware trip counts | 3 | 8,201 | 339 | 6 | 128 | **8,677** | 1.50 | 2 | 3535 | 30.67 | 2.3× | 29,504 | 69,416 |
| A2 | + address generators, accumulators instead of running sums | 2 | 4,105 | 140 | 4 | 128 | **4,379** | 2.99 | 1 | 2437 | 10.67 | 6.5× | 16,896 | 35,032 |
| A3 | + two 16-bit weights per word, two-lane MAC PEs | 2 | 2,057 | 140 | 4 | 128 | **2,331** | 5.97 | 1 | 2437 | 5.68 | 12.2× | 8,704 | 18,648 |
| A4 | weight-stationary 4x4, gating unit overlapped | 0 | 784 | 28 | 2 | 128 | **942** | 15.67 | 1 | 1430 | 1.35 | 51.3× | 12,672 | 7,536 |

A0 is main's measured RTL (results/step5/cycles.csv, synth.json). A1–A4 are cumulative model points: kernel cycles = II × trip count + the pipeline fill measured on main; the path is main's measured MAC PE (A0, A1), main's plain PE once the multiplier output is registered (A2, A3), and rc_cgra's synthesized critical path (A4). SRAM accesses = scratchpad (A0–A3) or weight-bank (A4) reads and writes per block step. A full GRU step is 8 block steps: with 8 array instances (main's spec) its latency is one block step; on one array that holds all 8 blocks' weights it is the last column (cycles).
