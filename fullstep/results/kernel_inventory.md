# Kernel inventory of one DreamerV3 acting step

<!-- Written by fullstep/eval/kernel_inventory.py. Do not edit. -->

Source: DreamerV3 Agent.policy @ e01491f, size1m + dmc_proprio (walker-walk), float32, batch 1. The jaxpr of `Agent.policy` has 443 primitive operations after flattening nested calls; every one is attributed to a source line and assigned to exactly one kernel class below.

## Kernel classes

| kernel class | primitives | element ops | MACs | JAX primitives | model source lines |
|---|---|---|---|---|---|
| block GEMV (BlockLinear) | 2 | 2,048 | 229,376 | dot_general×2 | rssm.py:150, rssm.py:152 |
| GEMV (Linear) | 13 | 780 | 146,048 | dot_general×13 | agent.py:125, rssm.py:141, rssm.py:143, rssm.py:145, rssm.py:170, rssm.py:222, rssm.py:84 |
| data movement: concat, repeat, reshape, split, cast | 44 | 23,793 | 0 | broadcast_in_dim×19, reshape×15, concatenate×5, slice×3, transpose×2 | agent.py:125, agent.py:51, agent.py:53, rssm.py:136, rssm.py:139, rssm.py:140, rssm.py:141, rssm.py:143, rssm.py:145, rssm.py:147, rssm.py:148, rssm.py:150, rssm.py:152, rssm.py:153, rssm.py:170, rssm.py:171, rssm.py:219, rssm.py:222, rssm.py:82, rssm.py:84 |
| RMSNorm: mean of squares, rsqrt, scale | 110 | 4,674 | 0 | broadcast_in_dim×22, mul×22, integer_pow×11, reduce_sum×11, div×11, name×11, add×11, rsqrt×11 | agent.py:125, rssm.py:142, rssm.py:144, rssm.py:146, rssm.py:151, rssm.py:223, rssm.py:85 |
| GRU gating: sigmoid(r), tanh(r c), sigmoid(u - 1), blend | 9 | 4,608 | 0 | mul×3, logistic×2, sub×2, tanh×1, add×1 | rssm.py:155, rssm.py:156, rssm.py:157, rssm.py:158 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | 34 | 2,952 | 0 | broadcast_in_dim×5, sub×4, add×3, stop_gradient×3, convert_element_type×2, max×2, log×2, neg×2, shift_right_logical×1, or×1, bitcast_convert_type×1, mul×1, argmax×1, iota×1, eq×1, reduce_max×1, exp×1, reduce_sum×1, div×1 | rssm.py:87 |
| bias add | 15 | 2,828 | 0 | add×15 | agent.py:125, rssm.py:141, rssm.py:143, rssm.py:145, rssm.py:150, rssm.py:152, rssm.py:170, rssm.py:222, rssm.py:84 |
| SiLU: x sigmoid(x) | 22 | 2,304 | 0 | logistic×11, mul×11 | rssm.py:151, rssm.py:223 |
| reset / availability masks (select) | 62 | 2,188 | 0 | broadcast_in_dim×36, select_n×12, reduce_and×8, ne×4, not×2 | rssm.py:219, rssm.py:76, rssm.py:77, rssm.py:78, rssm.py:79 |
| diagnostic: isfinite checks of the outputs (not needed in hardware) | 30 | 1,527 | 0 | reduce_and×15, is_finite×12, broadcast_in_dim×3 | agent.py:129 |
| posterior distribution: unimix softmax -> log probs | 15 | 1,344 | 0 | broadcast_in_dim×3, div×2, mul×2, reduce_max×1, max×1, stop_gradient×1, sub×1, exp×1, reduce_sum×1, add×1, log×1 | rssm.py:174 |
| RNG: key split and random bits (threefry2x32) | 40 | 279 | 0 | slice×17, squeeze×16, random_wrap×3, random_bits×2, random_split×1, random_unwrap×1 | agent.py:18, rssm.py:87 |
| symlog of the observation | 12 | 96 | 0 | sign×3, abs×3, log1p×3, mul×3 | rssm.py:219 |
| action sample: eps = sqrt(2) erfinv(u); a = mean + std eps | 14 | 69 | 0 | mul×3, broadcast_in_dim×2, sub×2, add×2, shift_right_logical×1, or×1, bitcast_convert_type×1, max×1, erf_inv×1 | agent.py:18 |
| dead code: minent / maxent entropies of the action head (unused when acting) | 10 | 60 | 0 | mul×4, integer_pow×2, log×2, add×2 | agent.py:125 |
| action head: tanh(mean); std = lo + (hi - lo) sigmoid(s + 2) | 7 | 42 | 0 | add×2, broadcast_in_dim×2, logistic×1, mul×1, tanh×1 | agent.py:125 |
| action clip: a / max(1, |a|) | 4 | 24 | 0 | abs×1, max×1, stop_gradient×1, div×1 | rssm.py:137 |

## Linear layers

| layer | K (in) | N (out) | blocks | MACs | RMSNorm length |
|---|---|---|---|---|---|
| enc/mlp0 | 24 | 64 | 1 | 1,536 | 64 |
| enc/mlp1 | 64 | 64 | 1 | 4,096 | 64 |
| enc/mlp2 | 64 | 64 | 1 | 4,096 | 64 |
| dyn/dynin0 | 512 | 64 | 1 | 32,768 | 64 |
| dyn/dynin1 | 128 | 64 | 1 | 8,192 | 64 |
| dyn/dynin2 | 6 | 64 | 1 | 384 | 64 |
| dyn/dynhid0 | 256 | 64 | 8 | 131,072 | 512 |
| dyn/dyngru | 64 | 192 | 8 | 98,304 | - |
| dyn/obs0 | 576 | 64 | 1 | 36,864 | 64 |
| dyn/obslogit | 64 | 128 | 1 | 8,192 | - |
| pol/mlp/linear0 | 640 | 64 | 1 | 40,960 | 64 |
| pol/mlp/linear1 | 64 | 64 | 1 | 4,096 | 64 |
| pol/mlp/linear2 | 64 | 64 | 1 | 4,096 | 64 |
| pol/head/action/mean | 64 | 6 | 1 | 384 | - |
| pol/head/action/stddev | 64 | 6 | 1 | 384 | - |
| **total** | | | | **375,424** | |

MACs here are dense, as JAX computes them: `dyn/dynin1` and the z part of `pol/mlp/linear0` multiply a one-hot vector (32 of 128 entries are 1).

## Attribution (model line → library function → primitive)

| kernel class | model site | model line | library | primitive | count | elements | MACs |
|---|---|---|---|---|---|---|---|
| GEMV (Linear) | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | nets.Linear.__call__ | dot_general | 5 | 204 | 49,920 |
| GEMV (Linear) | rssm.py:141 | `x0 = self.sub('dynin0', nn.Linear, self.hidden, **self.kw)(deter)` | nets.Linear.__call__ | dot_general | 1 | 64 | 32,768 |
| GEMV (Linear) | rssm.py:143 | `x1 = self.sub('dynin1', nn.Linear, self.hidden, **self.kw)(stoch)` | nets.Linear.__call__ | dot_general | 1 | 64 | 8,192 |
| GEMV (Linear) | rssm.py:145 | `x2 = self.sub('dynin2', nn.Linear, self.hidden, **self.kw)(action)` | nets.Linear.__call__ | dot_general | 1 | 64 | 384 |
| GEMV (Linear) | rssm.py:170 | `x = self.sub(name, nn.Linear, self.stoch * self.classes, **kw)(x)` | nets.Linear.__call__ | dot_general | 1 | 128 | 8,192 |
| GEMV (Linear) | rssm.py:222 | `x = self.sub(f'mlp{i}', nn.Linear, self.units, **self.kw)(x)` | nets.Linear.__call__ | dot_general | 3 | 192 | 9,728 |
| GEMV (Linear) | rssm.py:84 | `x = self.sub(f'obs{i}', nn.Linear, self.hidden, **self.kw)(x)` | nets.Linear.__call__ | dot_general | 1 | 64 | 36,864 |
| GRU gating: sigmoid(r), tanh(r c), sigmoid(u - 1), blend | rssm.py:155 | `reset = jax.nn.sigmoid(reset)` | - | logistic | 1 | 512 | 0 |
| GRU gating: sigmoid(r), tanh(r c), sigmoid(u - 1), blend | rssm.py:156 | `cand = jnp.tanh(reset * cand)` | - | mul | 1 | 512 | 0 |
| GRU gating: sigmoid(r), tanh(r c), sigmoid(u - 1), blend | rssm.py:156 | `cand = jnp.tanh(reset * cand)` | - | tanh | 1 | 512 | 0 |
| GRU gating: sigmoid(r), tanh(r c), sigmoid(u - 1), blend | rssm.py:157 | `update = jax.nn.sigmoid(update - 1)` | - | logistic | 1 | 512 | 0 |
| GRU gating: sigmoid(r), tanh(r c), sigmoid(u - 1), blend | rssm.py:157 | `update = jax.nn.sigmoid(update - 1)` | - | sub | 1 | 512 | 0 |
| GRU gating: sigmoid(r), tanh(r c), sigmoid(u - 1), blend | rssm.py:158 | `deter = update * cand + (1 - update) * deter` | - | add | 1 | 512 | 0 |
| GRU gating: sigmoid(r), tanh(r c), sigmoid(u - 1), blend | rssm.py:158 | `deter = update * cand + (1 - update) * deter` | - | mul | 2 | 1,024 | 0 |
| GRU gating: sigmoid(r), tanh(r c), sigmoid(u - 1), blend | rssm.py:158 | `deter = update * cand + (1 - update) * deter` | - | sub | 1 | 512 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | nets.Norm.__call__ | add | 3 | 3 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | nets.Norm.__call__ | broadcast_in_dim | 6 | 195 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | nets.Norm.__call__ | div | 3 | 3 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | nets.Norm.__call__ | integer_pow | 3 | 192 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | nets.Norm.__call__ | mul | 6 | 384 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | nets.Norm.__call__ | name | 3 | 3 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | nets.Norm.__call__ | reduce_sum | 3 | 3 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | nets.Norm.__call__ | rsqrt | 3 | 3 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:142 | `x0 = nn.act(self.act)(self.sub('dynin0norm', nn.Norm, self.norm)(x0))` | nets.Norm.__call__ | add | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:142 | `x0 = nn.act(self.act)(self.sub('dynin0norm', nn.Norm, self.norm)(x0))` | nets.Norm.__call__ | broadcast_in_dim | 2 | 65 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:142 | `x0 = nn.act(self.act)(self.sub('dynin0norm', nn.Norm, self.norm)(x0))` | nets.Norm.__call__ | div | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:142 | `x0 = nn.act(self.act)(self.sub('dynin0norm', nn.Norm, self.norm)(x0))` | nets.Norm.__call__ | integer_pow | 1 | 64 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:142 | `x0 = nn.act(self.act)(self.sub('dynin0norm', nn.Norm, self.norm)(x0))` | nets.Norm.__call__ | mul | 2 | 128 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:142 | `x0 = nn.act(self.act)(self.sub('dynin0norm', nn.Norm, self.norm)(x0))` | nets.Norm.__call__ | name | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:142 | `x0 = nn.act(self.act)(self.sub('dynin0norm', nn.Norm, self.norm)(x0))` | nets.Norm.__call__ | reduce_sum | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:142 | `x0 = nn.act(self.act)(self.sub('dynin0norm', nn.Norm, self.norm)(x0))` | nets.Norm.__call__ | rsqrt | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:144 | `x1 = nn.act(self.act)(self.sub('dynin1norm', nn.Norm, self.norm)(x1))` | nets.Norm.__call__ | add | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:144 | `x1 = nn.act(self.act)(self.sub('dynin1norm', nn.Norm, self.norm)(x1))` | nets.Norm.__call__ | broadcast_in_dim | 2 | 65 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:144 | `x1 = nn.act(self.act)(self.sub('dynin1norm', nn.Norm, self.norm)(x1))` | nets.Norm.__call__ | div | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:144 | `x1 = nn.act(self.act)(self.sub('dynin1norm', nn.Norm, self.norm)(x1))` | nets.Norm.__call__ | integer_pow | 1 | 64 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:144 | `x1 = nn.act(self.act)(self.sub('dynin1norm', nn.Norm, self.norm)(x1))` | nets.Norm.__call__ | mul | 2 | 128 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:144 | `x1 = nn.act(self.act)(self.sub('dynin1norm', nn.Norm, self.norm)(x1))` | nets.Norm.__call__ | name | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:144 | `x1 = nn.act(self.act)(self.sub('dynin1norm', nn.Norm, self.norm)(x1))` | nets.Norm.__call__ | reduce_sum | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:144 | `x1 = nn.act(self.act)(self.sub('dynin1norm', nn.Norm, self.norm)(x1))` | nets.Norm.__call__ | rsqrt | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:146 | `x2 = nn.act(self.act)(self.sub('dynin2norm', nn.Norm, self.norm)(x2))` | nets.Norm.__call__ | add | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:146 | `x2 = nn.act(self.act)(self.sub('dynin2norm', nn.Norm, self.norm)(x2))` | nets.Norm.__call__ | broadcast_in_dim | 2 | 65 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:146 | `x2 = nn.act(self.act)(self.sub('dynin2norm', nn.Norm, self.norm)(x2))` | nets.Norm.__call__ | div | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:146 | `x2 = nn.act(self.act)(self.sub('dynin2norm', nn.Norm, self.norm)(x2))` | nets.Norm.__call__ | integer_pow | 1 | 64 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:146 | `x2 = nn.act(self.act)(self.sub('dynin2norm', nn.Norm, self.norm)(x2))` | nets.Norm.__call__ | mul | 2 | 128 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:146 | `x2 = nn.act(self.act)(self.sub('dynin2norm', nn.Norm, self.norm)(x2))` | nets.Norm.__call__ | name | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:146 | `x2 = nn.act(self.act)(self.sub('dynin2norm', nn.Norm, self.norm)(x2))` | nets.Norm.__call__ | reduce_sum | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:146 | `x2 = nn.act(self.act)(self.sub('dynin2norm', nn.Norm, self.norm)(x2))` | nets.Norm.__call__ | rsqrt | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:151 | `x = nn.act(self.act)(self.sub(f'dynhid{i}norm', nn.Norm, self.norm)...` | nets.Norm.__call__ | add | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:151 | `x = nn.act(self.act)(self.sub(f'dynhid{i}norm', nn.Norm, self.norm)...` | nets.Norm.__call__ | broadcast_in_dim | 2 | 513 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:151 | `x = nn.act(self.act)(self.sub(f'dynhid{i}norm', nn.Norm, self.norm)...` | nets.Norm.__call__ | div | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:151 | `x = nn.act(self.act)(self.sub(f'dynhid{i}norm', nn.Norm, self.norm)...` | nets.Norm.__call__ | integer_pow | 1 | 512 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:151 | `x = nn.act(self.act)(self.sub(f'dynhid{i}norm', nn.Norm, self.norm)...` | nets.Norm.__call__ | mul | 2 | 1,024 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:151 | `x = nn.act(self.act)(self.sub(f'dynhid{i}norm', nn.Norm, self.norm)...` | nets.Norm.__call__ | name | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:151 | `x = nn.act(self.act)(self.sub(f'dynhid{i}norm', nn.Norm, self.norm)...` | nets.Norm.__call__ | reduce_sum | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:151 | `x = nn.act(self.act)(self.sub(f'dynhid{i}norm', nn.Norm, self.norm)...` | nets.Norm.__call__ | rsqrt | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:223 | `x = nn.act(self.act)(self.sub(f'mlp{i}norm', nn.Norm, self.norm)(x))` | nets.Norm.__call__ | add | 3 | 3 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:223 | `x = nn.act(self.act)(self.sub(f'mlp{i}norm', nn.Norm, self.norm)(x))` | nets.Norm.__call__ | broadcast_in_dim | 6 | 195 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:223 | `x = nn.act(self.act)(self.sub(f'mlp{i}norm', nn.Norm, self.norm)(x))` | nets.Norm.__call__ | div | 3 | 3 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:223 | `x = nn.act(self.act)(self.sub(f'mlp{i}norm', nn.Norm, self.norm)(x))` | nets.Norm.__call__ | integer_pow | 3 | 192 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:223 | `x = nn.act(self.act)(self.sub(f'mlp{i}norm', nn.Norm, self.norm)(x))` | nets.Norm.__call__ | mul | 6 | 384 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:223 | `x = nn.act(self.act)(self.sub(f'mlp{i}norm', nn.Norm, self.norm)(x))` | nets.Norm.__call__ | name | 3 | 3 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:223 | `x = nn.act(self.act)(self.sub(f'mlp{i}norm', nn.Norm, self.norm)(x))` | nets.Norm.__call__ | reduce_sum | 3 | 3 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:223 | `x = nn.act(self.act)(self.sub(f'mlp{i}norm', nn.Norm, self.norm)(x))` | nets.Norm.__call__ | rsqrt | 3 | 3 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:85 | `x = nn.act(self.act)(self.sub(f'obs{i}norm', nn.Norm, self.norm)(x))` | nets.Norm.__call__ | add | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:85 | `x = nn.act(self.act)(self.sub(f'obs{i}norm', nn.Norm, self.norm)(x))` | nets.Norm.__call__ | broadcast_in_dim | 2 | 65 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:85 | `x = nn.act(self.act)(self.sub(f'obs{i}norm', nn.Norm, self.norm)(x))` | nets.Norm.__call__ | div | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:85 | `x = nn.act(self.act)(self.sub(f'obs{i}norm', nn.Norm, self.norm)(x))` | nets.Norm.__call__ | integer_pow | 1 | 64 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:85 | `x = nn.act(self.act)(self.sub(f'obs{i}norm', nn.Norm, self.norm)(x))` | nets.Norm.__call__ | mul | 2 | 128 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:85 | `x = nn.act(self.act)(self.sub(f'obs{i}norm', nn.Norm, self.norm)(x))` | nets.Norm.__call__ | name | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:85 | `x = nn.act(self.act)(self.sub(f'obs{i}norm', nn.Norm, self.norm)(x))` | nets.Norm.__call__ | reduce_sum | 1 | 1 | 0 |
| RMSNorm: mean of squares, rsqrt, scale | rssm.py:85 | `x = nn.act(self.act)(self.sub(f'obs{i}norm', nn.Norm, self.norm)(x))` | nets.Norm.__call__ | rsqrt | 1 | 1 | 0 |
| RNG: key split and random bits (threefry2x32) | agent.py:18 | `sample = lambda xs: jax.tree.map(lambda x: x.sample(nj.seed()), xs)` | outs.Normal.sample | random_bits | 1 | 6 | 0 |
| RNG: key split and random bits (threefry2x32) | agent.py:18 | `sample = lambda xs: jax.tree.map(lambda x: x.sample(nj.seed()), xs)` | outs.Normal.sample | random_wrap | 1 | 1 | 0 |
| RNG: key split and random bits (threefry2x32) | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | - | random_split | 1 | 16 | 0 |
| RNG: key split and random bits (threefry2x32) | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | - | random_unwrap | 1 | 32 | 0 |
| RNG: key split and random bits (threefry2x32) | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | - | random_wrap | 1 | 1 | 0 |
| RNG: key split and random bits (threefry2x32) | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | - | slice | 17 | 62 | 0 |
| RNG: key split and random bits (threefry2x32) | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | - | squeeze | 16 | 32 | 0 |
| RNG: key split and random bits (threefry2x32) | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.Categorical.sample | random_bits | 1 | 128 | 0 |
| RNG: key split and random bits (threefry2x32) | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.Categorical.sample | random_wrap | 1 | 1 | 0 |
| SiLU: x sigmoid(x) | rssm.py:151 | `x = nn.act(self.act)(self.sub(f'dynhid{i}norm', nn.Norm, self.norm)...` | - | logistic | 1 | 512 | 0 |
| SiLU: x sigmoid(x) | rssm.py:151 | `x = nn.act(self.act)(self.sub(f'dynhid{i}norm', nn.Norm, self.norm)...` | - | mul | 1 | 512 | 0 |
| SiLU: x sigmoid(x) | rssm.py:223 | `x = nn.act(self.act)(self.sub(f'mlp{i}norm', nn.Norm, self.norm)(x))` | - | logistic | 10 | 640 | 0 |
| SiLU: x sigmoid(x) | rssm.py:223 | `x = nn.act(self.act)(self.sub(f'mlp{i}norm', nn.Norm, self.norm)(x))` | - | mul | 10 | 640 | 0 |
| action clip: a / max(1, |a|) | rssm.py:137 | `action /= sg(jnp.maximum(1, jnp.abs(action)))` | - | abs | 1 | 6 | 0 |
| action clip: a / max(1, |a|) | rssm.py:137 | `action /= sg(jnp.maximum(1, jnp.abs(action)))` | - | div | 1 | 6 | 0 |
| action clip: a / max(1, |a|) | rssm.py:137 | `action /= sg(jnp.maximum(1, jnp.abs(action)))` | - | max | 1 | 6 | 0 |
| action clip: a / max(1, |a|) | rssm.py:137 | `action /= sg(jnp.maximum(1, jnp.abs(action)))` | - | stop_gradient | 1 | 6 | 0 |
| action head: tanh(mean); std = lo + (hi - lo) sigmoid(s + 2) | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | heads.Head.bounded_normal | add | 2 | 12 | 0 |
| action head: tanh(mean); std = lo + (hi - lo) sigmoid(s + 2) | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | heads.Head.bounded_normal | broadcast_in_dim | 2 | 12 | 0 |
| action head: tanh(mean); std = lo + (hi - lo) sigmoid(s + 2) | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | heads.Head.bounded_normal | logistic | 1 | 6 | 0 |
| action head: tanh(mean); std = lo + (hi - lo) sigmoid(s + 2) | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | heads.Head.bounded_normal | mul | 1 | 6 | 0 |
| action head: tanh(mean); std = lo + (hi - lo) sigmoid(s + 2) | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | heads.Head.bounded_normal | tanh | 1 | 6 | 0 |
| action sample: eps = sqrt(2) erfinv(u); a = mean + std eps | agent.py:18 | `sample = lambda xs: jax.tree.map(lambda x: x.sample(nj.seed()), xs)` | outs.Normal.sample | add | 2 | 12 | 0 |
| action sample: eps = sqrt(2) erfinv(u); a = mean + std eps | agent.py:18 | `sample = lambda xs: jax.tree.map(lambda x: x.sample(nj.seed()), xs)` | outs.Normal.sample | bitcast_convert_type | 1 | 6 | 0 |
| action sample: eps = sqrt(2) erfinv(u); a = mean + std eps | agent.py:18 | `sample = lambda xs: jax.tree.map(lambda x: x.sample(nj.seed()), xs)` | outs.Normal.sample | broadcast_in_dim | 2 | 2 | 0 |
| action sample: eps = sqrt(2) erfinv(u); a = mean + std eps | agent.py:18 | `sample = lambda xs: jax.tree.map(lambda x: x.sample(nj.seed()), xs)` | outs.Normal.sample | erf_inv | 1 | 6 | 0 |
| action sample: eps = sqrt(2) erfinv(u); a = mean + std eps | agent.py:18 | `sample = lambda xs: jax.tree.map(lambda x: x.sample(nj.seed()), xs)` | outs.Normal.sample | max | 1 | 6 | 0 |
| action sample: eps = sqrt(2) erfinv(u); a = mean + std eps | agent.py:18 | `sample = lambda xs: jax.tree.map(lambda x: x.sample(nj.seed()), xs)` | outs.Normal.sample | mul | 3 | 18 | 0 |
| action sample: eps = sqrt(2) erfinv(u); a = mean + std eps | agent.py:18 | `sample = lambda xs: jax.tree.map(lambda x: x.sample(nj.seed()), xs)` | outs.Normal.sample | or | 1 | 6 | 0 |
| action sample: eps = sqrt(2) erfinv(u); a = mean + std eps | agent.py:18 | `sample = lambda xs: jax.tree.map(lambda x: x.sample(nj.seed()), xs)` | outs.Normal.sample | shift_right_logical | 1 | 6 | 0 |
| action sample: eps = sqrt(2) erfinv(u); a = mean + std eps | agent.py:18 | `sample = lambda xs: jax.tree.map(lambda x: x.sample(nj.seed()), xs)` | outs.Normal.sample | sub | 2 | 7 | 0 |
| bias add | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | nets.Linear.__call__ | add | 5 | 204 | 0 |
| bias add | rssm.py:141 | `x0 = self.sub('dynin0', nn.Linear, self.hidden, **self.kw)(deter)` | nets.Linear.__call__ | add | 1 | 64 | 0 |
| bias add | rssm.py:143 | `x1 = self.sub('dynin1', nn.Linear, self.hidden, **self.kw)(stoch)` | nets.Linear.__call__ | add | 1 | 64 | 0 |
| bias add | rssm.py:145 | `x2 = self.sub('dynin2', nn.Linear, self.hidden, **self.kw)(action)` | nets.Linear.__call__ | add | 1 | 64 | 0 |
| bias add | rssm.py:150 | `x = self.sub(f'dynhid{i}', nn.BlockLinear, self.deter, g, **self.kw...` | nets.BlockLinear.__call__ | add | 1 | 512 | 0 |
| bias add | rssm.py:152 | `x = self.sub('dyngru', nn.BlockLinear, 3 * self.deter, g, **self.kw...` | nets.BlockLinear.__call__ | add | 1 | 1,536 | 0 |
| bias add | rssm.py:170 | `x = self.sub(name, nn.Linear, self.stoch * self.classes, **kw)(x)` | nets.Linear.__call__ | add | 1 | 128 | 0 |
| bias add | rssm.py:222 | `x = self.sub(f'mlp{i}', nn.Linear, self.units, **self.kw)(x)` | nets.Linear.__call__ | add | 3 | 192 | 0 |
| bias add | rssm.py:84 | `x = self.sub(f'obs{i}', nn.Linear, self.hidden, **self.kw)(x)` | nets.Linear.__call__ | add | 1 | 64 | 0 |
| block GEMV (BlockLinear) | rssm.py:150 | `x = self.sub(f'dynhid{i}', nn.BlockLinear, self.deter, g, **self.kw...` | nets.BlockLinear.__call__ | dot_general | 1 | 512 | 131,072 |
| block GEMV (BlockLinear) | rssm.py:152 | `x = self.sub('dyngru', nn.BlockLinear, 3 * self.deter, g, **self.kw...` | nets.BlockLinear.__call__ | dot_general | 1 | 1,536 | 98,304 |
| data movement: concat, repeat, reshape, split, cast | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | nets.Linear.__call__ | broadcast_in_dim | 5 | 204 | 0 |
| data movement: concat, repeat, reshape, split, cast | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | outs.Normal.__init__ | broadcast_in_dim | 2 | 12 | 0 |
| data movement: concat, repeat, reshape, split, cast | agent.py:51 | `self.feat2tensor = lambda x: jnp.concatenate([` | - | concatenate | 1 | 640 | 0 |
| data movement: concat, repeat, reshape, split, cast | agent.py:53 | `nn.cast(x['stoch'].reshape((*x['stoch'].shape[:-2], -1)))], -1)` | - | reshape | 1 | 128 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:136 | `stoch = stoch.reshape((stoch.shape[0], -1))` | - | reshape | 1 | 128 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:139 | `flat2group = lambda x: einops.rearrange(x, '... (g h) -> ... g h', ...` | - | reshape | 2 | 2,048 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:140 | `group2flat = lambda x: einops.rearrange(x, '... g h -> ... (g h)', ...` | - | reshape | 4 | 3,584 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:141 | `x0 = self.sub('dynin0', nn.Linear, self.hidden, **self.kw)(deter)` | nets.Linear.__call__ | broadcast_in_dim | 1 | 64 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:143 | `x1 = self.sub('dynin1', nn.Linear, self.hidden, **self.kw)(stoch)` | nets.Linear.__call__ | broadcast_in_dim | 1 | 64 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:145 | `x2 = self.sub('dynin2', nn.Linear, self.hidden, **self.kw)(action)` | nets.Linear.__call__ | broadcast_in_dim | 1 | 64 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:147 | `x = jnp.concatenate([x0, x1, x2], -1)[..., None, :].repeat(g, -2)` | - | broadcast_in_dim | 2 | 1,728 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:147 | `x = jnp.concatenate([x0, x1, x2], -1)[..., None, :].repeat(g, -2)` | - | concatenate | 1 | 192 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:147 | `x = jnp.concatenate([x0, x1, x2], -1)[..., None, :].repeat(g, -2)` | - | reshape | 1 | 1,536 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:148 | `x = group2flat(jnp.concatenate([flat2group(deter), x], -1))` | - | concatenate | 1 | 2,048 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:150 | `x = self.sub(f'dynhid{i}', nn.BlockLinear, self.deter, g, **self.kw...` | nets.BlockLinear.__call__ | broadcast_in_dim | 1 | 512 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:150 | `x = self.sub(f'dynhid{i}', nn.BlockLinear, self.deter, g, **self.kw...` | nets.BlockLinear.__call__ | reshape | 2 | 2,560 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:150 | `x = self.sub(f'dynhid{i}', nn.BlockLinear, self.deter, g, **self.kw...` | nets.BlockLinear.__call__ | transpose | 1 | 512 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:152 | `x = self.sub('dyngru', nn.BlockLinear, 3 * self.deter, g, **self.kw...` | nets.BlockLinear.__call__ | broadcast_in_dim | 1 | 1,536 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:152 | `x = self.sub('dyngru', nn.BlockLinear, 3 * self.deter, g, **self.kw...` | nets.BlockLinear.__call__ | reshape | 2 | 2,048 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:152 | `x = self.sub('dyngru', nn.BlockLinear, 3 * self.deter, g, **self.kw...` | nets.BlockLinear.__call__ | transpose | 1 | 1,536 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:153 | `gates = jnp.split(flat2group(x), 3, -1)` | - | slice | 3 | 1,536 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:170 | `x = self.sub(name, nn.Linear, self.stoch * self.classes, **kw)(x)` | nets.Linear.__call__ | broadcast_in_dim | 1 | 128 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:171 | `return x.reshape(x.shape[:-1] + (self.stoch, self.classes))` | - | reshape | 1 | 128 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:219 | `x = nn.DictConcat(vspace, 1, squish=squish)(vecs)` | nets.DictConcat.__call__ | concatenate | 1 | 24 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:219 | `x = nn.DictConcat(vspace, 1, squish=squish)(vecs)` | nets.DictConcat.__call__ | reshape | 1 | 1 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:222 | `x = self.sub(f'mlp{i}', nn.Linear, self.units, **self.kw)(x)` | nets.Linear.__call__ | broadcast_in_dim | 3 | 192 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:82 | `x = tokens if self.absolute else jnp.concatenate([deter, tokens], -1)` | - | concatenate | 1 | 576 | 0 |
| data movement: concat, repeat, reshape, split, cast | rssm.py:84 | `x = self.sub(f'obs{i}', nn.Linear, self.hidden, **self.kw)(x)` | nets.Linear.__call__ | broadcast_in_dim | 1 | 64 | 0 |
| dead code: minent / maxent entropies of the action head (unused when acting) | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | outs.Normal.entropy | add | 2 | 12 | 0 |
| dead code: minent / maxent entropies of the action head (unused when acting) | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | outs.Normal.entropy | integer_pow | 2 | 12 | 0 |
| dead code: minent / maxent entropies of the action head (unused when acting) | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | outs.Normal.entropy | log | 2 | 12 | 0 |
| dead code: minent / maxent entropies of the action head (unused when acting) | agent.py:125 | `policy = self.pol(self.feat2tensor(feat), bdims=1)` | outs.Normal.entropy | mul | 4 | 24 | 0 |
| diagnostic: isfinite checks of the outputs (not needed in hardware) | agent.py:129 | `lambda x: jnp.isfinite(x).all(range(1, x.ndim)),` | - | broadcast_in_dim | 3 | 3 | 0 |
| diagnostic: isfinite checks of the outputs (not needed in hardware) | agent.py:129 | `lambda x: jnp.isfinite(x).all(range(1, x.ndim)),` | - | is_finite | 12 | 1,509 | 0 |
| diagnostic: isfinite checks of the outputs (not needed in hardware) | agent.py:129 | `lambda x: jnp.isfinite(x).all(range(1, x.ndim)),` | - | reduce_and | 15 | 15 | 0 |
| posterior distribution: unimix softmax -> log probs | rssm.py:174 | `out = embodied.jax.outs.OneHot(logits, self.unimix)` | outs.Categorical.__init__ | add | 1 | 128 | 0 |
| posterior distribution: unimix softmax -> log probs | rssm.py:174 | `out = embodied.jax.outs.OneHot(logits, self.unimix)` | outs.Categorical.__init__ | broadcast_in_dim | 3 | 192 | 0 |
| posterior distribution: unimix softmax -> log probs | rssm.py:174 | `out = embodied.jax.outs.OneHot(logits, self.unimix)` | outs.Categorical.__init__ | div | 2 | 256 | 0 |
| posterior distribution: unimix softmax -> log probs | rssm.py:174 | `out = embodied.jax.outs.OneHot(logits, self.unimix)` | outs.Categorical.__init__ | exp | 1 | 128 | 0 |
| posterior distribution: unimix softmax -> log probs | rssm.py:174 | `out = embodied.jax.outs.OneHot(logits, self.unimix)` | outs.Categorical.__init__ | log | 1 | 128 | 0 |
| posterior distribution: unimix softmax -> log probs | rssm.py:174 | `out = embodied.jax.outs.OneHot(logits, self.unimix)` | outs.Categorical.__init__ | max | 1 | 32 | 0 |
| posterior distribution: unimix softmax -> log probs | rssm.py:174 | `out = embodied.jax.outs.OneHot(logits, self.unimix)` | outs.Categorical.__init__ | mul | 2 | 256 | 0 |
| posterior distribution: unimix softmax -> log probs | rssm.py:174 | `out = embodied.jax.outs.OneHot(logits, self.unimix)` | outs.Categorical.__init__ | reduce_max | 1 | 32 | 0 |
| posterior distribution: unimix softmax -> log probs | rssm.py:174 | `out = embodied.jax.outs.OneHot(logits, self.unimix)` | outs.Categorical.__init__ | reduce_sum | 1 | 32 | 0 |
| posterior distribution: unimix softmax -> log probs | rssm.py:174 | `out = embodied.jax.outs.OneHot(logits, self.unimix)` | outs.Categorical.__init__ | stop_gradient | 1 | 32 | 0 |
| posterior distribution: unimix softmax -> log probs | rssm.py:174 | `out = embodied.jax.outs.OneHot(logits, self.unimix)` | outs.Categorical.__init__ | sub | 1 | 128 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.Categorical.sample | add | 2 | 256 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.Categorical.sample | argmax | 1 | 32 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.Categorical.sample | bitcast_convert_type | 1 | 128 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.Categorical.sample | broadcast_in_dim | 2 | 2 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.Categorical.sample | convert_element_type | 1 | 1 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.Categorical.sample | log | 2 | 256 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.Categorical.sample | max | 1 | 128 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.Categorical.sample | mul | 1 | 128 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.Categorical.sample | neg | 2 | 256 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.Categorical.sample | or | 1 | 128 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.Categorical.sample | shift_right_logical | 1 | 128 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.Categorical.sample | sub | 2 | 129 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.OneHot._onehot_with_grad | add | 1 | 128 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.OneHot._onehot_with_grad | broadcast_in_dim | 3 | 96 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.OneHot._onehot_with_grad | convert_element_type | 1 | 128 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.OneHot._onehot_with_grad | div | 1 | 128 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.OneHot._onehot_with_grad | eq | 1 | 128 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.OneHot._onehot_with_grad | exp | 1 | 128 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.OneHot._onehot_with_grad | iota | 1 | 4 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.OneHot._onehot_with_grad | max | 1 | 32 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.OneHot._onehot_with_grad | reduce_max | 1 | 32 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.OneHot._onehot_with_grad | reduce_sum | 1 | 32 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.OneHot._onehot_with_grad | stop_gradient | 3 | 288 | 0 |
| posterior sample: Gumbel-max argmax, one-hot, straight-through | rssm.py:87 | `stoch = nn.cast(self._dist(logit).sample(seed=nj.seed()))` | outs.OneHot._onehot_with_grad | sub | 2 | 256 | 0 |
| reset / availability masks (select) | rssm.py:219 | `x = nn.DictConcat(vspace, 1, squish=squish)(vecs)` | nets.available.fn | broadcast_in_dim | 3 | 3 | 0 |
| reset / availability masks (select) | rssm.py:219 | `x = nn.DictConcat(vspace, 1, squish=squish)(vecs)` | nets.available.fn | ne | 3 | 24 | 0 |
| reset / availability masks (select) | rssm.py:219 | `x = nn.DictConcat(vspace, 1, squish=squish)(vecs)` | nets.available.fn | reduce_and | 6 | 6 | 0 |
| reset / availability masks (select) | rssm.py:219 | `x = nn.DictConcat(vspace, 1, squish=squish)(vecs)` | nets.mask | broadcast_in_dim | 6 | 48 | 0 |
| reset / availability masks (select) | rssm.py:219 | `x = nn.DictConcat(vspace, 1, squish=squish)(vecs)` | nets.where.fn | broadcast_in_dim | 8 | 50 | 0 |
| reset / availability masks (select) | rssm.py:219 | `x = nn.DictConcat(vspace, 1, squish=squish)(vecs)` | nets.where.fn | select_n | 6 | 48 | 0 |
| reset / availability masks (select) | rssm.py:76 | `deter, stoch, action = nn.mask(` | nets.mask | broadcast_in_dim | 3 | 646 | 0 |
| reset / availability masks (select) | rssm.py:76 | `deter, stoch, action = nn.mask(` | nets.where.fn | broadcast_in_dim | 9 | 667 | 0 |
| reset / availability masks (select) | rssm.py:76 | `deter, stoch, action = nn.mask(` | nets.where.fn | select_n | 6 | 664 | 0 |
| reset / availability masks (select) | rssm.py:77 | `(carry['deter'], carry['stoch'], action), ~reset)` | - | not | 1 | 1 | 0 |
| reset / availability masks (select) | rssm.py:78 | `action = nn.DictConcat(self.act_space, 1)(action)` | nets.available.fn | broadcast_in_dim | 1 | 1 | 0 |
| reset / availability masks (select) | rssm.py:78 | `action = nn.DictConcat(self.act_space, 1)(action)` | nets.available.fn | ne | 1 | 6 | 0 |
| reset / availability masks (select) | rssm.py:78 | `action = nn.DictConcat(self.act_space, 1)(action)` | nets.available.fn | reduce_and | 2 | 2 | 0 |
| reset / availability masks (select) | rssm.py:78 | `action = nn.DictConcat(self.act_space, 1)(action)` | nets.mask | broadcast_in_dim | 2 | 12 | 0 |
| reset / availability masks (select) | rssm.py:78 | `action = nn.DictConcat(self.act_space, 1)(action)` | nets.where.fn | broadcast_in_dim | 2 | 2 | 0 |
| reset / availability masks (select) | rssm.py:79 | `action = nn.mask(action, ~reset)` | - | not | 1 | 1 | 0 |
| reset / availability masks (select) | rssm.py:79 | `action = nn.mask(action, ~reset)` | nets.mask | broadcast_in_dim | 1 | 6 | 0 |
| reset / availability masks (select) | rssm.py:79 | `action = nn.mask(action, ~reset)` | nets.where.fn | broadcast_in_dim | 1 | 1 | 0 |
| symlog of the observation | rssm.py:219 | `x = nn.DictConcat(vspace, 1, squish=squish)(vecs)` | nets.symlog | abs | 3 | 24 | 0 |
| symlog of the observation | rssm.py:219 | `x = nn.DictConcat(vspace, 1, squish=squish)(vecs)` | nets.symlog | log1p | 3 | 24 | 0 |
| symlog of the observation | rssm.py:219 | `x = nn.DictConcat(vspace, 1, squish=squish)(vecs)` | nets.symlog | mul | 3 | 24 | 0 |
| symlog of the observation | rssm.py:219 | `x = nn.DictConcat(vspace, 1, squish=squish)(vecs)` | nets.symlog | sign | 3 | 24 | 0 |
