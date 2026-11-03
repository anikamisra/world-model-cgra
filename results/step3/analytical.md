# Analytical cycle model (Step 3)

Machine-written by `eval/analytical_model.py` from `results/step3/mapping.csv` and the schedules in `cgra/mappings.yaml`. Kernel cycles = II x trip count per run; configuration = one scan-chain load (1 bit per cycle) per change of kernel; full step = 8 blocks; rollout = 15 steps.

| Array | Kernel runs per block step | Config loads | Block: kernel cycles | Block: measured | Block: config cycles | Full step: kernel | Full step: with config | 15-step rollout: with config | size12m block: kernel (projected) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| hycube4 (hycube rows=4 cols=4) | 11: gru_mac1 (II 1), gru_pre (II 2), gru_act (II 5), gru_rc (II 2), gru_blend (II 3) | 6 | 14170 | 14361 | 19744 | 113360 | 271312 | 4069680 | 204058 |
| hycube8 (hycube rows=8 cols=8) | 11: gru_mac1 (II 1), gru_pre (II 1), gru_act (II 2), gru_rc (II 1), gru_blend (II 2) | 6 | 13260 | 13479 | 38601 | 106080 | 414888 | 6223320 | 200460 |
| gru4 (gru rows=4 cols=4 mac_cols=1 act_cols=1) | 3: gru_mac (II 2), gru_gate_r_x (II 3), gru_gate_h_x (II 2) | 3 | 8645 | 8673 | 8155 | 69160 | 134400 | 2016000 | 198661 |

Speedup over hycube4 (its cycles / the array's cycles):

| Array | Full step: kernel | Full step: with config | size12m block: kernel |
| --- | --- | --- | --- |
| hycube4 | 1.00x | 1.00x | 1.00x |
| hycube8 | 1.07x | 0.65x | 1.02x |
| gru4 | 1.64x | 2.02x | 1.03x |

size12m: B = 256, same kernels and II; W (384 KB per block) streamed at 1 word per cycle per MAC run, so a MAC iteration costs max(II, W words per iteration / bandwidth).
