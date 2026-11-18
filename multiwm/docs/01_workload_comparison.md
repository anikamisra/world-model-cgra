# 01. DreamerV3 vs TD-MPC2: kernel and rollout workload (walker-walk)

Status: Step 1 of `multiwm/`. Correction (Nov 18): DreamerV3's dmc config uses action repeat 1, so it acts 40 times
per second in real time (1,000 actions per episode); TD-MPC2 repeats each action twice (20 per second). Both models are trained and verified on the same task, DMC walker-walk with
proprioceptive input. All numbers below come from the weight bundles and are machine-checked:
`multiwm/results/workload_compare.{md,json}` (script `multiwm/eval/workload_compare.py`).

| | DreamerV3 | TD-MPC2 |
| --- | --- | --- |
| weights | our run, size1m, seed 0, env step 1.1M (agent.pkl `db3be8eb…`) | official `walker-walk-1.pt`, 5M (`6b22a70c…`) |
| code | DreamerV3 @ e01491f | tdmpc2 @ 332f19e |
| return | 981 / 984 / 985 (fp32 rollout) | 993.8 / 991.9 (reference trace, eval_mode) |
| bundle | `fullstep/artifacts/walker_walk_size1m_seed0_20261114_bundle` | `multiwm/artifacts/tdmpc2_walker_walk_bundle` (sha256 `01df465a…`) |

## 1. The TD-MPC2 reference is trustworthy

The TD-MPC2 bundle (`report.json`) passes every check, and the MAC count was recomputed here independently:

- The instrumented planner gives the same action and planner mean as the unmodified `agent.act`, bit for bit, on
  all 1,000 steps. Replaying from the recorded noise reproduces them bit for bit, both teacher-forced and in closed loop.
- A float64 NumPy implementation that reads only `params.npz` and follows the SCHEMA pseudocode matches TD-MPC2
  run in float64 to within 1e-9 (relative). So the schema is a complete specification of the computation.
- fp32 vs fp64 for the same inputs: per network call at most 1.5e-6 relative (dynamics) and 2.2e-4 (sampled
  terminal action). The top-64 elite sets are identical.
- MACs per action: 23,213,053,952. `torch.utils.flop_counter` gives exactly 2x that, and our recount from the
  parameter shapes and the call structure gives the same number.

## 2. Per action

| | DreamerV3 acting step | TD-MPC2 MPPI planning |
| --- | ---: | ---: |
| MACs per action | 375,424 | 23,213,053,952 (61,832x) |
| acting parameters | 379,404 | 4,960,618 |
| weights at 16 bit | 0.76 MB | 9.9 MB |
| MACs per weight per action (weight reuse) | 0.99 | 4,680 |
| batch of every Linear call | 1 | 512 (24 for the policy trajectories) |
| serial Linear stages per action | 9 | 107 |
| average MACs per serial stage | 42 k | 217 M |
| actions per second in real time (25 ms control step) | 40 (dmc repeat 1) | 20 (action repeat 2) |
| GMAC/s for real time | 0.015 | 464 |
| state kept between actions | 646 values (h 512, z 32x4, a 6) | 18 values (planner mean, 3x6) |

"Serial Linear stages" = Linear layers on the longest dependency chain of one action:
- **DreamerV3:** max(encoder 3, core 3) → obs0 → obslogit → sample → actor 3 → heads.
- **TD-MPC2:** encoder 2 → policy trajectories 15 → 6 iterations x (3 dynamics steps x 3 layers + pi 3 + Q 3).
  The reward network runs beside the dynamics network and joins only at the value.

## 3. Kernels

### 3.1 Shared patterns (100% of the MACs in both models)

| kernel | DreamerV3 | TD-MPC2 |
| --- | --- | --- |
| Linear → norm → activation (the MLP layer) | 13 dense + 2 block layers; outputs 64 (128 for obslogit, 512 for dynhid0); inputs 6 to 640 | 14 layers per network; outputs 512 (12 or 101 for heads); inputs 24 to 518 |
| normalization | RMSNorm: 11 rows per action (1,152 elements); one row spans all 512 (dynhid0) | LayerNorm (mean and variance, affine): 83,234 rows, 42.6 M elements per action |
| activation | SiLU = x·σ(x): 1,152 per action | Mish = x·tanh(softplus(x)): 37.9 M per action |
| grouped softmax | unimix softmax: 32 groups of 4, then sample | SimNorm: 64 groups of 8 on every latent (4.7 M elements); two-hot decode: softmax over 101 bins, dot product with bins, symexp (15,360 decodes); MPPI score softmax (64) |
| Gaussian sampling | action: tanh(mean) + std·ε, 6 per action | policy: tanh(μ + ε·exp(log_std)), 3,144 per action; candidates: clamp(mean + std·ε), 52,704 FMA per action |
| ratio of activations to MACs | 1 per 326 MACs | 1 per 613 MACs |

Every output of a dot product passes through one activation in both models, so nonlinear throughput scales with the
number of output lanes, not with the MAC count.

### 3.2 Model-specific kernels

| DreamerV3 only | TD-MPC2 only |
| --- | --- |
| block-diagonal GEMV: dynhid0 8 x (256 → 64), dyngru 8 x (64 → 192); 61% of the MACs | Q ensemble: 5 heads stacked, 38% of the MACs (only 2 are averaged) |
| GRU gating: σ(r), tanh(r·c), σ(u − 1), h ← h + u(c − h); 512 lanes | top-64 of 512 values, 6 times per action |
| one-hot inputs (dynin1, the z part of the actor's first layer) | score-weighted mean and std over the elites (reductions over samples), sqrt, clamp |
| symlog on the observation | warm start: the planner mean is shifted by one step between actions |
| categorical sample of z (Gumbel-max or inverse CDF) | final Gumbel selection among 64 elites |

## 4. Rollouts

| | DreamerV3 acting | DreamerV3 imagination (training-time rollout) | TD-MPC2 planning |
| --- | --- | --- | --- |
| steps per rollout | 1 per action | 15 | 3, repeated for 6 iterations |
| independent trajectories | 1 (or one per environment) | 1,024 | 512 per iteration |
| MACs per latent transition | 375,424 (encoder + core + posterior + actor) | 365,696 (core + prior + actor) | 1,368,576 (dynamics + reward) |
| MACs per batch | 375,424 per action | 5.67 G per training step | 23.2 G per action |
| weight reuse | none (each weight once per action) | 1,024 per step | 512 per call; 4,680 per action |
| latent state per trajectory | h 512 + z 128 + a 6 | the same | z 512 + actions 18 + return 1 |
| state of the whole batch | 646 values | 0.66 M values | 0.27 M values (z of 512 samples) |
| bound by | latency (9 narrow serial stages) | throughput | throughput, but over a long serial chain (107 stages) |

Data movement (16-bit weights):
- **DreamerV3 acting:** all weights (0.76 MB) fit on chip. If they were streamed instead, that would be 0.76 MB per
  action, or 30 MB/s in real time (40 actions/s). State is 646 values, negligible.
- **TD-MPC2 planning:** full residency needs 9.9 MB: dynamics + reward + pi 3.8 MB, Q ensemble 5.8 MB, encoder 0.3 MB.
  Streaming each network once per batched call costs 97.5 MB per action (1.95 GB/s in real time). That is
  still only about 0.004 bytes per MAC, because each weight is used by 512 samples. The per-iteration batch state is
  0.27 M values (0.5 MB at 16 bit), and each 512-wide hidden layer of the batch is another 0.27 M values.

Savings an accelerator can take that the reference code does not (from the bundle; they overlap partly):
- Evaluate only the 2 Q heads the random draw picks: −23.0%.
- Share the depth-0 work, since all samples start from the same z0: −7.0%.
- Do not recompute the policy trajectories in every iteration: −2.1%.

Together that is about −30%, or roughly 16 GMAC per action.

## 5. What this means for the CGRA (observations, not yet a design)

1. **One shared kernel.** Linear → norm → activation is all of the MACs in both models. A PE array plus a row
   epilogue (a norm reduction and a programmable activation) covers both. The epilogue functions must be
   reconfigurable: RMSNorm or LayerNorm, SiLU or Mish, sigmoid and tanh for the GRU, grouped softmax (4, 8, 101,
   64), and log or exp for the samplers.
2. **Two opposite operating points on the same kernel.**
   - DreamerV3 acting is batch 1, uses each weight once, and has 9 narrow stages. It needs resident weights
     (0.76 MB) and low latency per stage.
   - TD-MPC2 is batch 512 and uses each weight about 4,700 times. It needs throughput, and its weights can stay in
     the PEs while the samples stream through.

   The measurable reconfiguration is therefore how the array is split between output lanes and samples (or
   trajectories). DreamerV3 spreads one vector over many lanes or blocks; TD-MPC2 tiles lanes x samples. This is
   Opportunities B and C of the plan, made concrete.
3. **Which data dominates movement depends on the workload.**
   - **DreamerV3 acting and TD-MPC2 planning:** weights dominate. The state is 646 values vs 379 k weights, and
     0.27 M batch values vs 5.0 M weights. A local state buffer matters for latency (no round trip between steps),
     but traffic is set by the weights.
   - **DreamerV3 imagination is the exception** (see 02). Its batch state, 1,024 trajectories x 646 values = 0.66 M,
     is 1.8x its weights (0.37 M). There, keeping the latent state on chip (Opportunity A) matters as much as
     keeping the weights.
   - At batch 1, streaming weights is memory bound, which matches WMPA's claim about rollouts. At batch 512 it is
     compute bound.
4. **The rollout pattern appears in TD-MPC2 planning and in DreamerV3 imagination, not in DreamerV3 acting.** To
   show one mechanism serving both models, the benchmark set should include DreamerV3 imagination (prior path, 1,024
   trajectories x 15 steps; the prior's 45,440 weights are already exported) next to DreamerV3 acting and TD-MPC2
   planning.
5. **Scale.** TD-MPC2 planning needs 464 GMAC/s for real time, or about 330 GMAC/s with the savings above. That is
   about 930 MACs/cycle at 500 MHz at full use, against 16 MACs in the current weight-stationary GRU block. The
   evaluation must choose between full real time on a large array, a reduced planner (fewer samples or iterations,
   with the return measured), or throughput per latent transition reported on a course-sized array.

## 6. Decisions for the next step

1. Benchmark set: DreamerV3 acting + DreamerV3 imagination + TD-MPC2 planning (recommended), or acting and planning only.
2. Target: real-time TD-MPC2 (a large array), a reduced planner, or transitions per second on a fixed-size array.
3. Whether to apply the accelerator-only savings (2 Q heads, shared depth-0 work) and verify them against the trace.
4. Numerics for TD-MPC2: a float32 port and a fixed-point golden model (LayerNorm, Mish, SimNorm, two-hot decode).
   Pass thresholds come from bf16 vs fp32 on its trace, as for DreamerV3.
