# Baseline timing (Step 2)

Machine-written by `workload/baseline_timing.py`. JAX 0.4.33, float32, matmul precision `highest`. Median of 200 timed calls after 20 warm-up calls; each call ends with `block_until_ready`.

- **cpu**: CPU: Intel(R) Xeon(R) Platinum 8468 (16 CPUs available), JAX jit
- **cuda**: GPU: NVIDIA H100 80GB HBM3, 595.71.05 (CUDA), JAX jit

`block` = one GRU block step (one of 8 per sequence-model step); `core` = DreamerV3's full `RSSM._core` (host part + 8 blocks).

| Platform | Kernel | Batch | Median µs per call | p10-p90 µs | µs per sample |
| --- | --- | --- | --- | --- | --- |
| cpu | block | 1 | 9.6 | 8.9-11.7 | 9.570 |
| cpu | core | 1 | 108.6 | 102.3-115.2 | 108.552 |
| cpu | block | 1024 | 117.5 | 112.9-126.5 | 0.115 |
| cpu | core | 1024 | 5392.3 | 5331.4-5458.4 | 5.266 |
| cuda | block | 1 | 37.8 | 37.0-39.2 | 37.817 |
| cuda | core | 1 | 81.9 | 80.1-85.8 | 81.945 |
| cuda | block | 1024 | 46.1 | 45.2-47.2 | 0.045 |
| cuda | core | 1024 | 157.1 | 156.3-158.9 | 0.153 |
