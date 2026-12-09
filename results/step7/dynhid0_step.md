# Step 7: dyn/dynhid0 (dense layer, RMSNorm, SiLU) on main's arrays

Machine-written by `explore/dynhid0/compose.py` from `results/step7/dynhid0_map.csv` and main's Step 5 results. A theoretical exploration: no golden model, no RTL run of the step.

Layer: dyn/dynhid0, one block: 256 inputs, 64 outputs, 16,384 multiply-accumulates, then RMSNorm and SiLU. Kernels mapped with CGRA-ME 2.0.1 (ClusteredMapper) on the arrays exactly as main generates them and simulated one by one on the generated RTL (`dynhid0_map.md`). The cycles of the block step are composed from those runs in main's accounting; the step as a whole has not been run in RTL.

| | HyCUBE 4x4 | HyCUBE 8x8 | gru 4x4 |
| --- | --- | --- | --- |
| Dense kernel: outputs per iteration, II | 3, II 1 | 6, II 1 | 4, II 1 |
| Pre-activation kernel, II | wm_pre, II 2 | wm_pre, II 2 | wm_pre_x, II 2 |
| Normalize + SiLU kernel, II | wm_normact, II 4 | wm_normact, II 2 | wm_normact_x, II 3 |
| Contexts needed / built on main | 4 / 5 | 2 / 2 | 3 / 3 |
| Kernel runs | 24 | 13 | 18 |
| Configuration loads x chain bits | 3 x 5,483 = 16,449 | 3 x 8,577 = 25,731 | 3 x 3,494 = 10,482 |
| Kernel runs, cycles | 6,247 | 3,217 | 4,576 |
| Controller overhead | 1,812 | 980 | 1,359 |
| **Block step, composed** | **24,508** | **29,928** | **16,417** |
| Configuration share | 67.1% | 86.0% | 63.8% |
| Speed vs HyCUBE 4x4 | 1.00x | 0.82x | 1.49x |
| Slowest path (ps), block step at that clock (us) | 2311, 56.6 | 1715, 51.3 | 3535, 58.0 |
| Area x time vs HyCUBE 4x4 | 1.00 | 3.07 | 1.12 |
| Multiply-accumulates per cycle inside the dense runs | 2.82 | 5.64 | 3.88 |
| For comparison: main's GRU block step, measured | 48,235 | 65,791 | 19,413 |

## Every mapping attempt

| array | kernel | II | result | RTL test |
| --- | --- | --- | --- | --- |
| HyCUBE 4x4 | wm_mac3 | 1 | mapped | PASS |
| HyCUBE 4x4 | wm_mac4 | 1 | failed: Impossible to place op i18_load(load) | - |
| HyCUBE 4x4 | wm_pre | 2 | mapped | PASS |
| HyCUBE 4x4 | wm_normact | 3 | failed (timeout) | - |
| HyCUBE 4x4 | wm_normact | 4 | mapped | PASS |
| HyCUBE 8x8 | wm_mac4 | 1 | mapped | PASS |
| HyCUBE 8x8 | wm_mac3 | 1 | mapped | PASS |
| HyCUBE 8x8 | wm_mac5 | 1 | mapped | PASS |
| HyCUBE 8x8 | wm_mac6 | 1 | mapped | PASS |
| HyCUBE 8x8 | wm_mac7 | 1 | failed (timeout) | - |
| HyCUBE 8x8 | wm_pre | 1 | mapped | FAIL |
| HyCUBE 8x8 | wm_pre | 2 | mapped | PASS |
| HyCUBE 8x8 | wm_normact | 1 | failed (timeout) | - |
| HyCUBE 8x8 | wm_normact | 2 | mapped | PASS |
| gru 4x4 | wm_mac4 | 1 | mapped | PASS |
| gru 4x4 | wm_mac5 | 1 | failed: [ERROR] ERR: net: i13_load_out could not be routed | - |
| gru 4x4 | wm_mac6 | 1 | failed: Impossible to place op shlshl(shl) | - |
| gru 4x4 | wm_pre_x | 1 | failed (timeout) | - |
| gru 4x4 | wm_pre_x | 2 | mapped | PASS |
| gru 4x4 | wm_normact_x | 1 | failed: Impossible to place op shr9ashr(ashr) | - |
| gru 4x4 | wm_normact_x | 2 | failed (timeout) | - |
| gru 4x4 | wm_normact_x | 3 | mapped | PASS |
| gru 4x4 | wm_normact_x | 4 | mapped | PASS |

An array is charged with its own scan chain as main built it when the kernels fit its contexts; otherwise with one chain of the contexts the layer needs. Logic area and slowest path are main's (results/step5/synth.json) and do not include an added context.
