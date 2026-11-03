# Custom FU ops vs the golden model (Step 3)

Machine-written by `tb/ops/check_ops.py`: the Verilog of `cgra/ops/gen_ops.py` (as included in CGRA-ME through `cgra/cgra-me.patch`), simulated with Icarus Verilog, against `golden/fixed.py`.

| Op | Inputs | Mismatches |
| --- | --- | --- |
| act16, b = 0 (tanh_fx), every 16-bit input | 65536 | 0 |
| act16, b = 1 (sigmoid_fx), every 16-bit input | 65536 | 0 |
| rsat16, k = 0..16, edge and seeded random 32-bit inputs | 340000 | 0 |

**PASS: bit-exact**
