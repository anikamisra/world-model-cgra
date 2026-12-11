# make reproduce-fast (Step 6)

Machine-written by `scripts/reproduce_report.py` from `scripts/reproduce.sh --fast` at commit `f8c5928` (Linux x86_64): the setup check, then each verify target in order.

| Target | Exit code | Wall time (s) |
| --- | --- | --- |
| `make verify-step0` | 0 | 409 |
| `make verify-step1` | 0 | 5 |
| `make verify-step2` | 0 | 10 |
| `make verify-step3` | 0 | 595 |
| `make verify-step4` | 0 | 185 |
| `make verify-step5` | 0 | 311 |
| `make verify-step7` | 0 | 197 |

Total: 1712 s. **PASS**
