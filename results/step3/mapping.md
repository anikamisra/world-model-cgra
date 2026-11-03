# CGRA-ME mappings (Step 3)

Machine-written by `cgra/map.py` from `cgra/mappings.yaml` (CGRA-ME 2.0.1 with `cgra/cgra-me.patch`). Utilization counts every context of the MRRG: ALU = PE function units, mem = memory-port units, routing = routing nodes. Kernel cycles: measured in the functional testbench, array cycles from release to the first drain-marker store, minus II.

| Kernel | Architecture | Mapper | II | Status | Ops / consts / mem ops | ALU util | Mem util | Routing util | Bitstream bits | Map time (s) | Testbench | Kernel cycles |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gru_mac1 | hycube rows=4 cols=4 | ClusteredMapper | 1 | mapped | 16 / 8 / 3 | 81.2% | 75.0% | 30.8% | 1097 | 1.1 | PASS | 4169 |
| gru_pre | hycube rows=4 cols=4 | ClusteredMapper | 2 | mapped | 26 / 14 / 4 | 68.8% | 50.0% | 22.7% | 2194 | 3.3 | PASS | 146 |
| gru_act | hycube rows=4 cols=4 | ClusteredMapper | 5 | mapped | 38 / 20 / 4 | 42.5% | 20.0% | 15.2% | 5484 | 13.7 | PASS | 346 |
| gru_rc | hycube rows=4 cols=4 | ClusteredMapper | 2 | mapped | 33 / 25 / 3 | 93.8% | 37.5% | 29.6% | 2194 | 8.4 | PASS | 157 |
| gru_blend | hycube rows=4 cols=4 | ClusteredMapper | 3 | mapped | 36 / 25 / 4 | 66.7% | 33.3% | 21.8% | 3291 | 6.9 | PASS | 221 |
| gru_mac1 | hycube rows=8 cols=8 | ClusteredMapper | 1 | mapped | 16 / 8 / 3 | 20.3% | 37.5% | 7.6% | 4289 | 2.4 | PASS | 4169 |
| gru_pre | hycube rows=8 cols=8 | ClusteredMapper | 1 | mapped | 26 / 14 / 4 | 34.4% | 50.0% | 14.9% | 4289 | 7.7 | PASS | 83 |
| gru_act | hycube rows=8 cols=8 | ClusteredMapper | 2 | mapped | 38 / 20 / 4 | 26.6% | 25.0% | 14.3% | 8578 | 43.9 | PASS | 157 |
| gru_rc | hycube rows=8 cols=8 | ClusteredMapper | 1 | mapped | 33 / 25 / 3 | 46.9% | 37.5% | 20.1% | 4289 | 19.9 | PASS | 94 |
| gru_blend | hycube rows=8 cols=8 | ClusteredMapper | 2 | mapped | 36 / 25 / 4 | 25.0% | 25.0% | 10.3% | 8578 | 28.5 | PASS | 158 |
| gru_mac | hycube rows=8 cols=8 | ClusteredMapper | 2 | mapped | 29 / 15 / 7 | 17.2% | 43.8% | 7.1% | 8578 | 9.4 | PASS | 8329 |
| gru_mac | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ClusteredMapper | 2 | mapped | 29 / 15 / 7 | 45.8% | 43.8% | 22.7% | 2330 | 38.8 | PASS | 8329 |
| gru_gate_r_x | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ClusteredMapper | 3 | mapped | 30 / 18 / 7 | 31.9% | 29.2% | 12.4% | 3495 | 5.3 | PASS | 202 |
| gru_gate_h_x | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ClusteredMapper | 2 | mapped | 28 / 17 / 6 | 45.8% | 37.5% | 22.4% | 2330 | 538.1 | PASS | 142 |
| gemv | hycube rows=4 cols=4 | ClusteredMapper | 1 | mapped | 13 / 7 / 2 | 68.8% | 50.0% | 18.9% | 1097 | 0.1 | - |  |
| fir | hycube rows=4 cols=4 | ClusteredMapper | 2 | mapped | 19 / 13 / 4 | 46.9% | 50.0% | 13.6% | 2194 | 1.0 | - |  |
| atax | hycube rows=4 cols=4 | ClusteredMapper | 1 | mapped | 9 / 3 / 3 | 37.5% | 75.0% | 15.7% | 1097 | 1.2 | - |  |
| gemv | hycube rows=8 cols=8 | ClusteredMapper | 1 | mapped | 13 / 7 / 2 | 17.2% | 25.0% | 5.9% | 4289 | 0.8 | - |  |
| fir | hycube rows=8 cols=8 | ClusteredMapper | 1 | mapped | 19 / 13 / 4 | 23.4% | 50.0% | 7.8% | 4289 | 2.8 | - |  |
| atax | hycube rows=8 cols=8 | ClusteredMapper | 1 | mapped | 9 / 3 / 3 | 9.4% | 37.5% | 5.6% | 4289 | 1.5 | - |  |
| gemv | adres rows=4 cols=4 | ClusteredMapper | 2 | mapped | 13 / 7 / 2 | 34.4% | 25.0% | 16.9% | 1730 | 141.7 | - |  |
| gemv | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ClusteredMapper | 1 | mapped | 13 / 7 / 2 | 45.8% | 25.0% | 19.2% | 1165 | 0.6 | - |  |
| fir | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ClusteredMapper | 1 | mapped | 19 / 13 / 4 | 62.5% | 50.0% | 26.9% | 1165 | 298.0 | - |  |
| atax | gru rows=4 cols=4 mac_cols=1 act_cols=1 | ClusteredMapper | 1 | mapped | 9 / 3 / 3 | 25.0% | 37.5% | 15.7% | 1165 | 4.9 | - |  |
