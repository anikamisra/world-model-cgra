# 02. Computational complexity of the three workloads, and what SambaNova's RDA suggests

Scope, as decided (Nov 18): forward execution only, with no backpropagation, optimizer or weight training. There are
three benchmark workloads: **DreamerV3 acting**, **DreamerV3 imagination**, and **TD-MPC2 planning**. Architecture
goal: a single reconfigurable CGRA that supports heterogeneous dynamics and runs multi-step latent rollouts
efficiently.

## 1. Complexity

The numbers below are closed-form counts in the model dimensions. They come from `multiwm/eval/complexity.py`,
results in `multiwm/results/complexity.{md,json}`, and are checked against the exact bundle counts (DreamerV3 size1m:
375,424 MACs and 379,404 parameters; TD-MPC2 5M: 23,213,053,952 MACs and 4,960,618 parameters).

### 1.1 Formulas

DreamerV3, with deter D, hidden Hd, stochastic Z = S·C (S = 32 groups x C classes), units U, blocks G = 8, observation
O, actions A:

| part | MACs per call |
| --- | --- |
| encoder | O·U + 2U² |
| core (dynin0/1/2, dynhid0, dyngru) | (D + Z + A)·Hd + D·(D/G + 3Hd) + 3D²/G |
| posterior | (D + U)·Hd + Hd·Z |
| prior | D·Hd + Hd² + Hd·Z |
| actor | (D + Z)·U + 2U² + 2U·A |
| heads on each imagined state (reward / continue / critic) | (D + Z)·U + 255U ; (D + Z)·U + U ; (D + Z)·U + 2U² + 255U |

- acting = encoder + core + posterior + actor
- imagination = B·H·(core + prior) + B·(H + 1)·actor, with B = 1,024 starts and H = 15

TD-MPC2, with latent L, MLP width M, Q heads Q, planner N = 512 samples, P = 24 policy trajectories, H = 3,
I = 6 iterations:

| part | MACs per call |
| --- | --- |
| dynamics | (L + A)·M + M² + M·L |
| reward, each Q head | (L + A)·M + M² + 101M |
| pi | L·M + M² + 2A·M |

- planning = encoder + (3P + I·N)·pi + (2P + I·H·N)·dynamics + I·H·N·reward + I·N·Q·q_head

The block-diagonal core makes DreamerV3's recurrent step cost 3D²/G rather than 3D². For TD-MPC2 the per-action
multiplier I·H·N = 9,216 model calls comes from the planner, not from the network.

### 1.2 The three workloads

| | DreamerV3 acting | DreamerV3 imagination | TD-MPC2 planning |
| --- | ---: | ---: | ---: |
| invocation | 1 action | 1 training step | 1 action |
| MACs | 375,424 | 5.67 G (8.35 G with reward/continue/critic heads) | 23.21 G (17.88 G with 2 Q heads) |
| weights used | 379,404 (0.76 MB) | 369,420 (0.74 MB); 534,347 with heads | 4,960,618 (9.92 MB) |
| independent trajectories | 1 | 1,024 | 512 per iteration |
| sequential steps | 1 | 15 | 3 per iteration, 6 iterations |
| MACs per latent transition | 375,424 | 365,696 | 1,368,576 (dynamics + reward) |
| MACs per weight (reuse) | 0.99 | 15,344 | 4,679 |
| serial Linear stages | 9 | 154 | 107 |
| state per trajectory (values) | 646 | 646 | 531 |
| state of the whole batch (values) | 646 | 661,504 | 271,872 |
| batch-wide barrier | none | none within the 15 steps | top-64 and MPPI update after every iteration |

Reading the table:
1. **Per latent transition, the models are within 4x of each other** (366 k vs 1.37 M MACs). The 61,832x gap per
   action between DreamerV3 acting and TD-MPC2 planning comes from the number of transitions (9,216 vs 1), not from
   the networks. On a rollout engine the comparable metric is latent transitions per second (and per joule).
2. **Weights differ 13x, but every workload has a small "working set":**
   - DreamerV3 acting or imagination: 0.74–0.76 MB.
   - TD-MPC2: dynamics + reward 2.75 MB, pi 1.07 MB, Q 5.8 MB (2.3 MB for the 2 heads that are used).
3. **The data that dominates movement differs per workload.** DreamerV3 imagination has more batch state (0.66 M
   values) than weights (0.37 M), so the latent buffer is as important as the weight buffer there. TD-MPC2 is
   weight-heavy.
4. **Serial depth is long for both rollout workloads** (154 and 107 Linear stages), but their parallel width (512 to
   1,024 trajectories) is far larger than the depth of one step (about 10 stages). A pipeline over trajectories can
   therefore stay full. TD-MPC2's per-iteration barrier drains it 6 times per action; DreamerV3 imagination has no
   barrier for 15 steps.

### 1.3 The weight-size gap, and how to close it if we want to

| model | weights | MACs per invocation |
| --- | --- | --- |
| DreamerV3 size1m acting / imagination (ours, trained) | 0.38 M / 0.37 M (0.76 MB) | 375 k per action / 5.67 G per training step |
| DreamerV3 size12m acting / imagination | 6.0 M / 5.9 M (12.0 MB) | 6.0 M per action / 90.5 G per training step |
| TD-MPC2 1M planning | 1.21 M (2.4 MB) | 6.58 G per action |
| TD-MPC2 5M planning (official, verified) | 4.96 M (9.9 MB) | 23.2 G per action (17.9 G with 2 Q heads) |

Two ways to match the weights:
- **Bring TD-MPC2 down:** TD-MPC2 1M is 3.2x DreamerV3 size1m, and both models' weights fit together in about 3.3 MB
  (DreamerV3 acting + prior + TD-MPC2 1M).
  The cost is training TD-MPC2 1M ourselves; only the 5M single-task checkpoints are released.
- **Bring DreamerV3 up:** DreamerV3 size12m is 1.2x TD-MPC2 5M. The cost is a new, longer DreamerV3 run.

Keeping both as they are is also defensible, because the gap is exactly what tests weight streaming against
residency. This is a decision for us (see 3).

## 2. SambaNova's Reconfigurable Dataflow Architecture: what is useful here

Sources: the SambaNova RDA whitepaper (2021), and the Plasticine retrospective (Prabhakar et al., ISCA 2017, the
research basis of the RDU).

### 2.1 What the RDA is
- **Tiles.** Pattern Compute Units (PCUs) are reconfigurable multi-stage SIMD pipelines: lanes give loop
  parallelism, stages give pipeline parallelism. The SN10 version adds a systolic array for matrix multiplication.
  Pattern Memory Units (PMUs) are banked scratchpads with address-calculation ALUs that hold sharded,
  double-buffered tensors. PCUs and PMUs are interleaved in a checkerboard.
- **Networks.** Three switch networks run in parallel: vector (data), scalar (single words) and control (tokens).
  The original networks were statically configured; the SN10 uses packet switching with credited streams.
- **Programming.** There is no fixed instruction set; the whole graph is configured once per model. The compiler
  maps parallel patterns (map, zip, reduce, plus filter and group-by) onto PCUs and PMUs. Reconfiguration takes
  10–40 µs, and graph sections can be time-multiplexed when the model does not fit.
- **Execution.** Different layers run at the same time on different samples (layer pipelining), and intermediate
  tensors stay in PMUs instead of making a round trip to DRAM between kernels. The fabric can also be partitioned
  among several concurrent graphs.
- **Claimed effect.** 3–10x more on-chip memory than chips with similar compute, and GPU-level utilization on large
  language models with about 10x less off-chip bandwidth.

### 2.2 How it maps onto our three workloads

| RDA idea | DreamerV3 acting | DreamerV3 imagination | TD-MPC2 planning |
| --- | --- | --- | --- |
| layer pipeline over a stream of samples | **no benefit** (batch 1); spread each layer over all units instead (our weight-stationary block) | **ideal**: 1,024 trajectories stream through about 10 stages per step | **ideal within an iteration**: 512 samples; drains at the top-64 barrier |
| loop-carried state in on-chip memory | h, z, a (646 values) | **essential**: 0.66 M values, 1.8x the weights; tile the trajectories to fit | z of 512 samples (0.27 M) |
| weights next to compute | all resident (0.76 MB) | all resident (0.74 MB) | does not fit a small chip (9.9 MB): load each network as a section (dynamics + reward, pi, Q) and reuse it for 512 samples |
| scalar network | action, sample indices | sampled z indices | returns G, values, top-k scores, MPPI weights |
| control tokens | stage handshakes | per-trajectory step counter (0..15) | horizon step, iteration, end-of-batch barrier |
| reduce patterns | RMSNorm (64, 512), unimix softmax (4) | the same plus the prior softmax | LayerNorm (512), SimNorm (8), two-hot (101), top-64 of 512, weighted mean/std |
| fabric partitioning | encoder alongside core | reward/continue/critic heads alongside the next step's core | reward alongside dynamics; the Q heads in parallel |
| fast reconfiguration | between acting and imagination | one configuration for all 15 steps | a few section switches per iteration (µs-scale, against an 8 ms iteration budget at 20 actions/s) |

### 2.3 Insights for our CGRA
1. **Two mapping modes on one fabric are the reconfiguration worth demonstrating.**
   - Batch-1 acting wants every unit on the same layer: output lanes and blocks in parallel, layers in sequence.
   - Rollouts want layers spread across the fabric with trajectories streaming through.

   The RDA shows the second mode is efficient at large batch; our weight-stationary GRU block is the first. Switching
   between them is meaningful reconfiguration, more than loading different weights.
2. **A rollout is a cyclic dataflow graph.** Close the loop through a latent-state memory tile (a PMU analog) that
   holds the batch state, double-buffered between steps. This is Opportunity A, and the imagination numbers show it
   carries as much traffic as the weights.
3. **Keep memory tiles separate from compute tiles.** Weight banks and state buffers are separate resources with their
   own address generators. Then 0.74 MB of DreamerV3 weights, 2.75 MB of TD-MPC2 dynamics + reward, and the batch
   states can be allocated per mode, instead of being fixed per PE as in the current block.
4. **Make the post-MAC unit a small PCU-like SIMD pipeline with a cross-lane reduce.** Then RMSNorm, LayerNorm,
   SiLU, Mish, the grouped softmaxes, two-hot decode, top-k and the MPPI moments are configurations of one unit,
   not separate fixed-function blocks.
5. **Use a scalar and control path for the rollout scheduler.** Step counters, iteration counters and the top-64
   barrier are control tokens and scalar values, not data. A small sequencer with counters, as in Plasticine, avoids
   a host round trip per step.
6. **Make reconfiguration cost µs, not ms.** CGRA-ME's scan chain cost 10,482 cycles per block step in gru 4x4; the
   RDA reconfigures in 10–40 µs. Section switching for TD-MPC2 (about 18 per action) is affordable only with
   descriptor-style configuration.
7. **What not to copy:** datacenter scale (hundreds of MB of SRAM, many tiles), packet switching, and a full graph
   compiler. For the course: a few compute and memory tiles, static configuration per mode, and hand-written
   mappings for three workloads.

## 3. Decisions this raises

1. **Model sizes:** keep DreamerV3 size1m with TD-MPC2 5M (official, as is), train TD-MPC2 1M (weights fit together
   in about 3.3 MB), or train DreamerV3 size12m.
2. **Rollout metric:** latent transitions per second (and per MB of SRAM) as the primary metric, with per-action
   latency for acting.
3. **Trajectory tile size** for the imagination and planning pipelines. It sets the state-buffer size against
   pipeline fill. Profile next, together with the mapping modes.
