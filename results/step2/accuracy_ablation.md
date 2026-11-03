# Closed-loop error ablation (Step 2)

Machine-written by `workload/accuracy_ablation.py` on Intel(R) Xeon(R) Platinum 8468: 20 committed imagine rollouts, 15 closed-loop steps each (spec §3.2). Per rollout: max abs error of h over its steps vs the float32 dump. Rung F5 equals `golden.fixed.rollout_fx` bit for bit (asserted).

| Rung | What is quantized | Max | p90 | Median | Rollouts > 2^-6 | Rollouts > 2^-5 |
| --- | --- | --- | --- | --- | --- | --- |
| F0 | float64 step, h stored as Q0.15 | 0.0013 | 0.0008 | 0.0003 | 0 | 0 |
| F1 | F0 + x -> Q4.11 | 0.0019 | 0.0011 | 0.0007 | 0 | 0 |
| F2 | F1 + W, b -> Q2.13 | 0.0151 | 0.0084 | 0.0042 | 0 | 0 |
| F3 | F2 + pre-activations -> Q4.11 | 0.0182 | 0.0076 | 0.0042 | 1 | 0 |
| F4 | F3 + r, c, u -> Q0.15, r*c -> Q4.11 (exact activations) | 0.0203 | 0.0100 | 0.0048 | 1 | 0 |
| F5 | F4 + PWL tanh/sigmoid, 128 segments = spec kernel | 0.0236 | 0.0136 | 0.0066 | 2 | 0 |
| F5-tanh256 | spec kernel with 256 tanh segments (spec fallback 1) | 0.0328 | 0.0107 | 0.0060 | 1 | 1 |
| F5-W24 | spec kernel with 24-bit Q2.21 weights | 0.0169 | 0.0084 | 0.0044 | 1 | 0 |
| F0+W | F0 + W, b -> Q2.13 only | 0.0155 | 0.0069 | 0.0046 | 0 | 0 |
| F0+pre | F0 + pre-activations -> Q4.11 only | 0.0047 | 0.0018 | 0.0010 | 0 | 0 |

Max |W| over the dumped weights: 2.5714, so the spec's fallback 2 (Q1.14 weights, needs every |W| < 2) is not applicable.

Thresholds: 2^-6 = 0.015625, 2^-5 = 0.03125.
