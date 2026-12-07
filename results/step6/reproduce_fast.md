# make reproduce-fast (Step 6)

Machine-written by `scripts/reproduce_report.py` from `scripts/reproduce.sh --fast` at commit `faf59b0` (Linux x86_64): the setup check, then each verify target in order.

| Target | Exit code | Wall time (s) |
| --- | --- | --- |
| `make verify-step0` | 0 | 409 |
| `make verify-step1` | 0 | 5 |
| `make verify-step2` | 0 | 11 |
| `make verify-step3` | 0 | 593 |
| `make verify-step4` | 0 | 184 |
| `make verify-step5` | 0 | 310 |
| `make verify-step7` | 0 | 195 |

Total: 1707 s. **PASS**
