"""Fixed-point acting step: unit properties of each epilogue and of the whole step."""
from fractions import Fraction

import numpy as np
import pytest

from golden import fixed as gf
from fullstep.golden import fixed as FX
from fullstep.golden import model as M


def test_wrap32_order_independent():
  rng = np.random.default_rng(0)
  terms = rng.integers(-(1 << 30), 1 << 30, 200)
  a = FX.wrap32(np.cumsum(terms)[-1])
  b = 0
  for t in rng.permutation(terms):
    b = int(FX.wrap32(b + t))
  assert a == b


def test_gru_matches_teammate_kernel():
  rng = np.random.default_rng(1)
  G, B = 8, 64
  W = rng.normal(0, 0.3, (G, B, 3 * B))
  b = rng.normal(0, 0.5, G * 3 * B)
  p = {'dyn/dyngru/kernel': W, 'dyn/dyngru/bias': b}
  q = FX.quantize_layer(p, M.LAYER['dyn/dyngru'], wf=13, bs=0)
  for _ in range(5):
    x = rng.integers(-16000, 16000, (G, B))
    h = rng.integers(-32768, 32768, G * B)
    mine = FX.gru_step_fx(FX.mac_block(x, q), h, 13, G)
    wq, bq = gf.quantize_block_params(W[0], b[:3 * B])
    ref = [gf.kernel_fx(x[k], h[k * B:(k + 1) * B], *gf.quantize_block_params(W[k], b[k * 3 * B:(k + 1) * 3 * B]))
           for k in range(G)]
    assert np.array_equal(mine, np.concatenate(ref))


class _Q:
  def __init__(self, wf, s, sf):
    self.wf, self.s, self.sf = wf, np.asarray(s, np.int64), sf


@pytest.mark.parametrize('N', [8, 64, 512])
@pytest.mark.parametrize('scale_exp', [-12, -4, 0, 6])
def test_norm_silu_vs_float(N, scale_exp):
  rng = np.random.default_rng(N + 100 + scale_exp)
  wf, sf = 15, 14
  s = rng.uniform(0.5, 1.5, N)
  q = _Q(wf, gf.quantize(s, sf, 16), sf)
  for _ in range(10):
    v = rng.normal(0, 2.0 ** scale_exp, N)
    acc = np.round(v * 2 ** (11 + wf)).astype(np.int64)
    acc = np.clip(acc, -(1 << 31), (1 << 31) - 1)
    out = FX.norm_silu_fx(acc, q) / 2 ** 11
    a = acc / 2 ** (11 + wf)
    y = a / np.sqrt(np.mean(a * a) + M.RMS_EPS) * (q.s / 2 ** sf)
    ref = y / (1 + np.exp(-y))
    assert np.abs(out - ref).max() < 2e-3, (N, scale_exp)


def test_norm_scale_invariance():
  """Block floating point: scaling every accumulator by 2^k moves the output by at most 1 LSB
  (only eps, a fixed 1e-4, does not scale)."""
  rng = np.random.default_rng(3)
  q = _Q(15, gf.quantize(rng.uniform(0.5, 1.5, 64), 14, 16), 14)
  acc = rng.integers(-(1 << 27), 1 << 27, 64)    # rms ~ 1.2 >> sqrt(eps)
  base = FX.norm_silu_fx(acc, q)
  for k in range(1, 4):
    assert np.abs(FX.norm_silu_fx(acc << k, q) - base).max() <= 1


def test_categorical_exact_inverse_cdf():
  rng = np.random.default_rng(4)
  S, C, wf = 32, 4, 15
  for _ in range(20):
    acc = rng.integers(-(1 << 27), 1 << 27, (S, C))
    u = rng.integers(0, 1 << 16, S)
    idx, probs, aux = FX.categorical_fx(acc, wf, u)
    e = aux['e']
    for g in range(S):
      Z = int(e[g].sum())
      cdf = Fraction(0)
      want = C - 1
      for k in range(C):
        cdf += Fraction(99, 100) * Fraction(int(e[g, k]), Z) + Fraction(1, 100 * C)
        if Fraction(int(u[g]), 1 << 16) < cdf:
          want = k
          break
      assert idx[g] == want
    assert np.allclose(probs.sum(-1), 1.0)


def test_categorical_frequencies():
  rng = np.random.default_rng(5)
  acc = np.array([[0, 1 << 26, -(1 << 26), 1 << 25]], np.int64)
  n = 40000
  u = rng.integers(0, 1 << 16, n)
  counts = np.zeros(4)
  for i in range(n):
    idx, probs, _ = FX.categorical_fx(acc, 15, u[i:i + 1])
    counts[idx[0]] += 1
  assert np.abs(counts / n - probs[0]).max() < 0.01


def test_action_clip_and_formats():
  rng = np.random.default_rng(6)
  a, aux = FX.action_fx(rng.integers(-(1 << 30), 1 << 30, 6), rng.integers(-(1 << 30), 1 << 30, 6), 15, 15,
                        rng.integers(0, 1 << 32, 6, dtype=np.uint64).astype(np.uint32))
  assert (aux['std'] >= FX.MINSTD_Q).all() and (aux['std'] <= 32767).all()
  assert np.abs(a).max() < 1 << 15


def test_onehot_operands():
  z = np.array([2, -1, 0])
  x = FX.onehot_x(z, 4)
  assert x.tolist() == [0, 0, 2048, 0, 0, 0, 0, 0, 2048, 0, 0, 0]
