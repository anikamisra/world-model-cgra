# Training trial (Step 2)

Machine-written by `workload/trial_summary.py`.

Machine: Darwin arm64 Apple M5. Config: dmc_proprio (size1m, walker-walk, train_ratio 1024), JAX on CPU.
Median over steady-state log lines (first line excluded).

| compute dtype | env steps/s | replayed steps/s | steady log lines |
| --- | --- | --- | --- |
| bfloat16 | 2.94 | 3009.6 | 4 |
| float32 | 5.0 | 5121.2 | 4 |

Faster: **float32**.
