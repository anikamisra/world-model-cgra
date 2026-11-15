"""Bit-exact fixed-point model of DreamerV3's full acting step (what the new array must match).

Integer NumPy (int64) throughout; every rounding is golden.fixed.rnd_shift (round half up) or
fullstep.golden.sfu.rshift, every saturation golden.fixed.sat. Structure follows
fullstep.golden.model.LAYERS; the numerics are specified in fullstep/docs/ARCH.md §5.

Number formats
  observations     int32 Q15.16 (host input)
  MAC operands x   int16 Q4.11  (activations, symlog(obs), one-hot z = 2048, clipped prev. action)
  state h          int16 Q0.15  (as a MAC operand: rnd_shift(h, 4) -> Q4.11)
  weights W        int16 with wf fractional bits (wf may exceed 15 for small weights), chosen per
                   layer: the most bits such that max|W| fits 16 bits AND the calibrated
                   accumulator range keeps ACC_MARGIN headroom in 32 bits (calibrate();
                   dyngru gets wf = 13, identical to the existing GRU golden model)
  bias b           int16 with wf - bs fractional bits; enters as acc0 = b << (11 + bs)
  accumulator      int32, two's-complement wrap (order independent), LSB 2^-(11 + wf)
  RMSNorm scale    int16 Q(15-sf).sf, sf per layer
  r, c, u, tanh    Q0.15 (teammate's 128-segment table)
  action           int16 Q4.11 (output); clipped to [-1, 1] as the next step's a_prev

Noise (noise_words of step_fx), per draw:
  u16 [S]        hardware sampler: integer inverse CDF of the unimix probabilities (categorical_fx)
  gumbel [S, C]  verification sampler: DreamerV3's own Gumbel-max, z = argmax(ln R_k + g_k) on the
                 same exact integer unimix weights (categorical_gumbel_fx); replays a recorded
                 DreamerV3 trace. Not a hardware specification: the noise and the log are float64.
  g32 [A]        hardware Gaussian: eps = gauss_icdf_fx(word), Q3.12
  eps [A]        verification: eps given as floats, quantized to Q3.12 (round half up, saturate)
"""
import dataclasses

import numpy as np

from golden import fixed as gf
from fullstep.golden import model as M
from fullstep.golden import sfu

rnd_shift, sat, quantize = gf.rnd_shift, gf.sat, gf.quantize
rshift = sfu.rshift

X_FRAC = 11
H_FRAC = 15
OBS_FRAC = sfu.OBS_FRAC
ONE_X = 1 << X_FRAC                       # 1.0 in Q4.11
EPS_Q62 = int(np.floor(M.RMS_EPS * 2.0 ** 62 + 0.5))
UNIMIX_NUM, UNIMIX_DEN = 1, 100           # unimix = 1/100, exactly
MINSTD_Q = int(np.floor(M.MINSTD * 2 ** 15 + 0.5))                # 3277
SPAN_Q = int(np.floor((M.MAXSTD - M.MINSTD) * 2 ** 15 + 0.5))     # 29491
STD_OFFSET_Q = 2 << X_FRAC                # +2.0 before the stddev sigmoid
assert abs(UNIMIX_NUM / UNIMIX_DEN - M.UNIMIX) < 1e-12


def wrap32(v):
  v = np.asarray(v, np.int64)
  return ((v + (1 << 31)) & ((1 << 32) - 1)) - (1 << 31)


WF_MAX = 20                               # most fractional bits a 16-bit weight may carry
ACC_MARGIN = 4.0                          # accumulator headroom over the calibrated range


def choose_frac(maxabs, lo=0, hi=15, bits=16):
  """Largest f in [lo, hi] with round(maxabs * 2^f) representable in `bits` signed bits."""
  top = (1 << (bits - 1)) - 1
  f = hi
  while f > lo and np.floor(maxabs * 2.0 ** f + 0.5) > top:
    f -= 1
  return f


# ------------------------------------------------------------------ parameters

@dataclasses.dataclass
class QLayer:
  W: np.ndarray        # int64, same shape as the float kernel
  b: np.ndarray        # int64 [N]
  wf: int              # weight fractional bits
  bs: int              # bias shift: acc0 = b << (11 + bs); b has wf - bs fractional bits
  s: np.ndarray = None # RMSNorm scale, int64 [N]
  sf: int = 0          # scale fractional bits


def acc_frac_limit(acc_max):
  """Most accumulator-LSB bits (11 + wf) such that ACC_MARGIN * acc_max still fits int32."""
  if not acc_max:
    return WF_MAX
  return int(np.floor(31 - np.log2(ACC_MARGIN * acc_max))) - X_FRAC


def quantize_layer(p, spec, wf=None, bs=None, acc_max=None):
  W = np.asarray(p[spec.name + '/kernel'], np.float64)
  b = np.asarray(p[spec.name + '/bias'], np.float64)
  if spec.epilogue == 'gru':  # fold the -1 of sigmoid(update - 1) into the update-gate bias
    G, B = W.shape[0], W.shape[1]
    b = b.reshape(G, 3, B).copy()
    b[:, 2] += M.UPDATE_BIAS
    b = b.reshape(-1)
  if wf is None:
    wf = min(choose_frac(np.abs(W).max(), hi=WF_MAX), acc_frac_limit(acc_max))
  if bs is None:
    bs = 0
    while np.floor(np.abs(b).max(initial=0) * 2.0 ** (wf - bs) + 0.5) > 32767:
      bs += 1
  q = QLayer(W=quantize(W, wf, 16), b=quantize(b, wf - bs, 16), wf=wf, bs=bs)
  if spec.norm:
    s = np.asarray(p[spec.norm + '/scale'], np.float64)
    q.sf = choose_frac(np.abs(s).max())
    q.s = quantize(s, q.sf, 16)
  return q


def quantize_params(p, calib=None, overrides=None):
  """Float32 policy parameters -> {layer name: QLayer}.

  calib: {layer name: max |Linear output|} from calibrate(); without it only max|W| decides.
  overrides: {name: dict(wf=, bs=)}."""
  overrides = overrides or {}
  calib = calib or {}
  return {l.name: quantize_layer(p, l, acc_max=calib.get(l.name), **overrides.get(l.name, {}))
          for l in M.LAYERS}


def calibrate(p, dims, steps):
  """Max |Linear output| per layer over float32 reference steps.

  steps: iterable of (state, obs, is_first, noise_words) for fullstep.golden.float_ref.step.
  The dyngru entry includes the folded -1 of the update gate."""
  from fullstep.golden import float_ref
  out = {}
  for state, obs, is_first, nw in steps:
    _, _, it = float_ref.step(p, dims, state, obs, is_first, nw)
    for name, y in it['pre'].items():
      y = np.asarray(y, np.float64)
      if name == 'dyn/dyngru':
        y = y.reshape(dims.blocks, 3, -1).copy()
        y[:, 2] += M.UPDATE_BIAS
      out[name] = max(out.get(name, 0.0), float(np.abs(y).max()))
  return out


# ------------------------------------------------------------------ MAC

class Stats:
  """Per-layer range statistics collected while running (for the range report)."""

  def __init__(self):
    self.d = {}

  def put(self, key, value):
    self.d[key] = max(self.d.get(key, 0), int(value))


def mac_dense(x, q, stats=None, name=''):
  """acc[n] = (b[n] << (11 + bs)) + sum_k x[k] W[k, n]; exact, then 32-bit wrap."""
  x = np.asarray(x, np.int64)
  acc = (q.b << (X_FRAC + q.bs)) + x @ q.W
  if stats is not None:
    stats.put(name + '/acc_max', np.abs(acc).max())
    stats.put(name + '/overflow', np.abs(acc).max() >= (1 << 31))
  return wrap32(acc)


def mac_block(x, q, stats=None, name=''):
  """BlockLinear: x [G, I] with W [G, I, O] -> acc [G * O] (bias flat [G * O])."""
  x = np.asarray(x, np.int64)
  G, I, O = q.W.shape
  y = np.einsum('ki,kio->ko', x.reshape(G, I), q.W).reshape(-1)
  acc = (q.b << (X_FRAC + q.bs)) + y
  if stats is not None:
    stats.put(name + '/acc_max', np.abs(acc).max())
    stats.put(name + '/overflow', np.abs(acc).max() >= (1 << 31))
  return wrap32(acc)


# ------------------------------------------------------------------ epilogues

def norm_silu_fx(acc, q, stats=None, name=''):
  """RMSNorm (over all N outputs) then SiLU: int32 acc [N] -> Q4.11 [N]. ARCH.md §5.3.

  Block-floating normalization, so no format has to be tuned for the pre-norm values:
    m = max|acc|, sh = max(0, bitlen(m) - 15), p = sat16(rnd_shift(acc, sh))
    ss = sum p^2; F = 2 (11 + wf - sh) + log2 N  (mean(acc^2) = ss 2^-F)
    V = ss + rshift(EPS_Q62, 62 - F)            (+ eps)
    a = bitlen(V) - 1 - F, q = floor(a / 2), tm = floor(V 2^(16 - F - 2q)) in [2^16, 2^18)
    rs = rsqrt_mant(tm)                          (Q1.15; rsqrt(mean + eps) = rs 2^-15 2^-q)
    g = rnd_shift(p rs, 15); y = sat16(rshift(g s, wf + sf + q - sh)); out = rnd_shift(y sigmoid(y), 15)
  """
  acc = np.asarray(acc, np.int64)
  N = acc.shape[-1]
  n = int(N).bit_length() - 1
  assert 1 << n == N, f'RMSNorm length {N} is not a power of two'
  m = np.abs(acc).max()
  sh = max(0, int(sfu.bitlen(m)) - 15)
  p = sat(rnd_shift(acc, sh), 16)
  ss = int(np.sum(p * p))
  F = 2 * (X_FRAC + q.wf - sh) + n
  V = ss + int(rshift(EPS_Q62, 62 - F))
  assert V >= 1
  a = int(V).bit_length() - 1 - F
  qe = a >> 1                                   # floor(a / 2)
  sht = F + 2 * qe - 16
  tm = V >> sht if sht >= 0 else V << -sht
  rs = int(sfu.rsqrt_mant_fx(np.int64(tm)))
  g = rnd_shift(p * rs, 15)
  K = q.wf + q.sf + qe - sh
  y = sat(rshift(g * q.s, K), 16)
  out = rnd_shift(y * gf.sigmoid_fx(y), 15)
  if stats is not None:
    stats.put(name + '/norm_shift', sh)
    stats.put(name + '/norm_y_max', np.abs(y).max())
    stats.put(name + '/norm_y_sat', int((np.abs(y) >= 32767).sum()))
    stats.put(name + '/norm_K_min_neg', -min(K, 0))
  return out


def quant_fx(acc, wf):
  """Accumulator -> Q4.11 pre-activation: sat16(rnd_shift(acc, wf))."""
  return sat(rshift(acc, wf), 16)


def gru_step_fx(acc, h, wf, blocks):
  """acc [G * 3B] -> h' [G * B]; per block: r = sig(pre_r), rc = sat16(rnd(r pre_c, 15)),
  c = tanh(rc), u = sig(pre_u) (the -1 is folded into the bias), h' = sat16(h + rnd(u (c - h), 15))."""
  h = np.asarray(h, np.int64).reshape(blocks, -1)
  B = h.shape[1]
  pre = quant_fx(np.asarray(acc, np.int64), wf).reshape(blocks, 3, B)
  r = gf.sigmoid_fx(pre[:, 0])
  rc = sat(rnd_shift(r * pre[:, 1], 15), 16)
  c = gf.tanh_fx(rc)
  u = gf.sigmoid_fx(pre[:, 2])
  return sat(h + rnd_shift(u * (c - h), 15), 16).reshape(-1)


def categorical_fx(acc, wf, u16):
  """Unimix categorical sample per group: acc [S, C] int32 logits, u16 [S] -> (idx [S], probs).

  d = acc - max_k acc (<= 0); dq = max(rshift(d, wf - 4), -16 * 2^15)  (logit difference, 2^-15 units)
  e_k = exp_neg(dq_k) (Q1.15), Z = sum_k e_k.
  p_k = (1 - a) e_k / Z + a / C with a = 1/100, so for U = u16 (u = U / 2^16):
    choose the first k with  U * DEN * C * Z  <  2^16 * R_k,
    R_k = sum_{j <= k} ((DEN - NUM) * C * e_j + NUM * Z)                 (exact integers)
  probs (float, for reporting) = R_k increments / (DEN * C * Z).
  """
  inc, Z, dq, e = unimix_weights_fx(acc, wf)
  C = inc.shape[-1]
  R = np.cumsum(inc, -1)
  lhs = np.asarray(u16, np.int64)[:, None] * (UNIMIX_DEN * C) * Z
  hit = lhs < (R << 16)
  idx = np.where(hit.any(-1), np.argmax(hit, -1), C - 1)
  probs = inc / (UNIMIX_DEN * C * Z).astype(np.float64)
  return idx, probs, dict(dq=dq, e=e)


def unimix_weights_fx(acc, wf):
  """acc [S, C] int32 logits -> (inc [S, C], Z [S, 1], dq, e): exact integer unimix weights,
  p_k = inc_k / (DEN * C * Z) with inc_k = (DEN - NUM) C e_k + NUM Z (see categorical_fx)."""
  acc = np.asarray(acc, np.int64)
  C = acc.shape[-1]
  d = acc - acc.max(-1, keepdims=True)
  dq = np.maximum(rshift(d, wf - 4), -(16 << 15))
  e = sfu.exp_neg_fx(dq)
  Z = e.sum(-1, keepdims=True)
  inc = (UNIMIX_DEN - UNIMIX_NUM) * C * e + UNIMIX_NUM * Z
  return inc, Z, dq, e


def categorical_gumbel_fx(acc, wf, gumbel):
  """Verification sampler (DreamerV3's Gumbel-max): acc [S, C], gumbel [S, C] floats -> (idx, probs).

  z = argmax_k (ln inc_k + g_k): ln p_k differs from ln inc_k by a per-group constant, so this is
  argmax(ln p_k + g_k), DreamerV3's jax.random.categorical on the unimix logits."""
  inc, Z, dq, e = unimix_weights_fx(acc, wf)
  C = inc.shape[-1]
  score = np.log(inc.astype(np.float64)) + np.asarray(gumbel, np.float64).reshape(inc.shape)
  idx = np.argmax(score, -1)
  probs = inc / (UNIMIX_DEN * C * Z).astype(np.float64)
  return idx, probs, dict(dq=dq, e=e)


MEAN_FRAC = 15                            # action mean pre-activation: Q4.15 (20 bits)


EPS_FRAC = 12                             # action noise eps: Q3.12


def action_fx(acc_mean, acc_std, wf_mean, wf_std, g32=None, eps=None):
  """Bounded-normal action: a = tanh(mean) + (0.1 + 0.9 sigmoid(std + 2)) eps, in Q4.11.

  m = tanh_fine(sat20(rshift(acc_mean, wf - 4)), 15)                    Q0.15 (Q4.15 input)
  s = MINSTD_Q + rnd_shift(SPAN_Q * sigmoid(sat16(sat16(rshift(acc_std, wf)) + 2.0)), 15)   Q0.15
  eps = gauss_icdf(g32), or quantize(eps floats) in verification     Q3.12
  a = sat16(rnd_shift((m << 12) + s * eps, 16))                        Q4.11
  """
  pre_m = sat(rshift(acc_mean, wf_mean + X_FRAC - MEAN_FRAC), 20)
  m = sfu.tanh_fine_fx(pre_m, MEAN_FRAC)
  sp = sat(quant_fx(acc_std, wf_std) + STD_OFFSET_Q, 16)
  s = MINSTD_Q + rnd_shift(SPAN_Q * gf.sigmoid_fx(sp), 15)
  eps = sfu.gauss_icdf_fx(g32) if eps is None else quantize(eps, EPS_FRAC, 16)
  a = sat(rnd_shift((m << 12) + s * eps, 16), 16)
  return a, dict(mean=m, std=s, eps=eps)


# ------------------------------------------------------------------ the acting step

def initial_state(dims):
  """h = 0 (Q0.15), z = none (-1 per group), a_prev = 0 (Q4.11)."""
  return dict(h=np.zeros(dims.deter, np.int64), z=-np.ones(dims.stoch, np.int64),
              a=np.zeros(dims.act, np.int64))


def onehot_x(z, classes):
  """Stochastic state as MAC operands: 1.0 (Q4.11) at each group's class, 0 for z = -1."""
  z = np.asarray(z, np.int64)
  x = np.zeros((z.shape[0], classes), np.int64)
  valid = z >= 0
  x[np.nonzero(valid)[0], z[valid]] = ONE_X
  return x.reshape(-1)


def quantize_obs(obs):
  return quantize(M.concat_obs(obs), OBS_FRAC, 32)


def quantize_state(state_f, dims):
  """Float state (deter, stoch one-hot, prevact) -> fixed state (teacher forcing)."""
  z = np.asarray(state_f['stoch']).argmax(-1).astype(np.int64)
  z = np.where(np.asarray(state_f['stoch']).max(-1) > 0, z, -1)
  a = quantize(state_f['prevact'], X_FRAC, 16)
  return dict(h=quantize(state_f['deter'], H_FRAC, 16), z=z, a=np.clip(a, -ONE_X, ONE_X))


def step_fx(qp, dims, state, obs_q, is_first, noise_words, stats=None, force_z=None):
  """One acting step in fixed point.

  qp: quantize_params(...); state: dict(h Q0.15 [D], z [S] (-1 = none), a Q4.11 [A] clipped);
  obs_q: int32 Q15.16 [obs]; noise_words: dict(u16 [S] or gumbel [S, C], g32 [A] or eps [A]).
  force_z [S] (optional, verification only): feed these classes to the actor and the next state
  instead of the sample (internals keep the sample as z_sampled).
  Returns (new_state, action Q4.11 [A], internals dict of integer arrays).
  """
  G, S, C = dims.blocks, dims.stoch, dims.classes
  h, z, a = state['h'], state['z'], state['a']
  if is_first:
    h, z, a = np.zeros_like(h), -np.ones_like(z), np.zeros_like(a)
  it = {}
  # Encoder.
  x = sfu.symlog_fx(obs_q)
  it['obs_symlog'] = x
  for i in range(3):
    name = f'enc/mlp{i}'
    x = norm_silu_fx(mac_dense(x, qp[name], stats, name), qp[name], stats, name)
  tokens = it['tokens'] = x
  # RSSM core.
  hx = rnd_shift(h, H_FRAC - X_FRAC)
  ins = {'dyn/dynin0': hx, 'dyn/dynin1': onehot_x(z, C), 'dyn/dynin2': a}
  xs = []
  for name in ('dyn/dynin0', 'dyn/dynin1', 'dyn/dynin2'):
    xs.append(norm_silu_fx(mac_dense(ins[name], qp[name], stats, name), qp[name], stats, name))
  it['x0'], it['x1'], it['x2'] = xs
  shared = np.concatenate(xs)
  xin = np.concatenate([hx.reshape(G, -1), np.repeat(shared[None], G, 0)], -1)
  name = 'dyn/dynhid0'
  xg = norm_silu_fx(mac_block(xin, qp[name], stats, name), qp[name], stats, name)
  it['xg'] = xg
  name = 'dyn/dyngru'
  acc = mac_block(xg.reshape(G, -1), qp[name], stats, name)
  h = gru_step_fx(acc, h, qp[name].wf, G)
  it['h'] = h
  hx = rnd_shift(h, H_FRAC - X_FRAC)
  # Posterior.
  name = 'dyn/obs0'
  o = norm_silu_fx(mac_dense(np.concatenate([hx, tokens]), qp[name], stats, name), qp[name], stats, name)
  it['o'] = o
  name = 'dyn/obslogit'
  logits = mac_dense(o, qp[name], stats, name).reshape(S, C)
  if 'gumbel' in noise_words:
    z, probs, cat = categorical_gumbel_fx(logits, qp[name].wf, noise_words['gumbel'])
  else:
    z, probs, cat = categorical_fx(logits, qp[name].wf, noise_words['u16'])
  it.update(logits=logits, logit_frac=X_FRAC + qp[name].wf, z_sampled=z, probs=probs,
            logit_dq=cat['dq'])
  if force_z is not None:
    z = np.asarray(force_z, np.int64)
  it['z'] = z
  # Actor.
  x = np.concatenate([hx, onehot_x(z, C)])
  for i in range(3):
    name = f'pol/mlp/linear{i}'
    x = norm_silu_fx(mac_dense(x, qp[name], stats, name), qp[name], stats, name)
    it[f'p{i}'] = x
  nm, ns = 'pol/head/action/mean', 'pol/head/action/stddev'
  acc_m = mac_dense(x, qp[nm], stats, nm)
  acc_s = mac_dense(x, qp[ns], stats, ns)
  act, ai = action_fx(acc_m, acc_s, qp[nm].wf, qp[ns].wf, noise_words.get('g32'),
                      noise_words.get('eps'))
  it.update(mean=ai['mean'], std=ai['std'], eps=ai['eps'], action=act)
  new_state = dict(h=h, z=z, a=np.clip(act, -ONE_X, ONE_X))
  return new_state, act, it


def dequantize_internals(it):
  """Integer internals -> float, for comparison with the float references."""
  f = lambda v, frac: np.asarray(v, np.float64) / (1 << frac)
  out = dict(deter=f(it['h'], H_FRAC), probs=np.asarray(it['probs'], np.float64), z=it['z'],
             z_sampled=it['z_sampled'],
             mean=f(it['mean'], 15), std=f(it['std'], 15), action=f(it['action'], X_FRAC),
             logits=f(it['logits'], it['logit_frac']))
  for k in ('tokens', 'x0', 'x1', 'x2', 'xg', 'o', 'p0', 'p1', 'p2', 'obs_symlog'):
    out[k] = f(it[k], X_FRAC)
  return out
