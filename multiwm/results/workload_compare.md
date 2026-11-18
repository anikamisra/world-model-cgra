# DreamerV3 vs TD-MPC2 on walker-walk: workload from the weight bundles

Machine-written by `multiwm/eval/workload_compare.py` from the two bundles (DreamerV3: our run, agent.pkl db3be8eb…, env step 1100000; TD-MPC2: official walker-walk-1.pt 6b22a70c…, model_size 5). MAC = multiply-accumulate in a Linear layer. Weights counted at 16 bit. Real time on DMC walker (25 ms control step): DreamerV3 acts every control step (repeat 1, 40 actions/s), TD-MPC2 every second one (repeat 2, 20 actions/s).

## Per action

| | DreamerV3 (acting step) | TD-MPC2 (MPPI planning) |
| --- | --- | --- |
| MACs per action | 375,424 | 23,213,053,952 |
| acting parameters | 379,404 | 4,960,618 |
| weight bytes (16 bit) | 758,808 | 9,921,236 |
| MACs per weight per action (reuse) | 0.99 | 4.68e+03 |
| batch of each Linear call | 1 | 512 |
| serial Linear stages per action | 9 | 107 |
| average MACs per serial stage | 4.17e+04 | 2.17e+08 |
| actions per second in real time | 40 | 20 |
| GMAC/s needed for real time | 0.015 | 464 |
| state kept between actions (values) | 646 | 18 |

TD-MPC2 does 61,832x the MACs of DreamerV3 per action.

## DreamerV3 by stage (acting step)

| stage | MACs |
| --- | --- |
| S1 encoder | 9,728 |
| S2-S3 core (dynin, dynhid0, dyngru) | 270,720 |
| S4 posterior | 45,056 |
| S5 actor | 49,920 |
| **total** | **375,424** |

One imagination step (core + prior + actor, the training-time rollout): 365,696 MACs per trajectory.

## TD-MPC2 by network (planning)

| network | MACs per sample | sample calls per action | MACs per action |
| --- | --- | --- | --- |
| encoder | 137,216 | 1 | 137,216 |
| dynamics | 789,504 | 9,264 | 7,313,965,056 |
| reward | 579,072 | 9,216 | 5,336,727,552 |
| pi | 530,432 | 3,144 | 1,667,678,208 |
| q_ensemble (5 heads) | 2,895,360 | 3,072 | 8,894,545,920 |
| **total** | | | **23,213,053,952** |

## Non-MAC work per action

| DreamerV3 | count |
| --- | --- |
| RMSNorm rows | 11 |
| RMSNorm elements | 1,152 |
| SiLU elements | 1,152 |
| GRU sigmoid (r, u) | 1,024 |
| GRU tanh (c) | 512 |
| unimix softmax exp | 128 |
| categorical samples | 32 |
| symlog (log1p) | 24 |
| action tanh + sigmoid | 12 |
| Gaussian draws | 6 |

| TD-MPC2 | count |
| --- | --- |
| layernorm_rows | 83,234 |
| layernorm_elements | 42,615,552 |
| mish_elements | 37,871,872 |
| simnorm_elements | 4,743,680 |
| simnorm_groups | 592,960 |
| two_hot_decodes | 15,360 |
| two_hot_softmax_elements | 1,551,360 |
| two_hot_dot_macs | 1,551,360 |
| pi_head_samples | 3,144 |
| candidate_sampling_fma | 52,704 |
| candidate_clamp | 52,704 |
| return_accumulation_ops | 36,864 |
| mppi_update_macs | 13,824 |
| score_exp | 384 |
| std_sqrt | 108 |
