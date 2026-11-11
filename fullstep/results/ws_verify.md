# Weight-stationary GRU block: verification

<!-- Written by fullstep/tb/ws_block/run_ws.py. Do not edit. -->

`fullstep/rtl/ws_gru_block.sv` with Verilator + cocotb. Block tests are main's own testbenches (`tb/gru_block/test_gru_block.py` unchanged; `test_ws_protocol.py` = main's `test_protocol.py` with the reset moved to cycle 100) on main's vectors and hex files (`golden/npz2hex.py`, golden.fixed closed loop).

## Units

| unit | inputs checked | mismatches | result |
|---|---|---|---|
| pwl | 65,540 | 0 | PASS |
| gate | 40,000 | 0 | PASS |

## Smoke

`directed/0_random_walk.npz`, block 0, 1 step: 64 h words, 0 mismatches, **817 cycles** start to done: PASS

## Host protocol

| check | result |
|---|---|
| busy high during a step | PASS |
| done is a one-cycle pulse, busy low after | PASS |
| step 0 takes the regression cycle count (no restart) | PASS |
| step 0 bit-exact despite writes and start while busy | PASS |
| W[0] write while busy ignored | PASS |
| step 1 bit-exact | PASS |
| reset while busy returns to idle | PASS |
| h untouched by the interrupted step | PASS |
| restart after reset reloads the configuration (same cycles) | PASS |
| step 2 bit-exact after the restart | PASS |
| out-of-map reads return 0 | PASS |
| out-of-map writes do not alias into the map | PASS |

Cycles per step: 817, 817, 817

## Regression

Blocks: 0, 1, 2, 3, 4, 5, 6, 7. Each run is one file's closed-loop rollout on one block; h is never rewritten by the host.

| set | files | runs | block steps | h words checked | mismatches | cycles per step | result |
|---|---|---|---|---|---|---|---|
| directed | 8 | 64 | 176 | 11,264 | 0 | 817 | PASS |
| imagine | 20 | 160 | 2,400 | 153,600 | 0 | 817 | PASS |
| observe | 10 | 80 | 80 | 5,120 | 0 | 817 | PASS |
| **total** | | 304 | 2,656 | 169,984 | 0 | | **PASS** |

**PASS**
