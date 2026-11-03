# CGRA-ME ILP-mapper attempts (Step 3)

Machine-written by `cgra/map.py` from `cgra/attempts_ilp.yaml` (CGRA-ME 2.0.1 with `cgra/cgra-me.patch`). Utilization counts every context of the MRRG: ALU = PE function units, mem = memory-port units, routing = routing nodes. Kernel cycles: measured in the functional testbench, array cycles from release to the first drain-marker store, minus II.

| Kernel | Architecture | Mapper | II | Status | Ops / consts / mem ops | ALU util | Mem util | Routing util | Bitstream bits | Map time (s) | Testbench | Kernel cycles |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gru_mac1 | hycube rows=4 cols=4 | ILPHeuristicMapper | 1 | mapped | 16 / 8 / 3 | 81.2% | 75.0% | 32.7% | 1097 | 25.2 | PASS | 4172 |
| gru_pre | hycube rows=4 cols=4 | ILPHeuristicMapper | 2 | failed | 26 / 14 / 4 | - | - | - |  | 571.6 | - |  |
| gru_act | hycube rows=4 cols=4 | ILPHeuristicMapper | 5 | failed | 38 / 20 / 4 | - | - | - |  | 679.8 | - |  |
| gru_rc | hycube rows=4 cols=4 | ILPHeuristicMapper | 2 | failed | 33 / 25 / 3 | - | - | - |  | 605.3 | - |  |
| gru_blend | hycube rows=4 cols=4 | ILPHeuristicMapper | 3 | failed | 36 / 25 / 4 | - | - | - |  | 613.0 | - |  |
| gemv | hycube rows=4 cols=4 | ILPHeuristicMapper | 1 | mapped | 13 / 7 / 2 | 68.8% | 50.0% | 27.5% | 1097 | 6.2 | - |  |
| fir | hycube rows=4 cols=4 | ILPHeuristicMapper | 2 | mapped | 19 / 13 / 4 | 46.9% | 50.0% | 18.8% | 2194 | 35.0 | - |  |
| atax | hycube rows=4 cols=4 | ILPHeuristicMapper | 1 | mapped | 9 / 3 / 3 | 37.5% | 75.0% | 17.6% | 1097 | 22.0 | - |  |
| gru_mac1 | hycube rows=8 cols=8 | ILPHeuristicMapper | 1 | mapped | 16 / 8 / 3 | 20.3% | 37.5% | 10.8% | 4289 | 47.5 | PASS | 4171 |
| gemv | hycube rows=8 cols=8 | ILPHeuristicMapper | 1 | mapped | 13 / 7 / 2 | 17.2% | 25.0% | 8.5% | 4289 | 36.2 | - |  |
| fir | hycube rows=8 cols=8 | ILPHeuristicMapper | 1 | mapped | 19 / 13 / 4 | 23.4% | 50.0% | 10.8% | 4289 | 138.1 | - |  |
| atax | hycube rows=8 cols=8 | ILPHeuristicMapper | 1 | mapped | 9 / 3 / 3 | 9.4% | 37.5% | 4.8% | 4289 | 23.9 | - |  |
| gru_mac | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ILPHeuristicMapper | 2 | failed | 29 / 15 / 7 | - | - | - |  | 609.6 | - |  |
| gru_gate_r_x | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ILPHeuristicMapper | 3 | failed | 30 / 18 / 7 | - | - | - |  | 604.5 | - |  |
| gru_gate_h_x | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ILPHeuristicMapper | 2 | failed | 28 / 17 / 6 | - | - | - |  | 601.5 | - |  |
| gemv | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ILPHeuristicMapper | 1 | mapped | 13 / 7 / 2 | 45.8% | 25.0% | 24.1% | 1165 | 1.3 | - |  |
| fir | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ILPHeuristicMapper | 1 | failed | 19 / 13 / 4 | - | - | - |  | 600.7 | - |  |
| atax | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ILPHeuristicMapper | 1 | mapped | 9 / 3 / 3 | 25.0% | 37.5% | 15.8% | 1165 | 16.4 | - |  |
| gru_mac1 | hycube rows=4 cols=4 | ILPMapper | 1 | failed (timeout) | 16 / 8 / 3 | - | - | - |  | 600.0 | - |  |
| gemv | hycube rows=4 cols=4 | ILPMapper | 1 | mapped | 13 / 7 / 2 | 68.8% | 50.0% | 30.5% | 1097 | 36.2 | - |  |
| fir | hycube rows=4 cols=4 | ILPMapper | 2 | failed (timeout) | 19 / 13 / 4 | - | - | - |  | 600.0 | - |  |
| atax | hycube rows=4 cols=4 | ILPMapper | 1 | mapped | 9 / 3 / 3 | 37.5% | 75.0% | 14.6% | 1097 | 39.9 | - |  |
