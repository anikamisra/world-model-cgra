# CGRA-ME ILP-mapper attempts (Step 3)

Machine-written by `cgra/map.py` from `cgra/attempts_ilp.yaml` (CGRA-ME 2.0.1 with `cgra/cgra-me.patch`). Utilization counts every context of the MRRG: ALU = PE function units, mem = memory-port units, routing = routing nodes. Kernel cycles: measured in the functional testbench, array cycles from release to the first drain-marker store, minus II.

| Kernel | Architecture | Mapper | II | Status | Ops / consts / mem ops | ALU util | Mem util | Routing util | Bitstream bits | Map time (s) | Testbench | Kernel cycles |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gru_mac1 | hycube rows=4 cols=4 | ILPHeuristicMapper | 1 | mapped | 16 / 8 / 3 | 81.2% | 75.0% | 30.3% | 1097 | 8.2 | PASS | 4170 |
| gru_pre | hycube rows=4 cols=4 | ILPHeuristicMapper | 2 | failed | 26 / 14 / 4 | - | - | - |  | 531.0 | - |  |
| gru_act | hycube rows=4 cols=4 | ILPHeuristicMapper | 5 | failed | 38 / 20 / 4 | - | - | - |  | 680.1 | - |  |
| gru_rc | hycube rows=4 cols=4 | ILPHeuristicMapper | 2 | failed | 33 / 25 / 3 | - | - | - |  | 604.3 | - |  |
| gru_blend | hycube rows=4 cols=4 | ILPHeuristicMapper | 3 | failed | 36 / 25 / 4 | - | - | - |  | 613.3 | - |  |
| gemv | hycube rows=4 cols=4 | ILPHeuristicMapper | 1 | mapped | 13 / 7 / 2 | 68.8% | 50.0% | 22.4% | 1097 | 5.5 | - |  |
| fir | hycube rows=4 cols=4 | ILPHeuristicMapper | 2 | mapped | 19 / 13 / 4 | 46.9% | 50.0% | 20.9% | 2194 | 21.3 | - |  |
| atax | hycube rows=4 cols=4 | ILPHeuristicMapper | 1 | mapped | 9 / 3 / 3 | 37.5% | 75.0% | 18.6% | 1097 | 3.2 | - |  |
| gru_mac1 | hycube rows=8 cols=8 | ILPHeuristicMapper | 1 | mapped | 16 / 8 / 3 | 20.3% | 37.5% | 10.3% | 4289 | 113.3 | PASS | 4171 |
| gemv | hycube rows=8 cols=8 | ILPHeuristicMapper | 1 | mapped | 13 / 7 / 2 | 17.2% | 25.0% | 8.5% | 4289 | 37.1 | - |  |
| fir | hycube rows=8 cols=8 | ILPHeuristicMapper | 1 | mapped | 19 / 13 / 4 | 23.4% | 50.0% | 9.7% | 4289 | 39.7 | - |  |
| atax | hycube rows=8 cols=8 | ILPHeuristicMapper | 1 | mapped | 9 / 3 / 3 | 9.4% | 37.5% | 5.2% | 4289 | 24.4 | - |  |
| gru_mac | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ILPHeuristicMapper | 2 | failed | 29 / 15 / 7 | - | - | - |  | 604.0 | - |  |
| gru_gate_r_x | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ILPHeuristicMapper | 3 | failed | 30 / 18 / 7 | - | - | - |  | 639.3 | - |  |
| gru_gate_h_x | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ILPHeuristicMapper | 2 | failed | 28 / 17 / 6 | - | - | - |  | 602.9 | - |  |
| gemv | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ILPHeuristicMapper | 1 | mapped | 13 / 7 / 2 | 45.8% | 25.0% | 25.2% | 1165 | 1.5 | - |  |
| fir | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ILPHeuristicMapper | 1 | mapped | 19 / 13 / 4 | 62.5% | 50.0% | 30.8% | 1165 | 94.4 | - |  |
| atax | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ILPHeuristicMapper | 1 | mapped | 9 / 3 / 3 | 25.0% | 37.5% | 15.8% | 1165 | 25.8 | - |  |
| gru_mac1 | hycube rows=4 cols=4 | ILPMapper | 1 | failed (timeout) | 16 / 8 / 3 | - | - | - |  | 600.0 | - |  |
| gemv | hycube rows=4 cols=4 | ILPMapper | 1 | mapped | 13 / 7 / 2 | 68.8% | 50.0% | 20.7% | 1097 | 264.8 | - |  |
| fir | hycube rows=4 cols=4 | ILPMapper | 2 | failed (timeout) | 19 / 13 / 4 | - | - | - |  | 600.0 | - |  |
| atax | hycube rows=4 cols=4 | ILPMapper | 1 | failed (timeout) | 9 / 3 / 3 | - | - | - |  | 600.0 | - |  |
