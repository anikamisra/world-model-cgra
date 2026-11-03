"""Float32 NumPy port of the host side of DreamerV3's RSSM._core (rssm.py lines 136-151).

host_f32(deter, stoch, action, p) returns x, the dyngru input for every block
[N, BLOCKS, B]: dynin0/1/2 (Linear -> RMSNorm -> SiLU), concatenation with each block's own
deter slice, dynhid0 (BlockLinear -> RMSNorm over all blocks -> SiLU).
core_step(h, stoch, action, p) runs the whole _core: host_f32 plus golden.float_ref per block.

The operation order is fixed, so results are deterministic on one machine (spec §3.2).
Parameters `p` use DreamerV3's checkpoint names (see PARAM_NAMES), as float32 arrays.
"""
import numpy as np

from golden import float_ref
from golden import params as P

F32 = np.float32
RMS_EPS = F32(1e-4)  # embodied.jax.nets.Norm default eps

# Checkpoint keys of every _core parameter, relative to the RSSM module ('dyn/').
PARAM_NAMES = [
    'dynin0/kernel', 'dynin0/bias', 'dynin0norm/scale',
    'dynin1/kernel', 'dynin1/bias', 'dynin1norm/scale',
    'dynin2/kernel', 'dynin2/bias', 'dynin2norm/scale',
    'dynhid0/kernel', 'dynhid0/bias', 'dynhid0norm/scale',
    'dyngru/kernel', 'dyngru/bias',
]


def silu(x):
  return (x * float_ref.sigmoid(x)).astype(F32)


def rms_norm(x, scale):
  """embodied.jax.nets.Norm('rms') over the last axis: x * rsqrt(mean(x^2) + eps) * scale."""
  x = np.asarray(x, F32)
  mean2 = np.mean(np.square(x), axis=-1, keepdims=True, dtype=F32)
  return (x * ((F32(1) / np.sqrt(mean2 + RMS_EPS)) * np.asarray(scale, F32))).astype(F32)


def linear(x, kernel, bias):
  return (float_ref.matvec_f32(x, kernel) + np.asarray(bias, F32)).astype(F32)


def block_linear(x, kernel, bias):
  """embodied.jax.nets.BlockLinear: einsum('...ki,kio->...ko') over blocks, then flat bias."""
  G, I, O = kernel.shape
  xb = np.asarray(x, F32).reshape(x.shape[:-1] + (G, I))
  kernel = np.asarray(kernel, F32)
  y = np.zeros(x.shape[:-1] + (G, O), F32)
  for i in range(I):  # fixed accumulation order, as in float_ref.matvec_f32
    y += xb[..., :, i, None] * kernel[:, i, :]
  return (y.reshape(x.shape[:-1] + (G * O,)) + np.asarray(bias, F32)).astype(F32)


def host_f32(deter, stoch, action, p):
  """deter [N, DETER], stoch [N, ...] (one-hot, flattened inside), action [N, A] -> x [N, BLOCKS, B]."""
  deter = np.asarray(deter, F32)
  N, G = deter.shape[0], P.BLOCKS
  stoch = np.asarray(stoch, F32).reshape(N, -1)
  action = np.asarray(action, F32)
  action = (action / np.maximum(F32(1), np.abs(action))).astype(F32)
  x0 = silu(rms_norm(linear(deter, p['dynin0/kernel'], p['dynin0/bias']), p['dynin0norm/scale']))
  x1 = silu(rms_norm(linear(stoch, p['dynin1/kernel'], p['dynin1/bias']), p['dynin1norm/scale']))
  x2 = silu(rms_norm(linear(action, p['dynin2/kernel'], p['dynin2/bias']), p['dynin2norm/scale']))
  shared = np.concatenate([x0, x1, x2], -1)                      # [N, 3H]
  shared = np.repeat(shared[:, None, :], G, axis=1)              # [N, G, 3H]
  per_block = np.concatenate([deter.reshape(N, G, -1), shared], -1)  # [N, G, B + 3H]
  y = block_linear(per_block.reshape(N, -1), p['dynhid0/kernel'], p['dynhid0/bias'])
  x = silu(rms_norm(y, p['dynhid0norm/scale']))                  # norm over all DETER outputs
  return x.reshape(N, G, -1)


def dyngru_block(p, k):
  """W_k [B, 3B] and checkpoint bias b_k [3B] of block k (gates interleaved per block)."""
  B = P.B
  return (np.asarray(p['dyngru/kernel'][k], F32),
          np.asarray(p['dyngru/bias'][k * 3 * B:(k + 1) * 3 * B], F32))


def core_step(h, stoch, action, p, return_internals=False):
  """Full _core: h [N, DETER] -> new h [N, DETER] (float32). Optionally returns x and pre."""
  h = np.asarray(h, F32)
  N, G, B = h.shape[0], P.BLOCKS, P.B
  x = host_f32(h, stoch, action, p)
  hb = h.reshape(N, G, B)
  out, pre = [], []
  for k in range(G):
    W, b = dyngru_block(p, k)
    hk, gk = float_ref.gru_block_step(x[:, k], hb[:, k], W, b, return_preacts=True)
    out.append(hk)
    pre.append(gk)
  h_new = np.stack(out, 1).reshape(N, -1)
  if return_internals:
    return h_new, dict(x=x, pre=np.stack(pre, 1))
  return h_new
