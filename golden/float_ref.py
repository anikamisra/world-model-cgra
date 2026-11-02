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


def gate_preacts(x, W, b):
  """g = x . W + b in float32. x [..., B], W [B, 3B], b [3B] (checkpoint bias, no -1)."""
  return (np.asarray(x, F32) @ np.asarray(W, F32) + np.asarray(b, F32)).astype(F32)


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
