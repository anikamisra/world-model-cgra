# make reproduce-fast (Step 6)

Machine-written by `scripts/reproduce_report.py` from `scripts/reproduce.sh --fast` at commit `0f43d22` (Linux x86_64): the setup check, then each verify target in order.

| Target | Exit code | Wall time (s) |
| --- | --- | --- |
| `make verify-step0` | 0 | 412 |
| `make verify-step1` | 0 | 5 |
| `make verify-step2` | 0 | 11 |
| `make verify-step3` | 0 | 588 |
| `make verify-step4` | 0 | 182 |
| `make verify-step5` | 0 | 306 |

Total: 1504 s. **PASS**
