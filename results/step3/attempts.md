# CGRA-ME mapping attempts (Step 3)

Machine-written by `cgra/map.py` from `cgra/attempts.yaml` (CGRA-ME 2.0.1 with `cgra/cgra-me.patch`). Utilization counts every context of the MRRG: ALU = PE function units, mem = memory-port units, routing = routing nodes. Kernel cycles: measured in the functional testbench, array cycles from release to the first drain-marker store, minus II.

| Kernel | Architecture | Mapper | II | Status | Ops / consts / mem ops | ALU util | Mem util | Routing util | Bitstream bits | Map time (s) | Testbench | Kernel cycles |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gru_pre | hycube rows=4 cols=4 | ClusteredMapper | 1 | failed: Impossible to place op and18and(and) | 26 / 14 / 4 | - | - | - |  | 0.2 | - |  |
| gru_act | hycube rows=4 cols=4 | ClusteredMapper | 4 | failed: [ERROR] ERR: net: shr3ashr_out could not be routed | 38 / 20 / 4 | - | - | - |  | 8.1 | - |  |
| gru_rc | hycube rows=4 cols=4 | ClusteredMapper | 1 | failed: Impossible to place op add31add(add) | 33 / 25 / 3 | - | - | - |  | 0.2 | - |  |
| gru_blend | hycube rows=4 cols=4 | ClusteredMapper | 2 | failed: Impossible to place op and28and(and) | 36 / 25 / 4 | - | - | - |  | 0.2 | - |  |
| gru_act | hycube rows=8 cols=8 | ClusteredMapper | 1 | failed: [ERROR] ERR: net: shr3ashr_out could not be routed | 38 / 20 / 4 | - | - | - |  | 228.6 | - |  |
| gru_blend | hycube rows=8 cols=8 | ClusteredMapper | 1 | failed (timeout) | 36 / 25 / 4 | - | - | - |  | 609.7 | - |  |
| gru_mac | hycube rows=8 cols=8 | ClusteredMapper | 1 | failed (timeout) | 29 / 15 / 7 | - | - | - |  | 604.1 | - |  |
| gru_mac | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ClusteredMapper | 1 | failed: Impossible to place op shl3shl(shl) | 29 / 15 / 7 | - | - | - |  | 0.2 | - |  |
| gru_gate_r_x | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ClusteredMapper | 2 | failed (timeout) | 30 / 18 / 7 | - | - | - |  | 601.7 | - |  |
| gru_gate_h_x | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ClusteredMapper | 1 | failed: Impossible to place op const1_dup0(const) | 28 / 17 / 6 | - | - | - |  | 0.2 | - |  |
| fir | hycube rows=4 cols=4 | ClusteredMapper | 1 | failed (timeout) | 19 / 13 / 4 | - | - | - |  | 600.3 | - |  |
| gemv | adres rows=4 cols=4 | ClusteredMapper | 1 | failed | 13 / 7 / 2 | - | - | - |  | 59.9 | - |  |
| gru_mac | hycube rows=4 cols=4 | ClusteredMapper | 2 | failed: [ERROR] ERR: net: i12_load_out could not be routed | 29 / 15 / 7 | - | - | - |  | 237.4 | - |  |
| gru_gate | hycube rows=8 cols=8 | ClusteredMapper | 3 | failed: Impossible to place op i17_load(load) | 212 / 141 / 17 | - | - | - |  | 2.0 | - |  |
| gru_gate_x | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ClusteredMapper | 3 | failed: Impossible to place op i63_load(load) | 49 / 28 / 11 | - | - | - |  | 0.3 | - |  |
| gru_mac1 | adres rows=4 cols=4 | ClusteredMapper | 2 | failed | 16 / 8 / 3 | - | - | - |  | 79.6 | - |  |
| gru_pre | adres rows=4 cols=4 | ClusteredMapper | 3 | failed | 26 / 14 / 4 | - | - | - |  | 212.1 | - |  |
| fir | adres rows=4 cols=4 | ClusteredMapper | 3 | failed | 19 / 13 / 4 | - | - | - |  | 112.4 | - |  |
| atax | adres rows=4 cols=4 | ClusteredMapper | 3 | failed | 9 / 3 / 3 | - | - | - |  | 22.4 | - |  |
| gru_mac | gru rows=4 cols=4 mac_cols=4 act_cols=4 | ClusteredMapper | 2 | mapped | 29 / 15 / 7 | 22.9% | 43.8% | 20.0% | 2722 | 284.0 | PASS | 8329 |
