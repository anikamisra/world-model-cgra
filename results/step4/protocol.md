# gru_block host protocol (spec §3.4)

Machine-written by `tb/gru_block/run_protocol.py` (cocotb `test_protocol.py`, Verilator) on `vectors/size1m/directed/0_random_walk.npz`, block 0, against golden.fixed.

| Check | gru4 | hycube4 | hycube8 |
| --- | --- | --- | --- |
| busy high during a step | PASS | PASS | PASS |
| done is a one-cycle pulse, busy low after | PASS | PASS | PASS |
| step 0 takes the regression cycle count (no restart) | PASS | PASS | PASS |
| step 0 bit-exact despite writes and start while busy | PASS | PASS | PASS |
| W[0] write while busy ignored | PASS | PASS | PASS |
| step 1 bit-exact | PASS | PASS | PASS |
| reset while busy returns to idle | PASS | PASS | PASS |
| h untouched by the interrupted step | PASS | PASS | PASS |
| restart after reset reloads the configuration (same cycles) | PASS | PASS | PASS |
| step 2 bit-exact after the restart | PASS | PASS | PASS |
| out-of-map reads return 0 | PASS | PASS | PASS |
| out-of-map writes do not alias into the map | PASS | PASS | PASS |

| Array | Start-to-done cycles of steps 0, 1, 2 | Result |
| --- | --- | --- |
| gru4 | 19413, 19413, 19413 | PASS |
| hycube4 | 48235, 48235, 48235 | PASS |
| hycube8 | 65791, 65791, 65791 | PASS |

**PASS**
