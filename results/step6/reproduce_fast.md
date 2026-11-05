# make reproduce-fast (Step 6)

Machine-written by `scripts/reproduce_report.py` from `scripts/reproduce.sh --fast` at commit `9a6aa71` (Linux x86_64): the setup check, then each verify target in order.

| Target | Exit code | Wall time (s) |
| --- | --- | --- |
| `make verify-step0` | 0 | 397 |
| `make verify-step1` | 0 | 4 |
| `make verify-step2` | 0 | 10 |
| `make verify-step3` | 0 | 592 |
| `make verify-step4` | 0 | 184 |
| `make verify-step5` | 0 | 313 |

Total: 1500 s. **PASS**
