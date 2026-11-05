# make reproduce-fast (Step 6)

Machine-written by `scripts/reproduce_report.py` from `scripts/reproduce.sh --fast` at commit `393be4e` (Linux x86_64): the setup check, then each verify target in order.

| Target | Exit code | Wall time (s) |
| --- | --- | --- |
| `make verify-step0` | 0 | 395 |
| `make verify-step1` | 0 | 5 |
| `make verify-step2` | 0 | 9 |
| `make verify-step3` | 0 | 585 |
| `make verify-step4` | 0 | 184 |
| `make verify-step5` | 0 | 309 |

Total: 1487 s. **PASS**
