# One Linear -> RMSNorm -> SiLU layer on main's arrays as built

<!-- Written by multiwm/cgra/explore.py from multiwm/cgra/jobs_layer.yaml. Do not edit. -->

CGRA-ME 2.0.1 with `cgra/cgra-me.patch`, ClusteredMapper (seed 10), 90 s per attempt unless the job sets its own. A failed or timed-out attempt is a result of the sweep; a longer search might still map it. PE and port use count every context. Kernel cycles: RTL simulation of the generated array, cycles from release until the result is complete, for the stated number of loop iterations (dummy included).

| kernel | architecture | PEs / ports | II | status | PE ops / memory ops | in / out pins | PE use | port use | bitstream bits | map time (s) | RTL test | iterations | kernel cycles |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| wm_mac4 | gru rows=4 cols=4 mac_cols=1 act_cols=1 | 24 / 8 | 1 | mapped | 15 / 5 | 2 / 4 | 62% | 62% | 1165 | 115.5 | PASS | 97 | 104 |
| wm_pre_x | gru rows=4 cols=4 mac_cols=1 act_cols=1 | 24 / 8 | 1 | failed (timeout) | 15 / 3 | 3 / 2 | - | - |  | 121.1 | - |  |  |
| wm_pre_x | gru rows=4 cols=4 mac_cols=1 act_cols=1 | 24 / 8 | 2 | mapped | 15 / 3 | 3 / 2 | 31% | 19% | 2330 | 14.0 | PASS | 65 | 139 |
| wm_normact_x | gru rows=4 cols=4 mac_cols=1 act_cols=1 | 24 / 8 | 1 | failed: Impossible to place op shr9ashr(ashr) | 23 / 5 | 6 / 0 | - | - |  | 0.1 | - |  |  |
| wm_normact_x | gru rows=4 cols=4 mac_cols=1 act_cols=1 | 24 / 8 | 2 | failed (timeout) | 23 / 5 | 6 / 0 | - | - |  | 124.6 | - |  |  |
| wm_normact_x | gru rows=4 cols=4 mac_cols=1 act_cols=1 | 24 / 8 | 3 | mapped | 23 / 5 | 6 / 0 | 32% | 21% | 3495 | 190.2 | PASS | 65 | 213 |
| wm_normact_x | gru rows=4 cols=4 mac_cols=1 act_cols=1 | 24 / 8 | 4 | mapped | 23 / 5 | 6 / 0 | 24% | 16% | 4659 | 8.1 | PASS | 65 | 276 |
| wm_mac3 | hycube rows=4 cols=4 | 16 / 4 | 1 | mapped | 12 / 4 | 2 / 3 | 75% | 100% | 1097 | 0.9 | PASS | 97 | 104 |
| wm_mac4 | hycube rows=4 cols=4 | 16 / 4 | 1 | failed: Impossible to place op i18_load(load) | 15 / 5 | 2 / 4 | - | - |  | 0.0 | - |  |  |
| wm_pre | hycube rows=4 cols=4 | 16 / 4 | 2 | mapped | 23 / 3 | 3 / 2 | 72% | 38% | 2194 | 3.4 | PASS | 65 | 145 |
| wm_normact | hycube rows=4 cols=4 | 16 / 4 | 3 | failed (timeout) | 42 / 5 | 6 / 0 | - | - |  | 99.2 | - |  |  |
| wm_normact | hycube rows=4 cols=4 | 16 / 4 | 4 | mapped | 42 / 5 | 6 / 0 | 66% | 31% | 4387 | 17.7 | PASS | 65 | 294 |
| wm_mac4 | hycube rows=8 cols=8 | 64 / 8 | 1 | mapped | 15 / 5 | 2 / 4 | 23% | 62% | 4289 | 12.3 | PASS | 97 | 104 |
| wm_mac3 | hycube rows=8 cols=8 | 64 / 8 | 1 | mapped | 12 / 4 | 2 / 3 | 19% | 50% | 4289 | 7.2 | PASS | 97 | 104 |
| wm_pre | hycube rows=8 cols=8 | 64 / 8 | 1 | mapped | 23 / 3 | 3 / 2 | 36% | 38% | 4289 | 14.7 | FAIL | 65 | 82 |
| wm_normact | hycube rows=8 cols=8 | 64 / 8 | 1 | failed (timeout) | 42 / 5 | 6 / 0 | - | - |  | 151.7 | - |  |  |
| wm_normact | hycube rows=8 cols=8 | 64 / 8 | 2 | mapped | 42 / 5 | 6 / 0 | 33% | 31% | 8578 | 76.5 | PASS | 65 | 168 |
| wm_pre | hycube rows=8 cols=8 | 64 / 8 | 2 | mapped | 23 / 3 | 3 / 2 | 18% | 19% | 8578 | 17.0 | PASS | 65 | 145 |
| wm_mac5 | hycube rows=8 cols=8 | 64 / 8 | 1 | mapped | 18 / 6 | 2 / 5 | 28% | 75% | 4289 | 3.0 | PASS | 97 | 104 |
| wm_mac6 | hycube rows=8 cols=8 | 64 / 8 | 1 | mapped | 21 / 7 | 2 / 6 | 33% | 88% | 4289 | 22.0 | PASS | 97 | 104 |
| wm_mac7 | hycube rows=8 cols=8 | 64 / 8 | 1 | failed (timeout) | 24 / 8 | 2 / 7 | - | - |  | 306.8 | - |  |  |
| wm_mac5 | gru rows=4 cols=4 mac_cols=1 act_cols=1 | 24 / 8 | 1 | failed: [ERROR] ERR: net: i13_load_out could not be routed | 18 / 6 | 2 / 5 | - | - |  | 465.6 | - |  |  |
| wm_mac6 | gru rows=4 cols=4 mac_cols=1 act_cols=1 | 24 / 8 | 1 | failed: Impossible to place op shlshl(shl) | 21 / 7 | 2 / 6 | - | - |  | 0.0 | - |  |  |
