# make reproduce-fast (Step 6)

Machine-written by `scripts/reproduce_report.py` from `scripts/reproduce.sh --fast` at commit `1473baf` (Linux x86_64): the setup check, then each verify target in order.

| Target | Exit code | Wall time (s) |
| --- | --- | --- |
| `make verify-step0` | 0 | 403 |
| `make verify-step1` | 0 | 4 |
| `make verify-step2` | 0 | 12 |
| `make verify-step3` | 0 | 594 |
| `make verify-step4` | 0 | 182 |
| `make verify-step5` | 0 | 308 |

Total: 1503 s. **PASS**
