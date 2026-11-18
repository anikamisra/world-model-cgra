# Computational complexity of the multiwm workloads

Machine-written by `multiwm/eval/complexity.py`. Closed-form counts in the model dimensions, checked against the bundle counts for DreamerV3 size1m and TD-MPC2 5M. MAC = multiply-accumulate in a Linear layer; weights at 16 bit. Real time: DreamerV3 40 actions/s (dmc repeat 1), TD-MPC2 20 actions/s (repeat 2).

## The three workloads (configurations we run)

| | DreamerV3 acting | DreamerV3 imagination | TD-MPC2 planning |
| --- | --- | --- | --- |
| invocation | 1 action | 1 training step (1,024 x 15) | 1 action (512 x 3 x 6) |
| MACs | 375,424 | 5,668,208,640 (8,351,514,624 with heads) | 23,213,053,952 |
| weights used (params) | 379,404 | 369,420 (534,347 with heads) | 4,960,618 |
| weights at 16 bit | 758.8 kB | 738.8 kB | 9.92 MB |
| independent trajectories | 1 | 1,024 | 512 per iteration |
| sequential steps | 1 | 15 | 3 per iteration x 6 iterations |
| MACs per latent transition | 375,424 | 365,696 | 1,368,576 |
| MACs per weight (reuse) | 0.99 | 15,344 | 4,679 |
| serial Linear stages | 9 | 154 | 107 |
| state per trajectory (values) | 646 | 646 | 531 |
| state of the whole batch (values) | 646 | 661,504 | 271,872 |

## Other model sizes (for matching weight sizes)

| model | acting / rollout weights | MACs per invocation | weights (16 bit) |
| --- | --- | --- | --- |
| DreamerV3 size1m acting | 379,404 | 375,424 per action | 758.8 kB |
| DreamerV3 size1m imagination | 369,420 | 5.67 G per training step | 738.8 kB |
| DreamerV3 size12m acting | 5,990,412 | 5,974,528 per action | 11.98 MB |
| DreamerV3 size12m imagination | 5,852,172 | 90.47 G per training step | 11.70 MB |
| DreamerV3 size25m acting | 13,458,444 | 13,434,624 per action | 26.92 MB |
| DreamerV3 size25m imagination | 13,152,780 | 203.50 G per training step | 26.31 MB |
| DreamerV3 size50m acting | 23,908,364 | 23,876,608 per action | 47.82 MB |
| DreamerV3 size50m imagination | 23,369,740 | 361.73 G per training step | 46.74 MB |
| TD-MPC2 1M planning | 1,214,651 | 6.58 G per action (6.58 G with 2 Q heads) | 2.43 MB |
| TD-MPC2 5M planning | 4,960,618 | 23.21 G per action (17.88 G with 2 Q heads) | 9.92 MB |
| TD-MPC2 19M planning | 17,010,794 | 77.94 G per action (60.02 G with 2 Q heads) | 34.02 MB |
