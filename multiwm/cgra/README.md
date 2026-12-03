# A second kernel on the three arrays: the layer in front of the GRU

The GRU block step (`cgra/`, `rtl/`, `results/`) is one kernel of DreamerV3's world model. This directory asks
whether another one maps onto the same CGRAs, unchanged: a dense layer followed by RMSNorm and SiLU. 11 of the 15
layers of an acting step have that shape. The instance is the largest of them, `dynhid0`, the last layer in front of
the GRU in `RSSM._core` (one block: 256 inputs → 64 outputs, 16,384 multiply-accumulates). Its output is the GRU's
input x of that block.

## Result

All three kernels map on HyCUBE 4×4, HyCUBE 8×8 and gru 4×4 exactly as `cgra/mappings.yaml` generates them, within
the contexts those arrays have, and every mapping used passes its RTL test.

| | HyCUBE 4×4 | HyCUBE 8×8 | gru 4×4 |
| --- | --- | --- | --- |
| Dense kernel: outputs per iteration, II | 3, II 1 | 6, II 1 | 4, II 1 |
| Pre-activation kernel, II | 2 | 2 | 2 |
| Normalize + SiLU kernel, II | 4 | 2 | 3 |
| Block step, composed (cycles) | 24,508 | 29,928 | 16,417 |
| Share spent loading configurations | 67.1% | 86.0% | 63.8% |
| Speed vs HyCUBE 4×4 (GRU block step) | 1.00× (1.00×) | 0.82× (0.73×) | 1.49× (2.47×) |
| Block step at the slowest path (µs) | 56.6 | 51.3 | 58.0 |
| Area × time vs HyCUBE 4×4 (GRU block step) | 1.00 (1.00) | 3.07 (3.43) | 1.12 (0.68) |

Full tables: [`../results/layer_on_main.md`](../results/layer_on_main.md) (the composed step) and
[`../results/cgrame_layer_map.md`](../results/cgrame_layer_map.md) (every mapping attempt, including the failed ones).

## What is measured and what is not

- **Measured:** each kernel mapped with CGRA-ME 2.0.1 (ClusteredMapper) and simulated on the RTL CGRA-ME generates,
  against the natively compiled kernel.
- **Composed:** the cycles of the block step. They are built from those kernel runs in the accounting of the GRU step:
  kernel run = II × iterations + the measured pipeline fill; controller overhead per run = II + (8 II + 64) + 1;
  configuration = 3 loads × the array's scan chain. `layer_on_main.py` checks that this overhead formula reproduces the
  measured overhead of the GRU step on all three arrays.
- **Not done:** an RTL run of the whole step. `rtl/gru_block.sv` has no schedule for these kernels, and the dense
  kernel hands its sums over on IO pins, which the controller would have to store in the scratchpad.
- **Not checked:** the kernels against a fixed-point golden model of this layer. The RTL tests compare with the C.
- The RMSNorm of `dynhid0` runs over all 8 blocks (512 values). Its reciprocal RMS is one scalar per layer, and the
  host computes it from the sums of squares between the second and the third kernel.
- One mapping is not used: `wm_pre` at II 1 on HyCUBE 8×8 maps but fails its RTL test (both sums wrong); II 2 passes.

## Files

| | |
| --- | --- |
| `kernels/wm_mac<U>.c` | dense layer: U outputs per run share the input vector (written by `kernels/gen_mac.py`) |
| `kernels/wm_pre.c` | sums + bias → 16-bit pre-activations; sum and sum of squares on output pins |
| `kernels/wm_normact.c` | scale by the reciprocal RMS and the learned gain, then y · gate(y) from a table (SiLU) |
| `kernels/wm_native.c`, `kernels/wm_kernel.h` | the same C compiled natively: the reference of the RTL tests |
| `jobs_layer.yaml` | the kernels, the three arrays and every mapping attempt of this study |
| `explore.py` | runs a job file through the flow of `cgra/map.py`; a failed attempt is a row, not an error |
| `run_tb.py`, `test_wm_kernel.py` | RTL test of one mapping (Verilator + cocotb) |
| `../eval/layer_on_main.py` | composes the block step from the mapping results and `results/step5/` |

The other kernels in `kernels/` (`wm_pwl`, `wm_max2`, `wm_gsub`, `wm_cumsum`, `wm_count`, `wm_mul`, `wm_gmax*`) are
for the softmax and the sampling; `wm_native.c` includes them, and this study does not map them.

## Reproduce

In the hardware container (CGRA-ME built, as for `make verify-step3`):

    python3 multiwm/cgra/explore.py --jobs-file multiwm/cgra/jobs_layer.yaml --tb --workers 2 --out cgrame_layer_map
    python3 multiwm/eval/layer_on_main.py

The first command takes about 40 minutes on 2 cores (the longest searches are given 600 s). The second needs no
tools: it reads `multiwm/results/cgrame_layer_map.csv` and `results/step5/`.
