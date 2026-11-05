# Step 5 summary: verification and evaluation

Machine-written by `eval/plots.py` from `results/step5/{regression.json,cycles.csv,synth.json}`, `results/step3/mapping.csv` and `results/step2/baseline.json`. Plots: `cycles.png`, `area.png`, `generic_kernels.png`. Power and energy: not measured.

## Verification (`regression.md`)

| Array | Vector files | Block steps | h words checked | Mismatches | Result |
| --- | --- | --- | --- | --- | --- |
| hycube4 | 38 | 332 | 21248 | 0 | PASS |
| hycube8 | 38 | 332 | 21248 | 0 | PASS |
| gru4 | 38 | 332 | 21248 | 0 | PASS |

Blocks: 0. Every committed directed case and closed-loop rollout, each run as one rollout without the host rewriting h, bit-exact against golden.fixed.

## GRU step: generic vs specialized

| Array | Cycles per block step (with host) | Full step (8 blocks) | 15-step rollout | Speedup vs hycube4 | Area: array + controller (um^2) | Area x cycles vs hycube4 | Slowest module path (ps) | Area x time vs hycube4 (at that path) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| hycube4 | 48,363 | 386,904 | 5,803,560 | 1.00x | 170,912 | 1.00 | 2311 | 1.00 |
| hycube8 | 65,919 | 527,352 | 7,910,280 | 0.73x | 579,471 | 4.62 | 1715 | 3.43 |
| gru4 | 19,541 | 156,328 | 2,344,920 | 2.47x | 186,895 | 0.44 | 3535 | 0.68 |

Full step: 8 block runs, one array instance per block with its W_k resident (spec §3.4), so it is 8 x the block step in array-cycles (`cycles.md`). Area x cycles: standard-cell area times cycles per block step, relative to hycube4 (lower is better; cells only, no SRAM, wiring or clock). The slowest module path is a lower bound on the clock period (`synth.md`): gru's fused multiply-add PE lengthens it, so the time comparison (area x cycles x that path) favours gru less than the cycle count does.

Kernel utilization on each array (`results/step3/mapping.md`): ALU / memory-port / routing.

| Array | Kernel | II | ALU | Mem | Routing |
| --- | --- | --- | --- | --- | --- |
| hycube4 | `gru_mac1` | 1 | 81.2% | 75.0% | 30.8% |
| hycube4 | `gru_pre` | 2 | 68.8% | 50.0% | 22.7% |
| hycube4 | `gru_act` | 5 | 42.5% | 20.0% | 15.2% |
| hycube4 | `gru_rc` | 2 | 93.8% | 37.5% | 29.6% |
| hycube4 | `gru_blend` | 3 | 66.7% | 33.3% | 21.8% |
| hycube8 | `gru_mac1` | 1 | 20.3% | 37.5% | 7.6% |
| hycube8 | `gru_pre` | 1 | 34.4% | 50.0% | 14.9% |
| hycube8 | `gru_act` | 2 | 26.6% | 25.0% | 14.3% |
| hycube8 | `gru_rc` | 1 | 46.9% | 37.5% | 20.1% |
| hycube8 | `gru_blend` | 2 | 25.0% | 25.0% | 10.3% |
| hycube8 | `gru_mac` | 2 | 17.2% | 43.8% | 7.1% |
| gru4 | `gru_mac` | 2 | 45.8% | 43.8% | 22.7% |
| gru4 | `gru_gate_r_x` | 3 | 31.9% | 29.2% | 12.4% |
| gru4 | `gru_gate_h_x` | 2 | 45.8% | 37.5% | 22.4% |

## Generic kernels

| Kernel | hycube4: II / ALU / mem / routing | hycube8: II / ALU / mem / routing | gru4: II / ALU / mem / routing |
| --- | --- | --- | --- |
| GEMV | 1 / 68.8% / 50.0% / 18.9% | 1 / 17.2% / 25.0% / 5.9% | 1 / 45.8% / 25.0% / 19.2% |
| FIR | 2 / 46.9% / 50.0% / 13.6% | 1 / 23.4% / 50.0% / 7.8% | 1 / 62.5% / 50.0% / 26.9% |
| ATAX | 1 / 37.5% / 75.0% / 15.7% | 1 / 9.4% / 37.5% / 5.6% | 1 / 25.0% / 37.5% / 15.7% |

Array area as above; the generic kernels need no controller or configuration ROM of the GRU schedule.

## Reference: server CPU and H100 (a different platform, `results/step2/baseline.md`)

JAX jit, float32, one GRU block step (B = 64): batch 1 per call, batch 1,024 per sample. CGRA columns: cycles per block step (with host) at the slowest module path's clock, an optimistic bound (the real period is longer), one array instance, int16 fixed point.

| Platform | Block step, batch 1 (us) | Block step, per sample at batch 1,024 (us) |
| --- | --- | --- |
| CPU: Intel(R) Xeon(R) Platinum 8468 (16 CPUs available), JAX jit | 9.57 | 0.1147 |
| GPU: NVIDIA H100 80GB HBM3, 595.71.05 (CUDA), JAX jit | 37.82 | 0.0450 |
| CGRA hycube4 at <= 433 MHz (bound) | >= 111.8 | >= 111.8 (no batching) |
| CGRA hycube8 at <= 583 MHz (bound) | >= 113.1 | >= 113.1 (no batching) |
| CGRA gru4 at <= 283 MHz (bound) | >= 69.1 | >= 69.1 (no batching) |
