# DreamerV3 smoke run (Step 0)

Machine-written by `scripts/dreamer_smoke.py`.

Command: `workload/run_dreamer.py --configs dmc_proprio debug --jax.platform cpu --jax.compute_dtype float32 --run.steps 20000` (logdir under `$WMCGRA_ARTIFACTS/smoke/`).

| Quantity | Value |
| --- | --- |
| Platform | Linux x86_64 |
| Exit code | 0 |
| Wall time (s) | 65.9 |
| Max logged step | 18600 |
| Metric rows | 25 |
| Episodes logged | 16 |

| Check | Result |
| --- | --- |
| exit_code_0 | PASS |
| under_600_s | PASS |
| checkpoint_saved | PASS |
| train_losses_logged | PASS |
| episode_scores_logged | PASS |

**Overall: PASS**
