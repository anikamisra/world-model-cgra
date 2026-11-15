"""Float32 NumPy model of DreamerV3's full acting step (the readable algorithm spec).

step(params, dims, state, obs, is_first, noise_words) follows Agent.policy at e01491f op for op:
encoder MLP on symlog(obs), RSSM._observe (_core, obs0, obslogit, unimix categorical sample),
actor MLPHead (bounded normal). Sampling uses the caller's noise words exactly as
fullstep.golden.dreamer_ref does, so the two agree to float32 rounding
(fullstep/tests/test_float_ref.py checks it against the real DreamerV3 code).

noise_words selects the sampler per draw:
  u16 [S]     inverse CDF, u = U16 / 2^16 (the on-chip RNG path)
  gumbel [S, C]  DreamerV3's own sampler: z = argmax(log(unimix probs) + g), as
              jax.random.categorical does on the unimix logits (replays a recorded trace)
  g32 [A]     eps = gauss_exact(word) (the on-chip RNG path)
  eps [A]     eps given directly as floats (replays a recorded trace)

state = dict(deter [D] float32, stoch [S, C] one-hot float32, prevact [A] float32).
"""
import numpy as np

from fullstep.golden import model as M
from fullstep.golden import noise as noise_lib

F32 = np.float32


def sigmoid(x):
  x = np.asarray(x, F32)
  return (F32(1) / (F32(1) + np.exp(-x))).astype(F32)


def silu(x):
  return (x * sigmoid(x)).astype(F32)


def rms_norm(x, scale):
  x = np.asarray(x, F32)
  mean2 = np.mean(np.square(x), -1, keepdims=True, dtype=F32)
  return (x * ((F32(1) / np.sqrt(mean2 + F32(M.RMS_EPS))) * np.asarray(scale, F32))).astype(F32)


# Every Linear output of the current step (pre-activations), for calibrating the fixed-point
# accumulator formats (fullstep.golden.fixed.calibrate).
_PRE = {}


def linear(x, p, name):
  y = (np.asarray(x, F32) @ p[name + '/kernel'] + p[name + '/bias']).astype(F32)
  _PRE[name] = y
  return y


def block_linear(x, p, name):
  W = p[name + '/kernel']
  G, I, _ = W.shape
  xb = np.asarray(x, F32).reshape(G, I)
  y = np.einsum('ki,kio->ko', xb, W).astype(F32).reshape(-1)
  y = (y + p[name + '/bias']).astype(F32)
  _PRE[name] = y
  return y


def dense_norm_silu(x, p, name, norm):
  return silu(rms_norm(linear(x, p, name), p[norm + '/scale']))


def symlog(x):
  x = np.asarray(x, F32)
  return (np.sign(x) * np.log1p(np.abs(x))).astype(F32)


def unimix_probs(logits, unimix=M.UNIMIX):
  logits = np.asarray(logits, F32)
  e = np.exp(logits - logits.max(-1, keepdims=True))
  probs = e / e.sum(-1, keepdims=True)
  C = logits.shape[-1]
  return ((1 - unimix) * probs + unimix / C).astype(F32)


def sample_categorical(probs, u):
  """First class k with u < cdf_k (u per group, in [0, 1))."""
  cdf = np.cumsum(probs, -1)
  idx = np.sum(cdf <= np.asarray(u, F32)[:, None], -1)
  return np.minimum(idx, probs.shape[-1] - 1)


def sample_gumbel(probs, gumbel):
  """DreamerV3's sampler: argmax(log(probs) + g) per group (g [S, C] standard Gumbel)."""
  mixlogit = np.log(np.asarray(probs, F32)).astype(F32)
  return np.argmax(mixlogit + np.asarray(gumbel, F32).reshape(mixlogit.shape), -1)


def initial_state(dims):
  return dict(deter=np.zeros(dims.deter, F32), stoch=np.zeros((dims.stoch, dims.classes), F32),
              prevact=np.zeros(dims.act, F32))


def step(p, dims, state, obs, is_first, noise_words):
  """One acting step. Returns (new_state, action [A], internals dict)."""
  D, G = dims.deter, dims.blocks
  deter, stoch, prevact = state['deter'], state['stoch'], state['prevact']
  if is_first:
    deter, stoch, prevact = (np.zeros_like(deter), np.zeros_like(stoch), np.zeros_like(prevact))
  it = {}
  _PRE.clear()
  # Encoder.
  x = symlog(M.concat_obs(obs).astype(F32))
  for i in range(3):
    x = dense_norm_silu(x, p, f'enc/mlp{i}', f'enc/mlp{i}norm')
  tokens = it['tokens'] = x
  # RSSM._core.
  action = (prevact / np.maximum(F32(1), np.abs(prevact))).astype(F32)
  x0 = dense_norm_silu(deter, p, 'dyn/dynin0', 'dyn/dynin0norm')
  x1 = dense_norm_silu(stoch.reshape(-1), p, 'dyn/dynin1', 'dyn/dynin1norm')
  x2 = dense_norm_silu(action, p, 'dyn/dynin2', 'dyn/dynin2norm')
  shared = np.concatenate([x0, x1, x2])
  xin = np.concatenate([deter.reshape(G, -1), np.repeat(shared[None], G, 0)], -1).reshape(-1)
  xg = silu(rms_norm(block_linear(xin, p, 'dyn/dynhid0'), p['dyn/dynhid0norm/scale']))
  gates = block_linear(xg, p, 'dyn/dyngru').reshape(G, 3, -1)
  reset, cand, update = [g.reshape(-1) for g in np.split(gates, 3, 1)]
  reset = sigmoid(reset)
  cand = np.tanh(reset * cand).astype(F32)
  update = sigmoid(update - F32(1))
  deter = (update * cand + (F32(1) - update) * deter).astype(F32)
  it.update(x0=x0, x1=x1, x2=x2, xg=xg, deter=deter)
  # Posterior.
  o = dense_norm_silu(np.concatenate([deter, tokens]), p, 'dyn/obs0', 'dyn/obs0norm')
  logits = linear(o, p, 'dyn/obslogit').reshape(dims.stoch, dims.classes)
  probs = unimix_probs(logits)
  if 'gumbel' in noise_words:
    idx = sample_gumbel(probs, noise_words['gumbel'])
  else:
    idx = sample_categorical(probs, noise_lib.u16_to_float(noise_words['u16']))
  stoch = np.eye(dims.classes, dtype=F32)[idx]
  it.update(o=o, logits=logits, probs=probs, z=idx)
  # Actor.
  x = np.concatenate([deter, stoch.reshape(-1)])
  for i in range(3):
    x = dense_norm_silu(x, p, f'pol/mlp/linear{i}', f'pol/mlp/norm{i}')
    it[f'p{i}'] = x
  mean = np.tanh(linear(x, p, 'pol/head/action/mean')).astype(F32)
  std = ((M.MAXSTD - M.MINSTD) * sigmoid(linear(x, p, 'pol/head/action/stddev') + F32(2))
         + M.MINSTD).astype(F32)
  if 'eps' in noise_words:
    eps = np.asarray(noise_words['eps'], F32)
  else:
    eps = noise_lib.gauss_exact(noise_words['g32']).astype(F32)
  act = (eps * std + mean).astype(F32)
  it.update(mean=mean, std=std, eps=eps)
  it['pre'] = dict(_PRE)
  new_state = dict(deter=deter, stoch=stoch, prevact=act)
  return new_state, act, it
