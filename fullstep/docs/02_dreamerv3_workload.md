# Step 1b (branch `jiyoon`): how DreamerV3 trains and acts, and what the chip needs from training

The question before any architecture change: what exactly does DreamerV3 compute when it trains
and when it acts, why is it a world model, how does one acting step decompose the way the GRU
step did (MAC → activation → state update), and which trained values does the chip need.

Sources: Hafner et al., *Mastering Diverse Domains through World Models* (arXiv 2301.04104v2,
Apr 2024; "the paper"), and DreamerV3's code at `e01491f`, the commit `main` pins. Numbers for
size1m / walker-walk are machine-written by `fullstep/eval/workload.py`
(`fullstep/results/workload.md`) and `fullstep/eval/kernel_inventory.py`
(`fullstep/results/kernel_inventory.md`), both read off DreamerV3's own code.

---

## 1. Why it is a world model

DreamerV3 learns a model of the environment, the **RSSM** (paper eq. 1), and then learns its
behaviour inside that model instead of in the real environment:

| part | role | code |
|---|---|---|
| sequence model | h_t = f(h_{t−1}, z_{t−1}, a_{t−1}): deterministic memory | `RSSM._core` (block GRU) |
| encoder (posterior) | z_t ~ q(z_t \| h_t, x_t): what the observation says | `Encoder` + `RSSM._observe` (`obs0`, `obslogit`) |
| dynamics predictor (prior) | ẑ_t ~ p(ẑ_t \| h_t): the same z, predicted without the observation | `RSSM._prior` (`prior0/1`, `priorlogit`) |
| reward, continue predictors | r̂_t, ĉ_t from (h_t, z_t) | `rew`, `con` heads |
| decoder | x̂_t from (h_t, z_t): forces z to carry the observation | `Decoder` |

z is 32 categorical variables (4 classes each at size1m), sampled with a 1% uniform mix. Because
the prior predicts z from h alone, the model can roll forward with no observations: it *imagines*
trajectories. The actor and critic are trained only on those imagined trajectories (paper §Critic
and §Actor learning). That is what makes it model-based: the environment is consulted only to
collect data and to act.

## 2. Training: one gradient step, three phases

Defaults (`configs.yaml`, `dmc_proprio`): batch 16 sequences × 64 steps from the replay buffer,
imagination from every one of the 1,024 posterior states for 15 steps, 16 environments, train
ratio 1024. Training runs `train_ratio / (16·64)` = **1 gradient step per environment step**
(`embodied/run/train.py`). One step (`Agent.loss`, one optimizer update over all modules):

1. **World-model learning** on the replayed sequences: encoder → RSSM observe (sequence model +
   posterior) over 64 steps → prior, decoder, reward and continue heads. Loss (paper eq. 2–3):
   reconstruction (symlog squared error), reward (symexp two-hot, 255 bins), continue (logistic),
   KL(posterior ‖ prior) with free bits 1 nat, as the dynamics loss (weight 1) and the
   representation loss (weight 0.1).
2. **Imagination**: from all 1,024 posterior states, prior + sequence model + actor for 15 steps.
   No gradient flows back into the world model (`sg(imgfeat)`): this phase is pure forward
   inference, like acting.
3. **Actor-critic learning** on the imagined states: predicted rewards and continues → λ-returns
   (λ = 0.95, horizon 333); critic = two-hot over 255 bins, regularized toward an EMA "slow
   critic"; actor = REINFORCE with returns normalized by their 5th–95th percentile range, entropy
   3·10⁻⁴; plus a critic loss on replayed states (weight 0.3).

Optimizer: adaptive gradient clipping (0.3) + LaProp, learning rate 4·10⁻⁵; the slow critic
follows the critic with rate 0.02.

**Compute of one training step** (`fullstep/results/workload.md`, dead code removed as XLA does):

| part | forward + backward MACs | share |
|---|---|---|
| world model (encoder, RSSM observe, prior for KL, decoder, reward + continue) | 1.59 G | 10.9% |
| imagination (RSSM + actor, forward only) | 5.67 G | 39.0% |
| actor-critic heads on imagined and replayed states | 7.28 G | 50.1% |
| **total** | **14.54 G** | |

Per environment step that is **14.5 G MACs of training against 375 k MACs of acting, 38,738×**.
Training belongs on a GPU. The chip's job is the deployed agent: acting with frozen weights. The
imagination phase is the same kind of forward-only work, which is why it is a natural extension
later.

## 3. Acting: one step, observation → action

`Agent.policy`: encoder → `RSSM.observe` (one step) → actor. The decoder is not called
(`dec_carry` is empty). State carried between steps: h (512), z (32 × 4 one-hot), a (6).

### 3.1 The GRU's three parts, generalized
`main` splits the block GRU into (1) MAC, (2) activation, (3) state update. Every stage of the
acting step has the same shape:

| stage | (1) MAC | (2) nonlinearity | (3) update / output |
|---|---|---|---|
| S0 input | — | symlog(obs); a/max(1,\|a\|); reset masks | operands for S1/S2 |
| S1 encoder | 3 Linear (24→64, 64→64, 64→64) | RMSNorm(64) + SiLU after each | tokens (64) |
| S2 core inputs | `dynin0/1/2` (512, 128 one-hot, 6 → 64); `dynhid0` 8 × (256→64) | RMSNorm(64) + SiLU; RMSNorm over all 512 + SiLU | xg (8 × 64) |
| S3 GRU (`main`'s kernel) | `dyngru` 8 × (64→192) | σ(r), tanh(r⊙c), σ(u − 1) | **h ← h + u⊙(c − h)** |
| S4 posterior | `obs0` (576→64), `obslogit` (64→128) | RMSNorm + SiLU; unimix softmax per group | **z ← sample** (32 × 4) |
| S5 actor | 3 Linear (640→64, 64→64, 64→64); heads 64→6, 64→6 | RMSNorm + SiLU; tanh(mean), 0.1 + 0.9σ(s + 2) | **a ← tanh(m) + std·ε** |

So "supporting the whole inference" means supporting three state updates instead of one (h, z
and a), five kinds of nonlinear stage, and 15 Linear layers of three shapes (dense, block,
one-hot).

### 3.2 Where the MACs are (`fullstep/results/kernel_inventory.md`)

| stage | MACs | share |
|---|---|---|
| S1 encoder | 9,728 | 2.6% |
| S2 `dynin0/1/2` | 41,344 | 11.0% |
| S2 `dynhid0` | 131,072 | 34.9% |
| S3 `dyngru` | 98,304 | 26.2% |
| S4 posterior | 45,056 | 12.0% |
| S5 actor | 49,920 | 13.3% |
| **total** | **375,424** | |

## 4. What training must produce for the chip

All learned parameters of the size1m agent (`fullstep/results/workload.md`):

| module | needed for | parameters |
|---|---|---|
| encoder (3 Linear + 3 RMSNorm scales) | acting | 10,112 |
| RSSM sequence model (`dynin0/1/2`, `dynhid0`, `dyngru` + norm scales) | acting | 273,664 |
| RSSM posterior (`obs0`, `obslogit`) | acting | 45,312 |
| actor (3 Linear + 3 scales + mean, stddev heads) | acting | 50,316 |
| RSSM prior (`prior0/1`, `priorlogit`) | imagination | 45,440 |
| decoder, reward, continue, critic, slow critic, normalizer statistics | training only | 282,136 |
| **total** | | **706,980** |

**The acting chip needs 41 tensors, 379,404 values** (54% of the model):

| group | tensors (DreamerV3 names) |
|---|---|
| encoder | `enc/mlp{0,1,2}/{kernel,bias}`, `enc/mlp{0,1,2}norm/scale` |
| sequence model | `dyn/dynin{0,1,2}/{kernel,bias}`, `dyn/dynin{0,1,2}norm/scale`, `dyn/dynhid0/{kernel,bias}`, `dyn/dynhid0norm/scale`, `dyn/dyngru/{kernel,bias}` |
| posterior | `dyn/obs0/{kernel,bias}`, `dyn/obs0norm/scale`, `dyn/obslogit/{kernel,bias}` |
| actor | `pol/mlp/linear{0,1,2}/{kernel,bias}`, `pol/mlp/norm{0,1,2}/scale`, `pol/head/action/{mean,stddev}/{kernel,bias}` |

The training-only modules are never loaded on the chip, but they must be trained: the actor only
learns through the reward, continue and critic predictions on imagined states.

Not learned, fixed by DreamerV3's configuration: RMSNorm ε = 10⁻⁴, the update-gate offset −1,
unimix 0.01, std range [0.1, 1], the symlog transform, 4 classes × 32 groups. After training we
derive one more thing ourselves: the fixed-point format of every tensor (calibrated on recorded
episodes, `fullstep/golden/fixed.py`).

**What we have today:** `params/size1m_core_params.npz` holds the 14 sequence-model tensors
(273,664 values, 72% of what acting needs). The other **27 tensors (105,740 values: encoder,
posterior, actor) must be exported** from the checkpoint (`LOGDIR/ckpt/<latest>/agent.pkl`;
`fullstep/golden/params_io.load_checkpoint` reads it).

## 5. Steps to support the whole acting step
1. **Weights**: export the 41 acting tensors (and the 8 prior tensors, for imagination later)
   from the trained walker-walk checkpoint.
2. **Kernels**: freeze the per-stage specification of §3.1 (shapes, formats, golden function);
   the golden model already implements every stage (`fullstep/golden/`).
3. **Accuracy**: rerun the bf16-criterion check and format calibration on the trained weights,
   including closed-loop episodes in the environment.
4. **Architecture**: choose the direction (`docs/01_analysis.md` §4) for the two dominant costs,
   MAC throughput and reconfiguration.
5. **RTL** per unit, then the whole step, bit-exact against the golden model.
6. **System test**: the chip in the loop with walker-walk, compared on episode return.
