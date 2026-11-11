# Full acting step: fixed point vs fp32 (bf16 as the budget)

<!-- Written by fullstep/eval/accuracy.py. Do not edit. -->

Parameters: provisional: DreamerV3 init (seed 0) + 14 trained _core tensors from params/size1m_core_params.npz (checkpoint step 1083520).

Data: 2 walker-walk episodes x 500 steps driven by the fp32 policy (1000 steps; fp32 episode returns 17.1, 27.7). Same noise words for every implementation.

## T1: one step, teacher-forced

| metric | fixed | bf16 (budget) | fixed <= bf16 | numpy fp32 (sanity) |
|---|---|---|---|---|
| deter_max | 0.00453 | 0.0124 | yes | 1.51e-06 |
| deter_rms | 0.000181 | 0.00108 | yes | 7.22e-08 |
| post_tv_mean | 0.000186 | 0.00154 | yes | 1.03e-07 |
| post_tv_max | 0.00114 | 0.00851 | yes | 5.03e-07 |
| z_mismatch_rate | 0.000281 | 0.00237 | yes | 0 |
| tanh_mean_max | 5.89e-05 | 0.000258 | yes | 1.68e-08 |
| std_max | 8.58e-05 | 0.0071 | yes | 1.79e-07 |
| action_max | 0.000595 | 0.0225 | yes | 4.77e-07 |
| action_rms | 0.000179 | 0.00295 | yes | 5.66e-08 |
| action_own_z_max | 0.00476 | 0.0225 | (not graded) | 4.77e-07 |

Actor rows (tanh_mean, std, action) feed the actor the fp32 sample of z; z flips are counted by z_mismatch_rate. action_own_z_max uses each implementation's own z.

## T2: 15-step windows, own h fed back (66 windows)

| step | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fixed | 0.0018 | 0.0021 | 0.0031 | 0.0059 | 0.0057 | 0.0048 | 0.0046 | 0.015 | 0.012 | 0.0054 | 0.012 | 0.014 | 0.016 | 0.009 | 0.0087 |
| bf16 | 0.01 | 0.015 | 0.026 | 0.035 | 0.029 | 0.028 | 0.037 | 0.2 | 0.13 | 0.056 | 0.097 | 0.066 | 0.047 | 0.061 | 0.053 |

T2 fixed <= bf16 at every step: yes.

## T3: closed loop in the environment (not graded)

| implementation | episode returns |
|---|---|
| fp32 | 17.1, 27.7 |
| bf16 | 19.0, 26.9 |
| fixed | 17.5, 24.7 |

**Overall (T1 + T2): PASS**

## Formats chosen per layer (fractional bits)

From max|W| and the calibration episode (300 steps, environment seed + 1000).

| layer | wf (W) | bs (bias shift) | sf (norm scale) | calibrated max abs Linear output |
|---|---|---|---|---|
| enc/mlp0 | 15 | 0 | 14 | 4.73 |
| enc/mlp1 | 16 | 0 | 14 | 2.62 |
| enc/mlp2 | 16 | 0 | 14 | 2.48 |
| dyn/dynin0 | 16 | 0 | 14 | 1.69 |
| dyn/dynin1 | 14 | 0 | 14 | 9.66 |
| dyn/dynin2 | 14 | 0 | 14 | 3.17 |
| dyn/dynhid0 | 15 | 0 | 13 | 1.61 |
| dyn/dyngru | 13 | 0 | - | 16.2 |
| dyn/obs0 | 17 | 0 | 14 | 1.26 |
| dyn/obslogit | 16 | 0 | - | 2.1 |
| pol/mlp/linear0 | 17 | 0 | 14 | 1.16 |
| pol/mlp/linear1 | 16 | 0 | 14 | 2.45 |
| pol/mlp/linear2 | 16 | 0 | 14 | 2.57 |
| pol/head/action/mean | 20 | 0 | - | 0.026 |
| pol/head/action/stddev | 20 | 0 | - | 0.0157 |

Accumulator overflow on the evaluation data: none. RMSNorm outputs saturated at Q4.11: none.
Largest accumulator, as a fraction of int32: 0.169 (pol/mlp/linear2).

Wall time 33.8 s.
