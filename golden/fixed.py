"""Bit-accurate integer model of the GRU-block kernel (docs/RSSM_team_plan.md §3.1, §3.2).

All arithmetic is NumPy int64 with explicit rounding and saturation; nothing here relies on
fixed-width wraparound. The C kernel (Step 3) and the RTL (Steps 4-5) must match these
functions bit for bit.

Conventions (spec §3.1):
  * rnd_shift(v, k): round to nearest by adding half an LSB, then arithmetic shift right
    (ties round toward +infinity).
  * sat(v, bits): saturate to the signed range of `bits` bits.
  * Float -> fixed: sat(floor(x * 2^frac + 0.5)), computed in float64.
"""
import numpy as np

from golden import params as P
from golden import tanh_table

_BASE, _SLOPE = tanh_table.table()


# ---------------------------------------------------------------- primitives

def rnd_shift(v, k):
  """Round-to-nearest arithmetic right shift: (v + 2^(k-1)) >> k. k = 0 returns v."""
  v = np.asarray(v, np.int64)
  if k == 0:
    return v
  return (v + (np.int64(1) << (k - 1))) >> k


def sat(v, bits):
  """Saturate to [-2^(bits-1), 2^(bits-1) - 1]."""
  lo, hi = -(1 << (bits - 1)), (1 << (bits - 1)) - 1
  return np.clip(np.asarray(v, np.int64), lo, hi)


def quantize(x, frac, bits):
  """Float -> signed fixed point with `frac` fractional bits: round half up, then saturate."""
  scaled = np.floor(np.asarray(x, np.float64) * (1 << frac) + 0.5)
  lo, hi = -(1 << (bits - 1)), (1 << (bits - 1)) - 1
  return np.clip(scaled, lo, hi).astype(np.int64)


def dequantize(q, frac):
  """Fixed -> float32."""
  return (np.asarray(q, np.float64) / (1 << frac)).astype(np.float32)


# Formats used by the kernel.
def q_h(x):
  return quantize(x, P.H_FRAC, P.H_BITS)


def q_x(x):
  return quantize(x, P.X_FRAC, P.X_BITS)


def q_w(x):
  return quantize(x, P.W_FRAC, P.W_BITS)


# ---------------------------------------------------------------- activations

def tanh_fx(x):
  """Piecewise-linear tanh: Q4.11 in, Q0.15 out (spec §3.1).

  a = |x| is computed in int64 (x = -32768 would overflow 16 bits). i = a >> 7, off = a & 0x7F.
  If i >= 128 the magnitude is 32767, else base[i] + rnd_shift(slope[i] * off, 11).
  The magnitude saturates to 32767 and the sign is restored.
  """
  x = np.asarray(x, np.int64)
  a = np.abs(x)
  i = a >> P.TANH_SEG_SHIFT
  off = a & P.TANH_OFF_MASK
  ic = np.minimum(i, P.TANH_SEGMENTS - 1)
  mag = _BASE[ic] + rnd_shift(_SLOPE[ic] * off, P.TANH_SLOPE_SHIFT)
  mag = np.where(i >= P.TANH_SEGMENTS, P.TANH_MAX, mag)
  mag = np.minimum(mag, P.TANH_MAX)
  return np.where(x < 0, -mag, mag)


def sigmoid_fx(v):
  """sigmoid(v) = 0.5 * tanh(v / 2) + 0.5: Q4.11 in, Q0.15 out (spec §3.1).

  t = rnd_shift(v, 1); y = tanh_fx(t); s = sat(rnd_shift(y, 1) + 16384, 16).
  """
  t = rnd_shift(v, 1)
  y = tanh_fx(t)
  return sat(rnd_shift(y, 1) + P.SIGMOID_HALF, P.ACT_BITS)


# ---------------------------------------------------------------- kernel

def fold_bias(b):
  """Float bias of one block [3B] (as in the checkpoint) -> with the -1 folded into the update gate."""
  b = np.asarray(b, np.float64).copy()
  b[..., 2 * P.B:3 * P.B] += P.UPDATE_BIAS_OFFSET
  return b


def quantize_block_params(W, b):
  """Float W_k [B, 3B] and checkpoint bias b_k [3B] -> (Wq, bq) in Q2.13, -1 folded first."""
  return q_w(W), q_w(fold_bias(b))


def accumulate(xq, Wq, bq):
  """Accumulator values [..., 3B]: (b << 11) + sum_i x[i] * W[i][j], exact in int64.

  Returns (acc, max_abs_partial) where max_abs_partial is the largest magnitude any running
  partial sum reaches (bias first, then i = 0..B-1), for the Q7.24 range check (spec §3.1).
  """
  xq = np.asarray(xq, np.int64)
  Wq = np.asarray(Wq, np.int64)
  acc = np.broadcast_to(np.asarray(bq, np.int64) << P.BIAS_SHIFT,
                        xq.shape[:-1] + (3 * P.B,)).copy()
  peak = np.abs(acc).max(initial=0)
  for i in range(P.B):
    acc += xq[..., i:i + 1] * Wq[i]
    peak = max(peak, np.abs(acc).max(initial=0))
  return acc, int(peak)


# The accumulator range the hardware computes exactly. Spec §3.1 gives Q7.24 in [-128, 128), but the
# generic arrays' C kernels round with a 32-bit add, (acc + 2^12) >> 13 (cgra/kernels/gru_kernel.h
# RND), which wraps for the top 2^12 values of that range. The specialized array's rsat16 rounds in
# 33 bits and has no such limit.
ACC_HW_MIN = -(1 << (P.ACC_BITS - 1))
ACC_HW_MAX = (1 << (P.ACC_BITS - 1)) - (1 << (P.ACC2PRE_SHIFT - 1)) - 1


def check_hw_acc_range(xq, Wq, bq, what='vector'):
  """Raise ValueError unless every accumulator of a closed loop is one the hardware computes exactly.

  xq [T, BLOCKS, B], Wq [BLOCKS, B, 3B], bq [BLOCKS, 3B]. Both acc = (b << 11) + x.W and the MAC's
  x.W alone (the 32-bit running-sum difference) must fit 32 bits, and acc <= ACC_HW_MAX. Called by
  the producers of expected hardware results (golden/npz2hex.py, cgra/native_check.py); the golden
  model itself stays exact in int64 so that it can also model out-of-range inputs.
  """
  lo, hi = ACC_HW_MIN, (1 << (P.ACC_BITS - 1)) - 1
  for k in range(np.shape(Wq)[0]):
    acc, _ = accumulate(np.asarray(xq)[:, k], Wq[k], bq[k])
    dot = acc - (np.asarray(bq[k], np.int64) << P.BIAS_SHIFT)
    if acc.min(initial=0) < lo or acc.max(initial=0) > ACC_HW_MAX or dot.min(initial=0) < lo or dot.max(initial=0) > hi:
      raise ValueError(f'{what}: block {k} accumulator [{acc.min()}, {acc.max()}] (x.W [{dot.min()}, {dot.max()}]) '
                       f'outside the hardware range [{ACC_HW_MIN}, {ACC_HW_MAX}] (golden/fixed.py ACC_HW_MAX)')


def kernel_fx(xq, hq, Wq, bq, return_internals=False):
  """One GRU block step in fixed point (spec §2, §3.1).

  xq: Q4.11 [..., B]; hq: Q0.15 [..., B]; Wq: Q2.13 [B, 3B]; bq: Q2.13 [3B] (-1 folded in).
  Returns the new h, Q0.15 [..., B]. With return_internals, also a dict with acc, pre, r, c, u.
  """
  B = P.B
  hq = np.asarray(hq, np.int64)
  acc, peak = accumulate(xq, Wq, bq)
  pre = sat(rnd_shift(acc, P.ACC2PRE_SHIFT), P.PRE_BITS)
  pre_r, pre_c, pre_u = pre[..., :B], pre[..., B:2 * B], pre[..., 2 * B:]
  r = sigmoid_fx(pre_r)
  rc = sat(rnd_shift(r * pre_c, P.RC_SHIFT), P.PRE_BITS)
  c = tanh_fx(rc)
  u = sigmoid_fx(pre_u)
  # Blend h + u * (c - h): (c - h) needs 17 bits; u * (c - h) fits in a signed 32-bit word.
  h_new = sat(hq + rnd_shift(u * (c - hq), P.BLEND_SHIFT), P.H_BITS)
  if return_internals:
    return h_new, dict(acc=acc, acc_peak=peak, pre=pre, r=r, rc=rc, c=c, u=u)
  return h_new


def step_all_blocks(xq, hq, Wq, bq):
  """All blocks: xq, hq [BLOCKS, B]; Wq [BLOCKS, B, 3B]; bq [BLOCKS, 3B] -> h [BLOCKS, B]."""
  return np.stack([kernel_fx(xq[k], hq[k], Wq[k], bq[k]) for k in range(P.BLOCKS)])


# ---------------------------------------------------------------- closed-loop rollout (§3.2)

def rollout_fx(h0, stoch, action, Wq, bq, core_params, x_given=None):
  """Closed-loop fixed-point rollout over all blocks (spec §3.2).

  h0: float h before the first step [BLOCKS, B] (from the float dump, h_in[0]).
  stoch [T, S*C], action [T, A]: teacher-forced from the float dump.
  Wq [BLOCKS, B, 3B], bq [BLOCKS, 3B]: quantized parameters (-1 folded).
  core_params: float32 `_core` parameters for golden.host.host_f32.
  x_given: optional float x [T, BLOCKS, B] (directed tests with no host model); when given,
    stoch/action/core_params are unused.

  Returns dict with xq [T, BLOCKS, B] (Q4.11 inputs fed to the kernel), h [T, BLOCKS, B]
  (Q0.15 state after each step) and h0q [BLOCKS, B].
  """
  from golden import host
  hq = q_h(h0)
  h0q = hq.copy()
  T = len(x_given) if x_given is not None else len(stoch)
  xs, hs = [], []
  for t in range(T):
    if x_given is not None:
      x = np.asarray(x_given[t], np.float32)
    else:
      deter = dequantize(hq, P.H_FRAC).reshape(1, P.DETER)
      x = host.host_f32(deter, stoch[t][None], action[t][None], core_params)[0]
    xq = q_x(x)
    hq = step_all_blocks(xq, hq, Wq, bq)
    xs.append(xq)
    hs.append(hq)
  return dict(xq=np.stack(xs), h=np.stack(hs), h0q=h0q)
