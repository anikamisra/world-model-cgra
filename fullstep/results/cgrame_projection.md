# Projection: the full acting step on the CGRA-ME arrays of `main`

<!-- Written by fullstep/eval/cgrame_projection.py. Do not edit. -->

Optimistic by construction (see the script docstring): every layer at the measured GRU MAC rate, every elementwise kernel at the measured gate-kernel cost per element, blocks batched per configuration, no cost for the new custom ops. Configuration = whole scan chain per kernel change, 1 bit/cycle.

Dense MACs per acting step: 375,424; kernel runs per step in this program: 44.

| | gru 4×4 | HyCUBE 4×4 |
|---|---|---|
| MAC kernel (measured on the GRU) | gru_mac | gru_mac1 |
| MACs per cycle | 1.48 | 0.98 |
| elementwise cycles per element per kernel | 2.69 | 3.40 |
| scan-chain bits per configuration load | 3,494 | 5,483 |
| configuration loads per acting step | 44 | 44 |
| MAC cycles | 254,468 | 382,115 |
| elementwise cycles | 9,815 | 12,411 |
| configuration cycles | 153,736 | 241,252 |
| controller overhead cycles | 3,784 | 3,904 |
| **total cycles, one array** | **421,803** | **639,682** |
| configuration share | 36% | 38% |
| slowest module path (ps) | 3535 | 2311 |
| time per acting step at that bound, one array | 1491 µs | 1478 µs |
| total cycles, 8 arrays (work split 8 ways, loads not) | 190,555 | 294,472 |
| time, 8 arrays | 674 µs | 681 µs |

## Kernel runs of one acting step (program order)

| # | kind | what | elements |
|---|---|---|---|
| 1 | elementwise | symlog | 24 |
| 2 | elementwise | rng | 38 |
| 3 | mac | enc/mlp0 | - |
| 4 | elementwise | enc/mlp0 RMSNorm sum of squares | 64 |
| 5 | elementwise | enc/mlp0 RMSNorm apply + SiLU | 64 |
| 6 | mac | enc/mlp1 | - |
| 7 | elementwise | enc/mlp1 RMSNorm sum of squares | 64 |
| 8 | elementwise | enc/mlp1 RMSNorm apply + SiLU | 64 |
| 9 | mac | enc/mlp2 | - |
| 10 | elementwise | enc/mlp2 RMSNorm sum of squares | 64 |
| 11 | elementwise | enc/mlp2 RMSNorm apply + SiLU | 64 |
| 12 | mac | dyn/dynin0 | - |
| 13 | elementwise | dyn/dynin0 RMSNorm sum of squares | 64 |
| 14 | elementwise | dyn/dynin0 RMSNorm apply + SiLU | 64 |
| 15 | mac | dyn/dynin1 | - |
| 16 | elementwise | dyn/dynin1 RMSNorm sum of squares | 64 |
| 17 | elementwise | dyn/dynin1 RMSNorm apply + SiLU | 64 |
| 18 | mac | dyn/dynin2 | - |
| 19 | elementwise | dyn/dynin2 RMSNorm sum of squares | 64 |
| 20 | elementwise | dyn/dynin2 RMSNorm apply + SiLU | 64 |
| 21 | mac | dyn/dynhid0 | - |
| 22 | elementwise | dyn/dynhid0 RMSNorm sum of squares | 512 |
| 23 | elementwise | dyn/dynhid0 RMSNorm apply + SiLU | 512 |
| 24 | mac | dyn/dyngru | - |
| 25 | elementwise | GRU gate r | 512 |
| 26 | elementwise | GRU gate h | 512 |
| 27 | mac | dyn/obs0 | - |
| 28 | elementwise | dyn/obs0 RMSNorm sum of squares | 64 |
| 29 | elementwise | dyn/obs0 RMSNorm apply + SiLU | 64 |
| 30 | mac | dyn/obslogit | - |
| 31 | elementwise | softmax (max, exp, sum) | 128 |
| 32 | elementwise | inverse-CDF sample | 128 |
| 33 | mac | pol/mlp/linear0 | - |
| 34 | elementwise | pol/mlp/linear0 RMSNorm sum of squares | 64 |
| 35 | elementwise | pol/mlp/linear0 RMSNorm apply + SiLU | 64 |
| 36 | mac | pol/mlp/linear1 | - |
| 37 | elementwise | pol/mlp/linear1 RMSNorm sum of squares | 64 |
| 38 | elementwise | pol/mlp/linear1 RMSNorm apply + SiLU | 64 |
| 39 | mac | pol/mlp/linear2 | - |
| 40 | elementwise | pol/mlp/linear2 RMSNorm sum of squares | 64 |
| 41 | elementwise | pol/mlp/linear2 RMSNorm apply + SiLU | 64 |
| 42 | mac | pol/head/action/mean | - |
| 43 | mac | pol/head/action/stddev | - |
| 44 | elementwise | action head + Gaussian sample | 6 |
