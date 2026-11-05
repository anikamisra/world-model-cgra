"""Float32 reference of one GRU block step: DreamerV3 rssm.py lines 152-158 (spec §2).

    g = x_k . W_k + b_k
    r = sigmoid(g[0:B]); c = tanh(r * g[B:2B]); u = sigmoid(g[2B:3B] - 1)
    h_k <- u * c + (1 - u) * h_k
"""
import numpy as np

F32 = np.float32


def sigmoid(x):
  x = np.asarray(x, F32)
  return (F32(1) / (F32(1) + np.exp(-x))).astype(F32)


def matvec_f32(x, W):
  """sum_i x[..., i] * W[i] in float32, accumulated in the fixed order i = 0, 1, ...

  An explicit loop instead of `@`: BLAS splits the sum differently for different thread counts
  and CPUs, which changes the last bit and, through the closed loop of spec §3.2, the fixed-point
  trajectory. Elementwise float32 multiply and add are exact IEEE operations, so this order gives
  the same result on every run of one machine (spec §3.2).
  """
  x = np.asarray(x, F32)
  W = np.asarray(W, F32)
  acc = np.zeros(x.shape[:-1] + W.shape[1:], F32)
  for i in range(W.shape[0]):
    acc += x[..., i, None] * W[i]
  return acc


def gate_preacts(x, W, b):
  """g = x . W + b in float32. x [..., B], W [B, 3B], b [3B] (checkpoint bias, no -1)."""
  return (matvec_f32(x, W) + np.asarray(b, F32)).astype(F32)


def gru_block_step(x, h, W, b, return_preacts=False):
  """One block, one step. x, h [..., B]; W [B, 3B]; b [3B]. Returns new h (float32)."""
  B = np.asarray(h).shape[-1]
  g = gate_preacts(x, W, b)
  reset, cand, update = g[..., :B], g[..., B:2 * B], g[..., 2 * B:]
  reset = sigmoid(reset)
  cand = np.tanh(reset * cand).astype(F32)
  update = sigmoid(update - F32(1))
  h_new = (update * cand + (F32(1) - update) * np.asarray(h, F32)).astype(F32)
  return (h_new, g) if return_preacts else h_new
