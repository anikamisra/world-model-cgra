"""Special-function unit (SFU) of the full-step array: integer primitives and PWL tables.

Every function here is bit-exact integer arithmetic (NumPy int64) and is what the RTL must
match. The GRU's tanh/sigmoid are the teammate's (golden.fixed.tanh_fx / sigmoid_fx, a
128-segment secant table) so the dyngru path stays bit-exact with the existing golden model.
The new tables share one datapath shape:

    value = base[i] + rnd_shift(delta[i] * off, OFF_BITS)

with i the segment index and off the offset inside the segment. base/delta are fitted
"minimax-offset": the secant of each segment shifted by half its largest deviation, which
halves the error of a plain secant table at no hardware cost.

Tables (all outputs unsigned except gauss):
  rsqrt_mant  t in [1, 4) with 16 fractional bits -> t^-1/2 in Q1.15   (RMSNorm)
  exp2_neg    f in [0, 1) with 15 fractional bits -> 2^-f in Q1.15     (categorical sampler)
  log2_mant   f in [0, 1) with 16 fractional bits -> log2(1 + f) Q1.15 (symlog of observations)
  gauss_icdf  31-bit tail word -> |Phi^-1| in Q3.12                     (action noise)
"""
import functools

import numpy as np

from golden.fixed import rnd_shift, sat  # noqa: F401  (re-exported for callers)


def rshift(v, k):
  """Round-to-nearest shift by k (k > 0: right, with rnd_shift; k <= 0: exact left shift).

  k may be an array (one shift per element)."""
  v = np.asarray(v, np.int64)
  k = np.asarray(k, np.int64)
  kp = np.maximum(k, 1)
  right = (v + (np.int64(1) << (kp - 1))) >> kp
  left = v << np.maximum(-k, 0)
  return np.where(k > 0, right, left)


def bitlen(v):
  """Number of bits of a non-negative integer (0 -> 0), elementwise. Leading-one detector."""
  v = np.asarray(v, np.int64)
  assert (v >= 0).all()
  out = np.zeros(v.shape, np.int64)
  w = v.copy()
  for s in (32, 16, 8, 4, 2, 1):
    m = w >= (np.int64(1) << s)
    out = np.where(m, out + s, out)
    w = np.where(m, w >> s, w)
  return np.where(v > 0, out + 1, 0)


def _round(v):
  return np.floor(np.asarray(v, np.float64) + 0.5).astype(np.int64)


def fit_pwl(fn, x0, width, segments, out_frac, off_bits, minimax=True):
  """Fit base/delta (integers) for `segments` segments [x0 + i*width, x0 + (i+1)*width).

  value(off) = base + rnd_shift(delta * off, off_bits), off in [0, 2^off_bits).
  """
  base, delta = [], []
  scale = 1 << out_frac
  for i in range(segments):
    a = x0 + i * width
    ya, yb = fn(a), fn(a + width)
    xs = a + width * np.linspace(0, 1, 257)
    err = fn(xs) - (ya + (yb - ya) * np.linspace(0, 1, 257))
    shift = 0.5 * (err.max() + err.min()) if minimax else 0.0
    base.append(_round((ya + shift) * scale))
    delta.append(_round((yb - ya) * scale))
  return np.array(base, np.int64), np.array(delta, np.int64)


def pwl_eval(base, delta, idx, off, off_bits):
  idx = np.asarray(idx, np.int64)
  return base[idx] + rnd_shift(delta[idx] * np.asarray(off, np.int64), off_bits)


# ------------------------------------------------------------------ tanh with a finer input

def tanh_fine_fx(v, frac):
  """tanh of v with `frac` >= 11 fractional bits, on the teammate's 128-segment table -> Q0.15.

  Segment width is 2^-4, so i = |v| >> (frac - 4) and off = the low frac - 4 bits;
  mag = base[i] + rnd_shift(slope[i] * off, frac), saturated to 32767 for i >= 128.
  With frac = 11 this is exactly golden.fixed.tanh_fx. Used by the action unit, where the
  pre-activation is small and a Q4.11 input would dominate the error.
  """
  from golden import tanh_table
  base, slope = tanh_table.table()
  v = np.asarray(v, np.int64)
  a = np.abs(v)
  i = a >> (frac - 4)
  off = a & ((np.int64(1) << (frac - 4)) - 1)
  ic = np.minimum(i, len(base) - 1)
  mag = base[ic] + rnd_shift(slope[ic] * off, frac)
  mag = np.where(i >= len(base), 32767, np.minimum(mag, 32767))
  return np.where(v < 0, -mag, mag)


# ------------------------------------------------------------------ rsqrt (RMSNorm)

RSQRT_IN_FRAC = 16     # t in [1, 4): tm in [2^16, 2^18)
RSQRT_SEG_BITS = 5     # 32 segments per unit of t -> 96 segments over [1, 4)
RSQRT_SEGMENTS = 3 << RSQRT_SEG_BITS
RSQRT_OFF_BITS = RSQRT_IN_FRAC - RSQRT_SEG_BITS   # 11
RSQRT_OUT_FRAC = 15


@functools.lru_cache(None)
def rsqrt_table():
  return fit_pwl(lambda t: 1.0 / np.sqrt(t), 1.0, 2.0 ** -RSQRT_SEG_BITS, RSQRT_SEGMENTS,
                 RSQRT_OUT_FRAC, RSQRT_OFF_BITS)


def rsqrt_mant_fx(tm):
  """tm = t * 2^16, t in [1, 4) -> round(t^-1/2 * 2^15) (approximately), Q1.15 in (2^14, 2^15]."""
  tm = np.asarray(tm, np.int64)
  assert ((tm >= 1 << RSQRT_IN_FRAC) & (tm < 4 << RSQRT_IN_FRAC)).all()
  r = tm - (1 << RSQRT_IN_FRAC)
  base, delta = rsqrt_table()
  return pwl_eval(base, delta, r >> RSQRT_OFF_BITS, r & ((1 << RSQRT_OFF_BITS) - 1),
                  RSQRT_OFF_BITS)


# ------------------------------------------------------------------ 2^-f (softmax / sampler)

EXP2_IN_FRAC = 15
EXP2_SEG_BITS = 5      # 32 segments over [0, 1)
EXP2_OFF_BITS = EXP2_IN_FRAC - EXP2_SEG_BITS   # 10
EXP2_OUT_FRAC = 15
LOG2E_Q15 = 47274      # round(log2(e) * 2^15)


@functools.lru_cache(None)
def exp2_table():
  return fit_pwl(lambda f: 2.0 ** -f, 0.0, 2.0 ** -EXP2_SEG_BITS, 1 << EXP2_SEG_BITS,
                 EXP2_OUT_FRAC, EXP2_OFF_BITS)


def exp_neg_fx(dq):
  """exp(d) for d <= 0 given as dq = d * 2^15 (int, dq >= -16 * 2^15) -> Q1.15 in [0, 2^15].

  z = rnd_shift(-dq * LOG2E_Q15, 15) (= -d * log2 e, 15 fractional bits); n = z >> 15,
  f = z & 0x7FFF; e = rnd_shift(2^-f from the table, n) (0 once n > 16).
  """
  dq = np.asarray(dq, np.int64)
  assert (dq <= 0).all() and (dq >= -(16 << 15)).all()
  z = rnd_shift(-dq * LOG2E_Q15, 15)
  n = z >> EXP2_IN_FRAC
  f = z & ((1 << EXP2_IN_FRAC) - 1)
  base, delta = exp2_table()
  v = pwl_eval(base, delta, f >> EXP2_OFF_BITS, f & ((1 << EXP2_OFF_BITS) - 1), EXP2_OFF_BITS)
  v = np.minimum(v, 1 << EXP2_OUT_FRAC)
  return np.where(n > 16, 0, rshift(v, np.minimum(n, 16)))


# ------------------------------------------------------------------ log2 (symlog)

LOG2_IN_FRAC = 16
LOG2_SEG_BITS = 6      # 64 segments over [0, 1)
LOG2_OFF_BITS = LOG2_IN_FRAC - LOG2_SEG_BITS   # 10
LOG2_OUT_FRAC = 15
LN2_Q16 = 45426        # round(ln 2 * 2^16)
OBS_FRAC = 16          # observations arrive as int32 Q15.16


@functools.lru_cache(None)
def log2_table():
  return fit_pwl(lambda f: np.log2(1.0 + f), 0.0, 2.0 ** -LOG2_SEG_BITS, 1 << LOG2_SEG_BITS,
                 LOG2_OUT_FRAC, LOG2_OFF_BITS)


def symlog_fx(xq):
  """symlog(x) = sign(x) ln(1 + |x|): x in Q15.16 (int32) -> Q4.11 (int16).

  v = |x| + 2^16 (= 1 + |x|), L = bitlen(v), k = L - 17 (integer part of log2 v),
  f = (v >> k) - 2^16 (16-bit mantissa fraction, truncated), lg = (k << 15) + log2(1 + f) [Q5.15],
  y = rnd_shift(lg * LN2_Q16, 20), sign restored.
  """
  xq = np.asarray(xq, np.int64)
  assert (xq >= -(1 << 31)).all() and (xq < (1 << 31)).all()
  v = np.abs(xq) + (1 << OBS_FRAC)
  k = bitlen(v) - (OBS_FRAC + 1)
  f = (v >> k) - (1 << OBS_FRAC)
  base, delta = log2_table()
  lm = pwl_eval(base, delta, f >> LOG2_OFF_BITS, f & ((1 << LOG2_OFF_BITS) - 1), LOG2_OFF_BITS)
  lg = (k << LOG2_OUT_FRAC) + lm
  y = rnd_shift(lg * LN2_Q16, LOG2_OUT_FRAC + 16 - 11)
  return np.where(xq < 0, -y, y)


# ------------------------------------------------------------------ Gaussian inverse CDF

GAUSS_OUT_FRAC = 12    # eps in Q3.12
GAUSS_OCTAVES = 28     # tail octaves; t < 2^-29 uses the last octave's segments (extrapolated)
GAUSS_SUB_BITS = 4     # 16 linear segments per octave
GAUSS_OFF_BITS = 12    # offset bits used for interpolation


@functools.lru_cache(None)
def gauss_table():
  """base/delta [GAUSS_OCTAVES, 2^SUB] of |Phi^-1(t)| over t = w * 2^-32, w in octave o.

  Octave o covers w in [2^(30-o), 2^(31-o)); segment s covers mantissa m = w / 2^(30-o) in
  [1 + s/16, 1 + (s+1)/16). Linear in w inside a segment.
  """
  from scipy.special import ndtri
  subs = 1 << GAUSS_SUB_BITS
  base = np.zeros((GAUSS_OCTAVES, subs), np.int64)
  delta = np.zeros((GAUSS_OCTAVES, subs), np.int64)
  for o in range(GAUSS_OCTAVES):
    lo = 2.0 ** (30 - o)
    fn = lambda m, lo=lo: -ndtri(np.asarray(m) * lo * 2.0 ** -32)
    b, d = fit_pwl(fn, 1.0, 1.0 / subs, subs, GAUSS_OUT_FRAC, GAUSS_OFF_BITS)
    base[o], delta[o] = b, d
  return base, delta


def gauss_icdf_fx(g32):
  """32-bit word -> eps in Q3.12: sign = bit 31, w = bits 30..0 (tail word), |eps| ~ -Phi^-1(w 2^-32).

  o = 31 - bitlen(w) (leading zeros of the 31-bit w); for o >= GAUSS_OCTAVES the word is
  treated as being in the last octave with its mantissa clamped to the segment start.
  The mantissa below the leading one gives SUB segment bits, then OFF offset bits.
  """
  g = np.asarray(g32, np.int64)
  neg = (g >> 31) & 1
  w = g & 0x7FFFFFFF
  o = 31 - bitlen(w)
  deep = o >= GAUSS_OCTAVES
  oc = np.minimum(o, GAUSS_OCTAVES - 1)
  msb = 30 - oc                                  # position of the leading one (in octave oc)
  frac = w - (np.int64(1) << msb)                # bits below the leading one: msb bits
  frac = np.where(deep, 0, frac)
  # Align the fraction to SUB + OFF bits.
  need = GAUSS_SUB_BITS + GAUSS_OFF_BITS
  fa = np.where(msb >= need, frac >> np.maximum(msb - need, 0), frac << np.maximum(need - msb, 0))
  seg = fa >> GAUSS_OFF_BITS
  off = fa & ((1 << GAUSS_OFF_BITS) - 1)
  base, delta = gauss_table()
  mag = base[oc, seg] + rnd_shift(delta[oc, seg] * off, GAUSS_OFF_BITS)
  mag = np.minimum(mag, (1 << 15) - 1)
  return np.where(neg == 1, -mag, mag)


# ------------------------------------------------------------------ table export

def tables():
  """Every SFU table as name -> int64 array (for ROM hex generation and the area model)."""
  out = {}
  for name, fn in [('rsqrt', rsqrt_table), ('exp2', exp2_table), ('log2', log2_table)]:
    b, d = fn()
    out[f'{name}_base'], out[f'{name}_delta'] = b, d
  b, d = gauss_table()
  out['gauss_base'], out['gauss_delta'] = b.reshape(-1), d.reshape(-1)
  return out
