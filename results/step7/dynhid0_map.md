# Step 7: dyn/dynhid0 kernels on main's arrays as built

Machine-written by `explore/dynhid0/explore.py` from `explore/dynhid0/jobs.yaml`. CGRA-ME 2.0.1 with `cgra/cgra-me.patch`, ClusteredMapper (seed 10), 90 s per attempt unless the job sets its own. A failed or timed-out attempt is a result of the sweep; a longer search might still map it. PE and port use count every context. RTL test: the mapping simulated on the array CGRA-ME generates for it (Verilator), with random operands, against the same C compiled natively; there is no fixed-point golden model of this layer. Kernel cycles: array cycles from release until the result is complete (output pins settled, or the first drain store minus II), for the stated number of loop iterations (dummy included).

| kernel | architecture | PEs / ports | II | status | PE ops / memory ops | in / out pins | PE use | port use | bitstream bits | map time (s) | RTL test | iterations | kernel cycles |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| wm_mac4 | gru4 | 24 / 8 | 1 | mapped | 15 / 5 | 2 / 4 | 62% | 62% | 1165 | 93.0 | PASS | 97 | 104 |
| wm_pre_x | gru4 | 24 / 8 | 1 | failed (timeout) | 15 / 3 | 3 / 2 | - | - |  | 120.3 | - |  |  |
| wm_pre_x | gru4 | 24 / 8 | 2 | mapped | 15 / 3 | 3 / 2 | 31% | 19% | 2330 | 9.7 | PASS | 65 | 139 |
| wm_normact_x | gru4 | 24 / 8 | 1 | failed: Impossible to place op shr9ashr(ashr) | 23 / 5 | 6 / 0 | - | - |  | 0.3 | - |  |  |
| wm_normact_x | gru4 | 24 / 8 | 2 | failed (timeout) | 23 / 5 | 6 / 0 | - | - |  | 121.3 | - |  |  |
| wm_normact_x | gru4 | 24 / 8 | 3 | mapped | 23 / 5 | 6 / 0 | 32% | 21% | 3495 | 158.3 | PASS | 65 | 213 |
| wm_normact_x | gru4 | 24 / 8 | 4 | mapped | 23 / 5 | 6 / 0 | 24% | 16% | 4659 | 4.8 | PASS | 65 | 276 |
| wm_mac3 | hycube4 | 16 / 4 | 1 | mapped | 12 / 4 | 2 / 3 | 75% | 100% | 1097 | 0.7 | PASS | 97 | 104 |
| wm_mac4 | hycube4 | 16 / 4 | 1 | failed: Impossible to place op i18_load(load) | 15 / 5 | 2 / 4 | - | - |  | 0.3 | - |  |  |
| wm_pre | hycube4 | 16 / 4 | 2 | mapped | 23 / 3 | 3 / 2 | 72% | 38% | 2194 | 2.4 | PASS | 65 | 145 |
| wm_normact | hycube4 | 16 / 4 | 3 | failed (timeout) | 42 / 5 | 6 / 0 | - | - |  | 94.1 | - |  |  |
| wm_normact | hycube4 | 16 / 4 | 4 | mapped | 42 / 5 | 6 / 0 | 66% | 31% | 4387 | 11.2 | PASS | 65 | 294 |
| wm_mac4 | hycube8 | 64 / 8 | 1 | mapped | 15 / 5 | 2 / 4 | 23% | 62% | 4289 | 7.6 | PASS | 97 | 104 |
| wm_mac3 | hycube8 | 64 / 8 | 1 | mapped | 12 / 4 | 2 / 3 | 19% | 50% | 4289 | 4.9 | PASS | 97 | 104 |
| wm_pre | hycube8 | 64 / 8 | 1 | mapped | 23 / 3 | 3 / 2 | 36% | 38% | 4289 | 7.4 | FAIL | 65 | 82 |
| wm_normact | hycube8 | 64 / 8 | 1 | failed (timeout) | 42 / 5 | 6 / 0 | - | - |  | 159.1 | - |  |  |
| wm_normact | hycube8 | 64 / 8 | 2 | mapped | 42 / 5 | 6 / 0 | 33% | 31% | 8578 | 40.7 | PASS | 65 | 168 |
| wm_pre | hycube8 | 64 / 8 | 2 | mapped | 23 / 3 | 3 / 2 | 18% | 19% | 8578 | 9.0 | PASS | 65 | 145 |
| wm_mac5 | hycube8 | 64 / 8 | 1 | mapped | 18 / 6 | 2 / 5 | 28% | 75% | 4289 | 2.7 | PASS | 97 | 104 |
| wm_mac6 | hycube8 | 64 / 8 | 1 | mapped | 21 / 7 | 2 / 6 | 33% | 88% | 4289 | 19.8 | PASS | 97 | 104 |
| wm_mac7 | hycube8 | 64 / 8 | 1 | failed (timeout) | 24 / 8 | 2 / 7 | - | - |  | 303.2 | - |  |  |
| wm_mac5 | gru4 | 24 / 8 | 1 | failed: [ERROR] ERR: net: i13_load_out could not be routed | 18 / 6 | 2 / 5 | - | - |  | 440.6 | - |  |  |
| wm_mac6 | gru4 | 24 / 8 | 1 | failed: Impossible to place op shlshl(shl) | 21 / 7 | 2 / 6 | - | - |  | 0.2 | - |  |  |
