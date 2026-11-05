# Native check of the C kernels (Step 3)

Machine-written by `cgra/native_check.py`: the CGRA-ME kernel C (`cgra/kernels/`), compiled with `clang -std=gnu11 -O2 -Wall -Werror native_test.c` (Ubuntu clang version 14.0.6), run on every committed vector file, every block, every step of the closed loop (h kept in memory), and compared with `golden.fixed` bit for bit.

| Gate variant | Kernels per step | Files | Block-steps checked | Mismatches |
| --- | --- | --- | --- | --- |
| full | gru_mac, gru_gate | 38 | 2656 | 0 |
| split | gru_mac, gru_gate_r, gru_gate_h | 38 | 2656 | 0 |
| micro | gru_mac1 x3, gru_pre x3, gru_act x3, gru_rc, gru_blend | 38 | 2656 | 0 |

| Source | Files | Steps per file | Block-steps per variant |
| --- | --- | --- | --- |
| imagine | 20 | 15 | 2400 |
| observe | 10 | 1 | 80 |
| directed | 8 | 1, 15 | 176 |

**PASS: bit-exact**
