# make reproduce-fast (Step 6)

Machine-written by `scripts/reproduce_report.py` from `scripts/reproduce.sh --fast` at commit `730c5af` (Linux x86_64): the setup check, then each verify target in order.

| Target | Exit code | Wall time (s) |
| --- | --- | --- |
| `make verify-step0` | 0 | 410 |
| `make verify-step1` | 0 | 4 |
| `make verify-step2` | 0 | 9 |
| `make verify-step3` | 0 | 598 |
| `make verify-step4` | 0 | 119 |
| `make verify-step5` | 0 | 312 |

Total: 1452 s. **PASS**
