# Training trial (Step 2)

Machine-written by `workload/trial_summary.py`.

Machine: Linux x86_64, Intel(R) Xeon(R) Platinum 8468, 16 CPUs available, GPU NVIDIA H100 80GB HBM3. Config: dmc_proprio (size1m, walker-walk, train_ratio 1024).
Median over the steady-state log lines with throughput (the first one, before training starts, is excluded).

| trial | JAX platform | compute dtype | env steps/s | replayed steps/s | log lines used |
| --- | --- | --- | --- | --- | --- |
| gpu_float32 | cuda | float32 | 50.0 | 51202.5 | 11 |
| gpu_bfloat16 | cuda | bfloat16 | 52.26 | 53513.1 | 10 |

Faster: **gpu_bfloat16**.
