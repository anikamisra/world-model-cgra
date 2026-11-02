# CGRA-ME smoke run (Step 0)

Machine-written by `tb/cgrame_smoke/run_smoke.py`. Kernel: CGRA-ME `microbench/mac` (`sum += a[i]*b[i]`) on the built-in `adres` 4x4 architecture; DFG from CGRA-ME's own C flow (clang/opt 14).

DFG generated: True. Skipped: ILPMapper (no Gurobi license mounted).

| Mapper | II | Mapped | Map time (s) | Bitstream bits | Don't-care bits | Out pin | Verilator (dc=0) | Verilator (dc=1) | Icarus (raw X, info) | Latency (cycles) | Fill transient |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ClusteredMapper | 1 | True | 0.93 | 865 | 229 | io_top_3 | PASS | PASS | PASS | 6 | iteration 0 counted twice |
| ClusteredMapper | 2 | True | 7.91 | 1730 | 540 | io_top_3 | PASS | PASS | FAIL | 5 | iteration 0 counted once |

Pass criterion (required runs): after a fixed latency, the output pin advances by exactly a[k]*b[k] (32-bit) every II cycles for 31 consecutive iterations.

**Overall: PASS**
