# Accuracy report (Step 2)

Machine-written by `workload/accuracy_report.py` from the committed vectors and `params/size1m_core_params.npz`
(checkpoint `257f228bf4f045f2`), on Intel(R) Xeon(R) Platinum 8468.
The host model accumulates in a fixed order (spec §3.2), so the report is the same on every run of a machine; a 15-step rollout would amplify any last-bit difference that another CPU or NumPy build introduces (e.g. in exp or tanh).

## Real data (imagine + observe)

| Check | Max abs error | Target | Pass |
| --- | --- | --- | --- |
| (a) float_ref reproduces `pre` | 2.86e-06 | <= 1e-5 | True |
| (a) float_ref reproduces `h_out` | 1.79e-07 | <= 1e-5 | True |
| (a) host_f32 reproduces `x` | 3.81e-06 | <= 1e-5 | True |
| (b) fixed vs float, one step (310 steps) | 0.00102 (= 2^-9.93) | <= 2^-9 = 0.001953 | True |
| (b) 15-step closed loop (20 rollouts; per rollout: max over its steps), median | 0.00657 | <= 2^-6 = 0.01562 | True |
| (b) same, every rollout (max) | 0.0236 (= 2^-5.41) | <= 2^-5 = 0.03125 | True |
| (b) same, 90th percentile | 0.0136 | (reported) | |
| (b) same, rollouts above 2^-6 | 2 of 20 | (reported) | |
| (b) same, at step 15 only (max) | 0.0236 | (reported) | |

Why the closed-loop target is a median plus a 2^-5 bound: `results/step2/accuracy_ablation.md`.

Closed-loop error by step (max over rollouts):

| Step | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Max abs error | 8.70e-04 | 9.73e-04 | 2.26e-03 | 2.49e-03 | 2.22e-03 | 4.09e-03 | 2.86e-03 | 5.89e-03 | 7.36e-03 | 8.07e-03 | 7.25e-03 | 9.47e-03 | 9.31e-03 | 1.32e-02 | 2.36e-02 |

## Directed files (reported, not checked against the targets)

| File | T | float repro (pre, h_out) | fixed one step | fixed closed loop (max) |
| --- | --- | --- | --- | --- |
| `0_extremes.npz` | 1 | 0, 4.9e-32 | 0.000519 | - |
| `0_random_walk.npz` | 15 | 9.5e-07, 1.6e-07 | 0.00068 | 0.00068 |
| `0_sat_neg.npz` | 1 | 0, 0 | 3.05e-05 | - |
| `0_sat_pos.npz` | 1 | 0, 0 | 9.16e-05 | - |
| `0_update_near_0.npz` | 1 | 0, 0 | 6.1e-05 | - |
| `0_update_near_1.npz` | 1 | 0, 8.9e-08 | 0.000684 | - |
| `0_x_minus16.npz` | 1 | 0, 1.2e-07 | 0.000589 | - |
| `0_zero_h.npz` | 1 | 4.8e-07, 1.2e-07 | 0.000375 | - |

| Check | Pass |
| --- | --- |
| real_vectors_present | True |
| checkpoint_matches_params | True |
| a_pre_repro | True |
| a_h_out_repro | True |
| a_x_repro_host_f32 | True |
| a_directed_repro | True |
| b_one_step | True |
| b_rollout_15_median | True |
| b_rollout_15_every | True |

**All checks pass**
