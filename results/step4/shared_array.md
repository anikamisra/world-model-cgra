# Kernels on the shared array (Step 4)

Machine-written by `rtl/check_shared_array.py`: every scheduled kernel's Step 3 functional testbench (`tb/cgra_kernel/run_tb.py`, bit-exact against the native kernel) on the array of `rtl/generated/<arch>/` (CGRA-ME Verilog with CONTEXTS = the schedule's largest II) with the bitstream re-packed by `rtl/gen_rtl.py`.

| Array | Contexts | Chain bits | Kernel | II | Testbench | Kernel cycles | Step 3 kernel cycles |
| --- | --- | --- | --- | --- | --- | --- | --- |
| gru4 | 3 | 3494 | gru_mac | 2 | PASS | 8329 | 8329 |
| gru4 | 3 | 3494 | gru_gate_r_x | 3 | PASS | 202 | 202 |
| gru4 | 3 | 3494 | gru_gate_h_x | 2 | PASS | 142 | 142 |
| hycube4 | 5 | 5483 | gru_mac1 | 1 | PASS | 4169 | 4169 |
| hycube4 | 5 | 5483 | gru_pre | 2 | PASS | 146 | 146 |
| hycube4 | 5 | 5483 | gru_act | 5 | PASS | 346 | 346 |
| hycube4 | 5 | 5483 | gru_rc | 2 | PASS | 157 | 157 |
| hycube4 | 5 | 5483 | gru_blend | 3 | PASS | 221 | 221 |
| hycube8 | 2 | 8577 | gru_mac1 | 1 | PASS | 4169 | 4169 |
| hycube8 | 2 | 8577 | gru_pre | 1 | PASS | 83 | 83 |
| hycube8 | 2 | 8577 | gru_act | 2 | PASS | 157 | 157 |
| hycube8 | 2 | 8577 | gru_rc | 1 | PASS | 94 | 94 |
| hycube8 | 2 | 8577 | gru_blend | 2 | PASS | 158 | 158 |

**PASS**
