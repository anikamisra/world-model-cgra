# CGRA-ME smoke run (Step 0)

Machine-written by `tb/cgrame_smoke/run_smoke.py`. Kernel: CGRA-ME `microbench/mac` (`sum += a[i]*b[i]`) on the built-in `adres` 4x4 architecture; DFG from CGRA-ME's own C flow (clang/opt 14).

DFG generated: True. Skipped: none.

| Mapper | II | Mapped | Map time (s) | Bitstream bits | Don't-care bits | Out pin | Verilator (dc=0) | Verilator (dc=1) | Icarus (raw X, info) | Latency (cycles) | Fill transient |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ClusteredMapper | 1 | True | 0.16 | 865 | 233 | io_top_3 | PASS | PASS | PASS | 6 | iteration 0 counted 2x, plus 2 product(s) of the reset address |
| ClusteredMapper | 2 | True | 0.79 | 1730 | 553 | io_top_1 | PASS | PASS | FAIL | 5 | iteration 0 counted 1x, plus 1 product(s) of the reset address |
| ILPMapper | 1 | True | 54.55 | 865 | 233 | io_top_3 | PASS | PASS | FAIL (timed out after 180 s) | 6 | iteration 0 counted 2x, plus 2 product(s) of the reset address |
| ILPMapper | 2 | True | 27.84 | 1730 | 577 | io_top_1 | PASS | PASS | FAIL | 8 | iteration 0 counted 2x, plus 1 product(s) of the reset address |

Pass criterion (required runs): after a fixed latency, the output pin advances by exactly a[k]*b[k] (32-bit) every II cycles for 31 consecutive iterations.

**Overall: PASS**
