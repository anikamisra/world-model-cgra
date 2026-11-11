"""SFU primitives and tables: exact definitions and error bounds (fullstep/docs/ARCH.md §5)."""
import numpy as np
import pytest

from fullstep.golden import noise, sfu


def test_bitlen_and_rshift():
  v = np.array([0, 1, 2, 3, 4, 255, 256, (1 << 31), (1 << 51) + 5])
  assert sfu.bitlen(v).tolist() == [int(x).bit_length() for x in v]
  assert sfu.rshift(np.array([5, -5, 6, -6]), 1).tolist() == [3, -2, 3, -3]   # round half up
  assert sfu.rshift(np.array([3, -3]), -2).tolist() == [12, -12]               # exact left shift
  assert sfu.rshift(np.array([7]), np.array([0])).tolist() == [7]


def test_rsqrt_table():
  tm = np.arange(1 << 16, 4 << 16)
  r = sfu.rsqrt_mant_fx(tm) / 2 ** 15
  exact = 1 / np.sqrt(tm / 2 ** 16)
  assert np.abs(r - exact).max() < 1e-4
  assert sfu.rsqrt_mant_fx(tm).max() <= 1 << 15


def test_exp_neg():
  dq = np.arange(-(16 << 15), 1)
  e = sfu.exp_neg_fx(dq)
  assert np.abs(e / 2 ** 15 - np.exp(dq / 2 ** 15)).max() < 1e-4
  assert e.min() >= 0 and e.max() <= 1 << 15
  assert (np.diff(e) >= -1).all()    # monotone in d up to 1 LSB at segment joins


def test_symlog():
  rng = np.random.default_rng(0)
  x = np.concatenate([np.arange(-(1 << 18), 1 << 18, 3),
                      (rng.uniform(-3e4, 3e4, 100000) * 2 ** 16).astype(np.int64),
                      [-(1 << 31), (1 << 31) - 1, 0]])
  y = sfu.symlog_fx(x) / 2 ** 11
  xf = x / 2 ** 16
  assert np.abs(y - np.sign(xf) * np.log1p(np.abs(xf))).max() < 4e-4
  assert sfu.symlog_fx(np.array([0]))[0] == 0
  xs = x[x > -(1 << 31)]
  assert (sfu.symlog_fx(-xs) == -sfu.symlog_fx(xs)).all()


def test_gauss_icdf():
  w = noise.XorShift64(5).words(100000)
  extra = np.array([0, 1, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF, 1 << 30, (1 << 30) - 1], np.uint32)
  w = np.concatenate([w, extra])
  g = sfu.gauss_icdf_fx(w) / 2 ** 12
  ex = noise.gauss_exact(w)
  core = np.abs(ex) < 4.5
  assert np.abs(g - ex)[core].max() < 5e-4
  assert np.abs(g).max() < 6.0                         # tail truncated near 5.9 sigma
  # Symmetry: flipping the sign bit negates.
  assert (sfu.gauss_icdf_fx(w ^ np.uint32(1 << 31)) == -sfu.gauss_icdf_fx(w)).all()
  r = g[:100000]
  assert abs(r.mean()) < 0.02 and abs(r.std() - 1) < 0.02


def test_xorshift64_reference():
  # Independent restatement of Marsaglia's xorshift64 (13, 7, 17), seed 1.
  s, out = 1, []
  for _ in range(5):
    s ^= (s << 13) % (1 << 64)
    s ^= s >> 7
    s ^= (s << 17) % (1 << 64)
    out.append(s >> 32)
  assert noise.XorShift64(1).words(5).tolist() == out
  with pytest.raises(AssertionError):
    noise.XorShift64(0)


def test_tanh_fine_matches_teammate_at_q4_11():
  from golden import fixed as gf
  x = np.arange(-(1 << 15), 1 << 15)
  assert np.array_equal(sfu.tanh_fine_fx(x, 11), gf.tanh_fx(x))
  v = np.arange(-(1 << 19), 1 << 19, 13)
  t = sfu.tanh_fine_fx(v, 15) / 2 ** 15
  assert np.abs(t - np.tanh(v / 2 ** 15)).max() < 4.5e-4
  small = np.abs(v) < (1 << 11)          # first segment: secant + table rounding < 5e-5
  assert np.abs(t - np.tanh(v / 2 ** 15))[small].max() < 6e-5
