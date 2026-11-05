"""Unit tests for the integer primitives and the kernel's numerics (spec §3.1)."""
import numpy as np
import pytest

from golden import fixed
from golden import params as P


@pytest.mark.parametrize('v,k,expected', [
    (1, 1, 1), (-1, 1, 0),        # +-0.5 -> ties round up (toward +inf)
    (3, 1, 2), (-3, 1, -1),       # +-1.5
    (2, 2, 1), (-2, 2, 0),        # +-0.5
    (6, 2, 2), (-6, 2, -1),       # +-1.5
    (5, 2, 1), (-5, 2, -1),       # +-1.25
    (7, 2, 2), (-7, 2, -2),       # +-1.75
    (12345, 0, 12345),            # k = 0 is the identity
])
def test_rnd_shift_ties_and_signs(v, k, expected):
  assert fixed.rnd_shift(v, k) == expected


def test_rnd_shift_matches_floor_half_up():
  v = np.arange(-5000, 5000)
  for k in (1, 7, 11, 13, 15):
    assert np.array_equal(fixed.rnd_shift(v, k), np.floor(v / 2 ** k + 0.5).astype(np.int64))


def test_saturation():
  assert fixed.sat(40000, 16) == 32767 and fixed.sat(-40000, 16) == -32768
  assert fixed.sat(32767, 16) == 32767 and fixed.sat(-32768, 16) == -32768
  assert fixed.sat(2 ** 40, 32) == 2 ** 31 - 1


def test_quantize_rounding_and_saturation():
  lsb = 2.0 ** -11
  assert fixed.q_x(0.5 * lsb) == 1 and fixed.q_x(-0.5 * lsb) == 0  # ties half up
  assert fixed.q_x(1.4 * lsb) == 1 and fixed.q_x(-1.6 * lsb) == -2
  assert fixed.q_x(16.0) == 32767 and fixed.q_x(-16.0) == -32768 and fixed.q_x(-100.0) == -32768
  assert fixed.q_h(1.0) == 32767 and fixed.q_h(-1.0) == -32768
  assert fixed.q_w(4.0) == 32767 and fixed.q_w(-4.0) == -32768


def test_abs_of_minus_16_needs_17_bits():
  """x = -16 (-32768 in Q4.11): |x| = 32768 overflows 16 bits; the model must not wrap."""
  assert fixed.tanh_fx(-32768) == -32767
  assert fixed.tanh_fx(-32768) == -fixed.tanh_fx(32767)
  assert fixed.sigmoid_fx(-32768) == 1  # t = -16384 -> tanh = -32767 -> (-32767 >> 1) + 16384
  wrapped = np.int16(-32768)            # what a 16-bit abs would see
  assert np.abs(wrapped) == -32768      # (demonstrates the overflow the spec warns about)


def test_update_bias_folded_before_quantizing():
  b = np.zeros(3 * P.B, np.float32)
  b[2 * P.B:] = 0.25
  Wq, bq = fixed.quantize_block_params(np.zeros((P.B, 3 * P.B)), b)
  assert np.all(bq[:2 * P.B] == 0)
  assert np.all(bq[2 * P.B:] == fixed.q_w(0.25 - 1.0))


def _blend(h, c, u):
  return h + fixed.rnd_shift(u * (c - h), P.BLEND_SHIFT)


def test_blend_stays_between_h_and_c():
  rng = np.random.default_rng(0)
  h = rng.integers(-32768, 32768, 200000)
  c = rng.integers(-32767, 32768, 200000)
  u = rng.integers(0, 32768, 200000)
  out = _blend(h, c, u)
  assert np.all(out >= np.minimum(h, c)) and np.all(out <= np.maximum(h, c))
  ext = np.array([-32768, -32767, 0, 32767])
  for hh in ext:
    for cc in (-32767, 32767):
      for uu in (0, 1, 16384, 32767):
        prod = uu * (cc - hh)
        assert abs(prod) + (1 << 14) < 2 ** 31  # u*(c-h) + half fits a signed 32-bit word
        o = _blend(hh, cc, uu)
        assert min(hh, cc) <= o <= max(hh, cc)


def test_kernel_uses_one_multiply_blend_and_keeps_h_in_q015():
  rng = np.random.default_rng(1)
  for scale in (0.15, 1.0, 3.0):  # 3.0 drives pre-activations into saturation
    W = rng.normal(0, scale, (P.B, 3 * P.B))
    b = rng.normal(0, 1.0, 3 * P.B)
    Wq, bq = fixed.quantize_block_params(W, b)
    xq = fixed.q_x(rng.normal(0, 4, (32, P.B)))
    hq = rng.integers(-32768, 32768, (32, P.B))
    h_new, it = fixed.kernel_fx(xq, hq, Wq, bq, return_internals=True)
    assert np.array_equal(h_new, _blend(hq, it['c'], it['u']))
    assert h_new.min() >= -32768 and h_new.max() <= 32767
    assert np.all(h_new >= np.minimum(hq, it['c'])) and np.all(h_new <= np.maximum(hq, it['c']))


def test_kernel_accumulator_and_requantization():
  rng = np.random.default_rng(2)
  W = rng.normal(0, 0.2, (P.B, 3 * P.B))
  b = rng.normal(0, 0.5, 3 * P.B)
  Wq, bq = fixed.quantize_block_params(W, b)
  xq = fixed.q_x(rng.normal(0, 1, P.B))
  _, it = fixed.kernel_fx(xq, np.zeros(P.B, np.int64), Wq, bq, return_internals=True)
  acc = (bq << 11) + xq @ Wq
  assert np.array_equal(it['acc'], acc)
  assert np.array_equal(it['pre'], np.clip((acc + (1 << 12)) >> 13, -32768, 32767))
  assert np.array_equal(it['r'], fixed.sigmoid_fx(it['pre'][:P.B]))
  assert np.array_equal(it['u'], fixed.sigmoid_fx(it['pre'][2 * P.B:]))
  assert np.array_equal(it['c'], fixed.tanh_fx(np.clip((it['r'] * it['pre'][P.B:2 * P.B] + (1 << 14)) >> 15,
                                                       -32768, 32767)))


def test_hw_acc_range_guard():
  """acc = 2^31 - 2048 is inside Q7.24 [-128, 128) but wraps in the generic kernels' 32-bit rounding add."""
  B, G = P.B, P.BLOCKS
  Wq = np.zeros((G, B, 3 * B), np.int64)
  bq = np.zeros((G, 3 * B), np.int64)
  xq = np.zeros((1, G, B), np.int64)
  fixed.check_hw_acc_range(xq, Wq, bq)  # all zero: fine
  Wq[0, :, 0] = 1024
  bq[0, 0] = 31
  xq[0, 0, :] = 32767
  acc, _ = fixed.accumulate(xq[:, 0], Wq[0], bq[0])
  assert acc[0, 0] == (1 << 31) - 2048 and acc[0, 0] > fixed.ACC_HW_MAX
  with pytest.raises(ValueError, match='hardware range'):
    fixed.check_hw_acc_range(xq, Wq, bq)
  bq[0, 0] = 29  # acc = 2^31 - 6144: computed exactly
  fixed.check_hw_acc_range(xq, Wq, bq)
