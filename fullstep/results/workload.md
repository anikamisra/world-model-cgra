# DreamerV3 workload: parameters and MACs per phase

<!-- Written by fullstep/eval/workload.py. Do not edit. -->

Source: DreamerV3 @ e01491f, size1m + dmc_proprio (walker-walk), float32. Batch 16 x 64, imagination 1024 starts x 15 steps, 16 environments, train ratio 1024 (one training step every 1 environment steps).

## Parameters by module

| module | needed for | tensors | parameters |
|---|---|---|---|
| continue head | training only | 5 | 41,153 |
| decoder | training only | 15 | 51,096 |
| RSSM sequence model (_core) | acting | 14 | 273,664 |
| RSSM posterior (encoder head) | acting | 5 | 45,312 |
| RSSM prior (dynamics predictor) | imagination | 8 | 45,440 |
| encoder (MLP) | acting | 9 | 10,112 |
| actor | acting | 13 | 50,316 |
| return / value normalizer statistics | training only | 2 | 2 |
| reward head | training only | 5 | 57,663 |
| slow critic (EMA of critic) | training only | 11 | 66,111 |
| critic | training only | 11 | 66,111 |
| **total** | | | **706,980** |

Acting needs 379,404 parameters (53.7% of all); imagination adds 45,440 (the prior). Trainable parameters: 640,867 (the slow critic and the normalizer statistics are updated by rules, not gradients).

## MACs

| work | MACs |
|---|---|
| one acting step (Agent.policy, batch 1) | 375,424 |
| one training step, forward only | 10,908,205,056 |
| one training step, forward + backward | 14,543,355,904 |

### One training step, by part (attributed by call stack)

| part | forward MACs | forward + backward MACs | share of forward + backward |
|---|---|---|---|
| actor-critic: reward, continue, actor, critic, slow critic on imagined states | 4,573,888,512 | 7,012,876,288 | 48.2% |
| imagination: RSSM (sequence model + prior) | 4,850,319,360 | 4,850,319,360 | 33.4% |
| world model: RSSM observe (sequence model + posterior) | 323,354,624 | 969,670,656 | 6.7% |
| imagination: actor (one action per imagined step) | 817,889,280 | 817,889,280 | 5.6% |
| world model: reward + continue heads | 100,663,296 | 301,989,888 | 2.1% |
| actor-critic: critic + slow critic on replayed states | 134,086,656 | 268,173,312 | 1.8% |
| world model: decoder | 51,904,512 | 155,713,536 | 1.1% |
| world model: RSSM prior (for the KL losses) | 46,137,344 | 138,412,032 | 1.0% |
| world model: encoder | 9,961,472 | 28,311,552 | 0.2% |

## Per environment step

| | MACs |
|---|---|
| acting (one policy step) | 375,424 |
| training (forward + backward), amortized | 14,543,355,904 |
| training / acting | 38,738x |

The optimizer (AGC clipping + LaProp) adds a few elementwise operations per trainable parameter per training step; it has no MACs.
