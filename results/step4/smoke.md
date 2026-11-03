# gru_block smoke test (Step 4)

Machine-written by `tb/gru_block/run_smoke.py`: `rtl/gru_block.sv` with each array of `rtl/generated/`, Verilator + cocotb. The host loads the tanh table, W, b and h0 of block 0, then per step writes x, pulses `start`, waits for `done` and reads h, which is compared with `h_expect` from `golden/npz2hex.py` (golden.fixed). Cycles: from the clock edge that accepts `start` to the one that raises `done` (B = 64).

| Array | Vector | Steps | h words checked | Mismatches | Cycles per step (start to done) | Result |
| --- | --- | --- | --- | --- | --- | --- |
| gru4 | `vectors/size1m/directed/0_random_walk.npz` | 1 | 64 | 0 | 19413 | PASS |
| hycube4 | `vectors/size1m/directed/0_random_walk.npz` | 1 | 64 | 0 | 48235 | PASS |
| hycube8 | `vectors/size1m/directed/0_random_walk.npz` | 1 | 64 | 0 | 65791 | PASS |

**PASS**
