# Synthesis (Step 5)

Machine-written by `eval/synth.py`: Yosys 0.33 (git sha1 2584903a060), Nangate45 Open Cell Library `NangateOpenCellLibrary_typical.lib` (typical corner, SHA256 in `results/step5/synth.json`). Area: standard-cell area in um^2 (no wiring, placement or clock tree). Timing: ABC's longest combinational path inside one mapped module (registers and module ports are path ends), a lower bound on the clock period, since routes through several PEs in one cycle cross modules. Power: not measured.

| Array | Contexts | Array area (um^2) | Controller (um^2) | Total logic (um^2) | Slowest module path (ps) | Scratchpad (SRAM, not synthesized) | Configuration memory (ROM, not synthesized) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| gru4 | 3 | 186245 | 650 | 186895 | 3535 (gru_peNESW_mac_U5) | 43136 B, 9 ports | 3 x 3494 = 10482 bits |
| hycube4 | 5 | 170162 | 750 | 170912 | 2311 (hycube_in15_out15_U5) | 43136 B, 5 ports | 5 x 5483 = 27415 bits |
| hycube8 | 2 | 578626 | 845 | 579471 | 1715 (hycube_in15_out15_U5) | 43136 B, 9 ports | 5 x 8577 = 42885 bits |

| Array | Module type | Instances | Area per instance (um^2) | Longest path (ps) |
| --- | --- | --- | --- | --- |
| gru4 | `cgrame_contextcounter` | 32 | - | - |
| gru4 | `contextcell_U1` | 1 | 11.704 | 4.07 |
| gru4 | `gru_peNESW_U6` | 8 | 9179.926 | 2437.34 |
| gru4 | `gru_peNESW_act_U7` | 4 | 12060.706 | 3299.97 |
| gru4 | `gru_peNESW_mac_U5` | 4 | 13775.342 | 3534.76 |
| gru4 | `io_32b_U3` | 8 | 621.642 | 754.33 |
| gru4 | `memoryPort_4connect_32b_U4` | 8 | 477.47 | 1059.9 |
| hycube4 | `cgrame_contextcounter` | 32 | - | - |
| hycube4 | `contextcell_U1` | 1 | 17.556 | 4.07 |
| hycube4 | `hycube_in15_out15_U5` | 16 | 9962.764 | 2310.97 |
| hycube4 | `io_32b_U3` | 12 | 667.66 | 589.88 |
| hycube4 | `memoryPort_4connect_32b_U4` | 4 | 434.91 | 825.92 |
| hycube8 | `cgrame_contextcounter` | 96 | - | - |
| hycube8 | `contextcell_U1` | 1 | 5.852 | 4.07 |
| hycube8 | `hycube_in15_out15_U5` | 64 | 8736.238 | 1715.34 |
| hycube8 | `io_32b_U3` | 24 | 595.574 | 309.29 |
| hycube8 | `memoryPort_8connect_32b_U4` | 8 | 555.142 | 577.64 |

`-`: CGRA-ME's context counter is a parameterized module, which Yosys specializes per parameter set; `keep_hierarchy` names the unspecialized module only, so the counters are flattened into `cgra_U0`. Their area is in the array total but not listed per type.
